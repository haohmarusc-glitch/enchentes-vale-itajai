# Varredura de fontes e APIs — 12/12/2026

Pedido do Jefferson: "Faça uma varredura na web e busque fontes e API para o projeto". Busca na web e leitura (`GET`,
`User-Agent` do projeto) do que o ambiente deixou abrir. **Nada entrou em `data/`**: fonte nova entra por decisão do
Jefferson, com a prova aberta. Complementa `docs/VARREDURA-FONTES-2026-11-04.md`, sem repetir o que já está lá.

Lacunas que guiaram a busca: a faixa estadual (`rio_alarmes`) sumiu desde 17/11 (C37 no e-SIC, atendimento
2026049897); o AlertaBlu e o site da Defesa Civil de SC recusam acesso de fora do Brasil; Indaial, Gaspar, Ilhota e
Timbó seguem sem régua com cota.

**Limite:** desta sessão não abriram `sws.cemaden.gov.br` (plataforma PED), `api.open-meteo.com` e `www.sgb.gov.br`. O
navegador do Jefferson não estava conectado à sessão.

## Resumo

| # | Fonte | O que é | Situação | Vale para |
|---|---|---|---|---|
| 1 | **ANA — telemetria (`telemetriaws1.ana.gov.br/ServiceANA.asmx`)** | web service sem cadastro: lista de estações telemétricas e dados horários (nível, vazão, chuva) | **abre daqui em HTTPS** (antes ficava bloqueado); `robots.txt` 404 | estações das hidrelétricas na bacia; conferência de Blumenau |
| 2 | ANA — `HidroWebService` (API nova, REST/OAuth) | séries históricas e telemétricas "adotadas" | **acesso já concedido em 08/09/2026** e em uso na VPS (`ana_hidroweb.py`); a telemetria das réguas da EPAGRI volta vazia | histórico; telemetria só com resposta da ANA |
| 3 | CEMADEN — `resources.cemaden.gov.br/dados/327mi_24.json` | estações hidrológicas com `nivel`, `offset` e cotas de atenção, alerta e transbordamento | abre daqui; o projeto já lê esse endereço só para chuva | quase nada na bacia (ver §3) |
| 4 | CEMADEN — PED (`sws.cemaden.gov.br/PED/api`) | API oficial com token (JWT), 12 requisições/min para usuário externo | **não abre daqui** | séries históricas de nível e chuva |
| 5 | Open-Meteo | previsão de chuva por coordenada, sem chave | **não abre daqui** | previsão de chuva na bacia (contexto, nunca aviso) |
| 6 | CPTEC/INPE — MERGE | chuva diária em grade de 10 km, 1998–2024, CC BY-SA 4.0 | FTP público | chuva histórica de cada cheia |
| 7 | SGB — SACE (sistemas de alerta hidrológico) | boletins de alerta por bacia | **não há sistema para o Itajaí** (há Uruguai, Doce e outros) | — |

## 1. ANA — telemetria sem cadastro

`https://telemetriaws1.ana.gov.br/ServiceANA.asmx`. As operações que interessam:
- `ListaEstacoesTelemetricas?statusEstacoes=0&origem=`;
- `DadosHidrometeorologicos?codEstacao=…&dataInicio=dd/mm/aaaa&dataFim=dd/mm/aaaa`.

O serviço responde em XML. Em outubro, `docs/AUDITORIA-DOMINIOS-2026-10-07.md` dava este host como bloqueado ou sem
resposta em HTTPS. Hoje ele responde.

**Inventário:** 5.528 estações no país, 449 em SC e **58 na bacia do Itajaí** (códigos 83…). A lista completa da
bacia está no fim deste documento.

**Quem transmite agora (11–12/12/2026):**
- **Transmitem de hora em hora:** as estações das hidrelétricas. Exemplos: CELESC 83800010 (PCH Salto Jusante,
  Blumenau) e 83740000 (PCH Salto Barramento); CESAP 83461000 (UHE Salto Pilão Jusante, Apiúna, com vazão).
- **Não devolvem dado no período** ("Sem dados para esta estação"): as estações da **EPAGRI**, que são as réguas das
  cidades. São elas: Blumenau (PCD) 83800002, Apiúna Régua Nova 83500000, Timbó Novo 83677000, Ibirama 83440000, Rio do
  Sul Novo 83300200, Brusque (PCD) 83900000, Ituporanga 83250000, Taió 83050000, Luiz Alves 83880000 e Salseiro
  83892990.

