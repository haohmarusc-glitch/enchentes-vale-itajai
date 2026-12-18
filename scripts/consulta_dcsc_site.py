#!/usr/bin/env python3
"""As duas consultas que a API da Defesa Civil de SC aceita, com o texto exato do guia oficial.

O QUE MUDOU (descoberto em 20/11/2026): entre 17/11/2026 10h31 e 20/11, a API GraphQL de
monitoramento.defesacivil.sc.gov.br passou a recusar toda consulta que não seja o texto de uma lista
fechada (HTTP 400 `QUERY_NOT_ALLOWED`, "Use exatamente o texto das consultas do guia da API"). Até
achar o guia, usamos o texto da consulta que o mapa público deles faz (copiado do JavaScript do site).

O GUIA (18/12/2026): a GETIN/SDC mandou o "DCSC Monitoramento - Guia da API" em resposta ao
atendimento de Ouvidoria nº 2026049897 (o C37; processo SGP-e SDC 00006220/2026). Transcrição em
`docs/GUIA-API-DCSC.md`. O que ele fixa:

- só duas consultas, `Tags_data` e `Historic`, com o texto do guia campo a campo. Espaço, quebra de
  linha e `__typename` não contam; tirar, acrescentar ou trocar a ordem de um campo faz recusar;
- até 120 requisições por minuto por IP, das quais no máximo 15 `historic`;
- `historic` só nos últimos 90 dias; datas em hora de Brasília (`AAAA-MM-DD HH:MM:SS`) ou ISO 8601;
- `timestamp` (tags_data) e `ts` (historic) em hora de Brasília, SEM fuso; `proximaAtualizacaoEm`
  em UTC;
- a `Tags_data` NÃO traz `rio_alarmes`. A faixa estadual (classificação da DCSC por estação) não se
  lê por esta API: a classificação estadual sai `indisponivel`, com o motivo, e nunca é inventada.

Os textos ficam em arquivos próprios, copiados sem mudança do anexo HTML do guia
(`consultas_dcsc/tags_data_do_guia.graphql` e `historic_do_guia.graphql`). A consulta do site, que
tinha um campo a mais (`barramento.nivel.extravasor`), saiu: era aceita em 18/12/2026, mas o
contrato escrito é o guia. Se a DCSC trocar o guia, copia-se o texto novo — nunca se monta à mão.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

PASTA = Path(__file__).resolve().parent / "consultas_dcsc"
ARQUIVO = PASTA / "tags_data_do_guia.graphql"
ARQUIVO_HISTORIC = PASTA / "historic_do_guia.graphql"

#: De onde veio o texto, e quando.
ORIGEM = ("DCSC Monitoramento - Guia da API, anexo da resposta da GETIN/SDC ao atendimento de "
          "Ouvidoria nº 2026049897 (SGP-e SDC 00006220/2026)")
RECEBIDO_EM = "2026-12-18"

TAGS_DATA_DO_GUIA: str = ARQUIVO.read_text(encoding="utf-8")
HISTORIC_DO_GUIA: str = ARQUIVO_HISTORIC.read_text(encoding="utf-8")

#: Limites do guia, por IP. `historic` tem o seu, dentro dos 120.
REQUISICOES_POR_MINUTO = 120
HISTORIC_POR_MINUTO = 15
HISTORIC_DIAS = 90

#: O que vai para `consulta.motivo` e, daí, para o motivo da classificação estadual indisponível.
MOTIVO_SEM_ALARMES = ("a consulta do guia da API da Defesa Civil de SC (a única Tags_data aceita) "
                      "não traz rio_alarmes")


#: Hora de Brasília (sem horário de verão desde 2019).
FUSO_BRASILIA = timezone(timedelta(hours=-3))


def instante(carimbo: Any) -> datetime | None:
    """O `timestamp` da DCSC como instante com fuso.

    Até 17/11/2026 a API mandava UTC com offset (`…+00:00`). Desde a lista fechada, a consulta do site
    devolve o carimbo SEM fuso (`2026-11-20T19:55:00.000`), e ele é hora de BRASÍLIA: conferido em
    20/11/2026 às 22h57 UTC pelo cabeçalho `Date` do próprio servidor, com 170 estações marcando 19h55.
    Ler o sem-fuso como UTC deixaria toda leitura três horas mais velha, e leitura velha não pinta.
    Com offset, o offset manda; sem offset, Brasília.
    """
    if not carimbo:
        return None
    try:
        t = datetime.fromisoformat(str(carimbo).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=FUSO_BRASILIA)


def hora_de_brasilia(carimbo: Any) -> str | None:
    """O carimbo da DCSC no formato do projeto: hora de Brasília sem fuso, em segundos."""
    t = instante(carimbo)
    return t.astimezone(FUSO_BRASILIA).replace(tzinfo=None).isoformat(timespec="seconds") if t else None


class Recusada(RuntimeError):
    """A API devolveu `errors`. `args[0]` é a lista crua de erros, para o motivo sair como a API disse."""


def mensagem(e: Exception) -> str:
    """O que a API disse, como ela disse: `errors[].message` do GraphQL, ou o erro HTTP."""
    arg = e.args[0] if e.args else None
    if isinstance(arg, list):
        textos = [x.get("message") for x in arg if isinstance(x, dict) and x.get("message")]
        if textos:
            return "; ".join(str(t) for t in textos)
    return str(e)


def corpo(resposta: Any) -> dict:
    """O JSON de uma resposta do `requests`. A recusa do GraphQL vem em HTTP 400 COM `errors`: devolve o
    corpo, para a mensagem da API chegar ao motivo (o `raise_for_status` só diria "400 Client Error")."""
    if getattr(resposta, "status_code", None) == 400:
        try:
            j = resposta.json()
        except ValueError:
            j = None
        if isinstance(j, dict) and j.get("errors"):
            return j
    resposta.raise_for_status()
    return resposta.json()


def estacoes(j: dict) -> list[dict]:
    if j.get("errors"):
        raise Recusada(j["errors"])
    return (((j.get("data") or {}).get("tags_data") or {}).get("qualle_meteorologia") or [])


def tags_data(pedir: Callable[[str], dict]) -> tuple[list[dict], dict[str, Any]]:
    """Pede a `Tags_data` do guia. Devolve (estações, consulta).

    `pedir(query) -> corpo JSON` faz o POST (e levanta em erro HTTP). `consulta` diz o texto usado e por
    que não há faixa estadual — o motor e o site não dizem "a DCSC não publicou" quando não houve leitura.
    """
    try:
        lista = estacoes(pedir(TAGS_DATA_DO_GUIA))
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"consulta do guia recusada: {mensagem(e)}") from e
    return lista, {"degrau": "guia", "motivo": MOTIVO_SEM_ALARMES}
