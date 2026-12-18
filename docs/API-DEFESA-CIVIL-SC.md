<!-- Levantado pelo Jefferson em 13/09/2026, a partir do bundle do próprio site. Trazido para o
     repo sem alteração de conteúdo; os blocos marcados "NOTA DO REPO" foram acrescentados aqui. -->

# API da Defesa Civil de SC — monitoramento.defesacivil.sc.gov.br

> **NOTA DO REPO (18/12/2026) — o guia oficial substitui este levantamento no que conflitar.** A DCSC mandou o
> "DCSC Monitoramento - Guia da API" em resposta ao C37 (e-SIC 2026049897): `docs/GUIA-API-DCSC.md`. Desde ~17/11/2026
> a API só aceita as duas consultas do guia (`Tags_data` e `Historic`), com o texto exato, até 120 pedidos por minuto
> e 15 `historic` por minuto por IP. A `Tags_data` do guia **não traz `rio_alarmes`**: as consultas e a seção sobre a
> faixa estadual abaixo são históricas. Os textos usados pelos coletores ficam em `scripts/consultas_dcsc/`.

Levantamento feito em 13/09/2026 a partir do bundle do próprio site.

## Endpoint

```
POST https://monitoramento.defesacivil.sc.gov.br/graphql
Content-Type: application/json
```

**Sem autenticação.** Não precisa de token, cookie nem chave.

### A regra que derruba quase toda tentativa

O servidor rejeita qualquer requisição cujo `operationName` não seja um dos
quatro nomes que o próprio site usa, respondendo `{"errors":[{"message":"Operação bloqueada."}]}`:

| operationName | o que devolve |
|---|---|
| `Tags_data` | leitura atual de todas as estações |
| `Historic` | série histórica de uma estação |
| `Radares` | imagens de radar |
| `Nowcasting` | subscription |

Os **campos** dentro da query são livres (dá para pedir mais do que o site pede —
foi assim que apareceram os alarmes). O que não pode mudar é o nome da operação
e o `client`, que tem de ser a string `"secretaria-de-defesa-civil"`.

Introspection (`__schema`, `__type`) está **aberta** e não sofre esse bloqueio.

---

## 1. `Tags_data` — leitura atual

```graphql
query Tags_data {
  tags_data(clients: ["secretaria-de-defesa-civil"]) {
    qualle_meteorologia {
      codigo type timestamp
      name     { prefix general local }
      position { bacia regiao latitude longitude altitude }
      data {
        rio {
          rio_nivel { value } rio_nivel_tendencia { value } rio_vazao { value }
          rio_alarmes {
            inundacao { ativo{value} status{value}
                        atencao{value} alerta{value} emergencia{value} }
            estiagem  { atencao{value} alerta{value} emergencia{value} }
          }
        }
        chuva { acumulado { h001{value} h024{value} h168{value} } }
      }
    }
  }
}
```

**174 estações** no total; **97** com nível de rio. Tipos: `Hidro`, `Meteo`,
`Pluvio`, `Barragem`. A bacia `SC - Rio Itajaí` tem 61 estações
(66 contando a região "Vale do Itajaí").

### `rio_alarmes` — o que é e o que não é

`atencao`, `alerta` e `emergencia` **não são as cotas em metros**. São flags
0/1 dizendo em que faixa a estação está *agora*. Ou seja: a API não publica a
tabela de cotas, mas publica a **classificação pronta** — o que resolve o
problema da régua colorida sem precisar da cota.

Amostra real de 13/09/2026 23:01:

| estação | nível | atenção | alerta | emergência | status |
|---|---|---|---|---|---|
| DCSC-00013 Rio do Sul | 5,46 | 1 | 0 | 0 | 2 |
| DCSC-00031 Laurentino | 5,49 | 1 | 0 | 0 | 2 |
| DCSC-00032 Lontras | 5,50 | 1 | 0 | 0 | 2 |
| DCSC-00020 Ibirama | 2,67 | 1 | 0 | 0 | 2 |
| DCSC-00018 Botuverá 1 | 3,19 | 1 | 0 | 0 | 2 |
| DCSC-00021 José Boiteux | 3,06 | 0 | 1 | 0 | 1 |
| DCSC-00039 Ituporanga | 3,42 | 0 | 1 | 0 | 1 |

