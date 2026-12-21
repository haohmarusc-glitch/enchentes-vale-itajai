#!/usr/bin/env python3
"""
Avisa pelo ntfy quem entrou no site (ou tentou entrar e foi barrado).

O site fica atrás do Cloudflare Access (docs/PUBLICACAO-E-ACESSO.md). Cada vez que
alguém digita o e-mail e o código, o Access grava um registro de autenticação. Este
script lê esses registros e manda uma notificação por entrada nova:

    python3 scripts/avisar_acessos.py            # roda pelo cron, a cada 10 min
    python3 scripts/avisar_acessos.py --testar   # manda uma notificação de teste
    python3 scripts/avisar_acessos.py --listar   # só mostra as entradas, sem avisar

O QUE ELE VÊ E O QUE NÃO VÊ. O registro é de LOGIN, não de visita: quem já tem a
sessão aberta volta ao site sem gerar linha nova até a sessão expirar.
Quem não está na lista não recebe o código (o Access diz que mandou, mas não
manda), então a tentativa quase nunca vira registro "barrado" (conferido em
21/12/2026). O aviso que importa é o de quem entrou.

PRIMEIRA RODADA. Sem estado guardado, o script marca a entrada mais recente como
"já vista" e não avisa nada — para não disparar o histórico inteiro de uma vez.
Daí em diante, avisa só o que for novo.

CREDENCIAIS, no .env (nunca no código, nunca no chat):

    CLOUDFLARE_API_TOKEN=   o mesmo token do autorizar_email.py, com MAIS uma
                            permissão de conta: "Access: Audit Logs — Read"
    CLOUDFLARE_ACCOUNT_ID=  o mesmo do autorizar_email.py
    NTFY_URL=               endereço do tópico, ex.: https://ntfy.sh/<tópico>
                            No ntfy.sh, quem souber o nome do tópico lê as
                            mensagens: use um nome longo e difícil de adivinhar,
                            ou um servidor próprio com NTFY_TOKEN.
    NTFY_TOKEN=             opcional; token de acesso do servidor ntfy
    ACESSOS_IGNORAR=        opcional; e-mails separados por vírgula que não geram
                            aviso (o seu, por exemplo)

O estado (até onde já avisou) fica em data/tempo-real/estado_acessos.json, que o
.gitignore já deixa fora do repositório. Se o ntfy falhar, o estado não avança e a
entrada é avisada na rodada seguinte.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import requests

from comum import DADOS, USER_AGENT, carrega_env

API = "https://api.cloudflare.com/client/v4"
ESTADO = DADOS / "tempo-real" / "estado_acessos.json"
#: Só os registros da aplicação do site (o domínio próprio e as pré-visualizações).
DOMINIO_DO_SITE = "enchentes"
BRASILIA = timezone(timedelta(hours=-3))
#: Mais que isso numa rodada vira um aviso só, com a contagem.
MAX_AVISOS_POR_RODADA = 10

LerLogs = Callable[[str | None], list[dict[str, Any]]]
Publicar = Callable[[dict[str, Any]], None]


class ErroAcessos(Exception):
    """Erro com mensagem para quem roda o script — nunca carrega o token."""


# ---------------------------------------------------------------- Cloudflare

def leitor_cloudflare(token: str, conta: str) -> LerLogs:
    def ler(desde: str | None) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": 1000, "direction": "asc"}
        if desde:
            params["since"] = desde
        r = requests.get(
            f"{API}/accounts/{conta}/access/logs/access_requests", params=params, timeout=30,
            headers={"Authorization": f"Bearer {token}", "User-Agent": USER_AGENT},
        )
        try:
            dados = r.json()
        except ValueError as exc:
            raise ErroAcessos(f"Cloudflare: HTTP {r.status_code}, resposta não é JSON") from exc
        if r.status_code == 403:
            raise ErroAcessos("Cloudflare recusou (HTTP 403): o token precisa da permissão de conta "
                              "'Access: Audit Logs — Read' (My Profile → API Tokens → Edit)")
        if not r.ok or not dados.get("success", False):
            erros = "; ".join(f"{e.get('code')}: {e.get('message')}" for e in dados.get("errors") or [])
            raise ErroAcessos(f"Cloudflare: HTTP {r.status_code} — {erros or 'sem detalhe'}")
        return list(dados.get("result") or [])
    return ler


# ---------------------------------------------------------------- ntfy

def publicador_ntfy(url: str, token: str | None) -> Publicar:
    """Publica pelo formato JSON do ntfy (POST na raiz do servidor), que aceita acento no título."""
    partes = urlsplit(url)
    topico = partes.path.strip("/")
    if partes.scheme != "https" or not partes.netloc or not topico or "/" in topico:
        raise ErroAcessos("NTFY_URL precisa ser https://servidor/<tópico>")
    raiz = f"{partes.scheme}://{partes.netloc}"
    cabecalhos = {"User-Agent": USER_AGENT}
    if token:
        cabecalhos["Authorization"] = f"Bearer {token}"

    def publicar(msg: dict[str, Any]) -> None:
        r = requests.post(raiz, json={"topic": topico, **msg}, headers=cabecalhos, timeout=30)
        if not r.ok:
            raise ErroAcessos(f"ntfy: HTTP {r.status_code}")
    return publicar


# ---------------------------------------------------------------- lógica

def chave(reg: dict[str, Any]) -> str:
    return str(reg.get("ray_id") or f"{reg.get('created_at')}|{reg.get('user_email')}|{reg.get('allowed')}")


def do_site(reg: dict[str, Any]) -> bool:
    return DOMINIO_DO_SITE in str(reg.get("app_domain") or "")


def hora_brasilia(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(BRASILIA).strftime("%d/%m %H:%M")
    except (ValueError, AttributeError):
        return "hora desconhecida"


def mensagem(reg: dict[str, Any]) -> dict[str, Any]:
    email = reg.get("user_email") or "e-mail não informado"
    pais = reg.get("country")
    linha = f"{email} · {hora_brasilia(str(reg.get('created_at') or ''))} (Brasília)"
    if pais:
        linha += f" · {str(pais).upper()}"
    if reg.get("allowed"):
        return {"title": "Entrou no site", "message": linha, "tags": ["white_check_mark"]}
    return {"title": "Tentativa barrada no site", "message": linha, "tags": ["no_entry"], "priority": 4}


def decidir(registros: list[dict[str, Any]], estado: dict[str, Any] | None,
            ignorar: set[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Devolve (mensagens a publicar, estado novo). Sem estado: só marca a linha de base."""
    regs = sorted((r for r in registros if do_site(r) and r.get("created_at")), key=lambda r: str(r["created_at"]))
    if not regs:
        return [], (estado or {"ultimo": None, "vistos": []})
    ultimo = str(regs[-1]["created_at"])
    vistos_novos = [chave(r) for r in regs if str(r["created_at"]) == ultimo]
    if estado is None:
        return [], {"ultimo": ultimo, "vistos": vistos_novos}

    antes = estado.get("ultimo")
    vistos = set(estado.get("vistos") or [])
    novos = [r for r in regs
             if (antes is None or str(r["created_at"]) > antes
                 or (str(r["created_at"]) == antes and chave(r) not in vistos))]
    if antes is not None and ultimo == antes:
        vistos_novos = sorted(vistos | set(vistos_novos))
    avisar = [r for r in novos if str(r.get("user_email") or "").lower() not in ignorar]

    msgs = [mensagem(r) for r in avisar[:MAX_AVISOS_POR_RODADA]]
    resto = avisar[MAX_AVISOS_POR_RODADA:]
    if resto:
        msgs.append({"title": "Mais entradas no site",
                     "message": f"Mais {len(resto)} registro(s) nesta rodada; veja Zero Trust → Logs → Access.",
                     "tags": ["information_source"]})
    return msgs, {"ultimo": ultimo, "vistos": vistos_novos}


