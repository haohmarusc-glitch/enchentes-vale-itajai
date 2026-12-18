# DCSC Monitoramento - Guia da API

> Fonte: anexo da resposta da GETIN/SDC ao atendimento de Ouvidoria nº 2026049897
> (processo SGP-e SDC 00006220/2026, peça "Resposta Ouvidoria", página 4, arquivo HTML).
> Transcrito em 18/12/2026. O texto e a ordem dos campos são os do original; só a
> indentação das consultas foi refeita (o original veio sem recuo). Segundo o próprio guia,
> espaços e quebras de linha não fazem diferença para a API.

## Visão geral

A API entrega os dados das estações da Defesa Civil de Santa Catarina em blocos de 5 minutos, por duas consultas GraphQL: `tags_data` (situação mais recente de cada estação) e `historic` (série de uma estação num período).

| Ambiente | Endereço da API |
|---|---|
| Produção | https://monitoramento.defesacivil.sc.gov.br/graphql |

Pontos de atenção:

- Os dados são atualizados a cada 5 minutos e lidos com `tags_data`.
- **Consultas fixas.** A API só aceita o texto exato das consultas deste guia. Pedir outros campos é recusado.
- **Limite de uso.** Cada endereço IP pode fazer até 120 requisições por minuto, das quais no máximo 15 consultas `historic`.
- **Barragens.** As estações das barragens Sul, Oeste e Norte trazem também o nível, o volume e as comportas do reservatório.
- **Histórico limitado.** A consulta `historic` só busca dados dos últimos 90 dias.

## Preparando o Postman

O Postman é o jeito mais simples de fazer as consultas sem programar.

- Instale o Postman: https://www.postman.com/downloads/
- Abra o Postman e entre com sua conta, ou use o modo convidado.
- Clique em **New** (ou no **+** para abrir uma aba) e escolha **GraphQL**.
- No campo **Enter URL**, cole o endereço da API (tabela acima).
- Copie uma das consultas deste guia, cole no campo **Query** e clique em **Query** (ou **Send**).

A API não publica o esquema (schema). Por isso o Postman não vai autocompletar os nomes dos campos e pode mostrar um aviso de que não conseguiu carregar o esquema. Pode ignorar: basta colar as consultas exatamente como estão aqui.

## Regras de uso

A API recusa qualquer consulta fora das duas deste guia e limita o número de requisições por IP.

| Regra | Limite | O que acontece se passar |
|---|---|---|
| Consultas permitidas | Só Tags_data e Historic, com o texto exato deste guia | Erro QUERY_NOT_ALLOWED: "Consulta não permitida. Use exatamente o texto das consultas do guia da API." |
| Requisições por IP | 120 por minuto, somando todas as consultas | Erro TOO_MANY_REQUESTS até o minuto virar |
| Consultas historic por IP | 15 por minuto | Erro TOO_MANY_REQUESTS: "Limite de 15 requisições a cada 60 s excedido para este IP." |
| Período do histórico | Data inicial dentro dos últimos 90 dias | Erro BAD_REQUEST com a data mínima aceita |
| Formato de data | AAAA-MM-DD HH:MM:SS (horário de Brasília) ou ISO 8601 | Erro BAD_REQUEST: "Datas inválidas" |
| Estação | Código existente, ex.: DCSC-00001 | Erro NOT_FOUND: "Estação não encontrada" |

O texto da consulta precisa ser o mesmo, campo por campo. Espaços, quebras de linha e o campo `__typename` não fazem diferença. Tirar ou acrescentar um campo, ou trocar a ordem dos campos, faz a consulta ser recusada.

Na consulta `historic`, os valores que mudam (estação, datas e intervalo) vão na aba **Variables** do Postman, nunca dentro do texto da consulta.

## Consulta tags_data (dados atuais)

A `tags_data` devolve a leitura mais recente de todas as estações de uma vez (hoje, 175). Cole o texto abaixo inteiro no campo **Query**, sem variáveis.