O campo `status` acompanha a faixa (2 junto de `atencao`, 1 junto de `alerta`),
mas a numeração parece invertida em relação à severidade — **confirmar antes de
usar `status` sozinho**. O caminho seguro é ler as três flags.

### Cuidado com a unidade de `rio_nivel`

Vem misturado. Parte das estações informa **régua** (Indaial 6,39; Vidal Ramos 2,54;
Brusque 1,77) e parte informa **cota absoluta em metros acima do nível do mar**
(Rio do Campo 576,22; Atalanta 453,42; Mirim Doce 348,86). `unit` volta `null`.
Uma heurística prática: valor acima de ~100 é cota absoluta, não régua.

---

## 2. `Historic` — série histórica (o desbloqueio do Indaial)

```graphql
query Historic($stationCode: String!, $startDate: String!, $endDate: String!, $interval: QueryInterval) {
  historic(system: Qualle_Hidrometeorologia, client: "secretaria-de-defesa-civil",
           stationCode: $stationCode, startDate: $startDate, endDate: $endDate,
           interval: $interval, opts: { ordenacao: ASC })
}
```

Variáveis: datas em ISO-8601 UTC. `interval` ∈ `MIN_5, MIN_10, MIN_15, MIN_30,
HOUR_1, HOUR_3, HOUR_6, HOUR_12, HOUR_24, HOUR_48, HOUR_72, HOUR_96, HOUR_168`.

Resposta (`JSON` escalar): `{ items: [...], totalCount: n }`, cada item:

```json
{"ts":"2026-09-05T22:00:00.000","codigo":"DCSC-00006",
 "rio_nivel":6.14,"rio_variacao":0,
 "chuva_mm":0.08,"chuva_total":0.08,"chuva_taxa_med":0.125,"chuva_taxa_max":1.3,
 "bateria_v":12.375}
```

**DCSC-00006 (Indaial) responde normalmente** — era exatamente o ponto que estava
travado. Teste feito: 30 dias em `HOUR_1` = 743 pontos; 30 dias em `MIN_5` = 8.631 pontos.

### Os dois limites (medidos, não documentados)

1. **Janela por requisição:** até ~70 dias passa, 90 dias é recusado. Use ≤ 60 dias por chamada.
2. **Profundidade:** `startDate` só pode ir até **~89 dias atrás**. A partir de 90
   dias tudo volta `Operação bloqueada`, seja qual for o tamanho da janela.
   Janelas inteiramente no passado funcionam (ex.: −60 a −30 dias), desde que
   dentro dos 89 dias.
3. Rajadas são bloqueadas. Dê ~1 s entre chamadas.

**Consequência para o projeto:** a API é uma janela móvel de 90 dias, não um
arquivo histórico. As enchentes de 1983, 1984, 2008, 2011 e 2023 **não estão
aqui** — continuam dependendo da ANA/Hidroweb, do CEOPS/FURB e do ArcGIS da
Prefeitura de Itajaí. O jeito de ter histórico longo é começar a coletar agora e
acumular (é o que o `scripts/coletar_dcsc.py` faz, com append sem duplicar).

---

## 3. Outras fontes que o site usa

- `https://tile-service.quallecontrol.com.br/table.dcsc.rios.geom` — geometria dos rios (vector tiles)
- `https://tile-service.quallecontrol.com.br/table.dcsc.regioes.geom` — geometria das regiões
- `https://monitoramento.defesacivil.sc.gov.br/api/radares/imagens/` — imagens de radar
- Basemap: CARTO Voyager

---

## Exemplo mínimo (curl)

```bash
curl -s https://monitoramento.defesacivil.sc.gov.br/graphql \
  -H 'content-type: application/json' \
  -d '{"operationName":"Historic",
       "query":"query Historic($stationCode: String!, $startDate: String!, $endDate: String!, $interval: QueryInterval) { historic(system: Qualle_Hidrometeorologia, client: \"secretaria-de-defesa-civil\", stationCode: $stationCode, startDate: $startDate, endDate: $endDate, interval: $interval, opts: { ordenacao: ASC }) }",
       "variables":{"stationCode":"DCSC-00006",
                    "startDate":"2026-09-06T00:00:00.000Z",
                    "endDate":"2026-09-13T23:00:00.000Z",
                    "interval":"HOUR_1"}}'
```

