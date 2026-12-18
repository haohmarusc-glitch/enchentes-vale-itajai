#!/usr/bin/env python3
"""Testes das consultas do guia da API da DCSC (`consulta_dcsc_site.py`) — as únicas aceitas desde ~17/11/2026.

    python3 scripts/teste_consulta_dcsc_site.py
"""
import hashlib
import re
import sys
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import consulta_dcsc_site as c

FECHADA = [{"message": "Consulta não permitida. Use exatamente o texto das consultas do guia da API.",
            "extensions": {"code": "QUERY_NOT_ALLOWED"}}]
HASH_TAGS = "6162a73452b3bff3e6ce63667fb0af39b190ae4638c20cd880473a9e8503c052"
HASH_HISTORIC = "1d4be1a8331af38f75cd1844143beb348cde0c45c39b872f2dfee669320a1cfb"
OK = {"data": {"tags_data": {"qualle_meteorologia": [{"codigo": "DCSC-00019"}]}}}


class TextoDoGuia(unittest.TestCase):
    def test_os_textos_sao_os_do_guia_sem_mudanca(self):
        """Montar à mão já deu 400 (armadilha 9). Trocar o texto exige copiar de novo do guia."""
        self.assertEqual(hashlib.sha256(c.ARQUIVO.read_bytes()).hexdigest(), HASH_TAGS)
        self.assertEqual(hashlib.sha256(c.ARQUIVO_HISTORIC.read_bytes()).hexdigest(), HASH_HISTORIC)

    def test_traz_o_que_os_coletores_leem(self):
        plano = re.sub(r"\s+", " ", c.TAGS_DATA_DO_GUIA)
        for campo in ("codigo", "name { prefix general local }", "timestamp", "type",
                      "rio_nivel { value", "rio_nivel_tendencia { value", "rio_nome { value }",
                      "rio_area_drenagem { value }", "h024 { value", "h168 { value", "h001 { value",
                      "h012 { value", "tem_nivel_do_rio", "bacia latitude longitude"):
            self.assertIn(campo, plano)
        self.assertIn('clients: ["secretaria-de-defesa-civil"]', plano)

    def test_nao_traz_rio_alarmes(self):
        """A faixa estadual sai `indisponivel` — nunca inventada."""
        self.assertNotIn("rio_alarmes", c.TAGS_DATA_DO_GUIA)
        self.assertIn("rio_alarmes", c.MOTIVO_SEM_ALARMES)

    def test_ordem_de_senstermica_h168_e_a_do_guia(self):
        """O guia avisa: em `senstermica.historico.h168` a ordem é máxima, mínima, média — e a ordem conta."""
        plano = re.sub(r"\s+", " ", c.TAGS_DATA_DO_GUIA)
        trecho = plano[plano.index("senstermica"):plano.index("temperatura")]
        self.assertIn("h168 { maxima { value } minima { value } media { value } }", trecho)

    def test_historic_tem_os_valores_que_mudam_so_em_variaveis(self):
        plano = re.sub(r"\s+", " ", c.HISTORIC_DO_GUIA)
        for var in ("$stationCode", "$startDate", "$endDate", "$interval"):
            self.assertIn(var, plano)
        self.assertIn("opts: { ordenacao: ASC }", plano)


class Pedido(unittest.TestCase):
    def test_pede_o_texto_do_guia_uma_vez(self):
        pedir = unittest.mock.Mock(return_value=OK)
        est, consulta = c.tags_data(pedir)
        self.assertEqual(est, [{"codigo": "DCSC-00019"}])
        pedir.assert_called_once_with(c.TAGS_DATA_DO_GUIA)
        self.assertEqual(consulta, {"degrau": "guia", "motivo": c.MOTIVO_SEM_ALARMES})

    def test_recusa_levanta_com_a_mensagem_da_api(self):
        pedir = unittest.mock.Mock(return_value={"errors": FECHADA})
        with self.assertRaises(RuntimeError) as ctx:
            c.tags_data(pedir)
        self.assertIn("Consulta não permitida", str(ctx.exception))
        pedir.assert_called_once()

    def test_erro_de_rede_levanta(self):
        pedir = unittest.mock.Mock(side_effect=RuntimeError("timeout"))
        with self.assertRaises(RuntimeError) as ctx:
            c.tags_data(pedir)
        self.assertIn("timeout", str(ctx.exception))


class Hora(unittest.TestCase):
    def test_sem_fuso_e_brasilia(self):
        """Conferido em 20/11/2026 22h57 UTC: a API marcava 19h55 sem fuso. Ler como UTC envelhece 3 h."""
        self.assertEqual(c.hora_de_brasilia("2026-11-20T19:55:00.000"), "2026-11-20T19:55:00")

    def test_com_offset_converte(self):
        self.assertEqual(c.hora_de_brasilia("2026-11-17T13:31:05+00:00"), "2026-11-17T10:31:05")
        self.assertEqual(c.hora_de_brasilia("2026-11-17T13:31:05Z"), "2026-11-17T10:31:05")

    def test_ilegivel_nao_vira_hora(self):
        for carimbo in (None, "", "ontem"):
            self.assertIsNone(c.hora_de_brasilia(carimbo))


class Corpo(unittest.TestCase):
    def test_400_com_errors_devolve_o_corpo(self):
        r = unittest.mock.Mock(status_code=400)
        r.json.return_value = {"errors": FECHADA}
        self.assertEqual(c.corpo(r), {"errors": FECHADA})
        r.raise_for_status.assert_not_called()

    def test_400_sem_json_levanta_o_erro_http(self):
        r = unittest.mock.Mock(status_code=400)
        r.json.side_effect = ValueError("não é JSON")
        r.raise_for_status.side_effect = RuntimeError("400 Client Error")
        with self.assertRaises(RuntimeError):
            c.corpo(r)

    def test_500_levanta(self):
        r = unittest.mock.Mock(status_code=500)
        r.raise_for_status.side_effect = RuntimeError("500 Server Error")
        with self.assertRaises(RuntimeError):
            c.corpo(r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