**83800010 × AlertaBlu (Blumenau):** a 83800010 fica a ~120 m da régua da Ponte Adolfo Konder. Nas 23 horas em comum
com o `nivel_oficial.json` do AlertaBlu (lido no celular do Jefferson em 12/12), ela leu:
- **lida em hora de Brasília:** de **+3 a +6 cm acima** do AlertaBlu, hora a hora;
- **lida como UTC:** a diferença salta entre −21 e +49 cm.

Conclusões: o `DataHora` da ANA vem em **hora de Brasília**, e o nível em **centímetros** (226 = 2,26 m). É **outra
régua**, porque o desvio cresce com o nível, então não serve para conferir a PADKND ao centímetro, como o AlertaBlu
servia. Serve para outra coisa: um **sinal independente**, fora do bloqueio de quem acessa de fora do Brasil, de que o
rio em Blumenau está subindo ou descendo. Usar esse sinal (por exemplo, para recusar uma PADKND que ande na direção
contrária) é decisão do Jefferson.

**Para a VPS (só leitura):** repetir as consultas de lá. É preciso confirmar que a VPS também alcança o host e se as
estações da EPAGRI aparecem em outro período ou só na API nova (item 2).

## 2. ANA — HidroWebService (API nova)

**O Jefferson já tem acesso desde 08/09/2026** (e-mail da Telemetria/ANA). A API está em uso na VPS para séries
históricas (`scripts/ana_hidroweb.py`, `docs/ANA-API-2026-09-08.md`). Lá ficou registrado que a rota telemétrica
(`HidroinfoanaSerieTelemetricaAdotada`, v1 e v2) **devolveu zero registros** em onze chamadas para as réguas da EPAGRI,
mesmo com o inventário da própria ANA dizendo que elas transmitem. O serviço antigo, hoje, confirma o mesmo quadro: só
as estações das hidrelétricas têm dado recente. A pergunta continua em aberto, e é para a ANA (`hidro@ana.gov.br`):
falta permissão na credencial, ou essas estações não passam por esse canal? É e-mail, e depende do Jefferson.

## 3. CEMADEN — o arquivo público das hidrológicas

`327mi_24.json` traz 193 estações hidrológicas, 21 delas em SC, com `nivel`, `offset`, `cotaatencao`, `cotaalerta` e
`cotatransbordamento`. Na bacia só há duas:
- **Pomerode, Rio do Testo (421320321H):** `nivel` 10,342 e `offset` 10,585. O número parece ser a distância do sensor
  até a água, não a régua. Cotas zeradas.
- **Brusque, Ribeirão da Limeira (420290901H):** inativa (`status` 0), com cotas de 4,66 / 6,22 / 7,77 m.

Rende pouco aqui, mas confirma que o CEMADEN publica cotas próprias quando elas existem. A referência do nível segue
pendente no pedido C24.

## 4. O que a busca confirmou que não existe

- **Tabela estadual única de cotas por estação da Defesa Civil de SC:** não achada. As faixas da `rio_alarmes` seguem
  sem documento público. O caminho continua sendo o e-SIC (C37).
- **Sistema de alerta do SGB para o Itajaí:** não existe no SACE.
- **API JSON da EPAGRI/CIRAM para nível de rio:** não achada. O CIRAM diz que o boletim hidrológico divulga as estações
  telemétricas da ANA.

## 5. Decisões que ficam com o Jefferson

1. Usar a ANA 83800010 como sinal independente de Blumenau, sem conferência ao centímetro.
2. Perguntar à ANA por que a telemetria das réguas da EPAGRI volta vazia (o acesso à API já existe desde 08/09).
3. Previsão de chuva por Open-Meteo, a testar da VPS, como contexto e nunca como aviso.
4. Chuva histórica pelo MERGE do CPTEC, para a análise das cheias.

## Anexo — estações telemétricas da ANA na bacia do Itajaí (lista de 12/12/2026)