---

## NOTA DO REPO — o que já existe aqui e o que esta API destrava

| já no repo | o que faz |
|---|---|
| `scripts/coleta_nivel_sc.py` | leitura ao vivo (`Tags_data`), com as sete armadilhas tratadas |
| `scripts/coleta_chuva_sc.py` | chuva da mesma fonte |
| `scripts/baixar_historico_dcsc.py` | **novo (13/09)** — baixa as janelas da `Historic` |
| `scripts/consolidar_historico_dcsc.py` | interpreta as janelas e escreve `data/series/dcsc/*.csv` |
| `docs/API-DCSC-CAMPOS-NOVOS.md` | investigação de `type` e `tem_nivel_do_rio` (03/09) |

O baixador grava a resposta **crua**, no formato que o consolidador já lê, e o consolidador é o
único lugar que interpreta (sentinelas, picos de sensor, cristas). De propósito: duas leituras
independentes do mesmo dado acabam divergindo, e a divergência aparece numa cheia.

### ⚠️ A unidade de `rio_nivel` é o risco desta fonte

A própria API mistura **régua** com **cota absoluta acima do nível do mar** e devolve `unit: null`.
Na amostra de 13/09: Indaial 6,39 e Brusque 1,77 são régua; Rio do Campo 576,22 e Atalanta 453,42
são altitude. O `coleta_nivel_sc.py` descarta acima de 30 m — mas **Ilhota 9,96 m e Guabiruba
24,83 m passam pelo filtro e ninguém conferiu em que zero estão**.

Vale aqui a regra nº 1 do projeto: uma cota só pinta quando está amarrada à MESMA régua da
leitura. Nível da rede estadual sai com `usar_para_cota=False` até um offset ser calibrado por
estação — e um ponto só não basta (o caso Brusque, em 01/09: "offset ~0" às 17 h virou 1,9 m de
diferença às 23 h).

### `rio_alarmes` — a saída para pintar sem ter a cota

O campo publica, por estação, as flags `atencao`/`alerta`/`emergencia` **já classificadas pela
Defesa Civil de SC, no datum dela**. Isso contorna o problema acima sem violá-lo: não se compara
metro com metro nem se inventa cota — mostra-se a faixa que a fonte declara, dizendo de quem é.
É a rota mais curta para as cidades que hoje ficam cinzas por falta de cota casada com a régua.

**Coletado desde 14/09/2026** (`coleta_nivel_sc.classificar_alarmes`, aprovado pelo Jefferson com
condições): a `QUERY_CAMPOS_NOVOS` pede `rio_alarmes.inundacao`; cada leitura de
`ultimo_nivel_sc.json` ganha `classificacao_estadual` com `faixa` ∈ {atencao, alerta, emergencia}
ou `null`, mais o bruto (`ativo`, as três flags, `status`) e um `motivo` quando não há faixa.
Regras: `ativo = true` obrigatório; no máximo UMA flag ligada (duas = contraditório = `null`);
**"normal" não é afirmado** enquanto a semântica de `ativo` sem flag e a numeração de `status` não
forem validadas com dados reais na VPS. O site mostra a faixa no painel "Nível bruto — rede
estadual", rotulada como **classificação da Defesa Civil de SC**, só com leitura recente; nada disto
entra em `leituras`, então o bot de cotas não dispara por isto. A série `nivel-sc-AAAA-MM.ndjson`
guarda `faixa_estadual` por leitura — é com ela que se valida a semântica.

**Achado da primeira execução real (14/09/2026, 22:03 BRT, VPS):** a query enriquecida de 03/09
respondia **HTTP 400** e o coletor caía em silêncio para a query de 01/09 — ou seja, `type`,
`tem_nivel_do_rio` e agora `rio_alarmes` nunca tinham chegado; a classificação por dicionário
(`NAO_MEDE_NIVEL`/`SUSPEITAS`) foi o que valeu o tempo todo. Causa de forma: `rio_nome` e
`rio_area_drenagem` são objetos e exigem `{ value }` (é assim no script de 13/09, que funcionou), e
`filter { relacao { … } }` não existe no levantamento por introspecção. A query foi alinhada à
forma provada e o `filter` saiu. **Confirmar na próxima execução**: o aviso "query enriquecida …
recusada" NÃO pode aparecer; se aparecer, o 400 tem outra causa e a `Historic` de introspecção decide.

