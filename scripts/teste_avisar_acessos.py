#!/usr/bin/env python3
"""Testes do avisar_acessos.py, com Cloudflare e ntfy de mentira — sem rede, sem token."""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import avisar_acessos as aa  # noqa: E402


def reg(email: str, quando: str, ok: bool = True, ray: str | None = None,
        dominio: str = "enchentes.premercadosc.com") -> dict[str, Any]:
    return {"user_email": email, "created_at": quando, "allowed": ok, "ray_id": ray or f"{email}-{quando}",
            "app_domain": dominio, "country": "br"}


class Cenario:
    def __init__(self, registros: list[dict[str, Any]]) -> None:
        self.registros = registros
        self.enviados: list[dict[str, Any]] = []
        self.desdes: list[str | None] = []
        self.falhar = False

    def ler(self, desde: str | None) -> list[dict[str, Any]]:
        self.desdes.append(desde)
        return list(self.registros)

    def publicar(self, msg: dict[str, Any]) -> None:
        if self.falhar:
            raise aa.ErroAcessos("ntfy: HTTP 500")
        self.enviados.append(msg)


class TesteAvisarAcessos(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.estado = Path(self.dir.name) / "estado_acessos.json"

    def tearDown(self) -> None:
        self.dir.cleanup()

    def rodar(self, c: Cenario, ignorar: set[str] | None = None) -> str:
        return aa.rodar(c.ler, c.publicar, self.estado, ignorar or set())

    def test_primeira_rodada_so_marca_a_linha_de_base(self) -> None:
        c = Cenario([reg("a@x.br", "2026-12-20T10:00:00Z"), reg("b@x.br", "2026-12-21T10:00:00Z")])
        self.assertIn("linha de base", self.rodar(c))
        self.assertEqual(c.enviados, [])
        self.assertEqual(c.desdes, [None])

    def test_avisa_so_o_que_e_novo_e_uma_vez(self) -> None:
        c = Cenario([reg("a@x.br", "2026-12-20T10:00:00Z")])
        self.rodar(c)
        c.registros.append(reg("vidal@x.gov.br", "2026-12-21T20:30:00Z"))
        self.rodar(c)
        self.assertEqual(len(c.enviados), 1)
        self.assertEqual(c.enviados[0]["title"], "Entrou no site")
        self.assertIn("vidal@x.gov.br", c.enviados[0]["message"])
        self.assertIn("21/12 17:30 (Brasília)", c.enviados[0]["message"])  # UTC−3
        self.rodar(c)
        self.assertEqual(len(c.enviados), 1, "a mesma entrada não pode avisar duas vezes")
        self.assertEqual(c.desdes[-1], "2026-12-21T20:29:00Z")  # um minuto de folga

    def test_mesmo_instante_com_ray_diferente_avisa(self) -> None:
        c = Cenario([reg("a@x.br", "2026-12-21T10:00:00Z", ray="r1")])
        self.rodar(c)
        c.registros.append(reg("b@x.br", "2026-12-21T10:00:00Z", ray="r2"))
        self.rodar(c)
        self.assertEqual([m["message"].split(" ")[0] for m in c.enviados], ["b@x.br"])
        self.rodar(c)
        self.assertEqual(len(c.enviados), 1)

    def test_barrado_tem_titulo_proprio(self) -> None:
        c = Cenario([])
        self.rodar(c)
        c.registros.append(reg("estranho@x.com", "2026-12-21T12:00:00Z", ok=False))
        self.rodar(c)
        self.assertEqual(c.enviados[0]["title"], "Tentativa barrada no site")

    def test_ignora_e_mail_configurado_e_outra_aplicacao(self) -> None:
        c = Cenario([])
        self.rodar(c)
        c.registros += [reg("Dono@Gmail.com", "2026-12-21T12:00:00Z"),
                        reg("x@x.br", "2026-12-21T12:01:00Z", dominio="outro.exemplo.com")]
        self.rodar(c, ignorar={"dono@gmail.com"})
        self.assertEqual(c.enviados, [])

    def test_falha_do_ntfy_nao_avanca_o_estado(self) -> None:
        c = Cenario([reg("a@x.br", "2026-12-20T10:00:00Z")])
        self.rodar(c)
        c.registros.append(reg("b@x.br", "2026-12-21T10:00:00Z"))
        c.falhar = True
        with self.assertRaises(aa.ErroAcessos):
            self.rodar(c)
        c.falhar = False
        self.rodar(c)
        self.assertEqual(len(c.enviados), 1)

    def test_muitas_entradas_viram_resumo(self) -> None:
        c = Cenario([])
        self.rodar(c)
        c.registros += [reg(f"p{i}@x.br", f"2026-12-21T12:{i:02d}:00Z") for i in range(13)]
        self.rodar(c)
        self.assertEqual(len(c.enviados), aa.MAX_AVISOS_POR_RODADA + 1)
        self.assertIn("Mais 3", c.enviados[-1]["message"])

    def test_ntfy_url_precisa_de_https_e_topico(self) -> None:
        for ruim in ("http://ntfy.sh/topico", "https://ntfy.sh/", "https://ntfy.sh/a/b"):
            with self.assertRaises(aa.ErroAcessos):
                aa.publicador_ntfy(ruim, None)

    def test_publicador_manda_json_na_raiz_com_topico(self) -> None:
        resp = mock.Mock(ok=True, status_code=200)
        with mock.patch.object(aa.requests, "post", return_value=resp) as post:
            aa.publicador_ntfy("https://ntfy.sh/meu-topico", "tk")({"title": "Á", "message": "m"})
        args, kw = post.call_args
        self.assertEqual(args[0], "https://ntfy.sh")
        self.assertEqual(kw["json"], {"topic": "meu-topico", "title": "Á", "message": "m"})
        self.assertEqual(kw["headers"]["Authorization"], "Bearer tk")

    def test_403_explica_a_permissao(self) -> None:
        resp = mock.Mock(status_code=403, ok=False)
        resp.json.return_value = {"success": False, "errors": [{"code": 10000, "message": "Authentication error"}]}
        with mock.patch.object(aa.requests, "get", return_value=resp):
            with self.assertRaisesRegex(aa.ErroAcessos, "Audit Logs"):
                aa.leitor_cloudflare("t", "c")(None)

    def test_principal_sem_ntfy_url_falha_sem_avisar(self) -> None:
        c = Cenario([])
        err = io.StringIO()
        with mock.patch.dict(aa.os.environ, {"NTFY_URL": ""}, clear=False), \
                mock.patch.object(aa, "carrega_env"), contextlib.redirect_stderr(err):
            self.assertEqual(aa.principal([], ler=c.ler, caminho=self.estado), 1)
        self.assertIn("NTFY_URL", err.getvalue())
        self.assertFalse(self.estado.exists())


if __name__ == "__main__":
    unittest.main()