| Código | Estação | Município | Rio | Operadora |
|---|---|---|---|---|
| 83020000 | PCH Rudolf Montante | Taió | Itajaí do Oeste | Heidrich |
| 83026000 | PCH Passo Manso Jusante | Taió | Itajaí do Oeste | Heidrich |
| 83029900 | Barragem Taió Montante | Taió | Itajaí do Oeste | EPAGRI |
| 83029940 | DCSC Barragem Oeste Taió | Taió | Itajaí do Oeste | DCSC |
| 83030000 | Barragem Oeste | Taió | Itajaí do Oeste | EPAGRI |
| 83050000 | Taió | Taió | Itajaí do Oeste | EPAGRI |
| 83059000 | UHE Salto Pilão Rio do Oeste | Rio do Oeste | Itajaí do Oeste | CESAP |
| 83069000 | Agrolândia | Agrolândia | Trombudo | DCSC |
| 83075000 | Agronômica | Agronômica | Trombudo | DCSC |
| 83100101 | Alfredo Wagner | Alfredo Wagner | Itajaí do Sul | DCSC |
| 83145100 | DCSC Barragem Sul Ituporanga | Ituporanga | Itajaí do Sul | DCSC |
| 83145140 | DCSC Barragem Sul Ituporanga Jusante | Ituporanga | Itajaí do Sul | DCSC |
| 83250000 | Ituporanga | Ituporanga | Itajaí do Sul | EPAGRI |
| 83270000 | UHE Salto Pilão Aurora | Aurora | Itajaí do Sul | CESAP |
| 83300200 | Rio do Sul - Novo | Rio do Sul | Itajaí-Açu | EPAGRI |
| 83345000 | Barra do Prata | Santa Terezinha | Itajaí do Norte | EPAGRI |
| 83360000 | José Boiteux | José Boiteux | Itajaí do Norte | EPAGRI |
| 83430000 | PCH Ibirama Barramento | Ibirama | Itajaí do Norte | Ibirama Energética |
| 83440000 | Ibirama | Ibirama | Itajaí do Norte | EPAGRI |
| 83441000 | PCH Salto Rio Itajaí do Norte | Ibirama | Itajaí do Norte | CELESC |
| 83458000 | UHE Salto Pilão Barramento | Lontras | Itajaí-Açu | CESAP |
| 83461000 | UHE Salto Pilão Jusante | Apiúna | Itajaí-Açu | CESAP |
| 83500000 | Apiúna - Régua Nova | Apiúna | Itajaí-Açu | EPAGRI |
| 83677000 | Timbó Novo | Timbó | Benedito | EPAGRI |
| 83695000 | PCH Salto Rio Encano | Indaial | Encano | CELESC |
| 83740000 | PCH Salto Barramento | Blumenau | Itajaí-Açu | CELESC |
| 83800002 | Blumenau (PCD) | Blumenau | Itajaí-Açu | EPAGRI |
| 83800010 | PCH Salto Jusante | Blumenau | Itajaí-Açu | CELESC |
| 83880000 | Luiz Alves | Luiz Alves | Luiz Alves | EPAGRI |
| 83892990 | Salseiro | Vidal Ramos | Itajaí-Mirim | EPAGRI |
| 83900000 | Brusque (PCD) | Brusque | Itajaí-Mirim | EPAGRI |

A tabela mostra as estações em rios do tronco e dos afluentes que o projeto acompanha. A lista da ANA tem mais 27,
quase todas de pequenas hidrelétricas no Benedito, no Rio dos Cedros e no Krauel, e se refaz com
`ListaEstacoesTelemetricas`.

## Fontes

- [ANA — web service de telemetria](https://telemetriaws1.ana.gov.br/serviceana.asmx?op=DadosHidrometeorologicos)
- [ANA — pedido de acesso à API do HidroWeb](https://www.snirh.gov.br/hidroweb/acesso-api)
- [CEMADEN — Swagger da PED](https://sws.cemaden.gov.br/PED/api/ui/)
- [CPTEC — MERGE](https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/MERGE_READ-ME.pdf)
- [SGB — boletim do Uruguai (exemplo de SACE)](https://www.sgb.gov.br/sace/uruguai/ultimo_boletim.php)
- [EPAGRI/CIRAM — Rios](https://ciram.epagri.sc.gov.br/index.php/solucoes/rios/)
- [Manual de Operação das Barragens (Taió, 2025)](https://defesacivil.taio.sc.gov.br/wp-content/uploads/2026/08/2025-Manual-de-Operacao-das-Barragens-Atualizacao-2025.pdf)