**✅ Semântica validada (VPS, 14/09/2026 22:10 BRT, 25 estações da bacia, query alinhada):**

| padrão observado | estações | significado |
|---|---|---|
| `ativo=false`, sem flag, `status=0` | Agronômica 4,58 · **Ascurra 8,26** · Benedito Novo · Indaial 6,38 · Ilhota 9,76 · Arraial | **sem faixas configuradas pelo estado** — Ascurra é a prova: a COMPDEC escreveu que "não existe referência de faixa estabelecida pelo estado em cima de nossas cotas" |
| `ativo=true`, sem flag, `status=0` | Brusque 1,73 · Timbó 2,42 · Vidal Ramos 2,54 · Taió 4,53 · Agrolândia 0,90 · Pouso Redondo · Trombudo · Dr. Pedrinho · Pres. Getúlio · R. Cedros · barragens (11) | **NORMAL** — Brusque abaixo da atenção estadual de 3 m confirma |
| `ativo=true`, `atencao=1`, `status=2` | Rio do Sul 5,48 · Lontras 5,39 · Laurentino 5,39 · Ibirama 2,67 · Botuverá 3,19 | atenção — Rio do Sul 5,48 também é atenção na régua municipal (4,50–5,50) |
| `ativo=true`, `alerta=1`, `status=1` | José Boiteux 3,05 · Ituporanga 3,44 | alerta |

Conclusões gravadas em `coleta_nivel_sc.classificar_alarmes`: `ativo` = "tem faixas configuradas",
não "alarme disparado"; `ativo=true` sem flag = **normal** (agora afirmado); `status` é rótulo
(0 normal, 2 atenção, 1 alerta e, observado em 08/10/2026, **3 emergência** — Ituporanga 4,17 m
com `emergencia=1`), nunca decide. Nenhuma leitura contraditória na amostra.

### O mapa oficial NÃO mostra `rio_alarmes` (auditoria do bundle, 08/10/2026)

Pergunta que motivou: o site pintava Ituporanga de **vermelho** ("faixa estadual: emergência",
DCSC-00039 a 4,17 m) enquanto o mapa de `monitoramento.defesacivil.sc.gov.br` mostrava o marcador
**cinza**, sem a palavra "emergência". Baixei os 28 arquivos JS do site oficial (`/assets/*.js`,
bundle `DbhlrD0K5T.js` e os chunks que ele importa) e li o código. Conclusões, com o lugar no código:

1. **As consultas do mapa oficial não pedem `rio_alarmes`.** A `query Tags_data` (poll de 5 min) e a
   `subscription Nowcasting` (`nowcasting_unique`) pedem `codigo`, `name`, `show`, `timestamp`,
   `position`, `data.rio.{rio_nome, rio_nivel, rio_nivel_tendencia, rio_area_drenagem,
   homologacao.relacao.valido}` e os blocos de chuva, pressão, temperatura etc. O campo
   `rio_alarmes` só existe na API; o site oficial nunca o lê.
2. **Nenhum chunk contém as palavras "alarme", "atenção", "alerta" ou "emergência".** A
   classificação não aparece em texto em lugar nenhum da interface — nem no mapa, nem na página da
   estação (`/estacao/:codigo`), nem na tabela.
3. **Na visualização "Rio" todo marcador é cinza por construção.** O catálogo
   `opcoesVisualizacao` do mapa define `rio: { periodos: [{ key: "NivelRio", label: "Nível Atual" }],
   showOnZero: true }` **sem `legenda`**, enquanto chuva, temperatura, umidade etc. têm escala
   (`{modo, cores, minimo, maximo}`). O componente `MarcadorMapa` faz `let cor = "gray"; if
   (legenda) { … escolhe a cor pelos ranges … }` — sem legenda, fica `"gray"`. O cinza não é
   "normal": é "esta visualização não tem escala de cor".
4. **A visualização padrão é "Chuva" (3 h), com `showOnZero: false`:** estação Hidro com 0 mm nas
   últimas 3 h some ou fica no cinza da escala de chuva — também sem relação com o nível do rio.