```graphql
query Tags_data {
  tags_data(clients: ["secretaria-de-defesa-civil"]) {
    qualle_meteorologia {
      codigo
      name {
        prefix
        general
        local
      }
      show
      timestamp
      position {
        bacia
        latitude
        longitude
        regiao
        altitude
      }
      data {
        rio {
          rio_nome { value }
          rio_nivel { value show { value } format { value } unit { value } }
          rio_nivel_tendencia { value show { value } }
          rio_area_drenagem { value }
          homologacao { relacao { valido { value } } }
        }
        chuva {
          acumulado {
            min005 { value show { value } format { value } unit { value } }
            h001 { value show { value } format { value } unit { value } }
            h003 { value show { value } format { value } unit { value } }
            h006 { value show { value } format { value } unit { value } }
            h012 { value show { value } format { value } unit { value } }
            h024 { value show { value } format { value } unit { value } }
            h168 { value show { value } format { value } unit { value } }
            s015 { value show { value } format { value } unit { value } }
            min010 { value show { value } format { value } unit { value } }
            min015 { value show { value } format { value } unit { value } }
            h048 { value show { value } format { value } unit { value } }
            h072 { value show { value } format { value } unit { value } }
            h096 { value show { value } format { value } unit { value } }
            h120 { value show { value } format { value } unit { value } }
            h144 { value show { value } format { value } unit { value } }
          }
          homologacao { relacao { valido { value } } }
        }
        pressaoatmos {
          atual { value show { value } format { value } unit { value } }
          tendencia { value }
          homologacao { relacao { valido { value } } }
          historico {
            h001 { maxima { value } media { value } minima { value } }
            h168 { maxima { value } media { value } minima { value } }
          }
        }
        senstermica {
          atual { value show { value } format { value } unit { value } }
          historico {
            h001 { maxima { value } media { value } minima { value } }
            h168 { maxima { value } minima { value } media { value } }
          }
          tendencia { value }
          homologacao { relacao { valido { value } } }
        }
        temperatura {
          atual { value show { value } format { value } unit { value } }
          historico {
            h001 { maxima { value } media { value } minima { value } }
            h168 { maxima { value } media { value } minima { value } }
          }
          tendencia { value }
          homologacao { relacao { valido { value } } }
        }
        umidade {
          atual { value show { value } format { value } unit { value } }
          tendencia { value }
          homologacao { relacao { valido { value } } }
          historico {
            h001 { maxima { value } media { value } minima { value } }
            h168 { maxima { value } media { value } minima { value } }
          }
        }
        vento {
          direcao { value show { value } format { value } unit { value } }
          velocidade_maxima { value show { value } format { value } unit { value } }
          velocidade_media { value show { value } format { value } unit { value } }
          homologacao { relacao { valido { value } } }
        }
        barramento {
          nivel {
            percentual { value show { value } format { value } unit { value } }
            montante { value show { value } format { value } unit { value } }
            jusante { value show { value } format { value } unit { value } }
            vertido { value show { value } format { value } unit { value } }
          }
          capacidade {
            atual { value show { value } format { value } unit { value } }
            maxima { value show { value } format { value } unit { value } }
          }
          comportas {
            comporta_1 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_2 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_3 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_4 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_5 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_6 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_7 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_8 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_9 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
            comporta_10 { estado { value } habilitada { value } nome { value label { value } show { value } format { value } unit { value } } }
          }
        }
      }
      type
      filter {
        relacao {
          tem_chuva_acumulada
          tem_nivel_do_rio
          tem_pressao_atmosferica
          tem_sensacao_termica
          tem_umidade
          tem_vazao_do_rio
          tem_vento
          tem_barragem
        }
      }
    }
    proximaAtualizacaoEm
  }
}
```

Atenção à ordem em `senstermica.historico.h168`: é `maxima`, `minima`, `media` (diferente dos outros blocos, que são `maxima`, `media`, `minima`). Está assim no guia original e a ordem conta.

Como ler a resposta:

- `qualle_meteorologia` é a lista de estações. Procure a estação pelo `codigo`, por exemplo `DCSC-00001`.
- `timestamp` é o início do bloco de 5 minutos da última leitura, em horário de Brasília (ex.: `2026-11-13T09:45:00.000`).
- `value: null` quer dizer que a estação não mandou essa medida nos últimos 20 minutos, ou que ela não tem esse sensor.
- `filter.relacao` diz quais sensores a estação tem (`tem_nivel_do_rio`, `tem_vento`, `tem_barragem`...). Use para saber se um `null` é "sem sensor" ou "sem leitura recente".
- `show`, `format` e `unit` de cada valor são dicas de exibição do site. Na maioria das estações vêm `null`; as unidades estão no Dicionário.
- `proximaAtualizacaoEm` é o horário, em UTC, em que vale a pena consultar de novo.
- `homologacao.relacao.valido` igual a `false` indica sensor com dado não homologado.

Não existe filtro por estação nem por localização: a consulta sempre traz todas as estações.

### Barragens

As estações `DCSC-00038` (barragem Sul, Ituporanga), `DCSC-00040` (barragem Oeste, Taió) e `DCSC-00042` (barragem Norte, José Boiteux) têm `filter.relacao.tem_barragem = true` e preenchem `data.barramento`. Nas demais estações esse bloco vem com tudo `null`.

| Campo | O que é |
|---|---|
| nivel.montante | Cota do reservatório, em metros |
| nivel.percentual | Nível do reservatório, em % |
| nivel.jusante | Cota do rio abaixo da barragem, em metros |
| nivel.vertido | Lâmina vertida sobre o vertedouro |
| capacidade.atual / capacidade.maxima | Volume armazenado e volume máximo do reservatório, em hm³ |
| comportas.comporta_N.estado | 1 aberta, 0 fechada |
| comportas.comporta_N.habilitada | 1 se a comporta existe nessa barragem |
| comportas.comporta_N.nome | Sigla (value, ex.: C1) e nome por extenso (label, ex.: Comporta 1) |

Os dados das barragens são medidos poucas vezes por dia. Entre uma medição e outra, os valores repetem a última leitura. `jusante`, `vertido` e o estado das comportas podem vir `null` quando não foram informados.

## Consulta historic (série de uma estação)

A `historic` devolve as medidas de uma estação num período dos últimos 90 dias, agrupadas no intervalo escolhido e em ordem cronológica.

No campo **Query**, cole sempre este texto, sem mudar nada:

```graphql
query Historic($stationCode: String!, $startDate: String!, $endDate: String!, $interval: QueryInterval) {
  historic(
    system: Qualle_Hidrometeorologia
    client: "secretaria-de-defesa-civil"
    stationCode: $stationCode
    startDate: $startDate
    endDate: $endDate
    interval: $interval
    opts: { ordenacao: ASC }
  )
}
```

Na aba **Variables**, informe a estação, o período e o intervalo:

```json
{
  "stationCode": "DCSC-00001",
  "startDate": "2026-11-13 06:00:00",
  "endDate": "2026-11-13 08:00:00",
  "interval": "HOUR_1"
}
```

| Variável | Obrigatória | Como preencher |
|---|---|---|
| stationCode | sim | Código da estação, ex.: DCSC-00001 |
| startDate | sim | AAAA-MM-DD HH:MM:SS em horário de Brasília (ou ISO 8601), no máximo 90 dias atrás |
| endDate | sim | Mesmo formato. Se for depois de agora, a API usa o horário atual |
| interval | não | Um dos valores da tabela Intervalos, ex.: HOUR_1. Sem ela, usa MIN_5 |

Exemplo de resposta (DCSC-00001, intervalo de 1 hora):

```json
{
  "data": {
    "historic": {
      "items": [
        {
          "ts": "2026-11-13T07:00:00.000",
          "codigo": "DCSC-00001",
          "rio_variacao": 0,
          "rio_nivel_arbitrario": 5.63,
          "rio_nivel_altimetrico": 20.89,
          "cota_altimetrica_offset": 15.26,
          "chuva_mm": 0,
          "chuva_total": 0,
          "chuva_taxa_med": 0,
          "chuva_taxa_max": 0,
          "bateria_v": 13.33,
          "timestamp": "2026-11-13T07:00:00.000"
        }
      ],
      "totalCount": 1
    }
  }
}
```