def le_estado(caminho: Path) -> dict[str, Any] | None:
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (ValueError, OSError) as exc:
        raise ErroAcessos(f"estado ilegível em {caminho}: {exc}") from exc


def grava_estado(caminho: Path, estado: dict[str, Any]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(caminho)


def rodar(ler: LerLogs, publicar: Publicar, caminho: Path, ignorar: set[str]) -> str:
    estado = le_estado(caminho)
    # Um minuto de folga para trás: o filtro `since` da API não garante incluir o
    # próprio instante; a deduplicação por ray_id tira o repetido.
    desde = None
    if estado and estado.get("ultimo"):
        try:
            t = datetime.fromisoformat(str(estado["ultimo"]).replace("Z", "+00:00")) - timedelta(minutes=1)
            desde = t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            desde = None
    registros = ler(desde)
    msgs, novo = decidir(registros, estado, ignorar)
    for m in msgs:
        publicar(m)  # falhou → exceção antes de gravar: a rodada seguinte avisa de novo
    grava_estado(caminho, novo)
    if estado is None:
        return f"linha de base gravada ({novo.get('ultimo') or 'sem registros'}); nada avisado"
    return f"{len(msgs)} aviso(s) enviados"


def principal(argv: list[str] | None = None, ler: LerLogs | None = None,
              publicar: Publicar | None = None, caminho: Path = ESTADO) -> int:
    p = argparse.ArgumentParser(description="Avisa pelo ntfy quem entrou no site (Cloudflare Access).")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--testar", action="store_true", help="manda uma notificação de teste e sai")
    g.add_argument("--listar", action="store_true", help="mostra as entradas dos registros, sem avisar")
    a = p.parse_args(argv)

    carrega_env()
    try:
        if ler is None and not a.testar:
            conta = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
            token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
            if not conta or not token:
                raise ErroAcessos("falta CLOUDFLARE_ACCOUNT_ID e/ou CLOUDFLARE_API_TOKEN no .env")
            ler = leitor_cloudflare(token, conta)
        if a.listar:
            assert ler is not None
            regs = sorted((r for r in ler(None) if do_site(r)), key=lambda r: str(r.get("created_at")))
            for r in regs:
                m = mensagem(r)
                print(f"{'entrou ' if r.get('allowed') else 'BARRADO'}  {m['message']}")
            print(f"{len(regs)} registro(s)")
            return 0
        if publicar is None:
            url = os.environ.get("NTFY_URL", "").strip()
            if not url:
                raise ErroAcessos("falta NTFY_URL no .env (ex.: https://ntfy.sh/<tópico>)")
            publicar = publicador_ntfy(url, os.environ.get("NTFY_TOKEN", "").strip() or None)
        if a.testar:
            publicar({"title": "Teste do aviso de acessos",
                      "message": "Se chegou, o ntfy está ligado ao site.", "tags": ["bell"]})
            print("notificação de teste enviada")
            return 0
        ignorar = {e.strip().lower() for e in os.environ.get("ACESSOS_IGNORAR", "").split(",") if e.strip()}
        assert ler is not None
        print(rodar(ler, publicar, caminho, ignorar))
    except ErroAcessos as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(principal())