5. **Opacidade = idade.** `opacity: minutos_desde_timestamp < 60 ? 1 : 0.4`. Marcador apagado é
   leitura com mais de 60 min, não faixa.

**Confirmação empírica (08/10/2026, 14:41 UTC), para não ficar só na leitura do código.** Abri o mapa oficial
num Chromium controlado (Playwright; as requisições passam pelo Node com TLS verificado e o SharedWorker do
site fica desligado para a página buscar o GraphQL por HTTP), troquei "Tipo de Dado" para **"Nível do Rio"**
e li, no DOM, a cor computada de cada marcador:

- **96 marcadores visíveis, 96 em `rgb(128, 128, 128)`** — nenhum de outra cor;
- entre eles, os três que a API classificava naquele instante: Ituporanga **4,17** (`emergencia=1`),
  Rio do Sul **5,64** (`alerta=1`) e Lontras **6,29** (`alerta=1`) — todos cinza;
- o painel "Legenda" some nessa visualização (na de chuva ele mostra a escala em mm);
- a página `/estacao/DCSC-00039` mostra "Nível do Rio 4,17 m", gráfico e chuva, e **não contém** as palavras
  atenção, alerta ou emergência.

Portanto é regra, não observação pontual: a interface oficial não exibe a classificação por faixa em
lugar nenhum. Capturas em evidência local (`oficial/03-rio.png`, `oficial/04-estacao-00039.png`).

Logo, **o vermelho do site e o cinza do mapa oficial não se contradizem**: o site mostra o campo
`rio_alarmes.inundacao.emergencia = 1` que a própria Defesa Civil de SC publica para a DCSC-00039,
e o mapa oficial não exibe esse campo para estação nenhuma. A conferência "cor de duas ou três
estações em NORMAL no mapa oficial" (abaixo) deixa de fazer sentido: o mapa oficial não pinta
por faixa. O que continua valendo: a faixa estadual é o que a API declara (`classificar_alarmes`);
o site diz de quem é a classificação ("faixa estadual") e nunca compara o metro com cota própria.

Evidência no mesmo instante (08/10/2026 14:23 UTC = 11:23 BRT), direto na API, com os campos que o
mapa oficial pede mais `rio_alarmes`:

| estação | nível | show | valido | ativo | atenção | alerta | emergência | status |
|---|---|---|---|---|---|---|---|---|
| DCSC-00039 Ituporanga | 4,17 | true | true | true | 0 | 0 | **1** | **3** |
| DCSC-00013 Rio do Sul | 5,64 | true | true | true | 0 | 1 | 0 | 1 |
| DCSC-00032 Lontras | 6,29 | true | true | true | 0 | 1 | 0 | 1 |
| DCSC-00011 Rio dos Cedros | 3,54 | true | true | true | 1 | 0 | 0 | 2 |
| DCSC-00019 Brusque | 1,85 | true | true | true | 0 | 0 | 0 | 0 |
| DCSC-00003 Ascurra | 8,12 | true | true | **false** | 0 | 0 | 0 | 0 |

Observação sobre Ituporanga: em 14/09/2026 a DCSC-00039 estava em `alerta` a 3,44 m; em 08/10 está em
`emergencia` a 4,17 m — a ordem das faixas acompanha o nível. A régua da Prefeitura ("Centro",
2,04 m em "Alerta" na mesma manhã) é **outra régua**, a jusante da barragem, e não se compara com
esta (ver auditoria de Ituporanga).

**Camada 2 (pintar o mapa pela classificação estadual)** — em produção ("faixa estadual").
A conferência "cor de duas ou três estações em NORMAL no mapa oficial" **não é possível**: o mapa
oficial não pinta por faixa (seção acima, 08/10/2026).

**Validação pendente na VPS (antes de pintar o mapa) — FEITA, acima:** rodar `python3 scripts/coleta_nivel_sc.py`
e conferir em `ultimo_nivel_sc.json` (a) se estações em NORMAL no site oficial vêm com `ativo: true`
e nenhuma flag (então "normal" pode ser afirmado) ou com `ativo: false`; (b) a tabela `status` ×
flag em várias estações; (c) que nenhuma leitura veio `contraditório`.

Uma ressalva antes de usar: o campo `status` acompanha a faixa mas parece numerado ao contrário
da severidade. Ler as três flags, nunca o `status` sozinho.