`ts` (e `timestamp`, com o mesmo valor) é o horário do bloco em horário de Brasília, e `totalCount` é o número de itens. Cada item só traz as medidas que a estação tem: uma estação só hidrológica, como a do exemplo, não traz temperatura nem vento. Uma medida sem leitura no bloco vem como `null`. A mesma consulta repetida em menos de 30 segundos devolve a resposta guardada em cache.

Nas estações de barragem, cada item traz também `barramento_nivel` (cota do reservatório, m), `barramento_porc` (%), `barramento_cota_base` e `barramento_cota_vertedouro` (m).

## Ciclo de atualização

Os dados mudam uma vez a cada 5 minutos, normalmente entre 1 e 2 minutos depois de cada marco (:00, :05, :10…). Consultar mais vezes do que isso não traz dado novo e gasta o limite de requisições. Use `proximaAtualizacaoEm` para saber quando consultar de novo.

## Dicionário

### Métricas e unidades

| Métrica | Campo em tags_data | Campo em historic | Unidade |
|---|---|---|---|
| Nível do rio | rio.rio_nivel | rio_nivel_arbitrario, rio_nivel_altimetrico | metro (m) |
| Variação do nível | rio.rio_nivel_tendencia | rio_variacao | metro (m) |
| Chuva | chuva.acumulado.* | chuva_mm (no bloco), chuva_total | milímetro (mm) |
| Intensidade da chuva | — | chuva_taxa_med, chuva_taxa_max | milímetro por hora (mm/h) |
| Temperatura | temperatura | temp_media | grau Celsius (°C) |
| Sensação térmica | senstermica | sens_termica | grau Celsius (°C) |
| Umidade relativa | umidade | umid_rel | por cento (%) |
| Pressão atmosférica | pressaoatmos | pres_atmos | hectopascal (hPa) |
| Vento: velocidade | vento.velocidade_media, vento.velocidade_maxima | vento_vel_med, vento_vel_max | quilômetro por hora (km/h) |
| Vento: direção | vento.direcao | vento_dir | grau (°), 0 = norte |
| Radiação solar | — | radiacao | watt por metro quadrado (W/m²) |
| Tensão da bateria | — | bateria_v | volt (V) |

O nível do rio tem duas referências. A **cota arbitrária** é medida a partir do zero da régua da estação. A **cota altimétrica** é a altitude da água, igual à cota arbitrária somada a `cota_altimetrica_offset`. Em `tags_data`, `rio_nivel` traz a cota arbitrária, ou a altimétrica quando a estação só tem esta.

Nas métricas de `tags_data`:

- `atual` é o valor do último bloco de 5 minutos.
- `historico.h001` e `historico.h168` trazem a mínima, a média e a máxima da última hora e dos últimos 7 dias.
- `tendencia` é o valor atual menos a média da última hora: positivo subindo, negativo descendo.
- `chuva.acumulado` soma a chuva da janela: `min005` (5 minutos), `min010`, `min015`, `h001` (1 hora) e assim por diante até `h168` (7 dias). `s015` vem sempre `null`.

### Intervalos da consulta historic

| Valor de interval | Agrupamento |
|---|---|
| MIN_5 | 5 minutos (padrão) |
| MIN_10 | 10 minutos |
| MIN_15 | 15 minutos |
| MIN_30 | 30 minutos |
| HOUR_1 | 1 hora |
| HOUR_3 | 3 horas |
| HOUR_6 | 6 horas |
| HOUR_12 | 12 horas |
| HOUR_24 | 24 horas |
| HOUR_48 | 48 horas |
| HOUR_72 | 72 horas |
| HOUR_96 | 96 horas |
| HOUR_168 | 7 dias |