### ⛔ `rio_alarmes` bloqueado desde 13/10/2026 (registrado em 27/10/2026)

Desde **13/10/2026 ~10h30 (Brasília)** a API responde `{"errors":[{"message":"Operação bloqueada.",
"extensions":{"code":"INTERNAL_SERVER_ERROR"}}]}` a **qualquer** `Tags_data` que peça
`data.rio.rio_alarmes.inundacao.*`. A mensagem é a mesma da allowlist de operações, mas o `operationName`
e o `client` são os de sempre: o que a DCSC passou a recusar é o **campo**, não a operação.

**Testado campo a campo em 27/10/2026**, na mesma query, tirando um bloco por vez:

| campo pedido | resposta |
|---|---|
| `type` | liberado |
| `data.rio.rio_nome { value }` | liberado |
| `data.rio.rio_nivel { value }` | liberado |
| `data.rio.rio_area_drenagem { value }` | liberado |
| `data.rio.rio_alarmes { inundacao { … } }` | **"Operação bloqueada."** |

No log da VPS (`/var/log/niveis.log`) há 2.759 linhas `aviso: query enriquecida … recusada ([{'message':
'Operação bloqueada.' …` entre 13/10 (linha 398.800) e 27/10. A recusa isolada de 17/09 era outra coisa (um
*timeout*).

**Efeito até o PR de 27/10:** `buscar()` tinha dois degraus e descartava a `QUERY_CAMPOS_NOVOS` inteira,
caindo na `QUERY` de 01/09 — `ultimo_nivel_sc.json` saía com `classificacao_estadual: null`, `tipo_estacao:
null` e `rio_nome: null` nas 25 estações, e o motor e o site diziam "a Defesa Civil de SC não publicou
faixa para a estação", **o que é falso**: a DCSC publica, mas bloqueou a nossa leitura. As cidades que
pintavam pela faixa estadual (Timbó, Vidal Ramos, Ituporanga, Rio dos Cedros, Taió…) ficaram cinza.

**Desde o PR de 27/10:** três degraus em `buscar()` (`completa` → `sem_alarmes` → `original`), o degrau
usado e o motivo gravados em `consulta` no `ultimo_nivel_sc.json`, e cada leitura fora do degrau completo
com `classificacao_estadual: {faixa: null, ativo: null, indisponivel: true, motivo: "classificação estadual
indisponível: rio_alarmes recusado: Operação bloqueada."}` — texto da recusa real, não fixo. O motor e o
site passam esse motivo adiante. **A cor não volta por aqui:** sem `rio_alarmes` não existe faixa estadual
para mostrar, e comparar o metro bruto com cota municipal continua proibido. O que volta sozinho, se a
DCSC liberar, é a query completa — ela continua sendo o primeiro degrau. Pendência no README: perguntar à
DCSC se o bloqueio é proposital.

**✅ Liberado de novo (visto em 31/10/2026, 18h16 UTC).** O `ultimo_nivel_sc.json` publicado nessa coleta — ainda
com o coletor de dois degraus — veio com `tipo_estacao` preenchido nas 24 leituras e `classificacao_estadual` em
todas, **18 com faixa** (Presidente Getúlio `normal`, Ilhota e Agronômica `ativo=false`, como em 14/09). Ou seja, a
query completa foi aceita: a DCSC voltou a servir `rio_alarmes` em algum momento entre 27/10 e 31/10 (a data exata
está no `nivel-sc-2026-10.ndjson` da VPS, pelo primeiro `faixa_estadual` não nulo depois de 13/10). As cidades que
pintavam pela faixa estadual voltam a pintar sozinhas, sem deploy. O bloqueio durou pelo menos 14 dias
(13/10 → 27/10) e no máximo 18. Os três degraus e o motivo `indisponivel` ficam como proteção para a próxima
vez — e a pergunta à DCSC passa a ser se o bloqueio foi proposital e se pode voltar.

### Não é arquivo histórico

Janela móvel de ~90 dias. 1983, 1984, 2008, 2011 e 2023 **não estão aqui**. Série longa só
acumulando — o baixador é idempotente e nunca rebaixa janela que já está no disco, justamente
para rodar em cron sem repetir trabalho nem abrir buraco.
