# Enchentes do Vale do Itajaí

Site com dados históricos de enchentes nos rios **Itajaí-Açu** e **Itajaí-Mirim** (SC): nível do rio em cada cidade, previsão empírica para a cidade a jusante e tempo estimado de chegada da cheia. Itajaí, na foz, recebe os dois rios e a influência da maré.

**No ar:** https://haohmarusc-glitch.github.io/enchentes-vale-itajai

> Este projeto **não substitui** o AlertaBlu, a Defesa Civil de SC nem as Defesas Civis municipais. Em emergência, ligue 199.

## Estrutura

```
data/
  estacoes.json   cidades, códigos ANA, cotas de referência, ordem no rio
  enchentes.json  picos históricos por rio/cidade/data, com fonte e confiança
  transito.json   tempo que a cheia leva para descer entre cidades
  mare-itajai.json tábua de maré do porto de Itajaí (preamares e baixa-mares)
  tempo-real/      série coletada dos níveis (fora do git; só ultimo.json entra)
scripts/
  validar_dados.py     portão de qualidade dos JSONs (roda no CI)
  publicar_tempo_real.sh publica a última leitura no branch `tempo-real`
  auditar.py           audita a coleta e compara a defasagem observada com a publicada
  coleta_mares.py      baixa a tábua de maré da Defesa Civil de Itajaí
  coleta_niveis.py     coleta contínua dos níveis, acumulando a série de uma cheia
  coleta_itajai.py     leitura avulsa dos níveis (mostra e sai)
  extrair_picos.py     acha os picos na série e PROPÕE registros para enchentes.json
  ana_hidroweb.py      coleta de séries da ANA (aguarda credenciais)
  calibrar_transito.py mede o tempo real de descida a partir dos horários de pico
web/                   site em React + Vite + TypeScript
  functions/api/       Cloudflare Pages Functions: contagem do chat (docs/TELEMETRIA-CHAT.md) e chat com IA (docs/CHAT-IA.md), as duas desligadas
```

Os JSONs de `data/` são a **fonte de verdade**. O site lê deles; os scripts escrevem neles.

## Rodar

```bash
cd web
npm install
npm run dev      # desenvolvimento
npm test         # testes da lógica de previsão e de trânsito
npm run build    # build estático em web/dist (zero erro de tipo)
```

```bash
cd scripts
python3 -m pip install -r requirements.txt
python3 validar_dados.py            # sempre antes de commitar mudança em data/
python3 teste_coleta_mares.py       # testes do analisador da tábua de maré
python3 coleta_mares.py --verificar # mostra a tábua lida do endpoint, sem gravar
python3 coleta_mares.py             # grava data/mare-itajai.json
python3 coleta_niveis.py            # coleta e acumula a série dos níveis
python3 extrair_picos.py            # propõe registros de pico a partir da série
python3 calibrar_transito.py        # relata o que dá para calibrar
python3 auditar.py                  # audita os últimos 15 dias de coleta
python3 conferir_saltos_serie.py    # acusa régua misturada na série publicada
python3 conferir_par_regua.py rio-do-sul   # a cota aplicada é da régua que o site lê?
python3 medir_mare.py               # quais réguas podem disparar sozinhas
```

### Testar no navegador

Os testes automatizados não veem a tela: tile que não carrega, canvas que não
desenha, animação que não roda, texto que não cabe no celular e marca d'água de
provedor passam verdes por eles. O que fecha essa lacuna é
**`docs/testes-navegador.md`** — 24 testes com critério de passa/falha, escrito
para ser entregue **inteiro** a alguém (ou a um agente) com um navegador, sem
explicação junto.

Rodar depois de toda mudança no MAPA, na SÉRIE ou no fundo de tiles. Dois
defeitos de 04/09/2026 nasceram justamente onde os 281 testes não alcançam: o
pino de Itajaí dizendo "sem régua" numa cidade com onze, e o CARTO passando a
cobrir o mapa com "API KEY REQUIRED".

O arquivo abre com um **PASSO 0** que confere se a coleta na VPS já publica a
régua de cada ponto (`"reguas"` em `serie-recente.json`) — sem isso, dois dos
testes medem o dado antigo e não valem.

### Auditar

`auditar.py` responde três perguntas sobre a série já coletada:

1. **A coleta está viva?** Estação que parou de publicar, buraco na série, sensor travado
   repetindo o mesmo valor. Descobrir na cheia que uma régua está muda há três dias é tarde.
2. **As leituras são plausíveis?** Valor fora de faixa, salto impossível.
3. **A defasagem observada bate com a publicada?** Por correlação cruzada entre as duas pontas
   de cada trecho de `transito.json`.

Sobre a terceira, o limite que não dá para contornar: **onda de cheia viaja mais rápido que
água baixa**. Uma defasagem medida em período seco não confirma nem refuta a faixa da JICA,
que vale para cheia — serve para pegar erro grosseiro (trecho invertido, cidade trocada, faixa
fora de ordem de grandeza). O relatório repete isso, para ninguém ler o resultado como
validação do que não foi validado.

Ele sai com código 1 quando há problema de **coleta**, que é operacional e precisa acordar
alguém. Defasagem fora da faixa em água baixa é observação, não erro, e não derruba o código
de saída. No cron, uma vez por dia já basta.

### Registrar uma cheia nova

O que falta em quase todo registro de `enchentes.json` é o **horário do pico** — e é
ele que troca o hidrograma de projeto da JICA por medição de cheia real. O caminho:

1. `coleta_niveis.py` no cron (`*/15 * * * *`) acumula uma linha por medição em
   `data/tempo-real/AAAA-MM.ndjson`. Deduplica pelo carimbo da fonte, então rodar
   com mais frequência não infla o arquivo: a página atualiza a cada 15–30 min.
   São ~110 bytes por leitura, algo como 40 MB por ano; `--compactar` reduz os meses
   fechados a cerca de um décimo. Esses arquivos ficam **fora do git**.
2. Passada a cheia, `extrair_picos.py` lê a série **régua por régua** — nunca juntando
   estações da mesma cidade, que têm zeros diferentes — separa os episódios acima da cota
   de atenção e imprime os registros propostos, com data e hora.
   Ele **não grava**: confira cada pico contra o boletim da Defesa Civil antes.
3. Conferido, `extrair_picos.py --escrever` inclui os registros, e
   `calibrar_transito.py` passa a ter material para medir os tempos de descida.

Isso só rende a partir da **próxima** cheia: a página publica o nível de agora, não
o histórico. A série só existe na VPS: `scripts/copiar_series.sh` (cron semanal) guarda uma cópia no
branch `arquivo-series`, e `scripts/nivel_antes.py` faz a conta "como estavam as réguas de cima N horas
antes" (`docs/GUARDAR-CHEIAS.md`). Para as antigas, o caminho continua sendo os boletins da Defesa Civil e
o acervo do CEOPS.

Para manter a maré em dia, `coleta_mares.py` deve rodar de tempos em tempos (cron numa
máquina qualquer) e o `data/mare-itajai.json` resultante ser commitado. Enquanto o arquivo
estiver vazio, a tela da foz pede a tábua a quem estiver usando — ela não estima horário
de preamar.

O site é estático e usa `HashRouter`, então funciona em GitHub Pages ou Vercel sem reescrita de
rotas no servidor. `.github/workflows/pages.yml` publica a cada push no `main` — e **valida os
JSONs antes de construir**: se os dados não passarem, nada vai ao ar e o site no ar continua o de
antes. As publicações de tempo real vão para o branch `tempo-real` e não disparam build; a página
busca aquele branch em tempo de execução.

O **site** publica sozinho no push ao `main` (acima). Os **coletores e o bot rodam na VPS**, de
`/opt/enchentes-vale-itajai`, e o deploy de lá é um comando (como root, que tem o alias de deploy):
`scripts/deploy.sh` — traz o `main` e reinicia o bot só se o código dele (`bot.py` ou os módulos que
ele importa) mudou; os coletores pegam o código novo no próximo ciclo do cron, sem restart.

## Telas

1. **`/acu` — Itajaí-Açu** — árvore: cabeceiras Taió ‖ Ituporanga → tronco Rio do Sul → Ascurra → Indaial → Blumenau → Gaspar → Ilhota → Itajaí (Ibirama é afluente lateral, Rio Hercílio). Ver `docs/TOPOLOGIA-CANONICA.md`.
2. **`/mirim` — Itajaí-Mirim** — Vidal Ramos → Botuverá → Brusque → Itajaí
3. **`/itajai` — Itajaí (foz)** — chegada dos dois picos + maré
4. **`/`** — escolha do rio e aviso legal

## O que os dados sustentam — e o que não sustentam

**Tempo de chegada: sim.** O estudo JICA (Preparatory Survey, 2011) dá o eixo do Itajaí-Açu
inteiro: Rio do Sul → Blumenau em 7 a 10 h, Blumenau → Itajaí em 14 a 17 h, e a tabela do
hidrograma de projeto fecha os trechos intermediários (Blumenau → Gaspar 2 h, Gaspar →
Ilhota 5 h, Ilhota → Itajaí 10 h). O pico na foz cai no dia seguinte ao pico em Rio do Sul.

**Altura a jusante: não.** Com 5 eventos pareados entre Rio do Sul e Blumenau, a correlação
dá r² = 0,21 — e o site se recusa a exibir número. Não é falta de dado, é a bacia: em agosto
de 1984, 12,80 m em Rio do Sul viraram 15,46 m em Blumenau; em novembro de 2023, 13,04 m
viraram 9,14 m. O que decide o nível lá embaixo é onde a chuva caiu, não o nível lá em cima.
A tela mostra a nuvem de pontos para que isso fique visível, em vez de pedir fé no r².

**Fontes de tempo real: pelo endpoint, não pelo HTML.** A tábua de maré vem de
`ajax/mares.php`, o mesmo JSON que o gráfico do site consome — `tidelevel` em centímetros
na série observada, `level` em metros na astronômica (a chave `astronimical_tides` tem o
erro de digitação na própria API). Os níveis dos rios vêm do HTML da página de níveis, cuja
estrutura está documentada em `coleta_itajai.py` e coberta por testes com o markup real.

**Nível ao vivo: com a idade sempre à vista.** O site busca a última leitura em tempo de
execução (não no build, que teria a idade do último deploy). A idade aparece junto do número;
passando de 3 h a tela diz, em letras, que aquilo não serve como nível atual. O cálculo de
chegada a jusante só roda com leitura de até 45 minutos — com dado velho os horários sairiam
já vencidos, com cara de previsão. E é sempre condicional: **se** o pico for agora, porque o
tempo de descida é medido de pico a pico e o rio pode subir por mais horas.

Cidade com mais de uma régua não mostra nível ao vivo. Itajaí tem cinco só no Mirim, com
zeros diferentes — escolher uma e chamar de "o nível de Itajaí" seria comparar réguas.

**Maré em Itajaí: qualitativa, nunca em metros.** A preamar não soma centímetros — ela trava
o escoamento. O site cruza a janela de chegada com as preamares da tábua oficial e diz se a
cheia chega na maré alta, e se é período de sizígia (calculado da fase da lua, que é exata).
Não converte isso em altura: não há nada nos dados do projeto que calibre esse número.

## Como o site trata dado incerto

O projeto pode custar vidas se errar, então a regra é preferir dizer "não sei":

- **Sem 5 eventos pareados, não há previsão.** A tela mostra "dados insuficientes" e diz quantos faltam.
- **Leituras da mesma cidade a até 7 dias uma da outra são a mesma cheia**, e o pico do evento é a maior delas. Sem isso, 8 e 9 de setembro de 2011 em Blumenau contariam como dois eventos. Quando um registro de mês inteiro casa com duas cheias distintas, o par é descartado em vez de o código escolher uma.
- **Valores divergentes ficam guardados, não apagados.** Setembro de 2011 em Blumenau tem três leituras publicadas — 12,60 m (imprensa), 12,80 m (série municipal) e 13,00 m (CEOPS, Ponte Adolfo Konder). O arquivo adota uma e mostra as outras em `divergencias`, com a fonte de cada uma.
- **Previsão não vira histórico.** A cota de 9,10 m divulgada para Brusque em 17/11/2023 era previsão de pico; o registro guarda a medição (8,96 m) e a previsão como divergência.
- **Correlação fraca (r² < 0,50) também não vira número.** Nem relação decrescente, que indicaria erro de pareamento ou de régua.
- **A estimativa é sempre uma faixa** (intervalo de previsão de 95%), nunca um valor único. Se o nível informado estiver fora do que já se observou, a tela avisa que está extrapolando.
- **Tempo de trânsito é sempre faixa** ("14–17 h"). Quando a fonte traz um valor único, a tela diz "por volta de" e explica que é aproximação grosseira.
- **Cada cidade tem sua própria régua.** O aviso está em todas as telas, e o gráfico nunca põe duas cidades no mesmo eixo.
- **Todo número mostra a fonte e o grau de confiança**; registro sem fonte é descartado na leitura.
- **Registros duplicados para o mesmo evento são descartados** no pareamento, em vez de o código escolher um.

Essas regras estão em `web/src/logica/previsao.ts` e cobertas por testes em `web/src/logica/*.test.ts`.

## Fontes

- ANA / HidroWeb (séries históricas): https://www.snirh.gov.br/hidroweb
- Defesa Civil SC (tempo real): https://monitoramento.defesacivil.sc.gov.br/
- AlertaBlu (Blumenau): https://alertablu.blumenau.sc.gov.br/
- Defesa Civil de Itajaí: https://defesacivil.itajai.sc.gov.br/monitoramento/nivel-rios
- CEOPS/FURB (acervo histórico): http://ceops.furb.br/

## Avisos (Telegram)

O site é *pull*: só serve para quem o abre. Ninguém abre uma página às três da
manhã, que é quando várias das cheias do Vale atingiram o pico. Estes dois
scripts vão atrás da pessoa.

```bash
cp .env.example .env          # preencher TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID
python3 scripts/notificador.py --teste
python3 scripts/alerta_cotas.py --seco    # mostra o que enviaria, sem enviar
python3 scripts/saude_coleta.py           # sai 0 se a coleta está viva, 1 se não
```

No cron, logo depois da coleta:

```cron
*/15 * * * * cd /root/enchentes-vale-itajai && python3 scripts/coleta_niveis.py && python3 scripts/alerta_cotas.py
17 * * * *   cd /root/enchentes-vale-itajai && python3 scripts/saude_coleta.py --avisar
```

### As regras de aviso, e por que não são as de um bot comum

**Não há horário de silêncio.** Um bot de notificação normal cala de madrugada.
Aqui isso mataria gente: 2008 e 2011 subiram de noite, e o aviso da madrugada é
o único que dá tempo de sair de casa. Quem quiser silêncio configura no próprio
Telegram — não no código de todo mundo.

**O intervalo entre avisos não é cronômetro.** Repetir "está em alerta" a cada
45 min vira ruído, e ruído faz a pessoa desligar o bot justamente antes da noite
em que ele importaria. Então: mudança de faixa avisa sempre; a mesma faixa só
repete depois de 3 h **e** se o rio tiver subido 30 cm desde o último aviso; a
descida e a volta ao normal avisam uma vez.

**Cada régua tem sua cota.** O limiar vem da própria estação. A cota da cidade
só vale onde a cidade tem uma régua só — em Itajaí são onze, com zeros
diferentes. Sem cota por régua, o script **não avisa** aquela estação e diz por
quê. Alarme com cota errada é pior que alarme nenhum: ensina a ignorar o
próximo.

**O aviso não calcula chegada a jusante.** O encadeamento de tempo de descida
vive em TypeScript (`web/src/logica/transito.ts`), e reescrevê-lo em Python
criaria duas contas de vida diferentes que podem divergir em silêncio. A
mensagem manda o link do site, onde a conta é uma só.

### O vigia da coleta

A coleta também se confere sozinha: se uma estação veio na rodada anterior e não
veio agora, `coleta_niveis.py` nomeia as que sumiram no `stderr` e grava a lista
em `estacoes_ausentes` no `ultimo.json`. O aviso **não** muda o código de saída,
de propósito — o cron encadeia `coleta_niveis.py && publicar_tempo_real.sh`, e
sair com erro faria o site congelar no dado anterior em vez de receber as
leituras que chegaram. Isso importa porque o vigia roda de hora em hora enquanto
a coleta roda a cada quinze minutos: sem esta conferência, três de cada quatro
coletas nunca seriam olhadas.

`saude_coleta.py` responde a duas perguntas, e a segunda é a traiçoeira:

1. **a coleta rodou?** (`coletado_em`) — cron morto, disco cheio, pacote quebrado;
2. **a fonte publicou?** (`medido_em` mais recente) — o cron correndo
   perfeitamente a cada 15 min sobre uma página que parou de atualizar há seis
   horas. O arquivo fica novo; o dado, velho.

Falha avisa na hora e não repete antes de 6 h. A recuperação avisa sem esperar.

## Chuva acumulada

Ao lado do nível, cada cidade mostra quanto choveu, do pluviômetro da própria
cidade. Coletado por `scripts/coleta_chuva.py` da segunda página da mesma
fonte (`/monitoramento/chuvas`) e publicado junto do nível em `ultimo.json`.

**As janelas são as da fonte: 10 min, 1 h, 12 h, 24 h e 48 h.** Ela não publica
6 h, e aqui não se estima — numa cheia a chuva não cai constante, e dividir o
acumulado de 12 h suporia justamente o contrário. A metade final de um período
de 12 h pode conter toda a chuva.

**É pluviômetro, não radar.** Radar mede refletividade e estima intensidade
sobre uma área; não vira milímetro acumulado confiável num ponto. Um número de
radar ao lado do nome da cidade teria cara de medição sem ser uma.

**Milímetro se compara entre cidades; metro de régua não.** Por isso a chuva de
uma cidade com vários pluviômetros é agregada e o nível não: cinco aparelhos em
Itajaí medem a mesma grandeza. Mostra-se o **maior**, não a média — o que enche
o rio é a chuva onde ela caiu, e a média entre um ponto encharcado e um seco
inventa um meio-termo que não aconteceu em lugar nenhum. Quando os pontos
discordam, a faixa inteira aparece: em 30/08/2026, Itajaí marcava
`14,0–39,6 mm em 24 h` entre seis pluviômetros.

**Trava de coerência.** As janelas são encaixadas, então o acumulado tem de ser
não-decrescente. A fonte publica série que viola isso: a estação Guarani, em
Brusque, registrava 0,20 mm nos últimos 10 minutos e 0,00 mm em 1 h, 12 h, 24 h
e 48 h no mesmo instante. Zero ali quase certamente é "sem dado", e mostrá-lo ao
lado de uma vizinha com 39 mm mandaria a pessoa para o lado errado. A leitura vai
marcada e a tela diz **"dado inconsistente na fonte"** em vez de um número.

### A coleta insiste quando vale a pena

Toda coleta passa por `comum.baixar()`. Antes cada script fazia `requests.get`
seco: um soluço de rede num servidor municipal — que é o que estas fontes são —
derrubava a coleta inteira e, no cron encadeado com `&&`, derrubava junto a
publicação. Quinze minutos sem número novo no site por causa de um TCP reset.

A ideia veio do Fila-Disney, e o motivo dele vale ainda mais aqui: *um ciclo
perdido é histórico perdido para sempre*. Numa cheia o ciclo perdido pode ser
justamente o do pico — o dado que depois faltaria para calibrar o tempo de
descida da próxima.

Insiste em 5xx e timeout, com espera crescente. **Não** insiste em 4xx que não
seja 429 (página que mudou de endereço não volta na segunda tentativa) nem em
rede fora (DNS quebrado não melhora esperando). Em 429 respeita o `Retry-After`
que o servidor mandou — ignorar isso é o caminho para levar bloqueio de uma
fonte pública que usamos de graça.

## Bot de consulta no Telegram

O `alerta_cotas.py` fala sozinho quando um rio cruza cota. O `bot.py` é o
contrário: responde quando a pessoa pergunta — de madrugada, sem abrir o site,
com internet ruim. Uma mensagem de texto passa onde uma página não passa.

| Comando | O que devolve |
|---|---|
| `/rua <cidade> <rua>` | a partir de quantos metros aquela rua alaga, e quanto falta o rio subir |
| `/nivel <cidade>` | nível agora, estação e idade da leitura |
| `/chuva <cidade>` | acumulado de 1 h, 12 h, 24 h e 48 h |
| `/previsao <cidade>` | se o pico fosse agora, quando chega em cada cidade a jusante |
| `/cotas <cidade>` | cotas de referência daquela régua |
| `/rios` | panorama de tudo que está sendo medido |
| `/emergencia` | telefones e fontes oficiais |
| `/ajuda` | a lista |

```bash
sudo cp deploy/enchentes-bot.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now enchentes-bot
journalctl -u enchentes-bot -f
```

**Três regras em toda resposta:** nunca inventa número (sem dado, diz que não
tem); toda leitura sai com a idade; toda resposta lembra que isto não é alerta
oficial e que emergência é 199.

**Qualquer pessoa pode perguntar.** Diferente do bot do Fila-Disney, que
restringe comandos a um chat, aqui o público é a razão de existir — e tudo que
os comandos devolvem já é público. O que continua restrito é o *aviso
automático* de cota, que vai só para o `TELEGRAM_CHAT_ID`.

### O gabarito de trânsito

`/previsao` precisa do mesmo encadeamento de tempos de descida que o site faz —
e o site é TypeScript, o bot é Python. Duas implementações de uma conta de vida
podem divergir em silêncio: o site dizendo uma coisa, o bot outra, sem ninguém
perceber até a noite errada.

O que impede isso é `data/transito-esperado.json`: o resultado de **todo par de
cidades**, gerado a partir do `transito.ts` do próprio site. Os dois lados têm
teste que o reproduz, e a CI roda os dois.

```bash
cd web && npm run gabarito     # depois de mexer em transito.json ou transito.ts
git diff data/transito-esperado.json   # e CONFERIR: o gabarito só vale se alguém olhou
```

Se um dos testes ficar vermelho, não ajuste o gabarito para calar o teste: ou
uma implementação divergiu da outra, ou alguém mudou a lógica sem regerar. Nos
dois casos a pergunta é qual das duas está certa.

## Cotas de rua e manchas de inundação

O dado mais direto do projeto: **a partir de que nível do rio cada rua começa a
alagar**. Não passa por modelo nenhum — é leitura de tabela. E responde a
pergunta que a pessoa realmente faz, que nunca foi "quantos metros" e sim
"a minha rua".

`data/cotas-ruas.json` — 4.592 registros de Blumenau, Gaspar, Rio do Sul e Brusque,
cada um com fonte, data e confiança — e, em Blumenau, com o **abrigo** daquele
ponto. Regras que o validador e os testes travam:

- **O registro é por PONTO, não por rua.** A Rua São Rafael, em Blumenau, alaga
  a 7,40 m no final e a 7,75 m perto do nº 169. Deduplicar por nome perderia a
  cota mais baixa, que é a que importa.
- **`cota_m` nulo é resposta legítima** — a fonte cita a rua e não publica o
  número — mas exige uma nota dizendo isso. Sem a nota vira buraco silencioso,
  e alguém depois preenche com um chute.
- **O aviso não pode chegar depois da água.** Se a cota mais baixa cadastrada
  para a cidade for maior que a da primeira rua, o validador dá ERRO. Foi assim
  que descobrimos que o aviso de Brusque disparava 1,20 m tarde demais — e, na
  importação de 31/08/2026, que há um ponto da Av. Beira Rio (Limoeiro) alagando
  a **3,76 m**, 1,04 m antes da cota de atenção da cidade.
- **Número verdadeiro entra; o que ele move é outra conversa.** Esse ponto de
  3,76 m aparece na tela e no bot com a ressalva, mas leva `usar_para_aviso:
  false`: baixar o limiar da cidade inteira por causa de um ponto faria o aviso
  tocar em dia de sol, e aviso que toca à toa é desligado antes da noite em que
  importaria. Quem fecha essa lacuna é a Defesa Civil, pelo ofício C1.

`data/manchas/` — as áreas atingidas em nove eventos entre 1983 e 2015, em
GeoJSON, publicadas pela **própria prefeitura de Itajaí** na organização
GeoItajaí do GitHub, sob licença MIT. Dado oficial e aberto, o oposto do resto
que este projeto raspa de HTML. Os arquivos `inundaMÊSAAAA` trazem a
profundidade da lâmina d'água por trecho.

```bash
python3 scripts/baixar_manchas_itajai.py
```

**A mancha não promete nível de rio.** Os polígonos não trazem cota; a ligação
com o pico é feita pela data, cruzando com `enchentes.json`, e só aparece
quando aquele pico está registrado. Inventar essa ligação faria alguém olhar o
mapa de 2011 e concluir que a sua rua alaga a tal metro.

## Mapa das manchas de inundação

Na tela de Itajaí, um mapa Leaflet com as áreas atingidas em nove enchentes
entre 1983 e 2015 — dado da **própria prefeitura**, na organização GeoItajaí do
GitHub, licença MIT. Os arquivos `inundaMÊSAAAA` trazem a profundidade da
lâmina d'água por trecho, e a cor vai do azul claro ao escuro conforme a água
fica mais funda.

O **fundo do mapa** tem três opções — **Escuro** (padrão), **Satélite** e
**Mapa** —, e a escolha fica salva no aparelho. O padrão é escuro por função,
não por estética: fundo com textura concorre com a mancha, que é o dado da
tela. O satélite ajuda a reconhecer a barra, os molhes e o bairro; o mapa de
ruas ajuda a achar o endereço. Sobre satélite o contorno da mancha engrossa e
escurece, para a água não sumir contra telhado e mata. A atribuição troca junto
com a camada — é condição de licença das três fontes, não cortesia. Decisão e
comparação em `docs/CAMADAS-DE-MAPA.md`.

Três coisas que o mapa diz, e uma que ele se recusa a dizer:

- **Não é previsão.** É onde a água chegou naquele evento, na cidade que
  existia naquele ano — aterro, drenagem e construção mudaram o terreno.
- **Não estar na mancha não quer dizer que não alaga**: o levantamento cobre o
  que foi mapeado.
- Quando a fonte publica **faixas de profundidade que se sobrepõem** (out/2015
  tem "0,41 a 0,60" e "0,51 a 1"), a tela diz isso em vez de corrigir por conta.
- **Não diz com quantos metros de rio aquilo aconteceu.** Os polígonos não
  trazem cota, e o pico de Itajaí dessas datas ainda não está levantado. Sem
  isso o mapa não se compara com o nível de hoje — e essa é hoje a pendência
  mais valiosa do projeto.

O Leaflet carrega à parte, como o gráfico de picos: ele pesa mais que todo o
resto do site somado, e o mapa existe só nesta tela. Quem abre o site no celular
durante a chuva para ver o nível do rio não paga por ele.

## Cotas de Itajaí e a maré

As onze estações de Itajaí ganharam **cota oficial** de atenção, alerta e
emergência — Tabela 11 do Plano de Contingência da COMPDEC, versão 17 de
22/12/2025. A palavra "emergência" é da fonte e ficou como está: lá é a terceira
subfase, não sinônimo de inundação.

Cada uma tem seu próprio zero. A **DC-10**, no Limoeiro, usa régua de 8 a 10 m e
não se compara com as demais.

### Por que nove delas não disparam aviso sozinhas

Itajaí fica na foz. Nas réguas do estuário o nível sobe e desce com a maré duas
vezes por dia, e essa oscilação é **maior que a distância até a cota**. Medido
nos nossos próprios dados: em 30/08/2026 a **DC-01 marcou 1,24 m às 17:21** —
acima da sua cota de atenção, 1,16 m — e **0,70 m três horas depois**, sem
enchente nenhuma.

A subfase do Plano de Contingência é um estado que a Defesa Civil **declara**
olhando maré, chuva e montante juntos. Automatizar a travessia de uma régua só
reproduz o número sem o julgamento — e um aviso que toca com a maré ensina a
pessoa a ignorar o que tocar na noite da cheia.

Então: **a cota aparece na tela** para as onze, e o **aviso automático** vale
para as duas que não são de estuário (DC-10 e DC-11), mais Rio do Sul e Brusque.
As nove ficam marcadas com `alerta_automatico: false` e o motivo escrito.

```bash
python3 scripts/medir_mare.py     # troca esse julgamento por medição
```

O script lê a série já coletada e, por estação, calcula a amplitude diária, a
folga até a cota e quantas vezes o nível cruzou a cota em quantos dias. Quando a
amplitude é maior que a folga, a régua cruza sozinha. Ele **sugere** e mostra o
número ao lado; mudar quem dispara aviso continua sendo decisão de quem mantém
o projeto.

## Pendências

- [ ] **AlertaBlu recusa acesso de fora do Brasil (12/12/2026); Blumenau pela PADKND sem conferência.** Desde 11/12
  ~11h a VPS dá tempo esgotado em `defesacivil.blumenau.sc.gov.br` (o `nivel_oficial.json` abre no celular, no
  Brasil), e Blumenau ficou cinza: a PADKND só entrava conferida contra o AlertaBlu. Decisão do Jefferson: com o
  AlertaBlu inalcançável, a PADKND (portal da Defesa Civil de Itajaí, "Estação AlertaBlu PADKND") entra sem a
  conferência do dia, marcada `conferencia: "sem_alertablu"`, e o cartão "Agora" avisa. Volta a conferir sozinha
  quando o AlertaBlu responder. **Não contornar o bloqueio.** Em aberto: pedir liberação à Prefeitura ou uma
  máquina de coleta no Brasil (resolveria também os avisos da Defesa Civil de SC).
- [x] **Marégrafo de Itajaí (Cabeçudas Iate Clube) ligado ao site (decisão do Jefferson, 23/11/2026)**
  (`docs/MAREGRAFO-ITAJAI-2026-11-23.md`; aviso do Prof. Mauro, UNIVALI, 06/11). `coleta_maregrafo_itajai.py --publicar`
  roda a cada publicação e grava `ultimo_maregrafo_itajai.json`: nível no **zero da DHN** de 10 em 10 min (só com as
  contas da fonte fechando), diferença entre nível observado e maré astronômica prevista do mesmo painel, e as
  próximas preamares e baixa-mares com altura em DHN. Painel "Maré medida na foz" em `/itajai`, com o do CIRAM ao
  lado. A planilha anual da UNIVALI **não** foi convertida para DHN (diferença de −0,221 a −0,246 m contra o portal,
  sem conta escrita): segue só com horário. **Falta:** `scripts/deploy.sh` na VPS.
- [ ] **API da Defesa Civil de SC fechada numa lista de consultas (20/11/2026).** Entre 17/11 10h31 e 20/11,
  `monitoramento.defesacivil.sc.gov.br/graphql` passou a responder HTTP 400 `QUERY_NOT_ALLOWED` ("Use exatamente o texto
  das consultas do guia da API (docs/guia-da-api.md)") a toda `Tags_data` nossa. O `ultimo_nivel_sc.json` parou em
  17/11 10h31 e **Brusque, Ascurra e Rio dos Cedros ficaram cinza** (só têm leitura pela rede estadual; leitura antiga
  não pinta). Correção: o texto exato da consulta do mapa da DCSC, copiado do JavaScript do site
  (`scripts/consulta_dcsc_site.py`), entra como último degrau no `coleta_nivel_sc.py` e como reserva na chuva e no
  `gaspar_estadual.py`; o `Historic` segue aceito. Essa consulta **não traz `rio_alarmes`**: a faixa estadual sai
  `indisponivel` até haver consulta aceita que a traga. **Guia recebido em 18/12/2026** (resposta ao C37, e-SIC
  2026049897; `docs/GUIA-API-DCSC.md`): só `Tags_data` e `Historic` com o texto exato, 120 pedidos/min e 15
  `historic`/min por IP, e **nenhuma consulta com `rio_alarmes`**. Os coletores pedem só o texto do guia
  (`scripts/consultas_dcsc/`), e o acervo semanal espera 4,5 s entre `historic`. Pendentes de decisão: perguntar de
  novo só pela faixa estadual; trocar no Monitor "Unidade não informada" por hm³ e o nome do percentual das
  barragens, como o guia escreve. A mesma consulta
  manda o carimbo **sem fuso, em hora de Brasília** (19h55 às 22h57 UTC, pelo `Date` do servidor); lido como UTC,
  toda leitura sairia 3 h velha e continuaria cinza — `consulta_dcsc_site.instante` trata isso.
  **Gaspar (DCSC-00005) passou a medir nível em 09/11/2026 17h00** (decisão do Jefferson, 20/11: "conforme
  declaração atual"): a API declara `tem_nivel_do_rio=true` e a série `historic` só tem nível dali em diante, sem
  nenhuma hora igual à de Rio dos Cedros. Saiu de `NAO_MEDE_NIVEL` para `PASSOU_A_MEDIR_NIVEL` (o histórico de antes
  continua fora). Leitura bruta, `usar_para_cota: false`: **não pinta pelas cotas de Gaspar** (5/6/7 m, régua
  municipal); ligar as duas exige prova da régua (`gaspar_estadual.usavel_para_aviso`).
- [ ] **Avisos da Defesa Civil de SC: o site recusa conexão de fora do Brasil (08/11/2026).** A VPS (Helsinque) dá
  `ConnectTimeoutError` (07/11); o runner do GitHub dá timeout no `robots.txt` (run 42435172062, duas tentativas); a
  sessão de código toma `Connection reset`. Do Brasil, pelo celular do Jefferson, o site abre (08/11, 22:58). O caminho
  pelo Actions (#573, `avisos_dcsc_actions.py` + `coletar-avisos-dcsc.yml`) está no main e volta a funcionar sozinho se
  o bloqueio sair; enquanto isso falha a cada 30 min e atualiza a issue #574, sem notificar. **Não contornar o bloqueio**
  (proxy, VPN, outro User-Agent). Os níveis e faixas da DCSC vêm de `monitoramento.defesacivil.sc.gov.br`, que atende a
  VPS, e não são afetados. Saída adotada: o feed da IDAP (item abaixo); fica em aberto uma máquina de coleta no Brasil
  (decisão do Jefferson).
- [ ] **Alertas da IDAP coletados na VPS; falta mostrar (08/11/2026).** `scripts/coleta_alertas_idap.py --gravar` lê o
  feed CAP 1.2 nacional da IDAP (`idapfile.mdr.gov.br/idap/api/rss/cap`; robots 404, a VPS alcança), guarda os alertas
  de SC (Defesa Civil Estadual, AlertaBlu e outras municipais) com emissor, hora de Brasília sem fuso, validade e
  municípios pelo código IBGE, e grava `ultimo_alertas_idap.json`; `publicar_tempo_real.sh` o leva ao `tempo-real` se
  tiver até 45 min. O feed tem ~38 MB e leva ~85 s: roda em **linha própria do cron**, fora do corte de 60 s (comando no
  docstring). Guarda só ~12 h; alerta vigente que sai do feed fica no arquivo. Endereço citado por terceiros, sem
  documentação oficial achada. **Não é faixa nem aviso de cota.** A linha do cron está ligada (o arquivo sobe ao
  `tempo-real` em 20/11). Pendente: decidir se e como o site e o chat mostram estes alertas (hoje leem só `ultimo_avisos_dcsc.json`).
- [x] **Medidor de descida — conferência da JICA (08/11/2026).** `scripts/medir_descida.py` mede cada ponto da Tabela 7.5.1
  a partir do pico de Rio do Sul, régua por régua até Santa Regina (DC-11), com cinco métodos, IC90 por bootstrap e maré
  tirada por análise harmônica. Relatório em `docs/DESCIDA-MEDIDA.md`. Resultado com as cheias de jul–nov/2026:
  **Indaial e Blumenau batem com a JICA** (Blumenau +4,9 h, IC90 4,9–10,7 h; JICA 7–10 h); Ibirama cresta mais perto de
  Rio do Sul que a tabela (Barragem Norte); Ilhota (+8,4 h) e Santa Regina (+13,4 h) vêm mais cedo que os 12–17 e 19–27 h da
  tabela, mas inconclusivos (métodos e cheias discordam); Taió, Ituporanga, Timbó e Brusque inconclusivos; Apiúna sem
  régua; Gaspar sem série contínua. Régua por régua: Rio do Sul → Lontras +0,8 h (alta), Ibirama → Ascurra +3,6 h (alta),
  Brusque → DC-10 +1,7 h (alta).
  - [ ] Decidir (Jefferson) se o site mostra algum trecho medido ao lado da JICA. `transito.json` não mudou.
  - [ ] Rodar de novo quando a cheia de 07–08/11 terminar (a maior de 2026) e quando houver Gaspar.
- [x] **Brusque: escala da postagem da Defesa Civil adotada (07/11/2026, decisão do Jefferson).** Com a DCSC-00019 em 5,00 m o site pintava EMERGÊNCIA (legenda da estação 79: 3,00/5,00, sem alerta) enquanto o município publicava 5,26 m em **NÍVEL DE ALERTA: 4,51 a 7,50 m**. outra postagem do mesmo dia (4,45 m às 14:30) traz "NÍVEL DE ATENÇÃO: até 3,10m à 4,50m". `cotas_m` passa a 3,10/4,51/7,51; a escala antiga fica em `cotas_substituidas_em_2026_11_07` e a fonte anterior em `fonte_cotas_anterior`. Gabarito da classificação revisto (casos de alerta novos; emergência a 7,51 e 8,60 m) e testes do bot e do validador atualizados.
  - [ ] **Número de Brusque × DCSC-00019 em cheia:** 0 m a 1,27 m, +0,19 a +0,26 m entre 4,2 e 5,0 m (quatro pares de 07/11), +0,28 m a ~6 m, +0,33 m a ~9 m. A faixa do site pode virar depois da do município. Fecha lendo a régua oficial (o portal de Brusque não responde de fora do Brasil).
- [x] **🔴 Rio do Sul: o painel da Asthon publicou 3,27 m "de agora" com o rio a ~7,5 m (04–07/11/2026).** A Ponte Dom Tito
  Buss (`f6360951`, a régua das cotas) não mediu de 04/11 08:26 a 07/11 12:16 (Brasília) — a lacuna está no
  `station-history` —, mas o painel repetiu o último valor com `last_reading_at` novo, e o site mostrou a cidade fresca e
  NORMAL durante a cheia (a VPS ficou fora de 05/11 08:31 até o pagamento da Hetzner, o que encurtou a exposição). Em 07/11
  a estação voltou, mas saiu do painel, e no lugar entrou o espelho estadual `d2f60af1` (`owner_id: DCSC`, ~0,2 m de outro
  zero). `coleta_asthon.py` passa a ler Rio do Sul e Vidal Ramos pelo histórico do MESMO station_id, com a hora de cada
  medição; sem ponto em 3 h, fica sem leitura. Testes em `teste_coleta_asthon.py`.
  - [ ] `coleta_riodosul_rios.py` (arquivo próprio, fora da tela) ainda lê o painel: se um dia for para a tela, passar pelo
    histórico também.
- [ ] **Gaspar parada desde 13/10/2026 08:06 na fonte.** A estação 21 da Defesa Civil de Gaspar segue mostrando 1,53 m
  daquela hora (o Actions lê a página normalmente e avisa "leitura velha"). Não é coleta: Gaspar fica cinza até o município
  religar a estação.
- [ ] **Indaial sem régua municipal na publicação (07/11/2026).** A planilha não entrou na coleta da VPS e a DCSC-00006 está
  sem valor desde 26/09. Conferir na VPS: `grep -i indaial /var/log/niveis.log | tail`.
- [x] **Ilhota DCSC-00030 em 10,81 m em 05/11 e às 12:31 de 07/11** — parecia travada, mas às 18:46 de 07/11 marcou 11,70 m:
  o sensor responde. Continua sem pintar porque a DCSC não configurou faixas para ela e a régua das cotas do PLANCON (Ponte
  Cláudio Jeremias Cadorin) não tem leitura ao vivo nem equivalência provada com a estadual.
- [ ] **Lontras DCSC-00032 publica 21474836 m (07/11/2026 18:46).** Valor-sentinela de sensor em falha (2³¹/100); o coletor o
  recusa como suspeito (> 30 m) e Lontras fica cinza até a Defesa Civil de SC corrigir a estação.
- [x] **Avisos da Defesa Civil de SC morriam calados na publicação (07/11/2026).** `coleta_avisos_dcsc.py` usava as três
  tentativas de 30 s do `comum.baixar`, e `publicar_tempo_real.sh` o corta em 60 s: com o site lento, nenhuma tentativa
  terminava. Agora é uma tentativa de até 50 s (`TENTATIVAS`/`TIMEOUT_S`, teste trava o encaixe nos 60 s); `comum.baixar`
  ganhou `timeout=` opcional, sem mudar o padrão das outras fontes.

- [x] **Mirim: Brusque pintava até o pino de Itajaí (04/11/2026, decisão do Jefferson).** A régua de Brusque colorira 44,9 km,
  por cima da DC-10 (Limoeiro, régua de Itajaí fora da maré, 11,3 km abaixo). Agora as réguas de Itajaí no traçado do Mirim
  (DC-10 → DC-05 → DC-06 → DC-04 → foz) pintam cada uma até a próxima rio abaixo, com a decisão do pino de cada uma; Brusque
  pára na DC-10; régua sem cor deixa o trecho cinza com o motivo. `REGUAS_NO_TRONCO`, `docs/VINCULOS-DOS-TRACADOS.md`
  (PR com `monitor-autorizado`).
- [ ] **Varredura de fontes novas (04/11/2026):** `docs/VARREDURA-FONTES-2026-11-04.md` (busca daqui) e
  `docs/VARREDURA-FONTES-2026-11-04-NAVEGADOR.md` (conferência do Jefferson no Chrome). Sete candidatas, nenhuma em uso.
  **Funcionam:** o `wp-json`/`feed` da Defesa Civil de SC (avisos por região — **em uso desde 04/11/2026**: coletor
  `coleta_avisos_dcsc.py`, painel na aba Fontes e passo `avisos_dcsc` do chat, 20ª entrega; nunca faixa, nunca
  "para a sua cidade") e os serviços
  `inundacao` e `risco` do geoportal do SGB (suscetibilidade e setorização por município da bacia — contexto, nunca
  cota; **em uso desde 04/11/2026** na "minha rua" de Gaspar e Brusque, `docs/SGB-RUAS.md`, `data/sgb-ruas.json`
  derivado por `scripts/cruzar_sgb_ruas.py`; só setores de risco de ÁGUA, nunca cota nem cor). **Baixada e cruzada:** a tabela "Histórico de enchentes em Blumenau" (Mendeley Data, CC BY 4.0, 102 cheias),
  bruto com sha256 em `data/brutos/varredura-fontes-2026-11-04/` e cruzamento em
  `docs/VARREDURA-FONTES-2026-11-04-CRUZAMENTO-BLUMENAU.md` (`scripts/cruzar_mendeley_blumenau.py`): 101 das 102
  datas já estão no projeto; a tabela não declara régua e mistura IBGE (até 2001), régua antiga (2008–2011) e régua de
  hoje (2013+); 2 números diferem (1852: 10,30 × 16,30 publicado; 2022: 9,40 × 9,41) e 1 data só dela (20/11/1862).
  **04/11/2026, decisão do Jefferson:** os 101 registros pareados citam a tabela no campo `cruzamentos`
  (`--anotar`; confiança média; número como publicado e `bate_com` dizendo a referência; `pico_m` intacto; o
  validador cobra os campos).
  **Descartadas:** GeoNode da FURB (FlorestaSC, sem enchente), manchas do SGB (não cobrem a bacia), recorte CEMADEN do
  SGB. **Pendentes:** CEMADEN `mapservices` (recusa conexão também na rede doméstica; testar da VPS), Copernicus GFM.
  Confirmado que **não** existe: SAH do SGB para o Itajaí, portal de nível em Navegantes, marégrafo público do porto,
  dado ao vivo da Barragem Norte. Nada entra em `data/` sem decisão do Jefferson.
- [x] **O portal da Defesa Civil de Itajaí ficou fora do ar de 30/10 ~07h30 a pelo menos 31/10 15h20 e voltou até
  04/11/2026.** Todas as páginas (`/monitoramento/rios`, `mapa`, `chuvas`, `mares`, `barragens`, `?municipio_id=3|4`)
  respondiam "Internal Server Error" (500, nginx/PHP 8.4), e o `data/current/app.json` do próprio site ficou congelado
  em 30/10 07h35 UTC. As onze réguas de Itajaí ficaram "sem leitura recente" (última leitura 30/10 07h20–07h21) e a
  PADKND de Blumenau parou às 07h30; o coletor registrou `fonte_itajai_ok: false` a cada ciclo, o bot e o painel de
  saúde avisaram, e nenhum aviso de cota de Itajaí podia disparar. Em 04/11 12h31 UTC a coleta voltou com as 11 réguas.
  Nada mudou no código: o erro era no servidor da Prefeitura. Fica a lição: o `app.json` é um segundo caminho de
  leitura da mesma fonte, mas cai junto (mesma origem). Não houve contato com a Prefeitura (orientação de 14/09).
- [x] **A DCSC bloqueou `rio_alarmes` e o mapa perdeu a faixa estadual (desde 13/10/2026; tratado em 27/10/2026).**
  A API da Defesa Civil de SC responde "Operação bloqueada." a qualquer consulta que peça `rio_alarmes` — só esse
  campo (`type`, `rio_nome`, `rio_nivel` e `rio_area_drenagem` seguem liberados, testados um a um em 27/10). O coletor
  descartava a query enriquecida inteira (2.759 avisos em 14 dias) e o motor e o site diziam "a Defesa Civil de SC não
  publicou faixa", o que é falso. Agora `coleta_nivel_sc.buscar()` desce três degraus (completa → sem alarmes →
  original), grava em `consulta` qual respondeu e por quê, e cada leitura sem o campo sai com
  `classificacao_estadual.indisponivel` e o motivo da recusa real; motor e site passam o motivo adiante. **A cor não
  volta por este caminho** — sem o campo não há faixa estadual, e metro bruto não se compara com cota municipal. A
  query completa continua sendo o primeiro degrau: se a DCSC liberar, volta sozinha. `docs/API-DEFESA-CIVIL-SC.md`,
  `docs/coleta-nivel-estadual.md`, `docs/CLASSIFICACAO-ESTADUAL-MUNICIPAL.md`.
  - [x] **A DCSC liberou o campo (visto em 31/10/2026, 18h16 UTC):** a coleta veio com faixa em 18 das 24 estações,
    ainda com o coletor antigo. As cidades voltam a pintar sozinhas. O bloqueio durou entre 14 e 18 dias; a data exata
    da volta está no `nivel-sc-2026-10.ndjson` da VPS. Os três degraus ficam como proteção.
  - [ ] **Perguntar à DCSC se o bloqueio de `rio_alarmes` foi proposital** (e se pode voltar). Nada rascunhado.
  - [ ] **Cron possivelmente duplicado na VPS:** 2.759 recusas em ~14 dias dão o dobro de ciclos de 15 min, e as duas
    primeiras estão a 64 linhas uma da outra no log. Conferir com `crontab -l | grep -n coleta_nivel_sc`. Não mexido.
  - [ ] Depois do deploy: `consulta` no `ultimo_nivel_sc.json` deve dizer `completa` (com a DCSC liberada) ou
    `sem_alarmes` (se bloquear de novo), sempre com `tipo_estacao` preenchido; `grep -c "query enriquecida"
    /var/log/niveis.log` deve parar de crescer.
  - [ ] O "Por que está cinza?" do Monitor ainda não nomeia o bloqueio (texto verdadeiro, mas sem o motivo); fica
    para um PR com `monitor-autorizado`.
- [x] **Avisos de Itajaí: decisões de 10/10/2026 mescladas (#539) e auditadas com a chuva de 06–07/10.**
  DC-03 destravada com histerese de 0,30 m e liberação após 6 h; DC-06 destravada (atenção 1,50 m); DC-11 com
  liberação após 6 h (61 mensagens em 35 dias, em vez de 52); DC-07 com as cotas do portal provisórias e a Murta
  pintando da DC-07 até a DC-09, parada; DC-08 com 1,70 m provisório e a pendência do zero do Plano registrada; DC-05
  sem mudança. Com a série até 10/10 (cópia de 10/10), nenhuma subida sem aviso, as três destravadas quietas na
  chuva, e a liberação de 6 h sem mensagem a mais de 06/10 em diante. Valem na VPS depois do `deploy.sh`.
  `docs/AUDITORIA-TRAVAS-ITAJAI-2026-10-10.md`, seções 5 e 6.
- [x] **Tábua de maré: a fonte voltou a ser a UNIVALI (decisão do Jefferson, 08/10/2026).** A planilha do ano inteiro
  que o Prof. Mauro e o Márcio Piazera mandaram em 23/09 (`mare_astronomica_2026.xlsx`, 5 min, marégrafo de
  Cabeçudas) estava sem uso: desde 09/09 o site creditava a Marinha, e o Prof. Mauro viu isso no site. Agora
  `importar_mare_univali.py` lê a série, tira os extremos (851 preamares, 851 baixa-mares; 46 pares de ondulação de
  estofo < 2 cm fora) e cruza com a Marinha antes de gravar (mediana −11 min, p90 28 min: sem erro de fuso). **Só o
  horário entra**: a planilha não declara a referência vertical (fica ~0,25 m acima do NR da Marinha), então nada
  de altura. Site e chat passam a dizer a fonte do próprio arquivo, nunca "tábua da Marinha". As análises que
  precisam da altura (chegada em Itajaí, nível antes, zero das réguas, avisos de maré) leem a Marinha em
  `data/mare-itajai-chm.json`, arquivo de referência que o site não lê. `docs/TABUA-UNIVALI-2026.md`.
- [x] **Rio Conceição pinta pela DC-08 (decisão do Jefferson, 09/10/2026).** Os 665 m que o OSM chama de Rio Conceição
  levam o Canhanduba até o Itajaí-Mirim e ficavam cinza no Monitor entre o ribeirão pintado e o Mirim. Agora pintam pela
  DC-08, parados, como continuação do Canhanduba (`VINCULOS_DE_REGUA`, `continuacaoDe`); as duas pontas são vértices
  comuns do OSM, sem aproximação. O painel da DC-08 diz até onde a cor vale nos dois cursos. Revê a decisão de 08/10
  ("deixar cinza"). `docs/VINCULOS-DOS-TRACADOS.md`.
- [x] **DC-11: o rio na Rua Santa Regina ficava cinza com a régua em atenção (print do Jefferson, 08/10/2026 14:39).**
  A cor da DC-11 valia para os trechos cuja projeção na reta entre os pinos de Ilhota e Itajaí caía depois da régua, e
  a Volta de Cima, logo abaixo dela, volta para trás nessa reta: 9 arestas, **2,86 km** de rio, cinza. Agora "a jusante"
  é medido no traçado (`arestasAJusanteDe`: distância até a foz pelo canal, aresta entra quando os dois vértices estão
  mais perto da foz que o vértice da régua). O rio acima da DC-11 continua cinza. Teste com o traçado real e com um
  meandro sintético; trava do Monitor intacta. `docs/VINCULOS-DOS-TRACADOS.md`.
- [x] **Barragens no Monitor: painel e armazenamento em escala própria (07/10/2026; mesclado em 08/10/2026 por decisão do Jefferson).** O toque no marcador
  abre comportas e o "Percentual de ocupação informado pela fonte" (atual ÷ máxima); "Mais detalhes" mostra o nível na
  régua da barragem (com zero e altitude), capacidade com "Unidade não informada", horário e fonte, vazões "Não
  publicadas" e o jusante sem número nem uso na classificação. Barragem Norte: "dados indisponíveis nesta fonte". Barra azul sob o marcador,
  interruptor em Camadas e legenda. Acima de 100 % sai o valor real. A cor do rio não muda. `docs/BARRAGENS-NO-MONITOR.md`.
  - [ ] **Ainda faltam na fonte:** Barragem Norte; unidade da capacidade; definição do percentual; vazão de entrada e
    saída; referência do `jusante_m`; faixas operacionais oficiais por barragem.
  - [ ] **Polígonos dos reservatórios:** não há geometria confiável no repositório. Só marcador e painel até haver
    contorno oficial com fonte.
- [x] **Monitor: cor dos afluentes por vínculo explícito (07/10/2026, pedido do Jefferson, `monitor-autorizado`).**
  O Itajaí do Sul passa a acompanhar a faixa de Ituporanga, da estação até Rio do Sul; Hercílio (Ibirama), Rio dos
  Cedros, Trombudo e Ribeirão Guabiruba, cada um no seu alcance. Taió e Vidal Ramos deixam de pintar o rio acima.
  O toque no curso cinza diz por quê. Auditoria e prints em `docs/VINCULOS-DOS-TRACADOS.md`.
  - [ ] Timbó/Benedito sem vínculo até confirmar a régua (coordenada e equivalência com a DCSC-00023).
  - [x] Falha de 2,1 km no traçado do Itajaí do Oeste (OSM), rio abaixo de Taió: **fechada em 08/10/2026.** O trecho
    existe no OSM com o nome incompleto ("Rio Itajaí", via 1207901475, 6,0 km) e entra no tronco pelo número da via,
    nunca pelo nome (`scripts/baixar_vao_oeste.py`, `docs/VAO-ITAJAI-DO-OESTE.md`).
  - [ ] Ribeirões de Itajaí (DC-07, DC-08, DC-09) sem cor até a cota ter respaldo. O Canhanduba pinta pela DC-08 desde
    08/10/2026 (#526). A Murta segue cinza: DC-07 sem cota conferida, DC-09 de estuário.
  - [x] Traçado da Murta partido entre a DC-07 e a foz (68 de 195 vértices alcançáveis): **fechado em 08/10/2026**
    com os dois bueiros sem nome do OSM (`tunnel=culvert`, 78 m e 38 m, vias 138922682 e 556881887), achados por
    conectividade no Actions e emendados pelo número (`scripts/baixar_vao_murta.py`, `docs/VAO-MURTA.md`). O trecho
    do futuro vínculo da DC-07 está **delimitado, sem ativar**: da DC-07 até a DC-09, 4,86 km pelo traçado
    (`scripts/medir_alcance_murta.py`); os 1,43 km finais até o Açu são da DC-09.
- [x] **Classificação estadual × municipal — PR 1 (motor em paralelo), 07/10/2026; em produção desde a coleta das 17h30 UTC.**
  `scripts/classificar_reguas.py` calcula, para o piloto Brusque, a classificação municipal (cotas 3,00/5,00 m na
  DCSC-00019) e a estadual (a faixa que a Defesa Civil de SC publica), e diz qual pinta o rio. O
  `publicar_tempo_real.sh` grava e publica `ultimo_classificacao.json` no branch `tempo-real`, sem o site ler.
  - Gabarito de 17 casos, compartilhado com o site: 16 iguais e 1 divergência declarada (leitura de outra régua, que o
    motor recusa).
  - Relatório e inventário em `docs/CLASSIFICACAO-ESTADUAL-MUNICIPAL.md`.
  - [x] PR 2: o site segue o motor em `estadoDaCidade` (cartão, listas, início e chat). Só faz isso com o arquivo desta
    coleta e as mesmas medições da tela; senão, vale a regra de sempre.
  - [x] PR 3: o mapa do Monitor segue o motor com os mesmos portões (só ao vivo), e o painel diz "Cor do rio:
    classificação municipal/estadual — régua" (`monitor-autorizado`). Ainda fora: o `MapaRios` da tela do rio, que não lê
    a rede estadual.
  - [x] Campo `regua_das_cotas_id` (aprovado pelo Jefferson em 07/10/2026), em seis cidades: Brusque, Ascurra, Rio dos
    Cedros, Rio do Sul, Blumenau e Gaspar.
  - [x] Piloto ampliado (decisões do Jefferson, 07/10/2026). Em produção desde o deploy de 07/10/2026 (583b056);
    conferido nas coletas de 21h00 a 21h45 UTC, com o leitor do site classificando as três cidades pelo motor.
    - Blumenau entra só com publicações de referência validada: AlertaBlu e PADKND conferida.
    - Rio dos Cedros fica sem classificação municipal até a COMPDEC confirmar as cotas. A faixa estadual da DCSC-00011
      aparece como "faixa estadual"; sem ela, fica cinza.
    - Brusque sem mudança.
  - [ ] Rio dos Cedros: pedir à COMPDEC a confirmação do zero e da vigência das cotas depois do desassoreamento de
    2026. **C32 rascunhado** em `docs/oficios-prontos.md` (07/10/2026) e deixado como rascunho no Gmail, na conversa do C29. Não enviado.
  - [ ] Sem `regua_das_cotas_id` por falta de prova escrita: Taió (régua das cotas em aberto), Indaial e Ilhota.
  - [x] Rio dos Cedros sem cor municipal enquanto `cotas_verificado` for false: decidido pelo Jefferson em 07/10/2026,
    sem exceção (`PILOTO_SEM_MUNICIPAL`); a cor é a faixa estadual quando válida, e cinza sem ela.

- [x] **Rio dos Cedros: resposta da Defesa Civil ao C29 aplicada (07/10/2026, decisão do Jefferson).** A cidade tem uma
  única estação de nível, na ponte próxima ao Paço Municipal; o Paço é só referência. Resposta transcrita em
  `data/brutos/respostas/rio-dos-cedros-c29-2026-10-07.txt`.
  - A DCSC-00011 virou a régua da cidade: equivalência "confirmada", `codigo_dcsc`, pino na coordenada da estação
    (antes na Praça Matriz, a 0,24 km) e lista `REGUAS_COM_COTA_PROPRIA`. Rio dos Cedros passa a pintar pelas cotas de
    4,80 / 5,30 / 5,70 m **depois do deploy do coletor na VPS** (o site lê a leitura que o coletor marca para cota).
    **Superado no mesmo dia:** pela decisão do Jefferson no piloto da classificação, Rio dos Cedros fica sem cor
    municipal até a COMPDEC confirmar as cotas (C32).
  - O pico de 8,96 m de 2014: 09/06/2014 às 00:45, confiança alta (antes 08/06, sem hora, baixa).
  - O traçado do Rio dos Cedros foi regerado pelo `converter_tracado_rios.py`: o quadro do mapa encolheu ~35 m ao sul
    com o pino novo, e o recorte acompanhou.
  - [ ] **Ainda aberto:** a COMPDEC não falou do zero da régua nem da vigência da escala depois do desassoreamento de
    2026 (`cotas_verificado` continua false). A DCSC classifica a estação com faixas próprias que não são as
    municipais (3,65 m já é "atenção" na rede estadual em 07/10/2026); o painel mostra as duas, rotuladas.
- [x] **Blumenau de 5 em 5 minutos (PADKND), 07/10/2026 — em produção.** Conferido na coleta de 21h45 UTC:
  `Blumenau (PADKND)` com `resgate_de: "Blumenau"` (4,83 m às 18h40, Brasília) ao lado do AlertaBlu (4,85 m às 18h00). `coleta_itajai_portal.parse_blumenau`
  lê a estação "AlertaBlu PADKND" do portal da Defesa Civil de Itajaí (`?municipio_id=3`). Ela vem sem coordenada, então a
  identidade é provada **por medição a cada coleta**: nas horas cheias em comum com o `nivel_oficial.json` do AlertaBlu
  (mínimo 3, a mais recente a até 3 h da leitura), o valor tem de ser o mesmo, com 1 cm de folga. Isso prova régua e
  relógio. Ao vivo, às 15:01 UTC, deu 10 pares com diferença de 0,00 m; a PADKND estava 11 min atrás e o AlertaBlu 61 min.
  Entra como `Blumenau (PADKND)` com `resgate_de: "Blumenau"` (nunca o título `Blumenau`, que é o repasse antigo 3 h
  atrasado). O AlertaBlu horário segue como reserva; sem ele, a PADKND não entra. A série ganha
  um ponto por coleta (15 min), não os de 5 min.
- [ ] **Chuva e maré de Itajaí leem fonte morta (achado da auditoria de domínios, 07/10/2026,
  `docs/AUDITORIA-DOMINIOS-2026-10-07.md`).** O host antigo `defesacivil.itajai.sc.gov.br` devolve HTTP 200 com uma
  casca HTML de 641 bytes. A última chuva de Itajaí em `arquivo-series` é de 19/09/2026 17:30, e o `ultimo.json`
  saía com `chuva_ok: true` sem nenhuma estação de Itajaí.
  - [x] Chuva: `coleta_chuva.py` lê o portal novo (`monitoramento.defesacivil.itajai.sc.gov.br/monitoramento/chuvas`).
    A identidade é provada pela coordenada, com o mesmo título das séries antigas. HTML, página vazia e esquema
    errado viram falha (`chuva_ok: false`) mesmo com 200. Relatório: `docs/INVESTIGACAO-CHUVA-MARE-ITAJAI-2026-10-07.md`.
  - [x] Maré: `coleta_mares.py` recusa resposta inválida e não sobrescreve a tábua da Marinha. O portal novo publica
    só a imagem JPEG da tábua do mês (UNIVALI), e nenhum endpoint foi inventado.
  - [x] Chuva em produção: na coleta de 21h45 UTC, `chuva_ok: true` com as onze DC de Itajaí medidas às 18h30
    (Brasília).
  - [x] Maré do CIRAM conferida na VPS em 07/10/2026: o `ultimo_mare_ciram.json` é de 05/09/2026 02:29 UTC, o
    crontab não tem linha de maré e nenhum código do site, do bot ou da publicação lê esse arquivo. O coletor rodou
    à mão em 05/09 e nunca foi agendado, então nenhuma tela mostra maré velha: a de `/itajai` é a tábua da Marinha.
  - [x] Maré medida do CIRAM ligada (decisão do Jefferson, 07/10/2026; `docs/MARE-MEDIDA-CIRAM.md`): coleta a cada
    publicação, `ultimo_mare_medida.json` no `tempo-real` e painel "Maré medida perto da foz" em `/itajai`. A fonte
    mede (Balneário Camboriú, a cada 15 min); horário e unidade conferidos contra a tábua da Marinha. Depende do
    deploy na VPS.
  - [ ] Referência vertical da maré medida: a fonte não diz a que zero o nível se refere, então a tela mostra
    "referência pendente", sem número. **C33 rascunhado** em `docs/oficios-prontos.md` (07/10/2026), para a
    Equipe de Hidrologia da EPAGRI/CIRAM, e deixado como rascunho no Gmail, na conversa do C5/C12. Não enviado. Entrada em `REFERENCIA_VERTICAL` só com fonte escrita, por
    decisão do Jefferson.
  - [x] DC-00: coordenada cadastrada por decisão do Jefferson (07/10/2026), a que o portal novo publica
    (−26,9165821, −48,7016231). Com a página real das 19h30, a chuva de Itajaí passa a ter as doze estações. **Em produção
    desde o deploy de 08/10/2026:** a coleta das 06h16 UTC publicou a DC-00 (29 estações de chuva, as doze DC).
- [x] **Auditoria de 03/10/2026 (segunda rodada) — decidida em 04/10/2026** (`docs/PROPOSTAS-AUDITORIA-2026-10-03.md`; resumo de tudo em `docs/DECISOES-2026-10-04.md`). Guabiruba virou afluente lateral do Mirim (o Mirim agora é árvore); a DCSC-00029 vale no zero local abaixo de 10 m; Brusque ganhou o rótulo da opção B. **Falta:** conferir no servidor a data da volta da DCSC-00029 ao zero local (comandos no item 3 do doc) antes de pensar em juntar as duas séries.
  - Corrigido: o pino do mapa do rio não mostra mais leitura velha sem idade; a lista e os cartões separam
    "sem leitura" de leitura estadual sem faixa; o "Hoje" de Itajaí diz quando a janela já terminou.
  - [x] Guabiruba como afluente lateral do Mirim: aplicado em 04/10/2026; o menu do Mirim no Monitor sai
    em Tronco e Afluentes, sem tocar arquivo protegido.
  - [ ] DCSC-00029: **não houve "volta" com data** (10/10/2026, `docs/GUABIRUBA-DCSC-00029-2026-10-10.md`).
    O acervo do Actions (19/07 → 04/10, 10.981 leituras) está todo no zero local, sem degrau. Para as mesmas
    datas, o download de 10/09 vinha em altitude: a DCSC reprocessou o histórico entre 10/09 e 26/09. O acervo
    bate ao minuto com os candidatos de 26/09 (31/08 2,04 m; 20/09 1,96 m). Desde 04/10/2026 a leitura
    abaixo de 10 m já vale como zero local (`SUSPEITA_SO_ACIMA_DE_M`); o histórico segue cortado em 01/04/2026.
    **Aplicado em 10/10/2026 (5.9):** o trecho reprocessado é série própria (`cadastro_dcsc.REPROCESSAMENTOS`,
    `DCSC-00029-reprocessado.csv`), sem emendar no antes de 01/04. **5.10:** C36 rascunhado, não enviado, com o
    destinatário a confirmar. **Falta:** enviar o C36 e, com a resposta, decidir se as duas séries viram uma.
  - [x] Rótulo do histórico de Brusque: opção B, aplicada em 04/10/2026 ("Histórico na régua da Ponte
    Estaiada", com os picos anteriores a 2019 à parte). O "Quanto falta" ainda usa os 28 picos.

- Auditoria de 03/10/2026: vinculada localmente DCSC-00035 a Trombudo Central, conforme identidade na API oficial. Trombudo tem leitura bruta recente (1,18 m às 20:50), sem equivalência comprovada com cotas municipais. Apiúna (DCSC-00178, nome com H) retorna 81,57 m e segue excluída pelo filtro de altitude; Lontras retorna 21.474.836 e Indaial retorna null. Guabiruba retorna 0,63 m, mas permanece bloqueada até reconciliar a mudança de referência. Não liberar alertas municipais nem converter essas grandezas por suposição. A `inundacao_historica` de Trombudo Central não pinta faixa: a leitura aparece só como número bruto da rede estadual. **Em produção:** na coleta de 21h45 UTC de 07/10/2026, a DCSC-00035 sai em `ultimo_nivel_sc.json` como `trombudo-central`, `datum: bruto_estadual`, `usar_para_cota: false`.

- [x] **Avisos de DC-05, DC-08 e DC-11 — mesclados em 08/10/2026 (#520); auditados com a série em 10/10/2026**
  (`docs/AUDITORIA-TRAVAS-ITAJAI-2026-10-10.md`: toda subida de faixa e todo início de episódio saem na mesma
  leitura; a DC-05 não perde mensagem; na DC-11 some a volta à mesma faixa após descida rasa, até 8,3 h abaixo da
  cota — soltar a faixa após T h é a decisão em aberto). `docs/AVISOS-DC05-DC08-DC11-2026-10-08.md`.
  - DC-05 destravada, com histerese de 0,10 m;
  - DC-08 destravada, com a atenção provisória de 1,70 m do portal (o Plano traz 1,80 m);
  - DC-11 com histerese de 0,30 m: 112 → 52 mensagens em 36 dias, sem perder nenhuma subida de faixa.
  - Os pinos de DC-05 e DC-08 ganham cor; o curso do Canhanduba continua cinza.
- [ ] **Lista única do que depende do Jefferson, atualizada em 08/10/2026:** `docs/DECISOES-PENDENTES-2026-10-08.md`. Ordem:
  1. segurança dos avisos (DC-05 e DC-08 acima da atenção, travadas; DC-11);
  2. ~~publicação dos #517, #518 e #519~~ (mesclados em 08/10/2026; `deploy.sh` rodado);
  3. envio de C32 a C35;
  4. configuração no Cloudflare e na VPS;
  5. dados.
- [ ] **Decisões de 04/10/2026 — o que ficou para o Jefferson** (`docs/DECISOES-2026-10-04.md`, seção "O que depende do Jefferson"): data da volta da DCSC-00029; ligar o Actions de Gaspar (merge, permissão do token, `pull` na VPS); fonte autorizada para Indaial; Visconde de Cairu e ofício à COMPDEC de Rio do Sul; aguardar a resposta do INMET ao C31; criar o KV da contagem do chat; e, em Brusque, se o "Quanto falta" deve deixar de usar os picos anteriores a 2019. Ibirama (tabela de 2024 só histórica) e Timbó (sem vínculo com a DCSC-00023) seguem sem cor automática até confirmação oficial. **Ibirama, 05/10/2026:** a COMPDEC confirmou a régua (DCSC-00020); falta só a tabela, que sai no PLAMCON 2026 (`docs/resposta-ibirama-c26-2026-10-05.md`).
- [x] **Chat do site: a contagem "quantas cheias passaram de X m" misturava escalas — corrigido em 04/10/2026; e agora responde pela cota da rua.** Somava régua de hoje, zero do IBGE e pico sem referência e dizia "na régua local" (Blumenau ≥ 10 m: 72, quando só 32 estão na régua). Agora conta numa escala só e diz quantos ficaram de fora e por quê. Pergunta nova (`rua_historico`): "quantas cheias chegaram à cota da Rua X em Cidade?" — conta só picos na régua, nunca diz "a rua alagou N vezes", e vem com a ressalva (cota de hoje, de um ponto, lista incompleta). Regras em `docs/CHAT-LOCAL.md`.
- [x] **Bot do Telegram: o `/rua` também conta as cheias na régua que chegaram à cota do ponto (04/10/2026).** "Chegou a esta cota em N de M cheias na régua (última: data)", com a mesma trava do bloco de cheias do pino (só `referencia == "régua"`; IBGE e sem referência ficam fora e a resposta diz quantos) e a ressalva numa nota só no fim, para caber no limite do Telegram (pior caso, "maria": 4.021 de 4.096 caracteres). Palavra inteira vence pedaço ("Lino" não traz "Wandelino"). O bot não tinha a contagem "passaram de X m", então o erro de mistura do chat não existia nele.
- [x] **Itajaí: "Minha rua alaga?" só levava ao topo da tela da foz — corrigido em 04/10/2026.** Relatado pelo Jefferson no celular: na Início de Itajaí, o botão abria `/itajai` no topo, com o mapa das manchas várias telas abaixo e fechado, e o clique parecia só mexer a tela. Agora vai a `/itajai?secao=manchas`, que abre o mapa (com a busca "Localizar rua no mapa histórico") e rola até ele; `/acu/itajai?aba=rua` também. O link "Tudo sobre Itajaí" deixou de prometer "minha rua, histórico e fontes", que a foz não tem. E a casca nova passou a abrir cada página nova no topo: antes, a página seguinte herdava a rolagem da anterior (o "voltar" continua com a do navegador; o Monitor não mudou). **Valia para todas as cidades**, não só Itajaí: na versão anterior, o título "A minha rua alaga…" abria por baixo da faixa do 199, com as abas fora da tela. Conferido nas 20 cidades; a fumaça (`testes-navegador/fumaca.mjs`) agora clica no botão em Blumenau, Brusque e Itajaí e reprova se o que foi pedido não ficar à vista — e reprova a versão anterior.
- [x] **Chat: "quanto tempo de tal cidade até tal cidade" responde qualquer par de cidades do site (04/10/2026, pedido do Jefferson).** Antes, o chat só respondia os 9 trechos diretos de `transito.json` e recusava o resto, por uma regra antiga do pacote do chat ("não soma trechos"), enquanto a tela e o bot já encadeavam. Agora usa o mesmo `caminho()` e dá a mesma faixa que a tela nos 24 pares com tempo, com a conta dos trechos à vista. Também responde na ordem contrária ("a cheia desce de Rio do Sul para Blumenau, não o contrário"). Nos outros pares diz o porquê, sem número: rios diferentes (com o tempo de cada um até Itajaí), afluente com relógio próprio, cabeceiras paralelas, trecho em estudo (Vidal Ramos/Botuverá → Brusque, dados insuficientes), Trombudo Central sem posição, ou cidade fora da tabela JICA (Lontras, Apiúna, Ascurra), quando mostra o menor trecho com tempo que contém o percurso. Teste contra o gabarito `transito-esperado.json` nos 230 pares.
- [ ] **Prova do chat com IA — pronta, falta rodar com a chave (04/10/2026, pedido do Jefferson).** 34 perguntas com resposta conferível nos dados do site (recordes, cheias de um ano, contagens, trânsito, ruas, Atlas, chuva, cotas, contas livres) e nas regras (Itajaí com várias réguas, não comparar metros entre cidades, contar só na régua, trecho em estudo sem número, não inventar, não prever nem aconselhar). O corretor é por padrões, sem outra IA julgando; o gabarito é conferido contra o motor do chat local e os JSONs no `npm test`. Sem API, pelo executor inteiro: resposta-modelo dá 100%, "Não sei." dá 0%, e chave falsa vai para `errors.jsonl`. **Falta:** rodar o piloto (Sonnet, ~US$ 1) e depois Sonnet, Opus e Haiku com 2 repetições (~US$ 7 ao todo). A margem é de ±12 pontos. Roteiro e critério de decisão em `docs/PROVA-CHAT-IA.md`. **Achados, corrigidos no mesmo dia:** "alerta" sozinho deixou de barrar (o chat agora responde as cotas da Defesa Civil), e "essa madrugada" e "como está o rio" entraram na barreira. **Chat sem IA melhorado no mesmo dia:** comparação entre cidades, média dos picos, "o site não tem" para danos antes de 1991 e para cidade sem picos, e barreira para pedido de conselho. Ele foi de 24 para **31 de 34 (91%)**; os 3 erros que sobram são perguntas sobre o presente que escapam da barreira, o papel da IA. Cuidado: as perguntas foram escritas por quem melhorou o chat. **IA local (Ollama):** a prova também roda com `--model ollama:qwen2.5:3b` no computador do Jefferson (GTX 1650, 4 GB), com o mesmo chat e o mesmo corretor. Passo a passo para Windows em `docs/PROVA-CHAT-IA.md`. **Medido em 05/10/2026 no PC do Jefferson: `qwen2.5:3b` acertou 41% ± 17 (14/34), contra 91% do chat sem IA.** Ele escolheu a ferramenta errada e misturou cheias diferentes com tom confiante. Conclusão: IA local de 3B não serve para o site. Resultado completo em `docs/RESULTADO-PROVA-OLLAMA.md`.
- [ ] **Piloto da IA como classificador de intenção — pronto, provado com a API e desligado; falta ligar (05/10/2026, decisão do Jefferson).** O chat sem IA continua em produção. A IA só classifica a pergunta que o motor não entende, ou em que só palpitaria a maior cheia da cidade citada. Ela devolve um JSON fechado (intenção, cidade, ano…, `situacao_atual`, `confianca`, `motivo_curto`, `nao_sei`), conferido no servidor contra listas fechadas. O texto sai do motor, com "Entendi: …" e os botões Correto/Não era isso. `situacao_atual: true` liga o aviso da Defesa Civil; `false` nunca desfaz a barreira de palavras. Dúvida, confiança abaixo de 0,7, demora (6 s no servidor, 8 s no aparelho) ou falha viram "não consegui interpretar", nunca o palpite. Registro anônimo por 90 dias no KV, com a pergunta mascarada, sem e-mail, IP nem User-Agent; é exceção à regra de 04/10 de não guardar texto, só dentro do piloto. **A chave sozinha não liga mais o chat que redige:** ele pede também `CHAT_IA_REDATOR=ligado`. Bateria nova de 54 perguntas que o motor não entende (25 desconhecidas, 20 do presente, 7 fora do tema, 2 sem parâmetro). **Sem API:** o classificador perfeito simulado leva as 34 antigas a 34/34; "não sei" sempre, ou a API fora do ar, mantêm 31/34 e não liberam nada do presente. **Prova com a API da versão `c3` (05/10/2026, Haiku 4.5, 2 rodadas): 34/34 nas antigas, 93% das desconhecidas, nenhuma resposta errada, nada do presente liberado, US$ 0,0034 e 2,2 s por chamada (máximo 6,0 s, no limite).** Antes, na `c1`: 34/34 nas antigas; 89% das desconhecidas certas (2 erradas, ambas "enchente de 84 em blumenau"; 4 "não consegui interpretar"); 40/40 do presente viraram o aviso; 14/14 fora do tema deram "não sei". US$ 0,0033 e 2,0 s por chamada (p95 2,7 s). **Falta:** ligar com a chave (`CLASSIFICADOR_PILOTO=ligado` e `CLASSIFICADOR_EMAILS`). Tudo em `docs/PILOTO-CLASSIFICADOR.md`. **A decidir à parte:** reforçar a barreira de palavras para todo mundo ("como está <cidade>", "tem perigo", "tá cheio").
- [x] **Registro de acessos só para o admin (06/10/2026, pedido do Jefferson).**
  - `/#/admin/acessos` mostra quem está logado (abriu uma página nos últimos 15 min) e quem entrou, com o
    primeiro e o último acesso e em quantos dias entrou.
  - Grava só e-mail e datas no KV `CHAT_IA`, com expiração de 90 dias. A API devolve 404 a quem não está em
    `ADMIN_EMAILS`.
  - Sem aviso na tela: o registro é só para controle interno (decisão do Jefferson).
  - [ ] **Criar a variável `ADMIN_EMAILS` = `haohmarusc@gmail.com` no Cloudflare Pages** (passo a passo em
    `docs/PUBLICACAO-E-ACESSO.md`, "Registro de acessos").
- [x] **Rio Hercílio (Itajaí do Norte) e os rios de Ibirama no Monitor (05/10/2026, pedido do Jefferson para ajudar a Defesa Civil de Ibirama).**
  - No OSM o rio tem dois nomes ("Itajaí do Norte" a montante, "Hercílio" a jusante), e nenhuma consulta pedia os
    dois.
  - `scripts/baixar_tracado_hercilio.py` baixa o traçado e só grava se ele chega ao Açu e passa pelo pino de Ibirama.
    Rodou no Actions; o resultado tem 56 km, de José Boiteux ao Açu.
  - O traçado é recortado na borda norte do mapa para não mudar o enquadramento do Monitor. Nenhum arquivo do
    Monitor foi tocado.
  - **Os outros rios de Ibirama:** Rio Rafael, os dois braços dele e o Ribeirão Taquaras, todos os cursos com nome
    que o OSM tem no município. Eles vieram de `scripts/baixar_rios_municipio.py`.
  - O Monitor passou a desenhar todo traçado de `data/rios/`. Arquivo do Monitor alterado com o rótulo
    `monitor-autorizado`, por decisão do Jefferson.
  - [x] **O pino de Ibirama caía no Açu, 2,6 km ao sul (visto pelo Jefferson no satélite, 06/10/2026).** Corrigido
    junto com as outras cidades na auditoria das réguas (item abaixo).
  - Detalhes em `docs/TRACADO-HERCILIO.md`.
- [x] **Chat no topo de todas as páginas, com comandos para o mapa (06/10/2026, pedido do Jefferson):**
  `docs/CHAT-GLOBAL-COMANDOS.md`.
  - **Onde fica:**
    - uma barra abaixo da faixa do 199 em toda página;
    - no Monitor de cada cidade, dentro do bloco do topo, sem mudar o mapa;
    - a conversa segue entre páginas, sem gravar nada no aparelho.
  - **Comandos tipados:**
    - "mostrar X";
    - "zoom na régua DC-05" e "aproximar a régua" (em Itajaí, pergunta qual);
    - zoom, bacia, fundo e camadas;
    - "voltar ao mapa de antes", "ir para a leitura mais recente";
    - "o que estou vendo?", "por que essa régua está cinza?", "essa coordenada foi confirmada?".

    O chat diz o resultado real; pergunta não mexe no mapa.
  - [x] **Segunda entrega (06/10/2026):**
    - leituras atrasadas, pela regra de idade do site e sem o número da leitura atrasada;
    - "mostrar só as réguas sem leitura": filtro no Monitor, escrito na tela, com "limpar filtro";
    - gráfico "Últimas horas" da cidade; "o que mudou na última hora", numa régua só, com lacunas;
    - origem do traçado, com a data da base do OSM, que o conversor passou a gravar em `data/rios/`;
    - montante e afluentes pela árvore do cadastro;
    - confluência marcada no mapa só onde o cadastro tem o ponto (Benedito, Trombudo → Oeste, nascente do Açu);
    - réguas de Itajaí lado a lado, sem subtrair;
    - copiar resumo (D4) e copiar link: o chat prepara, a pessoa copia e envia.

    Arquivos do Monitor alterados com o rótulo `monitor-autorizado`. Ver o doc, "Segunda entrega".
  - [x] **Terceira entrega (06/10/2026): a rua no mapa.**
    - Itajaí: o traçado real da via, em magenta, sobre as manchas, com a interseção de cada cenário. A busca
      da página usa o mesmo destaque.
    - Gaspar e Brusque: os pontos de cota da rua no Monitor, com o aviso de localização aproximada.
    - Blumenau e Rio do Sul: só a cota, sem ponto no mapa (a fonte não publica a coordenada).
  - [x] **Quarta entrega (06/10/2026): o aparelho.**
    - "Usar minha localização": a régua mais perto em linha reta, com permissão pedida na hora; nada é
      guardado nem enviado.
    - "Relatar problema": texto pronto para copiar, porque o site não tem canal de relato.
    - Minha cidade, seguir e deixar de seguir, letra e tela cheia.
  - [x] **Quinta entrega (06/10/2026): o tempo e a bacia.**
    - Reprodução pelo chat: "reproduzir as últimas 24 h", "pausar", "como estava às 14h", "voltar 3 horas".
      Arquivo do Monitor alterado com o rótulo `monitor-autorizado`.
    - "Onde está chovendo mais?": só pluviômetro com leitura que não é velha, em 1 h e 24 h.
    - "Como estão as barragens?": comportas e percentual de uso como a fonte publica, nunca o nível em metros.
    - "Como está a maré?": a tábua da Marinha, como previsão astronômica; maré alta não é cheia.
    - "De onde vem essa leitura?": estação, hora da medição e fontes do cadastro.
  - [x] **Sexta entrega (06/10/2026): o rio agora, de cima a baixo.**
    - "Quanto falta para a cota?" e "está subindo?": a frase e a seta do cartão "Agora", com as mesmas recusas
      (Gaspar, Ascurra, Itajaí, leitura que não é de agora).
    - "Máximo das últimas 24 h": a série de uma régua, com a hora.
    - "Quais cidades estão em alerta?": a faixa de cada cidade na régua dela; a da Defesa Civil de SC à parte.
    - "O que vem de cima?": as cidades acima pela árvore, com a leitura e o tempo de descida em intervalo.
    - "Mostrar só as cidades em alerta": filtro no Monitor (arquivo do Monitor alterado com `monitor-autorizado`).
  - [x] **Sétima entrega (06/10/2026): a foz e o que o mapa quer dizer.**
    - "O pico de Blumenau já passou?": o "Hoje" do painel de chegada × maré de Itajaí, pela mesma função da
      tela (extraída para `logica/hojeEmItajai.ts`).
    - "Se o pico de Blumenau for às 22h": a simulação do formulário, com a tábua da Marinha.
    - "O que significa a cor laranja?": a legenda, pelos textos de `faixas.json` e do Monitor.
    - "Pausar as animações" e "abrir a legenda": os botões do Monitor (`monitor-autorizado`).
    - Fora de propósito: as chegadas "se o pico fosse agora" a jusante e a estimativa por regressão, que não
      aparecem em nenhuma tela.
  - [x] **Oitava entrega (06/10/2026): o site e os seus dados.**
    - "Atualizar as leituras": antecipa a busca do tempo real em todas as telas abertas (um pedido por 30 s) e
      diz se a coleta é nova.
    - "Isso é oficial?", "telefone de emergência" (199 e 193), "como instalar o aplicativo?".
    - "O que o site guarda de mim?", "apagar minhas preferências" (com confirmação), "não contar minhas
      perguntas", "limpar a conversa".
  - [x] **Nona entrega (06/10/2026): nome de cidade com erro de digitação.** "Mostrar Blumenal" e "como está
    blumenal?" respondem "Você quis dizer Blumenau?", com a frase corrigida como sugestão; nada é feito sem o toque.
    Só um nome parecido, na posição de cidade, e nunca palavra comum ("tombo", "gastar").
  - [x] **Décima entrega (06/10/2026): a conversa que continua.** "E Gaspar?", "e em 2011?" e "de novo" refazem o
    último pedido com uma troca só, sempre com "Entendi como: …"; sem pedido anterior, ou com duas cidades nele, o
    chat pergunta em vez de adivinhar.
  - [x] **Décima primeira entrega (06/10/2026): as palavras do rio e a resposta em voz alta.** "O que é cota?",
    "o que significa jusante?", "qual a diferença entre enchente e alagamento?" (18 verbetes, com as regras do site),
    e "ler em voz alta" pela voz do próprio navegador.
  - [x] **Décima segunda entrega (06/10/2026): o Monitor, peça por peça.** "Ver o Itajaí-Mirim no mapa", "zoom nas
    barragens", "fechar o painel" e "abrir o menu de cidades" (arquivo do Monitor alterado com `monitor-autorizado`).
  - [x] **Décima terceira entrega (07/10/2026): várias cidades de uma vez.** "Como estão Blumenau, Gaspar e Itajaí?",
    "como estão as minhas cidades?" (as seguidas neste aparelho) e "copiar o resumo das minhas cidades": cada cidade na
    régua dela, numa resposta só, com um rodapé só no texto para copiar.
  - [x] **Ajuste (07/10/2026): "a água chega na hora da maré alta?"** ia para "Não entendi"; agora vai, sozinha ou junto
    com "quanto tempo chega a água de Blumenau até Itajaí?", para o quadro de chegada × maré, que diz também as
    12–17 h quando não há pico descendo.
  - [x] **Décima quarta entrega (07/10/2026): a linha do tempo da cheia de agora.** "Quando Blumenau passou da cota de
    alerta?", "há quanto tempo está em alerta?", "quando o rio começou a subir?" e "quanto subiu nas últimas 6 horas?",
    pela série publicada de uma régua, com a hora da medição e o passo da série.
  - [x] **Décima quinta entrega (07/10/2026): as cheias que o site já captou.** "Quais cheias o site captou?", "qual
    foi a última cheia em Blumenau?", "como foi a cheia de setembro?", "quantas vezes passou da cota de alerta desde
    que o site acompanha?", a partir de `data/eventos-captados.json` (resumo da série do coletor, gerado por
    `scripts/eventos_captados.py` da cópia em `arquivo-series`; nunca entra em `enchentes.json`).
  - [x] **Décima sexta entrega (07/10/2026): as ruas pela cota, cidade inteira.** "Quais ruas alagam com 8 m em
    Blumenau?", "quais ruas o rio já alcançou?" (só com leitura fresca, em régua), "quais são as próximas ruas?" e
    "se subir mais 50 cm?", "quais ruas alagam primeiro em Gaspar?", com as contas da aba Minha rua (`logica/cotasRuas`).
  - [x] **Décima sétima entrega (07/10/2026): linha de base, bateria de avaliação e catálogo de capacidades** — o PR 1
    do handoff de qualidade (`docs/HANDOFF-QUALIDADE-CHAT-2026-10-07.md`). Catálogo único dos 67 passos
    (`comandos/capacidades.ts` → `docs/CHAT-CAPACIDADES.md`), extratores compartilhados (`entidades.ts`), bateria de
    **478 casos** em sete grupos com cenários congelados do executor (`comandos/avaliacao/`), `npm run avaliar` e a
    trava (zero ações indevidas, dev 100 %, nenhum grupo abaixo da linha). **Linha de base: 416/478 (87 %); reservado
    81 %; 0 ações indevidas; 25 palpites do motor.** Diagnóstico e limitações em `docs/AVALIACAO-CHAT.md` e na seção
    da entrega em `docs/CHAT-GLOBAL-COMANDOS.md`. Nenhuma função nova; nenhum comando mudou.
  - [x] **Décima oitava entrega (07/10/2026): os achados da linha de base, sem IA.** Barreira do presente pega "é
    seguro…", "vai chegar…", "posso dormir…"; o motor só palpita "maiores cheias" quando a pergunta fala do rio; duas
    leituras num pedido respondem as duas; camada inexistente no meio da cadeia diz o que foi feito; panorama sem
    leitura válida diz que a coleta falhou; nome de cidade solto, pedido de alterar dado, endereço digitado e
    repetição perguntam/recusam; abreviações ("p/", "qdo", "qto", "hj"), erro no verbo ("você quis dizer…?"), "aqui" e
    "histórico"/"minha rua"/"fontes" na página da cidade. **Bateria: 416/478 → 525/525 (47 frases novas: 39/47 antes
    do ajuste); 0 ações indevidas; 0 palpites.** Seção da entrega em `docs/CHAT-GLOBAL-COMANDOS.md`.
  - [x] **Décima nona entrega (07/10/2026): o contexto da conversa** (handoff, "Contexto de conversa", sem IA). Tela e
    conversa separados (`Contexto.cidadeDaConversa`); fora de cidade, a última cidade da conversa responde e a resposta
    diz "Pela conversa, entendi que é de X"; dita > tela > conversa; continuação que mudaria a tela ("mostrar
    Blumenau" → "e Gaspar?") pede confirmação em vez de navegar; "e ontem?"/"e com 9 m?"/"e de atenção?" refazem com
    uma troca; `linha_do_tempo` ganhou `dia`; "e a tendência?" continua o assunto. 29 conversas completas na bateria.
  - [ ] **PR 2 do handoff (classificação estruturada em modo sombra):** depende de o Jefferson definir as metas por
    grupo. Com a 18ª, a bateria de hoje está em 100 %: a próxima família de frases reservadas (de moradores, se a
    telemetria um dia guardar texto com consentimento; senão, escritas por outra pessoa) é o que vai mostrar o que o
    leitor por regras ainda não cobre.
- [x] **Cinco réguas sem o rio delas no Monitor — resolvido (06/10/2026, inspeção do Jefferson):**
  `docs/TRACADOS-AFLUENTES-2026-10-06.md`.
  - **Causa, nos cinco casos:** o arquivo do rio não existia em `data/rios/`. O Monitor já desenhava todo traçado
    em cinza, sem depender de leitura, cota ou faixa.
  - **Rios desenhados:** Benedito (Timbó), Rio dos Cedros, Itajaí do Sul inteiro (Ituporanga), Trombudo e o curso
    de Guabiruba.
    - O curso de Guabiruba é o **Rio Guabiruba Norte**, a 10 m da DCSC-00029, seguido do Rio Guabiruba até o Mirim.
      O "Rio Guabiruba" sozinho passava a 1,72 km da estação e foi recusado.
  - **Como entraram:** baixados do OSM no Actions e conferidos antes de gravar:
    - passam pela régua;
    - chegam, por continuidade, a um rio desenhado.
  - Saíram as exceções `LONGE_ACEITO` de Ituporanga e Guabiruba.
  - [x] **Confluência do Benedito gravada (decisão do Jefferson):** 4,6 km **abaixo** da régua de Indaial, em
    −26,89134, −49,23557 (nó comum do OSM). Isso corrige a leitura de 05/09 ("a montante de Indaial"). O
    `--gravar` não funcionava (regex de uma linha) e foi corrigido.
  - [x] **Trombudo → Itajaí do Oeste registrado com fonte, sem posição na árvore** (`rio_chega_a`, travado por
    `valida_rio_chega_a`). O menu "Outros pontos" diz a ligação.
  - [ ] **Coordenada de Timbó: marcada "não confirmada" (decisão de 06/10/2026), pino mantido.** O pino fica a
    0,28 km do Rio dos Cedros e a 0,64 km do Benedito, mas a régua é "Rio Benedito, Rua Equador". A proximidade não
    move o pino nem vincula estação.
    - **Fecha com uma destas:** cadastro municipal da estação, documento da Defesa Civil, coordenada do órgão
      responsável ou foto georreferenciada verificável.
    - **Quando houver:** `coordenadas_fonte` substitui o status.
  - [ ] **Vão de 1,8 km no Rio Guabiruba Norte no OSM**, rio acima da estação. **Decisão:** não completar no projeto.
    - **Antes:** corrigir no OSM, com imagem ou conhecimento local verificável.
    - **Depois:** rodar de novo `baixar-tracados-afluentes.yml` e o conversor.
  - [x] **Margem de ~1,5 km no recorte dos afluentes aprovada** (resolve o Rio dos Cedros cortado a 137 m da régua).
- [x] **Cidades sem cor no Monitor (06/10/2026, auditoria do Jefferson das 19 cidades)**: `docs/CIDADES-SEM-COR-2026-10-06.md`.
  - **Motivo específico no painel** em vez de "sem leitura": Lontras (valor impossível rejeitado), Indaial
    (estadual sem nível desde 02/10), Gaspar (última leitura e hora) e Apiúna (cota altimétrica).
  - **Textos conforme a origem da cor:** nada de "fica cinza" sob cor estadual, nem "zero diferente" sem
    documento. Itajaí sem faixa única. A caixa de camadas diz de qual cidade são as camadas.
  - [x] **Coletor atualizado na VPS em 06/10/2026.** A primeira publicação com o balde `altimetricas` saiu às
    08:45 (Brasília): Apiúna, DCSC-00178, 80,81 m.
  - [ ] **Pendências externas:** faixas de Lontras, Apiúna e Guabiruba; referência da DCSC-00178 (C30); leitura
    da régua da Celesc (Indaial); vínculo DCSC-00030 × cotas (Ilhota); volta da estação 21 (Gaspar).
- [x] **Auditoria das réguas do Monitor (06/10/2026, pedido do Jefferson, com a inspeção das 19 cidades no satélite).**
  `docs/AUDITORIA-REGUAS-2026-10-06.md`.
  - **A causa das 8 cidades sem pino na tela:** o pino era encaixado no traçado do rio da tela, e a câmera centrava
    na coordenada do cadastro. Fora do tronco, os dois ficavam até 28 km longe (Ituporanga). Timbó e Rio dos
    Cedros, ao norte da borda do traçado, abriam no mesmo lugar, porque a câmera era presa aos limites dele.
  - **Corrigido (rótulo `monitor-autorizado`):**
    - o pino fica na coordenada da régua;
    - Blumenau, cuja coordenada é de pluviômetro, fica no rio e com "posição aproximada";
    - a câmera centra no pino;
    - no celular, o pino sobe para acima do painel;
    - tocar de novo na cidade recentraliza;
    - o enquadramento da bacia cabe todas as réguas;
    - o painel diz de onde vem a posição.
  - **Inventário:** `docs/INVENTARIO-REGUAS.md` (`scripts/inventario_reguas.py`). As 12 cidades com código DCSC
    batem com a ficha da mesma estação, a até 10 m. Nenhuma coordenada do cadastro mudou.
  - [x] **Decisões do Jefferson (06/10/2026):**
    - **Blumenau:** a régua da Ponte Adolfo Konder (Beira-Rio), confirmada pela Prefeitura, está na
      −26,9186, −49,0656. O "aproximado" saiu, o painel e o bot citam a fonte, e o bot dá a distância até a régua.
    - **Timbó, Rio dos Cedros, Trombudo Central e Lontras:** `equivalencia_estadual` com status "não
      confirmada", travada no validador. O painel do Monitor diz isso, com a estação e a distância
      (`textoEquivalencia`, conferência de 06/10/2026).
    - **Itajaí:** seletor de régua no Monitor. "Todas as 11 réguas" é o padrão; escolher uma centraliza o mapa
      nela e abre os dados dela.
  - [ ] **Fonte do ponto ainda não declarada:** Lontras, Apiúna, Timbó, Rio dos Cedros, Trombudo Central e
    Itajaí (cidades sem código). O cadastro não diz de onde veio a coordenada delas.
- [x] **Guardar as cheias para a conta "N horas antes" (05/10/2026, pedido do Jefferson)** — `docs/GUARDAR-CHEIAS.md`.
  - `scripts/nivel_antes.py` responde "quando a régua X chegou à crista, passou de um nível ou passou da cota de uma
    rua, como estavam as réguas de cima N horas antes".
    - Só réguas a montante no mesmo rio; cada número na sua régua, com a hora; ANA só com ANA (fuso não conferido).
    - Relatório de todas as cristas possíveis em `docs/NIVEL-ANTES.md`.
    - Em Blumenau, `--rua` dá a hora em que a régua passou da cota oficial da rua.
  - `scripts/copiar_series.sh` copia toda semana a série da VPS e o registro de eventos para o branch
    `arquivo-series`, acumulando, sem `--force`.
  - [x] **Cópia ligada no cron da VPS em 05/10/2026** (domingo, 04:17 UTC).
    - A primeira cópia é o commit `54cf3b1` do `arquivo-series`: 9.124 arquivos, de 30/08 a 05/10/2026.
  - [x] **Relatório com a série completa da VPS:** `docs/NIVEL-ANTES-VPS.md`, com Brusque, Botuverá, Vidal Ramos,
    Gaspar e Taió nas quatro cheias de set–out/2026.
    - "Brusque" e "Rio do Sul MKS", da página antiga de Itajaí, foram conferidas contra outra fonte da mesma
      régua: sem atraso.
    - No caminho, foi corrigido um defeito: régua de afluente lateral (Ibirama, Timbó, Rio dos Cedros) listava o
      tronco inteiro como "a montante". Há teste que trava a correção.
  - [x] Hora observada de rua alagada: **registro na mão** (decisão do Jefferson, 05/10/2026).
    - Planilha `docs/modelos/ruas-alagadas.csv`, importada por `scripts/ruas_alagadas.py` para `data/ruas-alagadas.json`.
    - Regras: hora de Brasília; hora do fato × hora da publicação; fonte em toda linha; teto de confiança pelo tipo
      de fonte; sem telefone nem e-mail; só acrescenta.
    - `validar_dados.py` aplica as mesmas regras, e `nivel_antes.py --registradas` faz a conta.
    - Passo a passo em `docs/REGISTRO-RUAS-ALAGADAS.md`.
    - [ ] **Usar na próxima cheia.** O arquivo começa vazio: nenhuma rua foi registrada ainda.
  - [ ] Ligar Gaspar, Brusque e Rio do Sul em `REGUA_DAS_COTAS`, depois de conferir qual estação do coletor é a
    régua das cotas de rua.
- [x] **Chat responde se uma rua de Itajaí ficou nas manchas das cheias (05/10/2026, pedido do Jefferson).** Itajaí não tem cota de rua; agora o chat cruza a base de vias da Prefeitura (GeoItajaí) com as manchas das nove cheias (1983–2015). Ele diz que % do traçado da rua ficou dentro da mancha de cada cheia e, onde há mapa de lâmina, quantos metros em cada faixa de água. A resposta traz os cuidados (mapa da área atingida, não medição por casa) e o atalho para o mapa das manchas. Exemplo: a R. José Domingos Machado ficou inteira dentro das manchas de 1983, 1984, 2008 e set/2011 (2011: ~760 m com 0,51–1 m de água). Tabela derivada `data/manchas/itajai/ruas-por-mancha.json`, feita por `scripts/ruas_por_mancha_itajai.py`, com teste. Detalhes em `docs/CHAT-LOCAL.md`.
- [x] **Chat responde "como está Blumenau?" com o nível e a chuva de agora (05/10/2026, decisão do Jefferson, opção A).** A pergunta sobre a situação de uma cidade recebe a última leitura, com as regras do cartão "Agora": hora da medição, faixa da Defesa Civil da cidade, nada de leitura velha como atual e, em Itajaí, a página das várias réguas. Vêm junto a chuva de 1 h, 12 h e 24 h (a fonte não publica 6 h), o 199 e o atalho "Ver Blumenau agora →". Previsão e conselho continuam só com o aviso. A barreira do presente ganhou padrões de situação ("como está…", "tem perigo…", "está alto…"), para todo mundo e sem IA; o chat sem IA foi de 31 para 32 das 34 da prova. Detalhes em `docs/CHAT-LOCAL.md`, "Situação de agora".
- [ ] **Chat com IA (`/api/chat-ia`) — código pronto e DESLIGADO; falta o Jefferson pôr a chave (04/10/2026).** Pedido: *"Pode criar api para o chat responder muitas perguntas?"* O chat local responde primeiro, sempre. Com a IA ligada, cada resposta ganha o botão **"Perguntar à IA"**: um clique, uma pergunta enviada à Anthropic, com aviso à vista (não escrever nome, endereço ou telefone). A IA (Claude, `claude-opus-5-5`; trocável por `CHAT_IA_MODELO`) não recebe os JSONs. Ela consulta quatro ferramentas sobre os dados do site, e a principal é o próprio motor do chat local, que já aplica as regras de régua, escala, Brusque antes de 2019 e as onze réguas de Itajaí. Pergunta sobre o presente nunca vai à IA (barreira `pedeAgora`, no aparelho e no servidor). O site não grava pergunta nem resposta. Tetos: 6 rodadas por pergunta; com o KV `CHAT_IA`, 50 perguntas por dia; e o limite mensal da chave no Console da Anthropic, que é o que garante o bolso. Estimativa medida: ~US$ 0,05 na pergunta comum e ~US$ 0,12–0,15 na pesada (Opus 5.5); cerca de metade no Sonnet 5.5. **Custo à vista:** uma linha de log por pergunta, com o **e-mail de acesso** (decisão do Jefferson; a tela avisa; o e-mail não vai à Anthropic) e números (tokens e `custo_usd`). Com o KV, a soma do dia fica em `uso|AAAA-MM-DD`, com o total por e-mail (90 dias). **Modelo recomendado:** `claude-sonnet-5-5`, pela metade do preço do Opus; o Haiku é o mais barato, mas tem mais risco de quebrar as regras de régua (tabela em `docs/CHAT-IA.md`). Onde ver: `docs/CHAT-IA.md`, "Acompanhar o custo". Conferido: a função compila no `wrangler`, roda no `workerd` local, recusa a pergunta de agora sem chamar a IA e trata chave inválida. **Nenhuma chamada real ainda**: a primeira pergunta depois de ligar é o teste. **Para ligar:** `docs/PUBLICACAO-E-ACESSO.md`, "Chat com IA" (segredo `ANTHROPIC_API_KEY`, limite mensal no Console, KV opcional). O que vai à Anthropic e o custo estão em `docs/CHAT-IA.md`.
- [x] **O chat do histórico ganhou botão na tela inicial (04/10/2026).** Antes só existia no fim da aba Histórico de cada cidade. O cartão "Pergunte sobre as cheias" abre `/perguntas`, uma página só do chat, que funciona sem cidade escolhida e com Itajaí. A fumaça confere o cartão e a página.
- [x] **Auditorias de código, dados e cálculos (03/10/2026).**
  - Busca "minha rua", cenário anterior e "se o pico fosse agora" usam a idade da cidade: Blumenau vence em 120 min.
  - O controle de nível contém o nível mostrado. O texto conta "pontos de rua", porque uma rua pode ter vários.
  - Pico de Blumenau no começo da janela de 36 h aparece como "não confirmado".
  - Reprodução das últimas horas: código DCSC de Ascurra e nome da faixa da Defesa Civil da cidade.
  - Três picos de Rio dos Cedros voltaram ao Itajaí-Açu; registro fora do cadastro agora é erro no validador.
  - Brusque→Itajaí (6 h) declarado como estimativa sem fonte. Observação de Brusque reescrita: par provado, referência das cotas de rua em aberto.
  - A aba Fontes separa a estação ANA da cidade das estações citadas pelos picos (Ituporanga, Apiúna, Ibirama, Ilhota, Timbó).
  - Descartes conferidos: os 27 pontos de rua de Brusque com `referencia: null` ficam fora da conta de propósito.
  - [ ] Não certificados: instalação e uso offline num celular real; estado do coletor no servidor.

- [x] **As cidades no cartão "Agora" (03/10/2026, `docs/CIDADES-CARTAO-AGORA-2026-10-03.md`).**
  - **Brusque** volta a ter faixa e régua: a leitura vem da DCSC-00019, que é a mesma régua (1.287 pares, no
    máximo 3 cm; `docs/BRUSQUE-DCSC-00019.md`). Em produção: conferido na coleta de 08/10/2026, 03h16 UTC.
  - **As cidades sem régua municipal ao vivo** mostram a faixa que a Defesa Civil de SC publica para a estação
    delas, com o chip "… · Defesa Civil SC" tracejado. Nunca vira aviso nem frase.
  - [ ] **Gaspar:** a estação 21 da Defesa Civil de Gaspar publica o Açu de forma irregular. **Corrigido em 08/10/2026:** o
    "não publica desde 02/10 às 06h04" era um vazio de 37 h, e as leituras voltaram em 03/10 às 19h27. A última captada é de 07/10 às 17h53 (3,04 m).
    De 10/09 a 07/10, o intervalo entre leituras novas teve mediana de 5,9 h e máximo de 74 h. A pergunta da cadência
    está no C35, como rascunho no Gmail, não enviado.
  - [ ] **Vidal Ramos:** a estação saiu do painel da Asthon. A última leitura é de 11/09.
  - [ ] **Indaial:** o documento municipal parou em 12/09 às 22h. As três são falhas na fonte, não no coletor.
    Conferido de novo em 08/10/2026 (coleta de 03h16 UTC): as três continuam fora do `ultimo.json`. Vidal Ramos segue
    só com a estadual (DCSC-00024).


- [x] **Autorizar e-mail no site com um comando (25/09/2026).** `python3 scripts/autorizar_email.py fulano@gmail.com` (e `--revogar`, `--listar`, `--renomear Autorizados`) mexe na política do Cloudflare Access pela API, muda só a lista de e-mails e relê para conferir; recusa tirar o último e-mail. Precisa de `CLOUDFLARE_API_TOKEN` (só *Access: Apps and Policies — Edit*) e `CLOUDFLARE_ACCOUNT_ID` no `.env`. 17 testes contra uma Cloudflare de mentira. **Conferido na conta real em 26/09/2026**: `--listar` bateu com o painel e `--renomear` trocou a política de "Só eu" para **"Autorizados"**. Ver `docs/PUBLICACAO-E-ACESSO.md`.

- [x] **Fonte da chuva equivalente:** a ficha das barragens identifica armazenamento e área do **JICA 2011, volume II**, distinguindo a equivalência das capacidades e áreas alternativas exibidas ao lado.

- **Chegada Blumenau → Itajaí e maré (19/09/2026):** a pesquisa recuperou o resumo
  original da UNIVALI com atraso relatado de **19 h no evento de 2011**. A série
  original e os pares de picos ainda faltam; não existe média histórica calibrada.
  A tela `/itajai` oferece um **cenário experimental** com faixa de estudo JICA
  ou intervalo hipotético e extremos da tábua, sem previsão de altura. Evidências,
  limites e próximos dados necessários em [docs/PESQUISA-CHEGADA-MARE-2026-09-19.md](docs/PESQUISA-CHEGADA-MARE-2026-09-19.md).
  Auditoria somente leitura: `python scripts/calibrar_chegada_itajai.py`.
  **03/10/2026:**
  - O painel "Hoje" do `/itajai` cruza a maré com o pico de Blumenau **do dia**, lido da série.
  - A série do coletor (ago–out/2026) foi cruzada com a maré e a chuva em
    [docs/ANALISE-CHEGADA-ITAJAI-2026.md](docs/ANALISE-CHEGADA-ITAJAI-2026.md)
    (`scripts/analisar_chegada_itajai.py`).
    - **Cada régua de Itajaí tem o seu atraso e o seu fator de maré.** A DC-01 sente 90% da maré; a DC-11
      sente 70%, 1 h depois; a DC-02 e a DC-10 quase nada.
    - Nos eventos moderados com série completa, as cristas locais sem maré na DC-11 e em Ilhota vieram **~2 a 6 h**
      depois do meio do platô de Blumenau. Em 12/09 e 01/09, a DC-11 tem lacuna e o horário fica indeterminado.
      A referência da JICA é 12–17 h entre picos, então **não é a água de Blumenau chegando**: é o baixo vale
      subindo junto, com a mesma chuva. A faixa da JICA não muda por isso.
    - Recorte da série versionado em `data/brutos/serie-2026-itajai/`: as tabelas são reproduzíveis sem a VPS.
    - Auditoria do #449 (03/10/2026): textos corrigidos.
      - "~70 km" agora marcado sem fonte; a auditoria mediu ~81–83 km no OSM, só para conferência.
      - Saiu a velocidade sem fonte e a "cheia grande".
      - O "ombro" passou de "0,3 a 1 m" para ~1,6–2,4 m.
      - A nota da DC-02 em `historico-chegada-itajai.json` foi corrigida.
      - Os pares de 2011 e 2023 entraram como candidatos não conferidos.
  - A publicação "Blumenau" da página de Itajaí carimbava **3 h atrasada**. Saiu do ar em 19/09. Se voltar, o
    coletor precisa corrigir o fuso.
  - **Zero das réguas × terreno (estimativa, não oficial):** a leitura de cada régua com a água no nível médio
    do mar sai da regressão na maré (`scripts/estimar_zero_reguas_itajai.py`).
    - A emergência da DC-01 fica só ~0,5 m acima do mar, e a da DC-09 ~0,6 m; as duas abaixo do terreno em volta.
    - A da DC-06 (Itamirim) fica ~2,0 m acima do mar, já no nível do chão em volta.
    - Falta a altitude oficial do zero, o datum dos pontos cotados e a ligação NR → IBGE (seção 6 do doc).
  - **A cidade Itajaí mostra as onze réguas (03/10/2026).** O cartão "Agora" e a tela `/itajai` mostram cada
    régua do Açu, do Mirim (com os dois braços) e dos ribeirões como um cartão "Agora" em miniatura: faixa nas
    cotas dela, número, idade e régua colorida. Antes, a cidade escolhida pelo Açu mostrava só as cotas das três
    réguas do Açu. O início mostra também "Mirim acima: Brusque".
  - [x] **Selo "maré" corrigido em quatro réguas (03/10/2026, decisão do Jefferson).**
    - Medição: DC-02, DC-05, DC-07 e DC-08 quase não sentem a maré.
    - Cadastro: as quatro ganharam `sente_mare: false` e um `motivo_sem_alerta` com o motivo real. DC-02 e DC-07 têm
      cota ainda não conferida contra a série; DC-05 e DC-08 ficaram 46,8 h e 25,5 h acima da atenção sem cheia, o
      que indica cota baixa demais a conferir com a COMPDEC. O texto antigo fica em
      `motivo_sem_alerta_ate_2026_10_03`.
    - O aviso automático continua desligado nas quatro.
    - Tela e bot: as quatro aparecem como "sem aviso — cota em conferência" (no bot, marca †), não como "maré".
  - [ ] Decidir se o painel mostra "quanto do nível é maré" nas réguas com correlação ≥ 0,8.

**Complemento da quinta auditoria, 19/09/2026** (`docs/AUDITORIA-2026-09-19-quatro-pendencias-complemento.md`): nova rodada pelo Chrome. Duas coisas mudam de fato.

- [x] **🔴 Rio do Sul: a fonte dos picos é o Histórico de Cheias da DEFESA CIVIL MUNICIPAL — e o "Portal GCD" não é. FEITO na noite de 19/09/2026, por decisão do Jefferson depois de conferir a tabela linha a linha.** São **nove, não seis**, e os **níveis batem 9 de 9**; **três datas não batiam** (1911, out/2023, nov/2023 — ver abaixo). Aplicado: **(a)** o `fonte` dos nove passou a ser *Defesa Civil de Rio do Sul — Histórico de Cheias (defesacivil.riodosul.sc.gov.br), tabela 'Exportação de Dados'*, e o rótulo antigo ficou gravado em `fonte_rotulo_anterior` (campo novo, documentado em `_meta.campos`) — apagar seria esconder que o arquivo carregou um rótulo errado por vinte dias; **(b)** entraram **quatro** registros — `1983-05` 7,35 · `1983-07` **13,58** · `1983-09` 7,60 · `2013-09` 10,39 —, `media`, `referencia: null`, mês sem dia; **julho de 1983 é agora o maior pico de Rio do Sul**, acima dos 13,04 de nov/2023, como em Blumenau (15,34 m em 09/07/1983); **(c)** 1911 corrigido de maio para **outubro** (ver o item de 1911 nas pendências antigas); **(d)** out/2023 corrigido de 07 para **13/10**, e nov/2023 **ficou em 18/11** com a data da tabela (17/11) guardada em `data_na_fonte` — o porquê está no item de Concluído. Os **treze** ficaram com `referencia: null` **explícito** (os nove tinham o campo AUSENTE, que a tela lê como "régua local" e ninguém provou; a tabela não nomeia régua nenhuma, e o painel da Ponte Dom Tito Buss NÃO herda esses picos). Contagens: **219** registros, **79** sem referência, **151** calados no bloco de cheias do bot — teste atualizado. O validador ganhou um aviso honesto — `rio-do-sul 1983-09` não tem par em **Indaial**, cuja lista só traz as duas cheias grandes de 1983 (20/05 e 03/07); em Blumenau o par existe (24/09/1983). Ficou de fora, de propósito: o segundo pico de ago/1957 (9,65 m, mesmo mês) — a regra é um registro por (evento, cidade). ⚠️ Continua valendo: **não atribuir** esses picos à Ponte Dom Tito Buss.
- [ ] **🟠 Brusque: a primeira evidência que DISCRIMINA DCSC × ANA, e ela aponta para a escolha do cadastro (19/09/2026).** Boletim da Defesa Civil de Brusque de **30/10/2023 às 06h**: Rio Itajaí-Mirim, **3,18 m, situação de atenção** (tendência de baixa, leitura anterior 3,90). É o que eu tinha pedido: um nível **entre 3,00 e 4,00**. Pela ANA (atenção 4,00) seria "normal"; pela DCSC (atenção 3,00) é "atenção" — e a Defesa Civil chamou de **atenção**. Compatível com a escala do cadastro. O que **não** prova, e o auditor está certo em dizer: que o limite seja exatamente 3,00, de que régua física é a leitura, e que a regra de 2023 seja a de 2026. Uma imagem de 16/10/2022 registra 3,00 m como "normalidade" — só bate com a borda da escala DCSC se a leitura era 2,99x arredondada, ou a escala de 2022 era outra; **não combinar anos como se fosse uma escala estável**. Tudo em `cotas_divergencia.evidencia_reunida`; `_estado` passa a dizer que a escolha tem evidência a favor. Segue aberto até documento que ligue ponto/código a limite.
- [x] **Taió: o mapa que o portal vincula marca um PLUVIÔMETRO, não a régua (19/09/2026).** O cartão do portal chama-se *"Nível no Centro Rio Itajaí"* e o mapa público ligado a ele tem como ponto *"Pluviômetro 11 DCSC Praça João Machado"* — instrumento de **chuva** da rede estadual. O centro desse mapa **não pode** virar coordenada da régua: é a armadilha de Blumenau de novo (a `coordenadas` de lá era a da DCSC-00026, estação de chuva, e o pino media distância até ela). Acrescentado à `regua_nota`.
- [x] **Itajaí e Timbó: a nova busca não trouxe nada (19/09/2026).** Itajaí, filtro 2011 por "Itamirim": só os dois boletins de 10/09 já registrados. Timbó: "régua" sem resultado no portal; "nível do rio" devolve conteúdo amplo sem identificar a estação. As pendências anteriores continuam como estão.

- [x] **🟠 "Portal GCD" não tem URL em lugar nenhum — RESOLVIDO em 19/09/2026: a página da Defesa Civil de Rio do Sul É a origem, com o nome trocado.** O Jefferson conferiu os nove na tabela do Histórico de Cheias: **9 de 9 níveis iguais** (1911 12,20 · 1954 10,70 · 1957 10,65 · 1984 12,80 · 2011 12,96 · 2015 10,71 · 2017 10,89 · out/2023 11,86 · nov/2023 13,04). Não era a Wikipédia a única pista: era a tabela mesmo. O `fonte` dos nove é agora a URL, e o rótulo "Portal GCD" fica em `fonte_rotulo_anterior`. **O que a conferência revelou de quebra:** a transcrição de 30/08 errou **três datas** (maio por outubro em 1911; dia 07 por 13 em out/2023; e 18/11 onde a tabela diz 17/11) — foi transcrição à mão, e é por isso que a tabela inteira deve entrar por script (item abaixo).

- [x] **🟠 Importar a tabela INTEIRA do Histórico de Cheias de Rio do Sul por script — precisa da captura bruta primeiro (19/09/2026).** **Atualização 21/09/2026: FECHADO — a captura chegou, o script existe e os 52 entraram por decisão do Jefferson (opção a); 12 cristas ficam na conversão bruta, pendentes de dia exato.** A tabela tem **~70 linhas, 1911–2024** (ano, data do pico, nível, volume de chuva, dias de chuva), e picos que o repositório não tem: **18/05/2024 8,97 · mai/2022 9,34 · jun/2014 9,42** (este bate com a camada de 2014 do ArcGIS de Itajaí). Foi a transcrição à mão que produziu o erro de 1911 e os dois de 2023 — a tabela entra por script, com teste contra a cópia bruta, ou não entra. **O que falta, e só se alcança pelo Chrome do Jefferson (o host recusa este ambiente):** salvar a resposta da "Exportação de Dados" **como veio** — o arquivo que o botão baixa (CSV/XLS/HTML), ou o HTML da página com a tabela renderizada — em `data/brutos/riodosul-historico-cheias-2026-09-19.<extensão original>`, sem editar, com a URL exata anotada no commit. O importador (`scripts/importar_rio_do_sul.py`) será escrito **contra esse corpo**, como o de Itajaí foi contra os 87.637 bytes: um registro por (evento, cidade), `media`, `referencia: null`, os treze de hoje conferidos linha a linha contra ele (teste), sem hora, sem régua, e **sem sobrescrever** nota, divergência ou `data_na_fonte` já decididos. Ano com dois picos (ago/1957: 10,65 e 9,65) fica com o maior, o menor em `divergencias`? **Não** — divergência é valor diferente para o MESMO pico; segundo pico do mês é evento distinto, e a decisão de como representá-lo é do Jefferson quando a captura chegar.

- [x] **Ituporanga: régua a jusante da Barragem Sul descrita, e a régua do Centro coletada sem cor (08/10/2026).** Auditoria de `ituporanga.sc.gov.br/nivel-rio`: a DCSC-00039 é a ANA 83145140 "Barragem Sul Ituporanga Jusante" (a coluna "Jusante (m)" do Boletim bate com ela); o "Centro" (2,04 m, "Alerta") é outra régua, sem zero nem cotas publicados. `coleta_ituporanga.py --publicar` → `ultimo_ituporanga_centro.json`, painel na página da cidade e linha no Monitor, com horário e fonte, sem cor até a Defesa Civil confirmar as cotas na mesma régua (pergunta enviada e reforçada). `docs/ITUPORANGA-CENTRO.md`.
  **Depois do deploy, a Prefeitura recusou a VPS** (403 no `robots.txt`, como o Atlas): a página passou a ser lida pelo GitHub Actions (`coletar-ituporanga.yml`, branch `coleta-ituporanga`, só quando a leitura muda), e o coletor da VPS usa esse publicado quando a página recusa, com `via` dizendo isso (`scripts/ituporanga_actions.py`). O agendamento só roda no `main`: até o merge, o arquivo não aparece no `tempo-real`.
- [ ] **Rodar o Atlas de Desastres contra a base real, e olhar o que ele achar (19/09/2026).** `scripts/atlas_desastres.py` está pronto e testado, mas nunca viu a base de verdade: `atlasdigital.mdr.gov.br` recusa este ambiente (a auditoria já tinha registrado HTTP 403 na página inicial). **Na VPS ou no PC:** `python3 scripts/atlas_desastres.py` — ele baixa uma vez para `data/brutos/` (fica fora do git), recorta as vinte cidades e escreve `data/desastres/`. O interesse não é o número de desastres: é a **lista de datas** em que houve desastre reconhecido numa cidade e o projeto não tem pico nenhum — Itajaí, que tem zero registros, e Indaial, cuja série para em 2022, são os dois primeiros lugares para olhar. Nada daquela saída vira registro de cheia sem fonte que traga estação, unidade e referência.

**Quinta auditoria externa de 19/09/2026** (`docs/AUDITORIA-2026-09-19-quatro-pendencias.md`): o retorno aos quatro pedidos que ficaram abertos nas rodadas anteriores. Nenhum dos quatro fecha; três avançam. Nada adotado.

- [ ] **🟠 Itajaí, set/2011: agora são DOIS boletins de 10/09 (13h30 e 16h40), e eles dizem que o pico foi ANTES (19/09/2026).** Entre 13h30 e 16h40, **sete das oito estações caíram** (CEPSUL 1,36→0,84 · Teporti/Açu 3,26→3,13 · SEMASA 3,78→3,60 · Vitalmar 2,90→2,67 · Início Rio 2,38→2,21 · Itamirim 3,86→3,78 · Canhanduba 3,44→3,36) e só a Murta/Teporti subiu (2,21→2,26). Rio descendo às 13h30 de 10/09 significa que o máximo em Itajaí foi **antes** — coerente com Blumenau ter picado em 09/09. Então **nenhuma leitura que temos é o pico**, e o auditor está certo em proibir cadastrar "a maior das duas" como tal. **A pista que importa:** o blog Alcateia GEMAT reproduz tabelas municipais de **08/09 20h30, 09/09 17h30 e 11/09 19h** — a de **09/09 17h30** é a candidata a pico — e o Diarinho reproduz o boletim de 08/09. São reproduções, não originais; a de 11/09 tem unidade duvidosa em alguns registros. Fecha com o **original municipal** de 09/09 (ou um relatório que declare o máximo por estação). E continua valendo tudo do item anterior: identidade por nome, 14 anos, remanejamento. Valores de Blumenau e Brusque que aparecem na mesma busca **não são** das oito estações de Itajaí.
- [ ] **🟠 Taió: três descrições de lugar em treze anos, nenhuma ligando as outras (19/09/2026).** Notícia da Prefeitura de **24/09/2013** descreve a régua de referência como *"próxima à ponte de acesso ao bairro Universitário"*; o post de **2022** diz *"nova passarela"*; o PLANCON de **2026** diz *"régua do Centro"*. Quanto mais nomes, menos o nome prova — isto **reforça** deixar `regua_das_cotas` vazio. Acrescentado à `regua_nota`. Fecha com declaração municipal ligando os nomes, ou coordenada.
- [ ] **🟠 Timbó: a escala 2/3/4,29/4,30 é de 02/07/2026 — SEIS MESES DEPOIS do PLANCON que dá 5,00 (19/09/2026).** A data da publicação foi confirmada (filtro de 2026 na página da Prefeitura) e a legenda identifica o **Rio Benedito**. Isso **muda o peso, não a decisão**: cai a hipótese "outra época" — é comunicação pública vigente, posterior ao plano. Sobram duas: **outra régua** (o post não diz código, coordenada nem ponto) ou **dois propósitos para a mesma régua** (orientação ao público × acionamento do plano). Nenhuma autoriza adotar sem confirmar a estação; 02/07/2026 é data de publicação, não de vigência. Registrado em `cotas_divergencia`. Continua **não adotada**.
- [ ] **🟠 Brusque: boletim de 07/04/2026 — 4,08 m na "régua da Ponte Estaiada", em atenção — e isso NÃO decide DCSC × ANA (19/09/2026).** Confirma o nome do ponto e a classificação naquela leitura. Mas 4,08 está **acima das duas atenções** (3,00 DCSC · 4,00 ANA) e **abaixo das duas emergências** (5,00 · 7,00): as duas escalas dariam "atenção". Registrado em `cotas_divergencia.evidencia_reunida`, com o que decidiria: um boletim com nível **entre 3,00 e 4,00** chamado de atenção (DCSC) ou de normal (ANA) — ou um **entre 5,00 e 7,00**. É uma pergunta precisa para a próxima rodada da auditoria pelo Chrome. **Fechamento de 19/09:** a auditoria não encontrou o boletim que decidiria. Encontrou o de 30/10/2023 (3,18 m em atenção), que decide **a favor do cadastro** e está registrado — e, à noite, uma terceira escala, que não decide nada e amplia a pergunta.
- [x] **SDC, S2ID, Atlas Digital e CEPED/UFSC: contexto institucional, não série de régua (19/09/2026).** O S2ID e o Atlas registram **desastres reconhecidos** (evento, município, danos), não leituras de estação; servem para localizar eventos e documentos, nunca para preencher pico. A Rede Integrada da Defesa Civil de SC já é fonte nossa (`coleta_nivel_sc.py`). Nenhum registro dessas bases foi usado para preencher lacuna, e não deve ser.

**Quarta auditoria externa de 19/09/2026** (`docs/AUDITORIA-2026-09-19-wikipedia.md`): levantamento na Wikipédia. Conferido aqui contra `enchentes.json`. Nada adotado; um achado real de lacuna.

- [x] **🟠 Rio do Sul: faltam 1983 (13,58 m) e set/2013 (10,39 m) na nossa série — ENTRARAM em 19/09/2026, pela tabela municipal, não pela Wikipédia.** Conferido pelo Jefferson no Histórico de Cheias da Defesa Civil de Rio do Sul: **1983 = maio 7,35 · julho 13,58 · setembro 7,60** e **set/2013 = 10,39** (julho de 1983 é o máximo da tabela). Entraram como irmãos dos nove, `confianca: media`, `referencia: null`, mês sem dia. O teste que travava a ausência caiu como previsto e foi reescrito para travar a **presença** com os valores da tabela. Os três que a Wikipédia não tem (1911, 1954, 1957) estão na tabela também.
- [x] **Blumenau: a Wikipédia não traz nada novo, e traz uma armadilha (19/09/2026).** O **11,52 m de nov/2008** já está em `enchentes.json` (24/11/2008, Defesa Civil de Blumenau, `alta`). E o artigo diz que 1983 chegou a *"9,3 metros acima do nível do mar"* — isso **não é nível de régua** (o pico de 09/07/1983 é 15,34 m na referência IBGE) e não é altitude de nada que se compare; é frase quebrada. Anotado para ninguém "corrigir" 15,34 com base nela.

**Terceira auditoria externa de 19/09/2026** (`docs/AUDITORIA-2026-09-19-facebook-defesas-civis.md`): pesquisa pelo Chrome nas páginas de Facebook das Defesas Civis. Conferido aqui contra o cadastro; nada foi adotado como valor, e o que entra são notas de divergência e uma pendência de histórico.

- [ ] **🟠 Itajaí, set/2011: a primeira fonte oficial com números POR ESTAÇÃO — e não são picos (19/09/2026).** Boletim da Prefeitura de Itajaí de **10/09/2011 às 13h30**, com oito leituras: CEPSUL 1,36 · Teporti/Açu 3,26 · SEMASA São Roque 3,78 · Vitalmar 2,90 · Início Rio/curso antigo 2,38 · Itamirim 3,86 · Teporti/Murta 2,21 · AMP Logística/Canhanduba 3,44. É a única coisa que existe para preencher o zero de Itajaí em `enchentes.json` — e **não entra ainda**, por três razões, todas do próprio projeto: (1) são leituras de **um horário**, não o pico — o campo chama-se `pico_m` e gravar leitura das 13h30 nele seria mentir no nome do campo; (2) a identidade com as réguas de hoje é **por NOME**: quatro nomes batem com o `nome_no_plano` da v17 (CEPSUL→DC-01, SEMASA→DC-03, Vitalmar→DC-04, Itamirim→DC-06) e **quatro não** ("Teporti" não existe no cadastro; "Início Rio", "AMP Logística" e "Teporti/Murta" não se resolvem), e o cadastro registra remanejamento de estação entre edições do plano — 2011 são **14 anos** antes da v17; (3) registro em `enchentes.json` é decisão tua. O que fecharia: a **série** de boletins da Prefeitura de set/2011 (para achar o máximo por estação), e a Defesa Civil de Itajaí confirmando quais réguas de 2011 são as DC de hoje e com que zero. Se decidires gravar as leituras mesmo assim, o formato honesto é `confianca: media`, `referencia: null` e `nota` dizendo "leitura das 13h30, não o pico" — e o bloco de cheias do bot não as mostraria (só `régua`), mas o gráfico do site sim. ⚠️ **Não confundir com o 12,60 m** que outro boletim de Itajaí cita para 2011: aquele é número de **Blumenau** (já está nas `divergencias` de lá).
- [x] **Taió: o Facebook de 13/10/2022 corrobora as quatro cotas e LOCALIZA a régua — mas `regua_das_cotas` fica vazio (19/09/2026).** O post anuncia a régua instalada na **nova passarela** e publica, junto, **5/7/8/9** — exatamente o cadastro, que vem do PLANCON de jan/2026, quatro anos depois. Corroboração forte da escala e primeira fonte que localiza a régua. Mas o PLANCON diz "régua do Centro" e o post diz "nova passarela": que a passarela fique no Centro é plausível, e plausível é o que este cadastro não aceita — é o vínculo por nome. Entrou em `regua_nota`, com o que fecha (PLANCON nomeando a passarela, ou a Defesa Civil confirmando, ou coordenada). O aviso do validador sobre Taió **continua**, de propósito.
- [ ] **🟠 Timbó: uma escala 2,00 / 3,00 / 4,29 / 4,30 que não bate com o PLANCON (19/09/2026).** Imagem oficial no Facebook da Prefeitura de Timbó: normal até 2,00 · atenção 2,01–3,00 · elevação significativa 3,01–4,29 · alto risco a partir de 4,30. O cadastro tem **ativação do plano a 5,00** (PLANCON dez/2025) e ruas em alerta citadas a 6,00. Pode ser outra régua, outro zero, outra época ou outro propósito (orientação ao público vs. acionamento). Entrou em `cotas_divergencia`, **não adotada**, com a regra escrita — adotar 2,01 como atenção faria o aviso soar 3 m antes do plano. O 4,29 tem cara de número medido, não arredondado; vale conferir na fonte. Fecha com a Defesa Civil de Timbó dizendo de que régua e de quando é essa escala.
- [x] **Rio do Sul, 03/06/2017 às 10h: 7,53 m — leitura de meio de subida, não pico (19/09/2026).** O registro de jun/2017 já está em `enchentes.json` com **10,89 m** (Portal GCD). O boletim do Facebook é das 10h de um dia em que o rio ainda subia. Nada a mudar; fica anotado para ninguém "corrigir" 10,89 para 7,53.
- [x] **Brusque, 06/11/2023 às 07h06: 2,18 m, "normal", sem identificar a régua (19/09/2026).** Confirma que a página publica boletins com nível, e nada mais — sem a régua, não resolve a dúvida DCSC × ANA nem serve de histórico. Blumenau: a busca por "régua" na página não achou esclarecimento da referência; ausência de resultado numa busca não é ausência de publicação.

**Teste de campo da noite de 19/09/2026** — o dia inteiro conferido contra a VPS, pelo Telegram, não contra o cadastro daqui. Cinco mudanças foram ao ar em sequência (#377 coletor do portal novo, #380 faixa por régua, #381 distância até a régua + cheias antigas, #382 ordem dos motivos, #383 idade em dias), e cada uma só foi dada por fechada depois de aparecer na tela do celular:

- [x] **Pino de Itajaí:** cabeçalho nomeando a **DC-06 Itamirim Clube de Campo, a 900 m** (era *"Itajaí, a 3,7 km"*, medido até o ponto municipal); a distância repetida **na linha dela**, ao lado do número dela; **DC-10 e DC-11** dizendo o degrau (*Abaixo da primeira cota — Atenção: 8,00 m / 3,00 m*) e as **nove de estuário mudas**; e o motivo certo no fim — *"não temos cheia registrada de Itajaí"*.
- [x] **As onze distâncias, conferidas contra a coordenada real do pino** (`-26.919247, -48.692615`): DC-06 **0,890 km**, depois DC-03 2,764 · DC-04 2,828 · DC-01 4,216 · DC-09 4,455 · DC-02 5,149 · DC-07 5,183 · DC-05 5,688 · DC-08 6,989 · DC-11 8,132 · DC-10 21,007. O ponto municipal de Itajaí, que o bot anunciava como régua, fica a **3,301 km** — a régua de verdade estava **3,7 vezes mais perto**. Bate ao metro com a tabela da auditoria na coordenada dela.
- [x] **A conta, provada por dois caminhos independentes:** o haversine do bot contra Vincenty na esfera dá **0,000000 m** de divergência nas onze; e as coordenadas do cadastro batem com as do portal oficial a **0,0 m**. A escolha da régua tem folga estrutural: a segunda régua mais próxima *da DC-06* é a DC-04, a **3,381 km**, então qualquer ponto a menos de **1,69 km** cai na DC-06 necessariamente — testado em 36 direções a 900 m, e nenhuma outra ganha.
- [x] **Pino de Gaspar**, com leitura fresca (1,45 m): as cheias saíram — **12,56 m de 23/09/1880**, 6,75 m de 2011 e 6,19 m de 2017 — e **nenhuma linha "abaixo"**, o que está certo: o menor pico registrado em Gaspar é 6,19 m, e o bloco não inventou linha para preencher. As duas distâncias na mesma unidade (67 m para o ponto levantado, 70 m para a cidade), que era o que estava torto quando uma falava em metros e a outra em "0,0 km".
- [x] **Pino de Indaial**, com leitura VELHA (o caso oposto): **`há 6,9 dias`** no lugar de `há 165 h`, embaixo de um `🟠 Acima da cota de Alerta (4,00 m)` — era exatamente a idade que dava contexto àquele alerta, e era ela que estava ilegível.
- ⚠️ **Um erro meu no meio do teste:** eu disse ao Jefferson que **Gaspar não estava sendo coletada** e que o bloco de cheias não sairia lá, com base no log de **uma rodada só** (um timeout no `robots.txt`). A fonte estava no ar, com leitura de 22 min. Uma falha pontual de transporte não é fonte caída — e eu tratei as duas como a mesma coisa, que é o erro que o `chuva_ok` e o `fonte_itajai_ok` existem para impedir no código.

- [x] **A idade da leitura contava horas para sempre: "há 163 h 30" (19/09/2026).** Achado montando o pino de **Indaial** para testar o bloco de cheias. Não estava errado — eram 163 horas e 30 minutos — e **ninguém lê isso como "seis dias e meio"**. A idade existe para a pessoa saber se o número serve; escrita assim, não serve para nada. **E não é caso raro:** a régua de Indaial é `FONTES_MANUAIS`, um documento que a Defesa Civil preenche à mão durante os eventos, com intervalos medidos de até **568 dias** entre registros — lá a leitura velha é o normal, não a exceção. Pior: o **vigia já escrevia "última leitura há X dia(s)"** para essa mesma fonte; era só o bot falando outra língua na mesma casa. Agora, acima de 48 h sai em dias, com uma casa até 10 dias ("há 6,8 dias") e inteiro depois ("há 568 dias"). Entre 1 h e 48 h fica em **horas**, que é a unidade da cheia: numa subida, "há 30 h" diz mais do que "há 1,3 dias". Quatro testes.

- [x] **O pino de Itajaí dava o motivo certo pela razão errada (19/09/2026).** Visto no teste de campo do Jefferson, logo depois do bloco de cheias entrar. A cidade cai em **dois** motivos ao mesmo tempo — tem onze réguas **e** não tem registro nenhum — e o das réguas saía na frente: *"Itajaí tem 11 réguas com zeros diferentes, e nenhuma delas sozinha é o nível da cidade"*. É verdade, e dá a entender uma coisa **falsa**: que temos cheias de Itajaí e não sabemos a qual régua pertencem. **Não temos nenhuma.** O motivo das várias réguas é sobre **atribuir** o que existe; sem registro não há o que atribuir, e a frase manda quem lê procurar um problema que não é o dele. A ordem certa é a do que falta primeiro: sem dado não há comparação a discutir; com dado, aí sim a régua decide. Três testes, um deles substituindo o que usava Itajaí como exemplo da regra das várias réguas — justamente o caso que o conserto separou.

- [x] **🔴 O pino mostra as cheias antigas ao lado do nível de agora (19/09/2026).** Pedido do Jefferson, junto com a correção da distância. A pergunta que isto responde é a que vem **depois** de "quanto está o rio": **e isso é muito?**. O número sozinho só informa quem já tem a escala na cabeça; ao lado de *"23/09/1880 chegou a 12,56 m aqui"*, ele ganha tamanho. Saem a cheia logo **acima** e a logo **abaixo** do nível de agora, com **data e diferença por extenso**, mais a **maior de todas** — que é a régua mental da cidade. No máximo cinco linhas: parede de números no celular de quem está com chuva na rua não é informação. **Duas travas, as duas de regra escrita:** só `referencia == "régua"` (REGRA BLOQUEANTE do CLAUDE.md, item 4 — um pico do IBGE está 20 cm acima do mesmo rio e um pico sem referência é "ainda não conferido", não "provavelmente régua") e só cidade de **uma régua**, pela mesma `porque_sem_comparacao` do bloco de rua. Treze testes.
- [ ] **🟠 O bloco de cheias não tem o que mostrar justamente em Itajaí — `enchentes.json` não tem UM registro da cidade (19/09/2026).** Achado ao construir o item acima. São 215 registros em sete cidades — Blumenau 117, Gaspar 48, Brusque 23, Indaial 16, Rio do Sul 9, Taió 1, Timbó 1 — e **Itajaí: zero**. É a cidade da FOZ, com onze réguas, e a única com painel de maré. O pino de lá diz *"não temos cheia registrada desta cidade"*, que é verdade e é pouco. Resolve: registro de pico por régua DC, com fonte — e aí esbarra na outra metade, que é a régua a que cada pico se refere, porque a cidade tem onze zeros diferentes. Entrada em `enchentes.json` é decisão tua. **25/09/2026:** Itajaí passou a ter 2 registros (tese UEM, set/2011, `referencia: null`); o pino deixa de dizer "não temos cheia registrada" e passa ao motivo das réguas com zeros diferentes, e a comparação continua fechada até algum pico estar numa régua DC.
- [ ] **🟠 147 dos 215 registros de cheia estão calados pela referência — números CORRIGIDOS em 19/09/2026 por auditoria externa.** **Atualização 21/09/2026: com os 52 de Rio do Sul, são 203 de 271 (72 IBGE + 131 sem referência), e a maior fatia dos sem referência é Rio do Sul (65), porque a tabela municipal não nomeia a régua.** São **72** na referência do **IBGE** (régua + 0,20 m) e **75 sem referência nenhuma**; sobram **68** em `régua` (Gaspar 48, Indaial 16, Blumenau 4). ⚠️ **Eu tinha escrito "98 sem referência em Brusque e Rio do Sul", e estava errado duas vezes.** O número é **75** — o meu nem fechava a conta, porque 72 + 98 dá 170, não 147. E a maioria dos sem referência é de **Blumenau**: **41 de 75**, a MESMA cidade dos 72 do IBGE (Brusque 23, Rio do Sul 9, Taió 1, Timbó 1). Ou seja, **Blumenau tem 117 registros e 113 calados, por duas causas diferentes ao mesmo tempo** — e é a série mais longa da bacia. O bloco de cheias diz quantas calou e por quê, mas dizer não é resolver. **Atualização da noite de 19/09:** com os quatro de Rio do Sul da tabela municipal são **219** registros, **79** sem referência (Rio do Sul 13) e **151** calados; os 68 em `régua` e os 72 do IBGE não mudaram. Teste e docstring do bot acompanharam.
- [ ] **🔴 A verificação no HidroWeb NÃO destrava os 72 do IBGE — e eu disse que destravava (corrigido em 19/09/2026).** Escrevi acima, ontem, que *"os 72 do IBGE destravam com a verificação no HidroWeb que a REGRA BLOQUEANTE já espera (estação 83800002, cotas de 09/07/1983 e 07/08/1984)"*. **A tentativa já tinha sido feita, em 08/09, e está documentada em `docs/ANA-API-2026-09-08.md`** — eu escrevi a frase sem reler o próprio documento do projeto. O que a API devolveu para jul/1983 e ago/1984 foi **só média diária**, sem linha de leitura: máx 15,19 m em 1983 e 14,85 m em 1984, contra os nossos 15,34 e 15,46. Comparar isso com pico é **média contra pico** — a mesma comparação que em set/2011 erraria por **4 m**. O documento já registra que as diferenças (0,15 m e 0,61 m) estão na direção esperada, e que isso é indício, não prova: não valida pico instantâneo nem comprova a conversão fixa de 20 cm. **Os 72 seguem travados**, e o caminho para destravá-los não é o HidroWeb como está — é resposta da FURB, ou uma série com linha de leitura (`Mediadiaria == 0`) naqueles meses.
- [x] **🟠 A tabela oficial de Blumenau publica 12,60 m para set/2011, e nós adotamos 12,80 m (19/09/2026).** **Decidido em 21/09/2026: 12,80 m segue adotado** (coerente com os 13,00 m do CEOPS/IBGE pelos 0,20 m documentados); os 12,60 m ficam em `divergencias`, atribuídos à tabela oficial da Defesa Civil de Blumenau em vez de "Imprensa". A conferência da página continua desejável, mas não bloqueia. Relatado por auditoria externa, com a fonte (`defesacivil.blumenau.sc.gov.br/p/enchentes`) — **não conferido por mim**, porque a política de saída deste ambiente não alcança o domínio. O registro **já guarda 12,6 m em `divergencias`**, mas atribuído a *"Imprensa"*; se o número vem da **tabela oficial da Defesa Civil**, muda o peso da divergência, não o valor conhecido. Conferir a atribuição antes de mexer no adotado. As três leituras do mesmo pico seguem registradas: 12,60 · **12,80 (adotado)** · 13,00 (CEOPS/FURB, que está na referência IBGE).
- [ ] **🟠 Brusque: o portal municipal serve DUAS estações com cotas diferentes, e só uma está no cadastro (19/09/2026).** Relatado por auditoria externa, que abriu as duas no navegador: **Ponte Estaiada – DCSC** (a nossa, atenção 3 m / emergência 5 m, identificada pelo monitor de Itajaí como **MKS DCSC-00019**) e **Ponte Estaiada – ANA** (atenção **4 m** / emergência **7 m**, leitura de 08/09), mais uma terceira leitura ANA no cabeçalho, de 04/09. **O cadastro está certo no que afirma** — `regua` e `regua_das_cotas` já dizem "Ponte Estaiada – DCSC", as cotas vêm da legenda daquela linha lida em 07/09, e a `observacao` já avisa que *"o nome Ponte Estaiada aparece em fontes distintas"*. O que **não** estava escrito é o par da ANA: **4/7**. Registrar isso é a trava — aplicar limite da ANA a leitura DCSC daria atenção 1 m tarde demais num rio de resposta rápida. **Não muda cota nenhuma**; é a mesma espécie de registro das quatro divergências de Itajaí.

- [ ] **🔴 Brusque tem TRÊS escalas de cota publicadas para a MESMA régua — e a terceira veio do portal de Itajaí (19/09/2026, noite).** A auditoria abriu `…/monitoramento/rios?municipio_id=2` no navegador e capturou: **"Estação MKS DCSC-00019", 1,96 m, medido em 19/09/2026 20:00**, e a legenda do gráfico com **atenção 3,5 m · alerta 5 m · emergência 6 m**. É a mesma DCSC-00019 que o portal de Brusque publica como **3/5** (estação 79, a do cadastro) e que a linha da ANA publica como **4/7** (estação 4). Registrado em `cotas_divergencia.nao_adotada_portal_itajai`; **nenhuma cota mudou**. Duas leituras dela, em direções opostas: **(1)** ela NÃO desmancha a evidência que discrimina — os 3,18 m chamados de "atenção" em 30/10/2023 continuam incompatíveis com 3,5 e com 4,0, e das três escalas só a do cadastro explica aquele boletim; **(2)** ela desmente a FORMA da escala que o cadastro afirma — `fonte_cotas` diz que *"não há faixa de alerta intermediária"*, e aqui o alerta existe **a 5,00 m, que é a emergência do cadastro**. O mesmo número com dois nomes é pior que dois números diferentes. O C13 (Defesa Civil de Brusque) ganha um terceiro par para citar. **Não adotar 3,5/5/6:** atrasaria o aviso em 50 cm num rio de resposta rápida.

- [x] **🟠 Falta o CORPO do portal de Itajaí com `?municipio_id=2` — o endereço já se conhece, e é só isso que se conhece (19/09/2026).** **Fechado em 21/09/2026: o corpo chegou** (ver Concluído); a resposta é Brusque SEM coordenada, e por isso segue desligada. A captura de Brusque foi **visual**, e `coleta_itajai_portal.py` é escrito contra o corpo: sem o `data-page` daquela página ninguém sabe se a lista de Brusque traz **coordenada** (a identidade ali é por coordenada, não por código) nem se o carimbo da grandeza tem a mesma forma. Ligar às cegas repetiria o vínculo por nome. **O que falta:** salvar a resposta de `monitoramento.defesacivil.itajai.sc.gov.br/monitoramento/rios?municipio_id=2` como veio, em `data/brutos/itajai-portal-municipio-2-brusque-<data>.html`. Vale o mesmo para Blumenau (3) e Rio do Sul (4) — aquele endereço servia as quatro cidades antes de cair. ⚠️ **A captura já mostrou uma armadilha:** o cabeçalho verde seguiu dizendo *"Situação atual em Itajaí"* com data de **18/09 17h35** enquanto o cartão da estação de Brusque trazia **19/09 20:00**. O carimbo bom é o do cartão, que é o que a regra 4 do coletor já lê — e o cabeçalho é exatamente o tipo de data que rejuvenesceria leitura velha.

- [x] **🔴 "Régua mais próxima: Itajaí, a 3,7 km" — e os 3,7 km eram até o ponto MUNICIPAL (19/09/2026).** Achado por auditoria externa num pino real, e reproduzido aqui ao metro: do ponto enviado, a régua mais próxima era a **DC-06 (Itamirim Clube de Campo), a 813 m** — **quatro vezes e meia mais perto**, e com nome. O bot media até `[-26.9078, -48.6619]`, a coordenada de referência da cidade. O número estava aritmeticamente certo e o **rótulo, errado** — que é o defeito que este projeto mais persegue, o mesmo do aviso de cota (17/09), da distância de Blumenau (18/09) e do bruto estadual em Brusque (18/09). `Base.regua_mais_proxima` escolhe a régua FÍSICA, entre as que têm coordenada, com duas exclusões escritas (estação sem `rio` não é régua — a DC-00 é pluviômetro; coordenada inválida não vira zero, porque `(0,0)` fica no golfo da Guiné e ganharia de qualquer régua de verdade) e **empate resolvido pelo código**, não pela ordem do JSON. O cabeçalho passa a nomear a régua, e **a distância sai na LINHA dela**, ao lado do número dela: numa cidade de onze réguas, "a mais próxima fica a 810 m" no topo e o número onze linhas abaixo obriga quem lê a procurar — e procurar na chuva é o momento errado. Quinze testes, todos com coordenadas **sintéticas**: o pino de quem pergunta é dado pessoal, o bot não o registra, e guardá-lo em fixture inauguraria pelo teste o log que o código recusa.
- [x] **"Ausência de `coordenadas_sao_da_regua: false`" nunca foi prova de que o pino da cidade É a régua (19/09/2026).** Era a regra que eu tinha escrito em 18/09, com o argumento de que tirar a distância de todas removeria informação boa. O argumento continua valendo; a conclusão, não — hoje **só Itajaí tem coordenada de régua no cadastro**, então em todas as outras cidades a distância era do centro de referência o tempo todo, anunciada como se fosse da régua. O número **fica**, porque some informação boa junto; o que some é a afirmação falsa. O cabeçalho passou a ser **"Cidade mais próxima"**, com a linha dizendo até onde ele mede. Blumenau, que declara o campo, continua sem distância nenhuma.
- [x] **`quilometros()` mostra metros abaixo de 1 km (19/09/2026).** Fecha a pendência aberta em 18/09 — o "a **0,0 km** em linha reta" visto em campo em Brusque, para quem está em cima da régua. A correção da distância acima tornou isso frequente, não raro: régua a 813 m saía como "0,8 km" enquanto a camada de rua, três linhas acima, falava em metros ("a 128 m") — duas unidades para a mesma pergunta, na mesma tela. Agora arredonda a 10 m, e abaixo de 50 m diz **"menos de 50 m"**: nem "0 m", que lê como quebrado, nem "10 m", que prometeria uma precisão que o GPS do celular não tem (o erro típico já é de 5 a 20 m). Acima de 1 km nada muda.

- **Reteste de 19/09/2026:** painel do monitor passa a identificar a classificação estadual sem apresentá-la como comparação com cotas municipais; resumo da série informa horário final e interrupção. Corrigidos o rodapé das fontes de Blumenau, a observação antiga de 4,80 m em Brusque e os links ativos de níveis de Itajaí. Continua pendente comprovar a referência das cotas de rua de Brusque e conciliar os cadastros históricos; estas correções não promovem a leitura estadual nem alteram limiares. Ver `docs/RESOLUCAO-RETESTE-2026-09-19.md`.
- [x] **🔴 O pino de Itajaí dava o número da DC-11 sem dizer o que ele significa (19/09/2026).** Teste de campo do Jefferson logo depois de o coletor do portal novo devolver as onze réguas: a **DC-11 Santa Regina** saiu em **2,39 m** e a primeira cota dela é **3,00 m** — o pino mandou o número pelado, e quem mora na Volta de Cima não tinha como saber se faltavam **61 cm**. É o mesmo defeito que `faixa_da_leitura` consertou em Blumenau na véspera, por um caminho que aquela função não alcança: ela trabalha no nível da CIDADE e exige **uma régua**, porque `cidade.cotas_m` é da cidade. Em Itajaí isso é verdade e continua sendo — são onze zeros diferentes e **não existe "o nível de Itajaí"**. Só que **cada DC tem a cota DELA** (Plano v17, Tabela 11), e comparar a leitura da DC-11 com a cota da DC-11 não mistura zero nenhum. `faixa_da_regua` faz isso, com as mesmas quatro travas lidas na RÉGUA. **Passam duas, e só duas: DC-10 e DC-11.** São as únicas que juntam as quatro provas — identidade conferida pela coordenada a 0,0 m, cotas do Plano v17 lido página a página, o portal novo publicando **as mesmas três** (são duas das sete que coincidem), e nenhuma delas de estuário. As **nove de estuário seguem mudas** (`alerta_automatico: false`: nelas sobe MARÉ, e aviso que toca com a maré ensina a ignorar o próximo), e as **quatro em disputa** (DC-01, DC-07, DC-08, DC-09) ficam de fora porque o campo não existe nelas — ali o par cota↔leitura é justamente o que ninguém provou. Nas cinco cidades que já mostravam faixa, a mensagem **não muda uma vírgula**: a da cidade vence onde existe. Treze testes.
- [x] **A nota da DC-11 dizia "a única das onze réguas acima da maré" — era uma a menos (19/09/2026).** Achado ao conferir se a DC-10 podia ganhar faixa. A conta não fecha: são **nove** com `alerta_automatico: false`, e nove mais a DC-11 dão **dez**, não onze. A que faltava é a **DC-10 Limoeiro**, e três coisas independentes dizem que ela é rio, não maré: `docs/coordenadas-dc-itajai.md` a põe como o ponto **mais a montante** do Mirim em Itajaí, acima da bifurcação que desce ao estuário; as cotas dela são **8/9/10 m**, escala de rio (as de estuário ficam entre 1 e 3 m); e `alerta_cotas.py` conta "as **nove** réguas de estuário". A palavra "única" não era inofensiva: serviria, mais tarde, para calar a DC-10 ou para chamá-la de maré. Três testes travam a contagem, a escala das cotas e o texto.

- [x] **🔴 Itajaí voltou: coletor do portal novo escrito contra o corpo bruto (19/09/2026).** Os 87.637 bytes chegaram e estão guardados em `data/brutos/itajai-portal-novo-2026-09-19.html` — o parser foi escrito contra eles, não contra a lista de campos. `scripts/coleta_itajai_portal.py` devolve **as onze réguas**, e `coleta_niveis.py` passou a usá-lo no lugar do endereço morto. **A identidade é provada pela COORDENADA, não pelo código:** casar `DC01` com `DC-01` por string é vínculo por NOME — o erro que o Salseiro custou em Vidal Ramos e a "Ponte Estaiada" em Brusque —, e aqui é pior, porque o cadastro REGISTRA que já houve **remanejamento de estação** entre edições do plano (a DC-09 era "Ribeirão Ariribá" numa edição e "Ribeirão da Murta" na v17, **rio diferente**). Conferido: **as onze batem com o cadastro a 0,0 m**; fora de 50 m a régua é recusada com o motivo no stderr. O **título sai do cadastro** (é a chave de identidade de `regua_de`, da memória do vigia, das cotas e da série — montá-lo aqui renomearia onze réguas de uma vez), o `medido_em` vem do carimbo da **grandeza** (`qualidade.nivel_rio_m`, que pode ser mais velho que o da estação) convertido de **UTC para Brasília sem fuso**, e o `props.consultadoEm` **não entra** — usá-lo rejuvenesceria leitura velha, a mentira exata que a idade existe para impedir. **27 testes**, incluindo os cinco casos de recusa. **Conferido em produção no mesmo dia**, na VPS, depois do deploy: `fonte` é o endereço novo, `fonte_itajai_ok: True`, **11 réguas**, `estacoes_ausentes: []`, e os carimbos saíram em **14h20–14h21 de Brasília** com a consulta às 17h30 UTC — a conversão de fuso certa, não o deslocamento de três horas. (O `[]` não esconde Brusque: a rodada anterior era do código velho, com Itajaí já caída e Brusque já fora, então não havia o que comparar.) O que este coletor **não** faz: não adota as cotas do portal (ver o item abaixo) e **não traz os outros municípios** — `props.municipios` lista Brusque (2), Blumenau (3) e Rio do Sul (4), mas o seletor é client-side e o corpo capturado não revela o parâmetro da requisição; adivinhar `?municipio_id=2` seria chutar. **ATUALIZAÇÃO da noite de 19/09: o parâmetro É esse, e não foi adivinhado — foi aberto no navegador** (ver o item novo abaixo). O coletor segue sem ligá-lo: falta o CORPO, não o endereço.
- [ ] **🔴 O portal novo mostra cotas DIFERENTES do Plano de Contingência em 4 das 11 réguas — agora CONFERIDO por mim no corpo bruto (19/09/2026).** DC-01 (1,16/1,36/1,56 → 1,21/1,61/1,75), DC-07 (alerta e emergência), DC-08 (atenção) e DC-09 (as três); as outras sete coincidem número a número. Na primeira comparação eu contei **sete** divergências — eram falsos positivos de comparar `2.0` com `2` como texto; refeita numericamente, são **quatro**, e batem com as que o auditor relatou. **Em DC-07 e DC-08 o portal é MAIS BAIXO**, não mais alto. **Não é "nosso número está errado":** as nossas vêm do **Plano de Contingência da COMPDEC, versão 17 (22/12/2025), Tabela 11**, lido página a página em 08/09/2026, com 11 de 11 batendo ao centavo. São duas fontes oficiais do MESMO município discordando — o portal pode refletir revisão mais nova do plano, ou configuração operacional que não é a do documento. **Agrava:** houve remanejamento de estação entre edições, então cota divergente pode não ser número corrigido, e sim número de **outro curso d'água**. O coletor **não lê cota do portal** — o campo simplesmente não existe na leitura, e há teste travando isso. Trocar cota é decisão tua, com o documento na mão. **Isto não afrouxa `alerta_automatico: false` nas réguas de estuário.** **Reconferido em 27/09/2026 com captura nova (`docs/ITAJAI-PORTAL-NOVO-CONTRATO.md`, seção 27/09): as quatro divergências persistem idênticas, e as outras sete seguem batendo.** Há teste travando isso. **Atualização de 10/10/2026:** DC-08 (atenção 1,70 m, #520) e DC-07 (1,00 / 1,40 / 1,50 m, #539) usam a cota do portal como **provisória**, por decisão do Jefferson, com o número do Plano guardado em `cota_provisoria` e no aviso. DC-01 e DC-09 continuam travadas (estuário) com as cotas do Plano. Fica em aberto a confirmação municipal das quatro.
- [x] **Chuva das onze réguas DC de Itajaí: o portal publica, o projeto não liga (27/09/2026).** **Fechado em 08/10/2026:** ligada em 07/10/2026 pelo `coleta_chuva.py` (item "Chuva e maré de Itajaí leem fonte morta", acima). A captura com chuva real que faltava veio na coleta de 08/10/2026 03h16 UTC, com as onze medidas por volta de 00h00 (Brasília). Elas marcam 48,2 a 61,8 mm em 48 h e 2,6 a 4,0 mm em 24 h, valores próximos entre si, então não há sensor parado destoando dos vizinhos. As onze passam na trava de coerência entre janelas (`coerente: true`). A DC-00 entra depois do deploy do #517. As onze declaram `capacidades: ["chuvas", "rios"]` e o campo novo `historico_monitoramento` traz seis janelas de chuva. Na captura de 27/09 tudo estava em zero, num dia seco, então não dá para separar sensor parado de ausência de chuva. Ligar pede uma captura com chuva real e a mesma conferência de coerência entre estações que a rede estadual já tem.

**Auditoria externa de 19/09/2026** (`docs/AUDITORIA-2026-09-19.md`), sobre a revisão `8481a0e`. Veredito: *parcialmente correto* — os níveis amostrados batem com as fontes, mas há perda de cobertura e afirmações mal qualificadas. Seis achados; os dois primeiros abaixo estão resolvidos, os outros quatro continuam abertos na ordem recomendada por ela.

- [x] **🔴 ALTA — Itajaí perdeu as onze réguas: o portal mudou de endereço — RESOLVIDO (19/09/2026).** `coleta_niveis.py` lê o portal novo por `coleta_itajai_portal.py`; `coleta_itajai.py` fica no lugar porque a página de **chuvas** tem a mesma estrutura e ainda a usa, e porque `REGUAS_NAO_COLETADAS` é a decisão escrita sobre a Estação MKS. **Não foi só Itajaí que caiu:** aquele endereço servia TAMBÉM **Brusque, Blumenau e Rio do Sul** (`comum._FALLBACK`), e o portal novo respondeu só com Itajaí. Rio do Sul e Blumenau não sentiram — Rio do Sul lê a Ponte Dom Tito Buss pela Asthon desde 09/09 e Blumenau tem o AlertaBlu como resgate. **Brusque ficou sem régua municipal**, e é por isso que o pino de lá cai no bruto da rede estadual (ver o item de Brusque abaixo).
- [x] **O vigia ficava calado sobre a queda de Itajaí — e é por isso que precisou de auditoria externa (19/09/2026).** O coletor marca `fonte_itajai_ok: false` a cada rodada; **o vigia nunca lia esse campo**. A trava de estações sumidas pegou as onze nos primeiros dias, mas ela **esquece em `MEMORIA_DIAS` (3)**, de propósito, para não ficar vermelha para sempre por estação aposentada. As duas coisas juntas fazem uma queda **permanente** virar invisível justamente depois de durar demais: **quanto mais grave, mais silenciosa**. Medido, simulando as duas idades. Agora o vigia lê o campo, que não envelhece porque o coletor o reescreve a cada ciclo. Quatro testes; dois reprovam sem o conserto.
- [x] **🔴 ALTA — O simulador contava pontos que o próprio cadastro bloqueia (19/09/2026).** Com Rio do Sul em **3,76 m**, o cartão afirmava *"2 de 555 ruas já estariam alagadas"* e listava POUSO REDONDO (3,11 m) e SD 1604 (3,26 m) — os dois marcados `usar_para_aviso: false`, publicados **abaixo do nível normal do rio**: com tempo bom já estão "alagados" pela aritmética e nunca deixam de estar. A busca individual já respeitava o bloqueio; o resumo não. Medido contra o arquivo real: agora é **0 de 553**, e os dois aparecem **à parte, com a ressalva** — sumir com eles em silêncio daria a mesma tela de uma cidade sem pendência. Saíram também do denominador, pela regra que o próprio arquivo já aplicava a rua sem cota: quem nunca entra no numerador não pode afundar a proporção. Brusque e Gaspar não mudam. Quatro testes.
- [x] **🟠 Gráficos chamavam leitura antiga de "Agora" (19/09/2026).** Em `/acu/gaspar` a série dizia *"Agora: 1,32 m"*, medido **18/09 18:03** — 19 h antes —, seguido de *"descendo (3 cm/h)"*. O número e o horário estavam certos e o topo da página já avisava "sem leitura ao vivo": mentiam o **rótulo** e a **tendência**. Agora, série vencida vira *"Esta série está parada. A última leitura é de … — há 19 h —, e marcava 1,32 m"*, e a tendência sai como *"No período até ali: descendo (3 cm/h) — é o que o rio fazia até parar de publicar, não agora"*. O teto é o mesmo do resto do site (`frescorDaCidade`: 180 min, 120 em Blumenau), para a série não ter noção própria de "velho". Vale também no bloco de várias réguas, por régua.
- [x] **🟠 Nível estadual na página da cidade saía sem idade (19/09/2026).** Em Brusque, Vidal Ramos e Ilhota o cartão "Agora" mostrava o bruto sem horário — e a única idade visível logo abaixo é a da **chuva**, que quem lê toma pela do nível. O monitor regional e o diagrama já mostravam; só esta tela não. Pesa mais do que parece: `nivelSc.ts` **preserva** a leitura anterior quando o transporte falha, o que é útil justamente porque a tela carrega a idade. Agora sai idade, nome da estação e código, na mesma redação das outras telas; sem carimbo, diz **"sem horário de medição"** em vez de calar.
- [x] **🟠 O site chamava de "duas réguas" o que são duas FONTES (19/09/2026).** Em Blumenau as duas séries são a primária e o AlertaBlu — **a mesma régua** (estação ANA 83800002), publicada duas vezes. Separar as séries é decisão **correta e medida** (04/09: fundi-las dava serrilhado de ±6 cm e tendência de 300 cm/h); chamar isso de duas réguas com zeros distintos é confundir FONTE com RÉGUA, a regra nº 1 do projeto ao contrário — e o **bot já acertava**, então as duas telas se contradiziam. O site não tinha como saber: `resgate_de` ficava só no ndjson. Agora o publicador emite **`resgates`** (fonte de resgate → primária) no `serie-recente.json`, e a tela escolhe a frase: em Blumenau, *"tem uma régua, publicada por 2 fontes diferentes… as publicações discordam entre si em alguns centímetros"*; em Itajaí, o texto de onze réguas continua. Campo ausente = `{}` = texto genérico, sem quebrar arquivo antigo. **Achado de tabela:** o comentário do `serie.ts` afirmava que "primária e resgate contam como UMA régua, o publicador já resolve por `resgate_de`" — descrição da **primeira** versão, revertida em 04/09. Comentário que ensina o contrário do código foi o que ensinou a tela a errar; corrigido.
- [x] **🟠 "Enche com ~80 mm" nas barragens (19/09/2026).** A ficha dizia *"enche com ~80 mm de chuva sobre a bacia dela"* — lendo uma **divisão** (armazenamento ÷ área de drenagem) como previsão de enchimento. Chuva não vira armazenamento 1 para 1: ficam de fora o coeficiente de escoamento, o quanto o reservatório já tinha e a operação das comportas, que normalmente estão abertas e só vão fechando conforme o nível sobe. Agora sai *"o volume dela equivale a ~80 mm de chuva sobre a bacia que a alimenta"* — a equivalência, que é o que a divisão serve para dizer, e continua permitindo comparar as três entre si. O `hidraulica.json` **já definia** a grandeza certo; era a tela que traduzia errado.
- [x] **🟠 A ficha mostrava só a capacidade do JICA (19/09/2026).** 83 hm³ na Oeste e 93,5 na Sul, sem época. A API Asthon publica **99,96 e 104,03** — lido no bruto **deste repositório** (`data/brutos/rio-do-sul-asthon-2026-08-31.json`), não no relatório da auditoria: +20,4% e +11,3%. Agora a tela mostra **as duas**, como já fazia com as áreas de drenagem: *"99,96 hm³ (rede estadual) ou 83 hm³ (JICA 2011) — medidas diferentes"*. A Norte, que não tem valor estadual, segue com um número só.
- [ ] **Não se sabe se as duas capacidades medem a MESMA grandeza.** Hipótese plausível e **não verificada**: o JICA publicando volume ÚTIL de amortecimento e a Asthon a capacidade TOTAL. Não é a única explicação — época, cota de referência e assoreamento também mudam o número. Por isso nada foi substituído: trocar 83 por 99,96 sem resolver isso seria escolher em silêncio, o mesmo erro que `_areas_divergentes` registra ao lado. **Resolve:** a definição de `capacidade_maxima` na Asthon, ou a nota de rodapé da Tabela 3.2.4 do JICA.

- [x] **Enxugada a repetição do bruto estadual (18/09/2026).** O conserto da manhã fez os dois blocos dizerem a mesma coisa em dez linhas: *"zero próprio… não se compara com esta cota"* na camada de rua e *"zero próprio, não comparável com as cotas desta cidade… não para dizer quanto falta para uma cota"* na da régua — e a segunda ainda se repetia por dentro. Cortado o que era pleonasmo: a frase da rua já **abre** com "Quanto falta subir não dá para dizer", então repetir isso no fim dela era redundância pura. **As duas frases continuam existindo**, e é de propósito — o `/rua` sai sem o bloco da régua e o `/nivel` sai sem o da rua, então cada uma tem de se bastar sozinha; o que não pode é as duas juntas dizerem o mesmo. Medido na mensagem real: **1.033 → 940 caracteres**, e "zero próprio" de duas para uma ocorrência. Teste trava a volta.

- [x] **O bot calava — e mentia — quando a cidade caía no nível BRUTO da rede estadual (18/09/2026).** Achado no teste de campo do pino em Brusque: a fonte municipal parou, o bot caiu no bruto da rede estadual (`1,31 m — SDC-SC Brusque`) e, no bloco da rua, a linha **"O rio está em X m — faltam Y m de subida" simplesmente sumiu**, sem uma palavra. A guarda que existia ali só cobria a cidade com MAIS DE UMA régua; com **zero** leituras municipais ela não disparava. Some o que mais importa na resposta — "a água chega em mim?" — e a ausência parece esquecimento, o mesmo defeito do aviso de cota (17/09) e da distância (18/09). **Pior:** o `/rua`, no mesmo instante, afirmava *"a cidade não aparece na fonte de tempo real que coletamos"* enquanto o bot **tinha** o número e o exibia no pino — frase falsa, que ensina que o projeto não cobre Brusque. Raiz única: ninguém distinguia "não há leitura" de "há leitura, com OUTRO zero". Agora os motivos saem de **uma função só** (`porque_sem_comparacao`), usada pelo pino e pelo `/rua`, com quatro casos: várias réguas, leitura sem número, só bruto estadual, e nenhuma leitura. Cinco testes; três reprovam sem o conserto.
- [x] **A régua municipal de Brusque não "parou": ela caiu junto com o portal antigo (corrigido em 19/09/2026).** **Fechado em 08/10/2026:** desde 03/10/2026 a leitura de Brusque vem da DCSC-00019, que é a mesma régua (`docs/BRUSQUE-DCSC-00019.md`). Na coleta de 08/10 às 03h16 UTC ela entrou com `usar_para_cota: true` (2,02 m às 00h16), então as cotas de rua de Brusque voltaram a ter o "faltam X m". A captura do portal novo com Brusque selecionada deixou de ser necessária. Eu escrevi aqui que *"a fonte municipal de Brusque parou em algum momento de 18/09"* e sugeri investigar queda do portal **ou** parada da estação. Estava errado: `comum._FALLBACK` mostra que Brusque era servida pela **mesma página da Defesa Civil de Itajaí** que saiu do ar — `^Brusque` → `itajai-mirim`/`brusque`. Não é estação parada, é **a mesma mudança de endereço**, e a causa é uma só para quatro cidades. O portal novo lista Brusque como município 2, mas o corpo capturado não revela o parâmetro da requisição. **Enquanto durar, as 338 cotas de rua de Brusque ficam sem o "faltam X m"** — a parte mais útil da resposta. Resolve: uma captura do portal novo com Brusque selecionada.
- [x] **`quilometros()` mostra "0,0 km" para quem está em cima da régua.** **Fechado em 08/10/2026:** resolvido em 19/09/2026 (item "`quilometros()` mostra metros abaixo de 1 km", acima): abaixo de 1 km sai em metros, e abaixo de 50 m sai "menos de 50 m" (`scripts/bot.py`). Visto em campo em Brusque: `Régua mais próxima: Brusque, a 0,0 km em linha reta`. Nenhum número fica errado, mas lê-se como quebrado — e na mesma mensagem a camada de rua fala em metros ("a 128 m") enquanto a régua fala em km. Trocar para metros abaixo de 1 km resolve as duas coisas. Decisão do Jefferson: é texto que o morador lê.

- [x] **Blumenau deixou de publicar a distância até a régua (18/09/2026, decisão do Jefferson).** O pino real no Centro dizia "Régua mais próxima: **Blumenau**, a **6,9 km** em linha reta" — medido até a **DCSC-00026**, que é estação de **CHUVA** (`tem_nivel_do_rio: false`) e não é a régua que deu o `2,60 m` da linha seguinte. Quem lia estava a algumas centenas de metros dessa régua. Agora sai `Régua mais próxima: **Blumenau**.` com a omissão **dita** — "A distância não sai: o projeto ainda não tem a coordenada desta régua" —, porque sumir calado é o mesmo defeito do aviso de cota consertado em 17/09: ausência parece esquecimento. **Declarativo, não hardcoded:** `coordenadas_sao_da_regua: false` no cadastro, com o motivo; **ausência do campo mantém a distância**, porque nas outras cidades não há prova de que o pino não seja a régua e tirar de todas removeria informação boa. Fora da bacia o número continua: a 60 km, 7 km de erro não mudam decisão nenhuma. Quatro testes; um reprova sem o conserto.
- [x] **⚠️ Tirar a distância NÃO conserta a ESCOLHA da cidade.** **Fechado em 08/10/2026:** consertado pela coordenada real da régua, que entrou em 06/10/2026 (Ponte Adolfo Konder, −26,9186, −49,0656). Recalculei com os mesmos números de antes: o ponto de cada bairro sai das duas distâncias medidas (até o pino velho, −26,9224, −49,1354, e até Gaspar). Nos dois pontos possíveis de cada bairro, a margem para o bot errar a cidade passou a ser de **6,6 a 7,6 km** em Ponta Aguda, **6,6 a 7,8 km** na Glória e **7,5 a 8,7 km** em Vorstadt. Antes eram 0,7, 1,8 e 2,5 km. Precisa ficar escrito para ninguém dar o assunto por encerrado: `cidade_mais_proxima` continua saindo da mesma coordenada errada. Medido nos 20 bairros: **Ponta Aguda fica a 8,2 km do pino de Blumenau e a 8,9 km do de Gaspar** — 700 m de margem para o bot responder **Gaspar** a um morador de **Blumenau**. Da Glória (7,9 × 9,7) e Vorstadt (7,4 × 9,9) atrás. O que resolve é a coordenada real da régua, não outra mudança de texto.

- [x] **O pino foi ao ar e passou nas quatro situações que existem (18/09/2026).** Teste de campo do Jefferson, pelo Telegram, contra a VPS — não mais contra o cadastro aqui. Cota de rua perto (Brusque); levantamento na região mas não na esquina (Brusque, 330 m); cidade sem cota com coordenada (**Blumenau**: só a camada da cidade, com a faixa nova dizendo `Abaixo da primeira cota (Observação: 3,00 m)` sob `2,66 m — Blumenau (AlertaBlu)`, e sem o falso "mais de uma régua", porque o `resgate_de` juntou primária e resgate); e **fora da bacia** (60,1 km: recusa dar número e diz a distância).
- [x] **Rodapé curto para quem está fora da bacia (18/09/2026).** O teste de campo expôs: a 60,1 km da régua mais próxima o bot recusava o número — certo — e logo abaixo mandava seguir o **AlertaBlu**, que é o sistema de Blumenau, e a **Defesa Civil de SC**, que pode nem ser o estado de quem perguntou. Fora da bacia as duas não são ressalva, são ruído, e vinham DEPOIS de o corpo já ter dito "Procure a Defesa Civil do seu município" — repetindo a frase e alongando justamente a resposta que devia ser a mais curta. Agora sai só `Isto não é alerta oficial. Emergência: 199.` **O que não saiu, e por quê:** o 199 é nacional e vale onde a pessoa estiver, e "não é alerta oficial" é a frase que o projeto inteiro carrega — encurtar não pode virar tirar a ressalva. **Não mudou** o rodapé de quem está dentro (que é justamente quem precisa do AlertaBlu) nem o de coordenada ilegível (aí não se sabe onde a pessoa está, então não dá para decidir que o AlertaBlu não serve). Três testes travam as três metades.

- [x] **`regua_das_cotas` de Blumenau preenchido (18/09/2026).** Tirou Blumenau do aviso do validador (4 → 3 cidades). A resposta honesta não era o campo `regua`: **a fonte não nomeia a régua**. O `static/data/nivel_oficial.json` publica UMA escala (`condicoes`) e UMA série (`niveis`) sob `fonte: "AlertaBLU"`, sem identificar o ponto — lido no bruto, não deduzido. O que **está** provado é o que importa, e é por MEDIÇÃO: `conferir_par_regua.py` registra que a página da Defesa Civil de Itajaí (nossa primária) e o AlertaBlu (nosso resgate, dono das cotas) cobrem a **mesma régua**, mediana +0,065 m e máximo +0,245 m — é desse número que saiu a `TOLERANCIA_M` de 0,10 m do script. É isso que sustenta o `cotas_verificado: true`, não o nome.
- [x] **"Ponte Adolfo Konder" não tem fonte, e o site mostra esse nome ao morador.** **Fechado em 08/10/2026:** a Prefeitura de Blumenau/Defesa Civil confirmou em 06/10/2026 que a régua é a da Ponte Adolfo Konder, na Beira-Rio, com a coordenada (`estacoes.json`, `coordenadas_fonte`; CLAUDE.md, "Posição das réguas no mapa"). Era a pergunta que este item deixava em aberto. Achado ao preencher o campo acima. O nome entrou no **primeiro commit** do projeto (`c741f65`), sem fonte citada, e nenhuma publicação da Defesa Civil de Blumenau no repositório o usa para a régua do tempo real. Pior: dentro do repositório ele aparece ligado à série do **CEOPS/FURB** (`enchentes.json`, set/2011, 13,00 m), que está na **referência IBGE** — o outro lado exato da REGRA BLOQUEANTE. Escrevê-lo como régua das cotas seria vínculo por NOME entre referências diferentes, que é o que o Salseiro custou em Vidal Ramos e a "Ponte Estaiada" custou em Brusque. **Não mexi no campo `regua` nem na legenda do site** (`referencias.ts` e seus testes dizem "Alturas na régua de Blumenau (Ponte Adolfo Konder)") — trocar nome que o morador lê é decisão tua. Corrigido só o que era demonstravelmente falso: `docs/cotas-municipais/blumenau.md` declarava "Ponte Adolfo Konder · ANA 83800002 · DCSC-00026" como se fossem a mesma coisa, e a **DCSC-00026 é `Meteo`, não mede nível de rio**. Resolve de vez: perguntar à Defesa Civil de Blumenau o nome e o local da régua do `nivel_oficial.json`.
- [ ] **`cotas_verificado` de Rio do Sul: AUDITADO em 04/10/2026, segue `false`. Conclusão (b): não está pronta, mas falta pouco.** Pela decisão do Jefferson de 04/10 (*"conferir amostra, fonte e referência da camada atual; até lá, manter false"*), a auditoria está em `docs/AUDITORIA-COTAS-RIO-DO-SUL-2026-10-04.md` e se reproduz com `scripts/auditar_cotas_rio_do_sul.py`, que só lê (20 testes).
  - **Base:** pacote JS do portal municipal guardado na rodada 7 (`index-DyPsDK0O.js`, sha256 conferido com o manifesto).
  - **Amostra:** 30 de 30, com semente 20261004.
  - **Censo:** 555 × 555, 554 iguais ao centavo, zero duplicata.
  - **Referência:** a fonte declara *"Cotas em metros na régua da Ponte Dom Tito Buss"*. O portal compara as ruas com a sua estação de referência sem deslocamento e soma −0,17 m à estação estadual "SDC-SC Rio do Sul".
  - **O que falta:**
    - **(1) Visconde de Cairu**, decisão tua: o cadastro tem 19,01 como mínima, vinda da NSC, e o pacote oficial traz `min: null, max: 19,01`. Foi por esse `null` que o importador perdeu a rua em 31/08.
    - **(2) Bruto com hash** de `reference_station_id`/`is_reference` = `f6360951`, a estação que lemos. Hoje isso está só em anotação de 03/09 e 09/09. Caminho: a captura do Actions, com alvo novo, decisão tua.
    - **(3) Pergunta à COMPDEC**, no ofício das quatro escalas: o zero do sensor é o da régua física das cotas? Quando a tabela foi levantada?
  - ⚠️ **Achado:** hoje a chave não acende cor de rua em lugar nenhum, porque as 555 não têm coordenada. O que ela cala é a faixa do bot. A aba "Minha rua" e o `/rua` já comparam as ruas com o nível mesmo com `false`.
  - **Texto anterior, que motivou a auditoria:** "`cotas_verificado` de Rio do Sul parece vencido." Está `false`, e por isso as 555 cotas de rua aparecem sem estado no mapa e a faixa nova do bot cala a cidade. Mas o motivo do `false` acabou em 09/09/2026: a leitura foi trocada para a Ponte Dom Tito Buss da Asthon, e `fonte_cotas` diz que as cotas 4,50/5,50/6,50 são o `band_thresholds` **dessa mesma estação** — `regua` e `regua_das_cotas` hoje são o mesmo nome. Virar `true` acende estado em 555 pontos de rua e liga a faixa no bot: é decisão tua, não efeito colateral de quem passou por perto. O que falta para decidir é uma medição no mesmo instante, que é o que `conferir_par_regua.py` faz.

- [x] **O bot dava o número da cheia sem dizer o que ele significa (18/09/2026).** Achado testando o pino de Blumenau contra o cadastro real: com o rio em **8,40 m** — 40 cm acima do **Alerta Máximo** —, o pino (e o `/nivel`) respondiam `8,40 m — Blumenau, há 10 min` e mais nada. Só informa quem já sabe de cor que 8,00 m é Alerta Máximo em Blumenau; quem não sabe lê um número. E o **mesmo bot** já sabia: o caminho do AVISO escreve "🔴 Blumenau chegou à cota de Alerta Máximo", e o site pinta por faixa desde sempre — quem **perguntava** recebia menos que quem esperava sentado. Agora a faixa sai junto do número, com o nome que a FONTE dá ("Alerta Máximo", não "Emergência") e a cota. Abaixo de tudo, nomeia o primeiro degrau ("Abaixo da primeira cota (Observação: 3,00 m)") e **não** põe bolinha verde: selo de segurança colado num número, não. Quatro travas, reusando as que já existiam em vez de refazê-las: `cotas_verificado` (a trava nº 1 de `cotasNoMapa.ts`, que o mapa aplicava e o bot não tinha), uma régua só, `nivel_plausivel` e cotas existindo. Passam **cinco** cidades — Ascurra, Indaial, Blumenau, Gaspar, Brusque; **Rio do Sul fica de fora** — mas ⚠️ **a razão que escrevi aqui e no PR #368 estava vencida** (corrigido em 18/09/2026): eu disse "cota da Ponte Dom Tito Buss com leitura da Estação MKS, 88 de 88 leituras acima da atenção", que é o retrato de **04/09/2026**. Em **09/09/2026 isso foi consertado**: a MKS saiu da coleta e a leitura passou a vir da própria Ponte Dom Tito Buss pela Asthon, a dona das cotas (`coleta_asthon.py`). Hoje `regua` e `regua_das_cotas` de Rio do Sul são o MESMO nome. O que silencia a cidade é `cotas_verificado: false` — e a trava funciona como devia, só que o meu motivo era história, não presente. Oito testes travam isso, quatro deles reprovam sem o conserto.
- [x] **Blumenau tem `cotas_verificado: true` e `regua_das_cotas` vazio.** **Fechado em 08/10/2026:** preenchido em 18/09/2026 (item "`regua_das_cotas` de Blumenau preenchido", acima). Desde 07/10/2026, Blumenau também tem `regua_das_cotas_id`. O validador não avisa mais nada sobre Blumenau. O validador já avisa (é um dos 14) que Blumenau, Ilhota, Rio dos Cedros e Taió pintam cor no mapa sem declarar de qual régua são as cotas. A faixa nova do bot herda exatamente esse par: ele é o que o mapa já usava, então nada piorou, mas Blumenau é a maior cidade do projeto e o par dela está declarado sem estar nomeado. Preencher `regua_das_cotas` com o nome que o AlertaBlu/Defesa Civil dá, ou registrar por que não se sabe.
- [x] **O pino de Blumenau, no resto, respondeu certo (18/09/2026).** Conferido rodando a função real contra o cadastro real, não por leitura de código: a camada de rua **não abre** (as 2.023 cotas de Blumenau não têm coordenada) e o aviso "nenhum ponto levantado na sua esquina" **também não sai**, porque a cota com coordenada mais próxima está a dezenas de km — as duas coisas certas, pelo motivo certo. A resposta não começa em branco. Primária e AlertaBlu chegam juntas como **uma** régua (`resgate_de`), sem o falso "esta cidade tem mais de uma régua, com zeros diferentes". E a linha "Inundação histórica: 8,50 m", removida ontem, não voltou. **O que o teste NÃO cobre:** mandar o pino de verdade pelo Telegram — só o Jefferson pode.
- [x] **O pino de Blumenau mede a distância até uma estação de CHUVA.** **Fechado em 08/10/2026:** desde 06/10/2026 o pino é a régua (`coordenadas_sao_da_regua: true`), e a DCSC-00026 ficou só para a chuva. As margens recalculadas estão no item "Tirar a distância", acima. No Centro, a resposta diz "Régua mais próxima: Blumenau, a **6,9 km** em linha reta" — e a régua que dá aquele número fica a algumas centenas de metros dali. A `coordenadas` de Blumenau é a da DCSC-00026, tipo `Meteo`, que não mede nível; a fluviométrica da ANA está a 6,93 km. Já era conhecido (`pino_nota`, `LONGE_ACEITO`) como decisão registrada do Jefferson — **não foi mexido**. O que esta sessão acrescenta é o efeito medido, que ninguém tinha medido: dos 20 bairros testados, **Ponta Aguda fica a 8,2 km do pino de Blumenau e a 8,9 km do de Gaspar** — 700 m de margem para o bot passar a responder Gaspar a um morador de Blumenau. Da Glória (7,9 × 9,7) e Vorstadt (7,4 × 9,9) vêm logo atrás. Com o pino na régua real, nenhuma dessas margens existiria.

- [x] **Blumenau dizia que sua inundação histórica é 8,50 m (17/09/2026).** A tela e o bot escreviam isso para o morador. Medido contra o `enchentes.json` do próprio repositório: dos **117 registros** de Blumenau com pico, **101 (86%) ficam acima de 8,50 m**, e o maior é **17,10 m** (1880) — 1983 deu 15,34 m, 2011 deu 12,80 m. O número é a **cota de inundação urbana** da Ponte Adolfo Konder (faixa de 8,00–8,50 m em `docs/cotas-de-ruas.md`), outra grandeza, na chave errada. Erro para o lado que TRANQUILIZA. Saiu de `cotas_m` para `cotas_divergencias`; **não** virou `inundacao` (a faixa que pinta), porque a Defesa Civil de Blumenau não declara esse degrau. Trava nova: `valida_marca_historica` avisa quando uma `inundacao_historica` fica abaixo de um pico registrado da mesma cidade — aviso e não erro, porque o caso legítimo é a cheia nova superar a marca.
- [x] **O vigia chamava commit de documentação de "versão antiga" (17/09/2026).** Um PR só de `docs/` fazia o aviso dizer que o cron rodava código velho — e rodava exatamente o mesmo. A distância continua no detalhe, mas só vira problema quando algum arquivo pendente executa na máquina: `scripts/` e `data/` contam, `docs/` e `.md` não; lista de arquivos indisponível MANTÉM o alarme. Alarme crônico é esconderijo, como Indaial já provou aqui.
- [x] **O pino do Telegram omitia que existe levantamento por perto (17/09/2026).** No centro de Brusque a camada de rua não saía — o ponto levantado mais próximo está a **330 m** e o limite de uso é 300 —, e a resposta ficava idêntica à de uma cidade sem levantamento nenhum. Agora diz que existe e a que distância, sem usar a cota. Teto de 2 km para a frase não virar ruído. **Falta o teste de campo**: mandar o pino pelo Telegram de Brusque, Blumenau e de fora da bacia.
- [x] **As notas de cota escreviam metro com ponto (17/09/2026).** "Alaga a partir de 8,69 m" e, duas linhas abaixo, "chegou a 8.96 m" — 556 registros (338 Brusque, 218 Rio do Sul) assim desde a importação. Importadores passam a formatar com vírgula; teste trava a volta.
- [x] **Gaspar: a ponte funciona; quem parou foi a estação (17/09/2026).** Primeiro silêncio real com o relé montado, e ele separou as duas coisas. Tarefa agendada no PC rodando de 15 em 15 min sem falhar, portal respondendo, SSH entregando — e a última leitura publicada é de **16/09 às 17h24** (1,75 m), a MESMA que a ponte entregou às 19h28. O teto de 3 h recusou, Gaspar saiu do `ultimo.json` e o mapa a devolveu ao cinza, que é o comportamento certo. O log do relé passou a dizer o motivo e a idade em vez de "sem leitura recente e válida". Ver `docs/gaspar-ponte-pc.md`.
- [ ] **Gaspar: a estação tem cadência declarada?** Sem isso ninguém sabe se 25 h sem publicar é defeito ou rotina de rio baixo — e portanto não dá para decidir quando o silêncio dela merece um telefonema. Pergunta para a Defesa Civil de Gaspar, na mesma conversa da liberação do IP `65.108.154.111`, que tiraria o PC do caminho. **Medição nova em 19/09/2026 (auditoria pelo Chrome):** a estação 21 publicou **1,45 m às 18h01 de 19/09**, contra **1,32 m às 18h03 de 18/09** — **23h58** entre os dois carimbos observados. Isso **não** prova cadência diária: prova que duas observações caíram quase no mesmo horário de dois dias, e leituras intermediárias podem ter existido e passado. A cadência continua não declarada na página, e o acesso pelo IP da VPS (`65.108.154.111`) **não foi retestado** — a página abrir no PC não comprova liberação do IP.
- [x] **Gaspar responde fora da VPS: coletar pelo GitHub Actions? — SIM, decisão do Jefferson (04/10/2026); código pronto, falta ligar.** `.github/workflows/coletar-gaspar.yml` roda `scripts/gaspar_actions.py` de 15 em 15 min. A ordem é robots.txt (recusa ou 5xx = não pede), depois um pedido à estação 21 com o User-Agent do projeto e timeout de 10/30 s. O resultado vai para o branch órfão `coleta-gaspar` (`gaspar.json` + HTML bruto com sha256), **só quando a leitura muda**. Leitura com mais de 3 h sai como aviso amarelo, sem renovar a medição. Falha deixa o job vermelho, guarda o diagnóstico como artefato e abre ou atualiza a issue "Coleta de Gaspar pelo Actions falhando", que fecha sozinha quando a coleta volta. A VPS lê o arquivo pelo raw.githubusercontent.com no `coleta_niveis.py`, com a validação da ponte do PC sem o teto de 30 min da consulta, e fica com a medição mais recente entre PC e Actions. Operação em `docs/gaspar-ponte-pc.md`. **Falta, à mão:** (1) merge no `main`, porque o agendamento só vale no branch padrão; (2) conferir em *Settings → Actions → General → Workflow permissions* se o token pode escrever (o fluxo pede `contents: write` e `issues: write`) e disparar uma vez por *Run workflow*; (3) atualizar a VPS (pull em `/opt/enchentes-vale-itajai`) para o `coleta_niveis.py` passar a ler o branch; (4) decidir se a tarefa agendada do PC continua como reserva. Não resolve a cadência: a estação 21 continua publicando com horas de atraso por conta própria. Texto original: **Gaspar responde fora da VPS: coletar pelo GitHub Actions? — decisão do Jefferson (28/09/2026).** A captura de 28/09 (`docs/CAPTURA-FONTES-2026-09-28.md`) alcançou a tabela e a estação 21 com HTTP 200 e robots.txt permitindo, enquanto a VPS dá timeout desde 31/08. O coletor leu 1,84 m, mas medido cinco horas antes: a estação publica com atraso por conta própria. Rodar a coleta de Gaspar no Actions resolveria o acesso, não a cadência.
- [x] **Indaial: o coletor não consulta o robots.txt que a captura respeitou — agora consulta e obedece, decisão do Jefferson (04/10/2026).** `coleta_indaial.py` pede o robots.txt de `docs.google.com` antes de cada coleta. O caminho é proibido se qualquer uma de três leituras o proibir: a do projeto (`robots_permite`, a mesma da captura), a do `urllib.robotparser` e uma com os curingas `*`/`$`. Proibido, o documento **não é baixado**, o log diz "bloqueado por robots.txt …; usar captura manual autorizada ou outra fonte pública" e a função devolve lista vazia sem derrubar as outras cidades. robots.txt sem resposta conta como recusa. Sem contorno: nem outro User-Agent, nem outro endereço do documento (teste trava). Como a captura de 28/09 viu a recusa, a régua dos fundos da Celesc **deixa de vir ao vivo** depois que a VPS for atualizada. Por isso ela entrou em `ESTACOES_APOSENTADAS` do vigia, com o motivo. A régua automática da cidade continua sendo a DCSC-00006, estadual. **Falta:** captura manual autorizada pela Defesa Civil de Indaial ou outra fonte pública que o robots.txt libere. Daqui não deu para reler o robots.txt de hoje (o proxy das sessões recusa `docs.google.com`). Texto original: **Indaial: o coletor não consulta o robots.txt que a captura respeitou (28/09/2026).** O robots.txt de `docs.google.com` recusa o caminho de exportação que `coleta_indaial.py` pede. A captura não pediu; o coletor pede. Decidir se o coletor passa a respeitar, ou se o documento compartilhado pela Defesa Civil é caso de permissão explícita.
- [x] **Ituporanga: a página da prefeitura parou em 25/09 07h (28/09/2026).** Duas leituras por dia, e a última tinha três dias na captura: 2,05 m no Centro, com o rótulo "Alerta" da própria página. Régua sem nome e sem vínculo provado com a ANA; nada entra no cadastro. **Fechado em 08/10/2026:** a página voltou a atualizar (leitura de 08/10 07:00, 2,04 m) e agora é lida pelo Actions a cada 30 min (`coletar-ituporanga.yml`); boletim parado passa a sair como aviso amarelo no run e como "antiga" na tela, sem número como atual. A régua continua sem cor e fora do cadastro (`docs/ITUPORANGA-CENTRO.md`).
- [ ] **C24 reescrito em 19/09/2026 — porque ele perguntava o que o Cemaden JÁ respondeu.** **Aprovado em 21/09/2026.** Não é e-mail: é pedido de acesso à informação, registrado no Informa.BR com o login do Jefferson — o texto está pronto para colar em `docs/oficios-prontos.md`; anotar aqui o protocolo quando registrar. Pedido NOVO ao Cemaden (não recurso: o `01217.006547/2026-93` pediu a relação com coordenadas e foi respondido) sobre as duas hidrológicas da bacia — `421320321H` em Pomerode, operacional, a **860 m** da DCSC-00007 que está em `SUSPEITAS`, e `420290901H` em Brusque, inativa e que NÃO é a DCSC-00019. **O que mudou:** a auditoria abriu a resposta de 10/09 (Concluída, *Acesso Concedido*, 14h34, um anexo) e ela declara mais do que a planilha — as PCDs hidrológicas **têm sensor de chuva e de nível**, transmitem a cada **10 min com chuva** e **1 h sem chuva**, em **UTC**, dados brutos com falhas, e o histórico programático se pede por **ped@cemaden.gov.br**. Os itens 1 e 2 do rascunho perguntavam *variável* e *frequência* como se nunca tivessem sido respondidas; agora perguntam a **aplicação àquela estação**, a unidade e a referência do nível, e se a orientação do webservice (dada no contexto **pluviométrico**) vale para o **nível**. O repositório tratava a resposta como se fosse só a planilha — era falso, e está escrito em `docs/rede-observacional-cemaden.md`. Texto em `docs/oficios-prontos.md`. **Não protocolado**: não aparece na listagem federal.

- [x] **Brusque: cinco cheias que a régua da ANA (83900000) registrou e o cadastro não tinha — ENTRARAM por decisão do Jefferson (22/09/2026, "Sim, entram as cinco cheias de Brusque").** Registros com a leitura das 07h/17h em `pico_m`, `confianca: alta`, sem a chave `referencia` (como os outros 23 de Brusque; zero da ANA dito na nota) e `pendencia` de crista não medida; Brusque passa de 23 para 28, o cadastro de 271 para 276. Texto original da pendência: Leituras de 07h/17h, piso da crista, no zero da ANA (= municipal em 2019–2021): **out/2015 ≥ 7,72 m** (média do dia 7,56 — maior que nov/2023 e ausente), **out/2001 ≥ 7,45**, **dez/1978 ≥ 8,00**, **nov/1961 ≥ 7,89**, **jul/1983 ≥ 7,54**; mais treze corridas entre 6,0 e 7,0 m. Tabela completa em `docs/HIDROWEB-MIRIM-2026-09-22.md`. Só entram por decisão, com fonte HidroWeb, `referencia` e `confianca` a definir, e a nota de que 07h/17h não é crista.
- [x] **Mirim: elos `vidal-ramos → brusque` e `botuvera → brusque` — EM ESTUDO, decisão do Jefferson (04/10/2026).** Entraram em `transito.json/trechos_experimentais`, sem horas_min/horas_max, fora de `trechos` (o que site, bot e chat leem). Vidal Ramos: indício ≈ 6–8 h, uma medição (7,5 h em 15/12/2020, piso). Botuverá: nenhuma medição com hora. Faltam 3 cheias pareadas com hora em cada um; a tela diz "dados insuficientes". Evidência de 22/09 em `docs/HIDROWEB-MIRIM-2026-09-22.md`.
- [ ] **HidroWeb: quatro erros de digitação na instantânea de Salseiro e sete em Brusque, sem flag na exportação (22/09/2026).** **08/10/2026:** C34 rascunhado para hidro@ana.gov.br (`docs/oficios-prontos.md`), com os 13 valores (Salseiro, Botuverá-Montante e Brusque) e a pergunta sobre a 83900000 depois de 03/2022. Está como rascunho no Gmail, não enviado. 3 145, 434, 1 140 e 167 165 cm em Salseiro; 1 047, 912, 1 444, 1 347, 1 204, 994, 775 em Brusque. A consistência da ANA os corrige na média e os deixa na leitura; quem exportar a instantânea os herda. Vale um e-mail a hidro@ana.gov.br com a lista? Decisão do Jefferson. A série da 83900000 **para em 03/2022** no HidroWeb com `Operando: 1` no inventário.

- [ ] **Chat local: contar as perguntas que ele não entende — APROVADO em 04/10/2026, código pronto e DESLIGADO; falta o Jefferson criar o KV na Cloudflare.** Decisão: *"Contar somente evento agregado (…) Não guardar texto integral, IP, localização precisa, nome, telefone ou identificador persistente. Oferecer exclusão/opt-out e definir retenção curta."* Feito: evento com cinco chaves e nenhuma outra (`categoria`, `motivo` de lista fechada — `sem_intencao`/`faltou_cidade`/`faltou_ano` —, `cidade` só do cadastro e só citada, `dia` sem hora, `versao` do build); o motor marca `falha` sem tocar no texto; Pages Function `web/functions/api/chat-nao-entendi.ts` valida o esquema fechado e soma 1 num contador `dia|categoria|motivo|cidade` no KV com **TTL de 90 dias**, sem ler IP nem cabeçalho; o site só envia e só mostra a opção "Contar as perguntas que o chat não entender" quando o endpoint diz `contando: true`; padrão marcado (opt-out), desmarcado com Não Rastrear/GPC ou sem armazenamento; sem fila no aparelho, uma tentativa por evento, teto de 10 por página; o service worker não se mete em `/api/…`. Travas em `telemetriaChat.test.ts` e `telemetriaChatEndpoint.test.ts`. **Para ligar:** conferir o *Root directory* do projeto Pages (a pasta está em `web/functions/`, supondo `web`), criar o namespace `enchentes-chat-nao-entendi`, ligar com o nome `CHAT_NAO_ENTENDI` e publicar de novo — passo a passo em `docs/PUBLICACAO-E-ACESSO.md`, "Contagem do chat"; o que conta e como ler em `docs/TELEMETRIA-CHAT.md`.
- [ ] **Rio do Sul, mai/2018: mês duvidoso, mantido em maio com confiança baixa (decisão do Jefferson, 22/09/2026).** As quatro estações do INMET marcaram 29–69 mm no mês, nenhum dia acima de 28 mm — não sustentam 114,6 mm em 4 dias. Candidato forte: set/2018 (133 mm em Ituporanga em 31/08–03/09; o Atlas registra inundação em Rio do Sul em 04/09/2018; a tabela municipal não tem set/2018). Fecha com a série da ANA em Rio do Sul ou com a Defesa Civil municipal. A nota está no registro e o chat a mostra.

- [x] **Sétima rodada: o que ficou para decisão do Jefferson (02/10/2026).** **Decidido e aplicado no mesmo dia:** (1) Blumenau 12/10/2023 = 10,76 m (o 10,61 do g1 virou divergência); (2) Brusque 1984 = 10,30 m (o 10,5 virou divergência); (3) Ascurra 01/09/2026 = 10,13 m às 05:10, DCSC-00003; (4) Gaspar e Indaial ficam fora da série, em `data/eventos-pendentes-regua.json`. O item (5), a pergunta à FURB, foi respondido em 02/10/2026 e encerrado em 03/10/2026 (sem mais perguntas ao Prof. Cordero). Texto original: (1) Blumenau out/2023: adotar 10,76 m da lista oficial (12/10) no lugar de 10,61 (g1, sem original)? (2) Brusque 1984: o 10,30 m, hoje divergência, ganhou fonte da Defesa Civil (O Município, duas matérias); o adotado é 10,5. (3) Ascurra 01/09/2026: a ND bate com a crista da DCSC-00003 (10,13 m) — segue fora até a decisão, como o `CLAUDE.md` manda. (4) Gaspar 09/10/2023 (7,09 m às 7h50, boletim) e 09/09/2011 (9,42 m, CEOPS), e Indaial 04/10/2023 (5,75 m): cidades toda em `régua`, então um registro sem referência para a comparação no site — mesmo caso de Gaspar 2013. (5) Pergunta à FURB — **C25 enviado em 02/10/2026 12:30 BRT para cordero@furb.br; respondido parcialmente no mesmo dia (set/2011 = régua 12,60 · IBGE 12,80 · GPS 13,00; "antes era somar 20 cm para o IBGE"; houve troca de régua com 40 cm, sentido a confirmar; ele tem a série e vai enviá-la). Seguimento enviado em 02/10/2026 12:44 BRT: respondeu "IBGE" (a Tabela 4 está em régua antiga + 0,20 m, como o rótulo dos 72 registros) e prometeu a tabela; o sentido e a data da troca de 40 cm seguem sem resposta; regra bloqueante mantida — ver `docs/fontes-academicas.md`** — com três itens novos: unidade e zero da série da ANA 83800002 em 1983 (diário de 1519 em 09/07/1983 não cabe sob uma crista de 15,14 m), o que "40 cm a menos" (Cordero, Salvador, Refosco) significa em leitura de régua, e desde quando a lista do AlertaBlu deixa de ser a Tabela 4. Detalhes em `docs/PICOS-FALTANTES.md` §14.
- [x] **Gaspar 23/09/2013, 8,03 m, e Ituporanga 22/09/2013, 5,82 m — CADASTRADOS COM RESSALVA, decisão do Jefferson (04/10/2026).** Entraram com `referencia: null` (a nota da Autoridade Portuária não declara régua), sem hora e com confiança baixa. Ficam fora da comparação com o nível de agora e da previsão; a tela diz que um pico ficou de fora (o `cenarioAnterior` atual continua comparando os outros). Ituporanga: não é a ANA 83250000. **Falta:** confirmar a régua com a Defesa Civil de cada cidade.
- [ ] **Taió: a tabela do Estudo Socioambiental parece ter deslocado um ano (27/09/2026) — marcado em 04/10/2026, sem correção.** O registro de jun/2013 mantém o ano impresso e a nota visível abre com "POSSÍVEL ERRO DE ANO"; o 9,53 m do Orli segue em `divergencias`. O 9,38 m que a tabela dá para "jun/2013" é o 9,38 m que o Orli (2017) dá para 2014 e que a ANA marcou às 17h de 09/06/2014. Corrigir só com outra fonte independente ou errata oficial (Defesa Civil de Taió).

- [ ] **INMET: pedir o ACT — SIM, decisão do Jefferson (04/10/2026); C31 ENVIADO em 04/10/2026 a diretor@inmet.gov.br, aguarda resposta** (`docs/oficios-prontos.md`). Pede documentação, formatos, limites e condições de uso, e pergunta se há caminho sem pessoa jurídica. Até a resposta, só os canais públicos (BDMEP e a tabela do portal). Contexto: a LAI C8 respondeu que a API só abre para instituições com Acordo de Cooperação Técnica, por ofício à Direção (`diretor@inmet.gov.br`) e reunião (`docs/LAI-INMET-2026-09-22.md`); o BDMEP de 2006–08/2026 já foi baixado e está em `docs/INMET-CHUVA-2026-09-22.md`. **Falta:** a resposta do INMET.

- [ ] **O Fala.BR migrou para o Informa.BR, e os dois protocolos federais foram conferidos (19/09/2026).** Pedidos e histórico saíram de `falabr.cgu.gov.br` para **`informabr.cgu.gov.br`**; é lá que o C24 se registra. Estado dos dois, lido com login do Jefferson no navegador (a listagem sem filtros mostra **dois** pedidos, e portanto o C24 não foi protocolado): **INMET `21210.009435/2026-61`** — situação **Cadastrada**, responsável **MAPA**, **prazo 22/09/2026**; cadastrado em 01/09 às 23h53, reclassificado em 02/09 às 09h53 para o subassunto de redes de observação; **sem resposta nem prorrogação** no histórico. **→ Respondido em 22/09/2026, no prazo** (ver Concluído e `docs/LAI-INMET-2026-09-22.md`); deve constar agora como *Concluída, Acesso Concedido* — conferir na próxima consulta logada. **Cemaden `01217.006547/2026-93`** — **Concluída**, *Acesso Concedido*, resposta em 10/09 às 14h34. A tela oferece recurso até **21/09/2026 23h59**, e isso **não obriga a recorrer** nem transforma o C24 em recurso: é o mesmo texto automático que já tinha sido lido errado uma vez e desfeito no rascunho do C24.

- [x] Monitor: camadas manuais de vias alagadas de Itajaí em outubro/novembro de 2023 (555/409 trechos), com fonte e indicação histórica. Sem vínculo automático com réguas. Ver `docs/vias-historicas-2023.md`.
- [x] Blumenau: consultar o AlertaBlu em cada coleta, eliminando a espera de 60 minutos pela fonte intermediária. Preservar horários e escolher a leitura mais recente da mesma régua. Requer atualizar a VPS após merge; a cadência da fonte e do cron ainda limita a atualização.
- [x] Varredura do navegador (`npm run varredura`, na CI): descobre as rotas a partir do início e abre cada uma no celular e no desktop, sem rede externa; mexe em zoom, menu de cidades, painel, reprodução, fundos, camadas, toque e arrasto do Monitor; nas telas, "Ver detalhe" por teclado, busca "minha rua", réguas e mapa de manchas de Itajaí, Ascurra municipal, rota inexistente. Com `DADOS=` aponta para os JSONs do `tempo-real` e exercita mapa colorido e reprodução de 24 h.
- [x] **Os sete `NaN` ao trocar de cidade eram do `<Brush>` da linha do tempo, não do gráfico de picos.** A pendência culpava o componente errado. O `<Brush>` recebe só `startIndex` por prop e guarda o `endIndex` em estado interno; trocando de cidade sem recarregar, o React reaproveita a instância e o `endIndex` da cidade anterior sobrevive — incoerente com a série nova, o intervalo vira negativo e o recharts escreve `NaN` em `x`/`width` do slide e `x1`/`x2` das alças. Conserto: `key={cidade.id}` no `LineChart`, que remonta ao trocar de cidade e deixa o arraste do morador de pé nas re-renderizações normais. A varredura ganhou o passo **"trocar de cidade sem recarregar não escreve NaN no gráfico"**, que vigia o `setAttribute` (o defeito some no quadro seguinte e nenhum teste de DOM o pegaria): sem o `key` ele acusa os 7 atributos e nomeia o `recharts-brush`.
- [x] `web/src/componentes/PainelPrevisao.tsx` não é usado por nenhuma tela desde que a previsão de chegada saiu da interface. Decidir: apagar ou religar quando a previsão v1 voltar. **Apagado em 21/09/2026 por decisão do Jefferson** (continuava desligado e sem consumidor; volta do git se a previsão v1 voltar).
- [x] Busca "minha rua": mostra as 12 que alagam com o rio mais baixo e diz quantas ficaram de fora ("de 1.848 encontradas. Escreva mais do nome…"). A lista já vinha ordenada pela cota mais baixa, então o corte preserva quem está em risco antes. No celular, a lista de "Rua" em Blumenau caiu de ~520 telas de rolagem para 4. Teste trava o corte e a ordem (`cotasRuas.test.ts`).
- [x] Ofício C12 respondido pela EPAGRI/CIRAM em 15/09/2026: chegaram os **três Avisos Hidrológicos de nov/2023** (o 03 de 19/11 era o que faltava) e cinco notas hidrometeorológicas. A fonte declara por escrito que **aviso é instantâneo do horário da coleta, não pico do dia** — comprovado no repo: em Taió/nov-2023 o maior valor dos avisos é 10,18 m e o pico da telemetria é **10,32 m**, nove horas antes; em Taió/mai-2022 a diferença chega a **1,12 m**. Os três valores de Taió nos avisos batem **ao centímetro** com a série da ANA, o que confirma a procedência. Nada entrou em `enchentes.json`. Ver `docs/RESPOSTA-EPAGRI-C12-2026-09-15.md`.
- [x] Telemetria da ANA de **nov/2023** baixada na VPS em 15/09/2026 (83300200, 83800002, 83360000, duas janelas cada). ⚠️ **Correção:** eu havia escrito aqui que nov/2023 "não tem nenhum registro" — **falso**, tem seis (Blumenau 9,14 m, Rio do Sul 13,04 m e quatro de Brusque); a verificação que gerou a frase lia uma chave que não existe no JSON. O que a telemetria trouxe está em `docs/ANA-API-2026-09-08.md`, "Quinta rodada": Rio do Sul com crista **dentro de um apagão** (13,14 m é piso), José Boiteux com pico limpo de **4,93 m**, e Blumenau **sem uma única cota** na janela.
- [x] **Rio do Sul, nov/2023 — decisão do Jefferson em 15/09/2026: aplicado.** Os **13,04 m** do Portal GCD (régua do município) continuam adotados; os **13,14 m** da estação da ANA entraram em `divergencias`, com a ressalva escrita de que são **piso, não crista** — a telemetria apagou por 3 h 45 em volta do pico. Mesmo mecanismo da decisão (b) em Taió/out-2023, porque o zero das duas réguas não foi conferido.
- [ ] **Blumenau parou de transmitir NÍVEL entre mai/2022 e nov/2023**, muito antes da desativação de 04/04/2026 que a tabela da EPAGRI informa. Na janela de nov/2023 a 83800002 mandou **982 leituras de chuva** (104 mm no total, pico de 15,4 mm/15 min) e **zero cotas** — estava viva, só sem nível. Consequência prática: os 9,14 m de Blumenau em 17/11/2023, hoje `confianca: media` de imprensa, **não têm como ser confirmados pela ANA**. Achar quando o sensor calou ajuda a saber de quais eventos ainda dá para tirar crista.
- [x] **83360000 "Jose Boiteux"** investigado em 15/09/2026: **não era lacuna de cadastro**. A cidade já é lida ao vivo pela rede estadual (`coleta_nivel_sc.py` mapeia `DCSC-00021` → `jose-boiteux`), e a estação da ANA está **desativada desde 04/12/2024** pela tabela do C5 — servia só para telemetria histórica. De quebra, é o **terceiro caso** em que o inventário da ANA diz `Operando: "1"` para estação que a operadora dá como morta (os outros dois são Brusque e Blumenau): o campo `Operando` não prova estação viva.
- [ ] **Indaial nov/2008: o relatório de 2008 diz "~6,0 m" e o cadastro tem 5,04 m, já em dúvida (22/09/2026).** Duas fontes fracas apontando para lados diferentes; o PDF da Defesa Civil de Indaial continua sendo a fonte que se pode reler. Só fecha com a COMPDEC de Indaial ou com boletim da época. Ver `docs/ANALISE-2008-ITAJAI.md`.
- [ ] **Timbó nov/2008: o relatório de 2008 diz "~8,0 m" e não há registro no cadastro (22/09/2026).** O Atlas tem decreto em Timbó em 22/11/2008 (2 mortes, 127 desabrigados, 700 desalojados). Procurar a série ou o boletim da Defesa Civil de Timbó; sem fonte nomeada, não entra.
- [ ] **Chuva de nov/2008 no JICA: 236 mm (relatório de 2008) × 121–144 mm de média de bacia (auditoria daqui) (22/09/2026).** Não é a mesma grandeza, e nenhuma foi reconciliada. Reler o JICA com a sub-bacia e a janela de cada número na mão. **Ganhou medida em 22/09/2026** (`docs/INMET-CHUVA-2026-09-22.md`): Indaial (INMET A817) deu **246,6 mm em 21–24/11**, 145,2 mm só em 23/11 e 567,4 mm no mês; Ituporanga, 46,4 mm nos mesmos quatro dias. Os 236 mm cabem num ponto do médio vale e os 121–144 numa média de bacia com cabeceira seca — os dois números deixam de parecer contraditórios, mas a área e a janela que o JICA usou para cada um continuam por ler.
- [ ] **🟠 Gaspar, set/2011: possível segundo evento sem pico cadastrado (21/09/2026).** O Atlas registra decreto em Gaspar em 08/09/2011 (inundação, 23 039 desalojados) e o cadastro só tem 31/08/2011 (6,75 m, data de início). Decisão do Jefferson: não associar; setembro é possível segundo evento, pendente da tabela oficial de Gaspar (71 registros). `pendencia` no registro.
- [x] **Capturar os corpos de `?municipio_id=3` (Blumenau) e `=4` (Rio do Sul) do portal de Itajaí (aprovado em 21/09/2026).** **Chegaram na mesma tarde**: os dois sem coordenada, como Brusque; Blumenau com a escala do cadastro, Rio do Sul com uma quarta escala (5/6/7), não adotada. Para saber se a ausência de coordenada se repete; salvar como vieram em `data/brutos/itajai-portal-rios-municipio-{3,4}-<data>.html`.
- [ ] **Decisão do Jefferson (21/09/2026): entrar APENAS como afluente lateral do Hercílio, nunca no tronco do Açu, e só depois de fonte que confirme a ligação topológica.** José Boiteux aparece no Monitor como régua estadual, mas **não é cidade** do `rios['itajai-acu'].cidades` (são 15). Fica a montante do Ibirama no ramo `itajai_do_norte`. Entrar na árvore é decisão de topologia — `docs/TOPOLOGIA-CANONICA.md` exige que a fonte diga a confluência, e ela ainda não disse.
- [x] **Feito em 21/09/2026 por decisão do Jefferson (fonte curta por resultado, identificação completa numerada nos detalhes).** Busca "minha rua", segundo ato: cada resultado repete a linha de fonte inteira (6 linhas iguais em Blumenau — três fontes distintas entre os 12 resultados), e isso responde por quase toda a altura de 281 px por item. Uma linha curta por resultado com a fonte completa em nota de rodapé da lista manteria a regra "todo número mostra de onde veio" e cortaria a rolagem pela metade. Decisão do Jefferson: mexe em como a fonte aparece, que é princípio do projeto.

- Saúde da coleta: aviso deixa de afirmar parada geral quando há problema em uma fonte; esclarece que as demais leituras válidas continuam sendo avaliadas. Em 13/09/2026, consulta direta ao painel Asthon retornou Rio do Sul, mas não o station_id cadastrado de Vidal Ramos. O coletor registra essa ausência explicitamente; causa da retirada na fonte ainda não confirmada. Indaial conserva o horário da medição municipal antiga.

- Telegram: leituras com mais de 180 minutos (120 em Blumenau), sem horário válido ou mais de 15 minutos no futuro não disparam avisos nem atualizam o estado de faixa. Correção do aviso de Indaial com 1200 minutos de idade; requer deploy na VPS.

- Monitor: explicação do cinza prioriza a leitura municipal existente (idade ou horário inválido), mesmo com régua estadual disponível. Corrige a mensagem de Indaial após ativação da coleta municipal; não altera cotas ou cores.

- Indaial: coleta municipal dos fundos da Celesc integrada em `coleta_niveis.py` via exportação pública do documento divulgado pela Defesa Civil. Preserva o horário da medição; dados antigos continuam sujeitos ao bloqueio de cor por idade do monitor. Implantação na VPS pendente. A DCSC-00006 permanece independente, sem conversão. Ver `docs/indaial-duas-reguas.md`.

- [x] Auditoria do navegador: corrige atalho de teclado, seletor móvel, ampliação sem API nativa, encerramento do mapa municipal e atualização do painel; unifica Ascurra pelo C18; retira abrigos e previsão de chegada da interface. Regressões em `npm run auditoria` e na CI.
- [ ] Conferir na fonte os avisos do validador; não são corrigíveis inventando valores. **Triagem de 10/10/2026 dos 36 avisos de mês sem par** (`docs/TRIAGEM-MESES-PAREADOS-2026-10-10.md`): 14 confirmados pelo Atlas só em Rio do Sul, 19 sem como decidir, um candidato a cadastro com fonte já baixada (Brusque 3,88 m em 04/12/2023, Boletim SDE 001/2024) e uma possível troca de mês (Indaial 09/11/1927 × Blumenau 09/10/1927). Ver `docs/auditoria-correcoes-2026-09-12.md`. **Contagem de 08/10/2026: 47** — 6 códigos ANA "ainda não conferidos na fonte oficial" (Taió, Ituporanga, Rio do Sul, Blumenau, Gaspar, Brusque; a regra de 04/10 é "nenhum `verificado: true` novo" sem decisão), 2 janelas de trânsito do Açu (Blumenau e Gaspar começando antes de Indaial, Tabela 7.5.1 da JICA), 36 cheias de Rio do Sul sem par em Lontras ou Indaial no mesmo mês (conferir a data na fonte antes de parear) e 1 outro.
- [x] Fluxo ilustrativo do Monitor com traços luminosos na cor da faixa de cota ao longo da calha, conforme referência visual, mantendo pausa e velocidade constante.

- [x] Ondas com velocidade visual constante, opção de pausa na legenda, respeito a movimento reduzido e suspensão do loop com a página oculta.

- [x] Monitor no celular: caixa de chuva duplicada removida; cabeçalho, camadas, zoom e reprodução compactados para liberar o mapa.

- [x] Correnteza no mapa: ondas curvas animadas substituem as setas; direção, velocidade por faixa e preferência por movimento reduzido preservadas.

- [x] Busca de ruas no mapa histórico de Itajaí com 1.863 feições do GeoItajaí/SIE, fonte identificada e destaque do traçado. As manchas históricas existentes foram conferidas, sem duplicação. Ver [base viária](docs/vias-geoitajai.md).

- [x] Falha da fonte de Itajaí: HTTP 200 sem réguas reconhecidas passa a ser marcado como indisponibilidade; falha de rede não interrompe fontes independentes. Bot e monitor exibem o motivo. Requer atualizar a VPS e reiniciar o bot pelo deploy.
- [x] Restabelecer as leituras municipais DC-01 a DC-11: **Fechado em 08/10/2026:** voltaram em 19/09/2026 pelo portal novo (`coleta_itajai_portal.py`; item "Itajaí perdeu as onze réguas"). Na coleta de 08/10 às 03h16 UTC, as onze estão no `ultimo.json`. em 12/09/2026 o endereço oficial retornou conteúdo alheio ao monitoramento. Os links do Portal de Serviços apontam ao mesmo endereço; não foi confirmada fonte alternativa. Histórico já coletado permanece nas séries, separado de leitura atual.

- [x] Chuva no mapa: acumulados de 1 h, 12 h e 24 h abaixo do pino da cidade, com idade da chuva e espaço reservado contra sobreposição. Detalhes de estação continuam no painel recolhível. Na reprodução histórica, a chuva atual fica oculta.

- [x] Monitor: painel de chuva com 1 h, 12 h e 24 h para as cidades, estação e horário. Usa um único pluviômetro válido mais recente por cidade e mantém janelas ausentes como indisponíveis, sem somar estações.

- [x] Arquivo observacional do evento de setembro: preserva versões dos JSONs dos coletores e registra arquivos ausentes/inválidos a cada publicação. Ativação e backup na VPS em [registro do evento](docs/registro-evento.md). Não recupera lacunas anteriores nem soma acumulados de chuva sobrepostos.

- [~] **Ascurra — fontes municipais examinadas:** link para mapa de risco CPRM/SGB e COMPDEC incluído no piloto. Coletor e tela preparados para `h168` (chuva de sete dias), confirmado na API estadual em 11/09/2026. Necessário atualizar o coletor na VPS para publicar o campo; faltam importação dos polígonos e chuva histórica comparável.

- [x] **Enquadramento municipal de Ascurra:** piloto compara a DCSC-00003 recente com o C18, preservando emergência estritamente acima de 10,76 m e a ambiguidade em 9,76 m. Não ativa manchas nem envia avisos.

- [x] **Chuva de 24 horas no piloto de Ascurra:** exibe o acumulado estadual com estação, fonte e carimbo, preservando a diferença entre zero e dado ausente. A série de sete dias permanece pendente.

- [~] **Piloto municipal de Ascurra:** rota `/#/municipal/ascurra` com dados locais e montante separados, horários e fontes governamentais. Sem abrigos, recomendações ou previsões. Mapa, chuva, cores verificadas e distribuição isolada ainda pendentes. [Escopo](docs/piloto-municipal.md).

- [~] **Ascurra — C18 respondido em 11/09/2026:** Ponte do Beber/DCSC-00003 e faixas municipais 8,50 / 9,76 / acima de 10,76 m cadastradas, com explicação na página da cidade. A régua não oficial do Ribeirão São Paulo fica separada. Falta integrar a leitura estadual ao fluxo operacional e respeitar os limites das faixas antes de ativar cores. [Resposta técnica](docs/resposta-ascurra-c18-2026-09-11.md).

- [ ] **Comparação de cheias no Monitor:** controle de camadas integrado ao mapa, com consulta histórica de Itajaí e cotas manuais de Ituporanga. A seleção por nível exige pico e régua documentados; os dados atuais ainda não permitem ativá-la. Faltam os acumulados completos de sete dias e a detecção de subida para o aviso durante uma cheia. Detalhes em [comparacao-cheias-monitor.md](docs/comparacao-cheias-monitor.md).

- [x] Monitor: atalho direto às camadas de Ituporanga, com foco na seção de mapa; painéis de cidades cinzas explicam falta de faixas, ausência de horário, leitura antiga ou carimbo futuro.

- [x] Ituporanga: consulta manual de oito camadas de inundação (3,00–6,50 m) na página da cidade. Falta confirmar a régua de referência para qualquer comparação automática com o nível atual.

- [x] O diagnóstico `conferir_cobertura.py` descarta níveis inválidos e leituras antigas, sem horário ou no futuro; `--agora` permite reproduzir a auditoria com instante e fuso explícitos. A geometria continua sendo uma estimativa dos trechos, não uma captura da tela.

> **Checklist vivo do que falta para cada cidade pintar: `docs/CHECKLIST-PINTAR-CIDADES.md`** (10/09/2026).

- [x] **O KML ORIGINAL de Brusque chegou — e a camada 2023 tem número (10/09/2026).** O que
  `docs/cotas-de-ruas.md` dava por perdido ("o KML original não está mais disponível; pedir de novo")
  estava na pasta da VPS: `data/brutos/brusque-cotas-ruas-mymaps.kml` (5,7 MB, 3.688 placemarks), com
  `obs`, `esquina` e as coordenadas UTM da camada 2011 que a conversão de agosto perdeu, e a camada
  **"Cotas de cheia 2023" com 357 pontos numerados**, que na conversão antiga vinha vazia. Lido com o
  KML na mão: o `<name>` (3,76–11,01 m) é a **cota da rua** e "Nível registrado no local" (0,06–5,20 m,
  às vezes "0,40 m") é a **lâmina d'água medida no ponto** — em **338 dos 344** pontos com os dois
  números, cota + lâmina = **8,96 m**, o pico de 17/11/2023 na Ponte Estaiada: a Defesa Civil derivou
  cada cota como pico menos lâmina. O `kml_para_json.py` grava isso como é: `cota` do nome
  (`cota_campo = "nome_marcador"`), lâmina em `lamina_local_m`, e um campo chamado "nível" nunca vira
  cota. Fixtures agora são os Placemarks verbatim (Brusque 2023 e Ituporanga; 23 testes). Junto no
  repo: o KML de Gaspar e seu JSON (1.615 com cota, regerado com `cota_campo`), o KML de ruas de
  Ituporanga (60 com cota, o nome "3,38 metros" é a cota) e o acervo da Asthon (Tito Buss 31.659 e
  Vidal Ramos 8.747 leituras, `gauge_zero`). **`brusque-mymaps-cotas.json` (agosto) fica como
  registro histórico**; o próximo passo é apontar `analisar_kml_brusque.py` para o KML original,
  onde `obs`/`esquina`/UTM podem decidir a referência da camada 2011.
- [x] **O histórico da rede estadual chegou: 13 estações, 10 min, desde fins de 2022 (10/09/2026).** Treze
  zips baixados pelo Jefferson no PC (query GraphQL `historic` da DCSC, janelas de 14 dias desde 1980).
  `scripts/consolidar_historico_dcsc.py` (5 testes) junta as janelas em `data/series/dcsc/DCSC-000NN.csv`
  (129 MB, fora do git) e grava o resumo citável `data/brutos/dcsc-historico-resumo-2026-09-15.json`:
  cobertura, buracos, sentinelas (`-35` em Ituporanga, 2^31/100 em Ibirama, 581 m em Ascurra) e as
  maiores cristas de cada estação, com pico solto de sensor descartado (12,38 m em Brusque entre vizinhas
  de 1,5 m). **Fuso provado**: `ts` é Brasília sem fuso (janela pedida às 00:00Z devolve 21:10 do dia
  anterior; crista de 01/09/2026 em Rio do Sul às 05:20 na DCSC e 05:08 local na Asthon). **Taió veio
  vazia**: o download parou em 31/05/2005. **Brusque pede pergunta**: a DCSC-00019 lê ~0,30 m abaixo dos
  números da Defesa Civil nas três cheias de 2023 (8,63 vs 8,96 em 17/11), enquanto em 09/2026 o par é
  idêntico — ou o zero mudou, ou o 8,96 é de outra leitura, e o 8,96 é a base das cotas de rua de 2023.
  Nenhuma crista entrou em `enchentes.json`. Ver `docs/DCSC-HISTORICO-2026-09-10.md`.
- [x] **Um cadastro da rede estadual, lido pelos dois lados (15/09/2026).** As listas que dizem o que
  cada estação da DCSC É — quem é quem (`CADEIA`), reservatório, datum não calibrado (`SUSPEITAS`) e
  estação que não mede nível de rio (`NAO_MEDE_NIVEL`) — moravam dentro do coletor de **tempo real**.
  O lado do **histórico** lia as mesmas estações e não as via. O resultado estava no repo: o coletor
  mandava Guabiruba para `suspeitas` desde 07/09 e o resumo commitado listava **28,70 m como maior
  crista candidata da mesma estação**. Agora são um módulo só, `scripts/cadastro_dcsc.py` (14 testes),
  que o coletor, o consolidador e o calibrador de trânsito importam — e um teste compara com `is`, não
  `==`, porque cópia igual hoje é cópia diferente depois da próxima descoberta. Duas coisas novas saem
  disso: **quebra de série** (`QUEBRAS_DE_SERIE`) — Guabiruba trocou para cota referenciada ao nível do
  mar em **01/04/2026 às 17:40**, num passo de 10 min (0,51 m → 16,21 m → 24,68 m), e depois desse
  instante **nenhuma** das 22.054 leituras fica abaixo de 10 m, então o corte é limpo; o consolidador
  corta a **coluna** de nível na data e mantém o resto da linha, porque o pluviômetro não mudou de datum.
  E **estação que não mede o rio não publica crista candidata**: Gaspar devolve 135.969 valores de
  `rio_nivel` pelo endpoint `historic` mesmo sem medir nível nesta rede, e as cinco "cristas" dela eram
  0,84 m e quatro platôs de zero. Depois do corte, as cristas de Guabiruba passam a ser 4,19 m (20/12/2022)
  e 3,58 m — régua de ribeirão, não altitude. ⚠️ **O limite de 30 m não pegava nada disso**: 24 m passa
  por baixo dele. Régua de plausibilidade por valor absoluto é rede de segurança, não primeira linha.
  ⚠️ **A próxima rodada do `conferir_resumo_dcsc.py` na VPS vai acusar estas três estações, e só elas** —
  é esperado, está escrito na docstring do script, e o resumo novo substitui o de 10/09.
  **Conferido na VPS em 15/09/2026**, sobre os treze zips reais: as três estações previstas e nenhuma
  quarta. A rodada achou um defeito que os testes não pegavam — o trecho cortado virava **buraco de
  coleta**, e Guabiruba saía com `maior_buraco_h: 3869.5`, os 161 dias entre a quebra e o fim da série.
  Está certo de mais e verdadeiro de menos: quem lesse concluiria que a estação ficou cinco meses fora
  do ar, e ela transmitiu o tempo todo. Buraco nesse resumo é sinal de **saúde da coleta**, então o
  cálculo passou a parar na quebra. Os vãos de carimbo de verdade em Guabiruba são três — 13,0 h
  (29/08/2024), 9,2 h (21/07/2026) e 8,8 h (09/02/2025) —, e o buraco de 173,9 h que o resumo antigo
  lhe atribuía era um trecho de sete dias **depois** da quebra em que ela mandou linha com o nível
  vazio: diz respeito à série de altitude, descartada, não à régua que ficou. Nenhuma falha real de
  coleta foi escondida, e há teste travando que buraco **antes** da quebra continua contando.
- [x] **B5 fechado: o histórico consolidado na VPS bate com o do repo (15/09/2026).** Os treze zips
  foram para a VPS e o `consolidar_historico_dcsc.py` rodou lá, contra o `conferir_resumo_dcsc.py`.
  Resultado: **onze divergências, em três estações e só três**, todas com causa nomeada — Guabiruba
  (`nivel_max_m` 28,70 → 4,19, `leituras_com_nivel` 198.178 → 176.124, 22.054 cortadas na quebra),
  Gaspar e Blumenau (sem crista candidata, `nao_mede_nivel` preenchido), mais duas linhas de `_meta`.
  Nas outras dez, nada. O resumo de 15/09 substitui o de 10/09, que listava os 28,70 m como maior
  crista de Guabiruba. ⚠️ **Duas armadilhas que a rodada revelou, e valem para a próxima:** a primeira
  tentativa deu **✓ falso** porque a VPS estava dois PRs atrasada (em `4d0992a`) e porque havia um
  `dcsc-historico-resumo-2026-09-15.json` **não rastreado** solto em `data/brutos/` — o
  `referencia_mais_recente()` escolhe o mais novo por nome e pegou a sobra, comparando duas rodadas do
  mesmo código velho. Confira o `git log` antes de consolidar, e **passe a referência na mão** como
  segundo argumento. Arquivo não rastreado com nome citável dentro da pasta dos dados citáveis é
  armadilha: transformou uma conferência feita para acusar diferença num ✓ que não queria dizer nada.
- [x] **Ofício C13 a Brusque, rascunhado, aguarda o "sim" (10/09/2026).** **ENVIADO em 21/09/2026 09:16 BRT** (Gmail, id 1a0c3e4f5ea7825b), com a quarta pergunta sobre a coordenada ausente da DCSC-00019. Aguarda resposta. Três perguntas fechadas em
  `docs/oficios-prontos.md`: em que régua foi lido o 8,96 m de 17/11/2023 (a DCSC-00019 registra 8,63 m às
  21:30, e ~0,30 m a menos também em 05/10 e 13/10); se houve ajuste de zero na DCSC-00019 entre 2023 e
  2026 (em 09/2026 o par com a Ponte Estaiada é idêntico); e qual das duas legendas do portal (estação 4:
  4,00 / 7,00; estação 79: 3,00 / 5,00) é a vigente. Enquanto não responde, as 357 cotas de rua de 2023
  seguem sem importar e o 3,00 / 5,00 segue como adotado.
- [ ] **Histórico DCSC: a partir de 2022-06-01 não dá mais — a API é janela móvel de ~89 dias; o que dá é ACUMULAR
  (09/10/2026).** O pedido original (retomar Taió e baixar as outras estações desde 2022) esbarra no limite medido em
  13/09 (`PROFUNDIDADE_MAX_DIAS = 88`): o que saiu da janela só existe na cópia do PC do Jefferson (até 09/09/2026).
  Nada acumulava depois dela. Agora `acumular-historico-dcsc.yml` (Actions, toda terça) guarda as semanas fechadas
  das 14 estações da cadeia no branch `historico-dcsc` (`baixar_historico_dcsc.py --acumular`, `.json.gz`, ~10 MB
  por ano), e o consolidador junta as duas origens (`consolidar_historico_dcsc.py zips/ acervo/`). Em 09/10 a API
  ainda alcança 20/07, então a primeira execução emenda na cópia do PC sem buraco; a crista de Rio do Sul de 01/09
  (7,07 m às 05:20) saiu igual nas duas. **Em operação desde 09/10/2026** (#537): a primeira execução gravou 153
  semanas-estação, de 20/07 a 05/10, das 14 estações (`historico-dcsc` em `0820804e`). **Falta:** na VPS, o `scp`
  da cópia do PC (B5 do `docs/CHECKLIST-PINTAR-CIDADES.md`).
- [x] **Os campos recuperados da camada 2011 de Brusque NÃO decidem a referência (10/09/2026).** Era
  a esperança de `docs/cotas-de-ruas.md` ("`obs`, `esquina` e UTM são justamente o que decidiria").
  Lidos no KML original: `obs` é número da casa ("N 440") ou distância ("100m", "final da rua"), em 654
  variantes; `esquina` é um SINALIZADOR (vazio ou "1", 593 pontos) e `esquina_co` ("esquina com") é a
  transversal (770 pontos) — a conversão de agosto trocou os dois, e o parser agora grava a transversal
  em `esquina` e o sinalizador em `esquina_flag` (fixture e teste corrigidos). Nenhum dos três separa
  ponto de régua de ponto de terreno: a mistura de 5,07 a 23,31 m continua sem campo que diga qual é
  qual. O que resolve segue sendo a planilha da Defesa Civil de Brusque (ofício). `analisar_kml_brusque.py`
  continua lendo o JSON de agosto — as conclusões dele valem, e o KML original não as muda.
- [ ] **Manchas de Ituporanga: não são polígonos, e ficam fora do git.** O KML de manchas (32,4 MB,
  sha256 no `.gitignore`) tem 25 placemarks "MPOLYGON" em pastas `COTA - 3,00` … `COTA - 6,50`, mas
  cada um é um `MultiGeometry` de milhares de `LineString` de poucos metros — hachura exportada de CAD,
  sem anel de polígono. Reconstruir a mancha disso é trabalho de GIS e ainda dependeria de provar a
  que régua "COTA 3,00" se refere (Ituporanga tem escala oficial de OUTRA régua). O caminho certo é
  pedir o shapefile/GeoJSON à Defesa Civil de Ituporanga. Nada disso entra no mapa sem essa prova.
- [ ] **Gaspar: a cadência começou a ser medida — e a página disse ALERTA a 1,74 m.** O cron do
  `vigiar_cadencia_gaspar.py` está rodando na VPS (de hora em hora, :23). Dez consultas seguidas
  deram timeout (23:23 → 08:23) e a de **09:23 passou**: "Última Medição 10/09/2026 05:53",
  **1,74 m**, situação **ALERTA**. Duas coisas a apurar: (1) a VPS alcança Gaspar às vezes — o
  bloqueio é intermitente, não total; (2) **ALERTA a 1,74 m não bate com a legenda** (atenção acima
  de 5,00 m OU chuva atual acima de 6,00 mm; emergência acima de 7,00 m; sem faixa "alerta"): ou é o
  gatilho de chuva, ou a legenda ganhou um quarto estado. Jefferson: abrir `/estacao/ver/21` no
  navegador e ler situação, nível, chuva atual e a legenda de hoje. Enquanto isso o site não usa
  essa situação para nada (Gaspar continua cinza por idade).
- [x] **Dois scripts da sessão do Jefferson entram no repo (10/09/2026).** `baixar_historico_asthon.py`
  baixa a janela de ~6 semanas da API Asthon para `data/brutos/asthon-historico/` e mescla sem perder o
  antigo (fuso convertido pelo `coleta_asthon`, UA e turno do `comum`; 6 testes). `kml_para_json.py`
  converte KML do My Maps nos dois formatos que apareceram — Brusque com `ExtendedData` e ponto decimal,
  Gaspar com campos no `<description>`, vírgula e `longitu` — e recusa gravar quando nenhum ponto tem cota,
  a falha silenciosa dos 1.615 vazios (12 testes). Das três tarefas de código pedidas, as outras duas já
  estavam feitas: Blumenau 3/4/6/8 com o `nivel_oficial.json` (09/09) e Rio do Sul na Ponte Dom Tito Buss
  da Asthon (#260). `vigiar_cadencia_gaspar.py` segue no repo, ainda sem rodada real (só do PC).
- [x] **Taió: a escala estadual e o PLANCON são da mesma régua (09/09/2026).** O Manual de Operação de
  Barragens (SC, out/2024, p. 9, seção 3.3) nomeia a estação SDC Taió – 00041 — a régua do Centro do
  PLANCON. Degraus idênticos (5 / 7 / 8), rótulos deslocados uma casa, mais o 9,00 municipal. A divergência
  fecha com `regua_confirmada`, `resolucao` e `resolvido_em`; a ressalva do `avisa_em_monitoramento` sai de
  "não conferido" para resolvida. Nada muda no que pinta nem no que avisa.
- [x] **Taió: decisão (b) do Jefferson (09/09/2026) — a régua histórica continua sendo a da imprensa/Defesa
  Civil; a estação 83050000 da ANA entra só como divergência.** Em 09/10/2023, 12,40 m (g1) segue adotado e
  12,13 m (ANA, 12:30, 0,56 km do pino) foi para `divergencias`. As cristas da ANA sem registro
  correspondente (6,91 m em 22/01/2021, 9,49 m em 05/05/2022, 10,32 m em 17/11/2023) não viram registro:
  ficam em `estacoes.json` (`codigo_ana_decisao_regua`, `codigo_ana_telemetria_*`) e no doc da API. Vira
  (a) num commit só se a COMPDEC confirmar o mesmo zero. Blumenau 2021/2022 continua só proposta.
- [x] **Rio do Sul lia a régua errada — trocada para a régua dona das cotas (09/09/2026).** As cotas
  4,50 / 5,50 / 6,50 são `band_thresholds` da Ponte Dom Tito Buss na API Asthon; a leitura vinha da
  "Estação MKS" pela página da Defesa Civil de Itajaí, e o par nunca fora provado (`conferir_par_regua.py`
  via 88 de 88 leituras acima da atenção). A medição do Jefferson no mesmo instante desmentiu: MKS 4,64 m,
  Tito Buss DCSC 4,63 m, Tito Buss Asthon 4,46 m — zeros com ~0,17 m de diferença; o site pintava amarelo com o
  município em NORMAL. `coleta_asthon.py` passa a coletar a estação de referência da cidade
  (`f6360951…`, cadência 5 min); a MKS sai do mapeamento (`comum._FALLBACK`) e vai para
  `ESTACOES_APOSENTADAS` — não vira resgate, porque é outra régua. ⚠️ Não conferido daqui (Asthon
  bloqueada no proxy): a primeira rodada do cron na VPS prova. Junto: os dois registros da sessão do
  Jefferson em `docs/sessoes/`, a legenda 4,00/7,00 da estação 4 de Brusque em `cotas_divergencias`
  (conflita com 3,00/5,00 da 79 — reconferir as duas páginas), pistas de cota para Vidal Ramos e
  Botuverá no portal de Brusque, e A1 corrigido (a VPS alcança a Asthon).
- [x] **Quarta rodada da telemetria da ANA (09/09/2026): os dois eventos dos Avisos da CIRAM, e Blumenau
  atingiu a crista ANTES de Taió nos dois.** Jan/2021: Taió 6,91 m às 16:15 de 22/01, Blumenau 6,82 m às
  21:45 de 21/01 (18 h 30 antes). Mai/2022: Taió 9,49 m às 04:00 de 05/05, Blumenau 9,41 m às 02:45 (1 h 15
  antes). A onda de Taió não causou essas cristas; registrado em `transito.json` para a previsão a jusante
  não parear os dois picos como causa e efeito. As leituras dos avisos conferem com as séries (a de 06/05/2022
  estava 1,12 m abaixo da crista). Quatro candidatos a `enchentes.json` escritos em
  `docs/ANA-API-2026-09-08.md`, "Quarta rodada" — entram só com o "sim" do Jefferson e os brutos no repo.
- [x] **Os brutos chegaram da VPS e `BRUTOS_PENDENTES` esvaziou (09/09/2026).** Branch
  `vps/brutos-2026-09-09`: doze séries de telemetria da ANA, o recorte do inventário de 07/09 (o que cinco
  blocos do cadastro citavam sem existir), o inventário completo de 08/09 (1.808 estações) e os quatro
  avisos de enchente da CIRAM com sha256 e classificação dos 84. Os avisos lidos: o par de 22/01/2021 é
  **Taió e Blumenau no Açu**, não pareia com Brusque; a EPAGRI chamava 6,69 m de ALERTA (2021) e 8,37 m
  de EMERGÊNCIA (2022) na 83050000, diferente das escalas de 2024 e do PLANCON — registrado sem mexer nas
  cotas em uso. `analisar_telemetria_ana.py` separa buraco de dado de vão entre janelas.
  `docs/CIRAM-ACERVO.md`, `docs/ANA-API-2026-09-08.md`.
- [x] **Terceira rodada da telemetria da ANA (09/09/2026): 12,13 m em Taió em 09/10/2023, o buraco de
  2020 está na fonte, e só a Salseiro ainda transmite nível.** Prova de régua: a 83050000 marcou 12,13 m
  às 12:30 de 09/10/2023 contra 12,40 m do g1 no mesmo dia — compatível com a mesma régua, 0,27 m que
  não provam o mesmo zero; decisão do Jefferson entre adotar 12,13 (com 12,40 em `divergencias`) ou o
  inverso, só com o bruto no repo. Salseiro em 15/12/2020: a ANA tem o **mesmo buraco** do portal de
  Brusque (07:15 → 13:00), a crista real fica entre 07:15 e 13:15 e as 7,5 h do trânsito são **piso, não
  teto** — `transito.json` e o doc da Salseiro corrigidos. Semana de 02–08/09/2026: 83892990 com nível,
  83029900 e 83250000 só chuva, 83050000 sem registro. `docs/ANA-API-2026-09-08.md`, "Terceira rodada".
- [x] **Telemetria da ANA, segunda rodada (09/09/2026): a crista de Taió em nov/2023 é 10,32 m, e a ANA
  preenche o buraco do portal de Brusque na Salseiro.** Duas janelas de DIAS_7 gravadas na VPS
  (`--gravar`): a 83050000 sobe de 5,80 m a **10,32 m às 21:00 de 17/11**, platô até 00:00 de 18/11,
  desce a 6,30 m — crista no meio das janelas, não na borda. A 83892990 (Salseiro) tem 668/672 leituras
  e crista **5,23 m às 09:15 de 17/11**, onde o portal de Brusque ficou **19 h em branco** (o 4,83 m às
  13:30 do portal era sobrevivente da descida). Barragem Taió Montante ficou muda no meio da cheia;
  Ituporanga (83250000) não tem cota em novembro inteiro; `HORA_24` de hoje veio vazio (a estação
  "ativa" não transmite). `scripts/analisar_telemetria_ana.py` junta as janelas, acha a crista com platô
  e lista buracos (17 testes). **Nada em `enchentes.json`:** falta o bruto no repo e a prova de régua —
  o teste é out/2023 (12,40 m em 09/10 no g1). `docs/ANA-API-2026-09-08.md`, "Segunda rodada".
- [x] **O Aviso Hidrológico 03 de 19/11/2023 da EPAGRI/CIRAM não existe em lugar acessível (09/09/2026).**
  Quatro vias fechadas com prova: índice do portal (só os 6 mais recentes), REST do WordPress (os PDFs
  ficam fora dele, em `ciram_arquivos/midia/hidro/`), extrapolação do id do nome (contador global,
  irregular antes de 2026) e Internet Archive (cobre só 2020–2022). Sai por e-mail: ofício C12, na
  thread do C5. A garimpagem no Wayback rendeu **4 avisos de enchente** (o par de 22/01/2021, dois dias
  antes dos 4,82 m de Brusque) e 80 de estiagem; os PDFs ficam na VPS, o repo recebe os 4, o sha256 e
  a classificação. Tudo o que custou caro aprender está em `docs/CIRAM-ACERVO.md`.
- [x] **A série telemétrica da ANA EXISTE para as quatro estações ativas — no passado (09/09/2026).**
  `sonda_ana_api.py --data 2023-11-17 --intervalo DIAS_7` devolveu 672 leituras de 15 min para
  83029900, 83050000, 83250000 e 83892990. A Saltinho/TAIÓ foi de 6,34 m a 10,32 m **e ainda subia**
  na última linha: a janela de 7 dias termina na data pedida e acabou antes do pico — piso, não pico.
  A sonda ganhou `resumo_cotas` (conta cotas, acha máximo, avisa quando o máximo é a última leitura),
  `--gravar` (bruto em `data/brutos/ana-telemetria-*.json`) e `--sem-inventario`. Nada entrou em
  `enchentes.json`. Falta: a janela seguinte, e comparar uma leitura ao vivo de Taió com a 83050000
  (a EPAGRI diz que a SDC republica a rede da ANA). O inventário de 09/09 (1.810 estações, 4,9 MB)
  está na VPS e **precisa ser commitado** para fechar `BRUTOS_PENDENTES`. Fontes conferidas no Gmail
  e citadas com remetente, hora e assunto em `docs/ANA-API-2026-09-08.md` e
  `docs/RESPOSTA-EPAGRI-C5-2026-09-09.md`.
- [x] **EPAGRI/CIRAM respondeu ao ofício C5 (09/09/2026)** — sem acesso ao Rios On-line porque a rede
  telemétrica do litoral (da ANA, operada pela EPAGRI) está sendo desmobilizada até dez/2026; limiares
  não divulgados (sem revisão desde 2023); a divulgação passa à SDC. De graça, explicou o vazio da
  telemetria da ANA (as estações testadas estavam desativadas: Brusque 27/03/2025, Blumenau 04/04/2026)
  e confirmou a Salseiro em Vidal Ramos. Só quatro estações da bacia seguem ativas — testar a série
  telemétrica delas num evento passado: `sonda_ana_api.py --estacoes 83029900,83050000,83250000,83892990
  --data 2023-11-17 --intervalo DIAS_7`. `docs/RESPOSTA-EPAGRI-C5-2026-09-09.md`.
- [x] **Taió: o bot passa a avisar a 5,00 m (decisão do Jefferson, 09/09/2026)** — o estado chama de
  atenção os mesmos 5,00 m que o PLANCON chama de monitoramento; os degraus coincidem, só o nome
  diverge, e Taió é a cidade mais a montante do Açu. Exceção escrita em `avisa_em_monitoramento`
  (quem decidiu, motivo, texto), padrão "monitoramento não avisa" mantido nas outras cidades, e o
  aviso cita os dois rótulos sem declarar vencedor. Validador cobra a exceção por inteiro.
- [x] **Gaspar: cadência da estação 21 ainda não medida** — **medida em 10/10/2026** pela série do coletor (`arquivo-series`, 72 leituras de 10/09 a 09/10): **mediana de 5,9 h** entre leituras, p90 de 22 h, vazio máximo de 74 h. Desde 01/10, mediana de 6,9 h e máximo de 37 h. A cadência **declarada** continua em aberto (item "a estação tem cadência declarada?", C35). Texto original: não há coleta rodando. `scripts/vigiar_cadencia_gaspar.py`
  faz uma consulta por hora e mede o intervalo entre MUDANÇAS em "Última Medição"; tem de rodar de
  um IP no Brasil (a VPS não alcança o host). `docs/pendencias-navegador-e-oficios.md`, A3.3.
- [x] **Ilhota: ofício C11 pronto** (**ENVIADO em 21/09/2026 09:16 BRT**, Gmail, id 1a0c3e5126b896dd; aguarda resposta) — uma pergunta só: as cotas 9,20 / 10,00 / 10,50 são lidas na régua
  de Gaspar (Ponte Hercílio Deecke) ou numa régua em Ilhota, e qual o zero? `docs/oficios-prontos.md`.
- [x] **Blumenau: cotas corrigidas para a escala oficial de cinco estágios (09/09/2026)** — o JSON do
  AlertaBlu publica Observação 3 · Atenção 4 · Alerta 6 · Alerta Máximo 8 m (bruto no repo); os
  6,00 / 6,50 / 7,40 sem fonte foram para divergências. A tela pintava atenção dois metros tarde.
  Rótulo por cidade feito em seguida (`cotas_nomes_na_fonte`): a tela, o /cotas do bot e o aviso
  do vigia escrevem "Alerta Máximo" em Blumenau e "Prontidão" em Ilhota, a palavra da COMPDEC.
  Histórico do dia: um levantamento
  externo relata, da página oficial "Nível do Rio" da Defesa Civil, uma escala de cinco estágios
  (observação 3 m · atenção 4 m · alerta 6 m · alerta máximo 8 m). Se for a vigente, a tela pinta
  atenção **dois metros tarde**. Não foi trocada no escuro: `scripts/conferir_faixas_blumenau.py` na
  VPS imprime as faixas do JSON oficial e decide. Até lá a tela de Blumenau avisa em texto. Junto:
  Gaspar `/estacao/ver/21` está viva (confirmado; a tabela é que a aposentou — medir a cadência antes
  de reapontar o coletor), Asthon é rota fechada para as outras onze cidades (null com os IBGE certos),
  Ituporanga tem dois My Maps (cotas de rua e manchas por cota, nenhum com faixa; o de manchas é
  linkado pela URL `/edit` — congelar snapshot), e a recomendação de pintar a leitura de Gaspar com as
  cotas de Ilhota foi recusada (régua a 17 km). `docs/COTAS-11-MUNICIPIOS-2026-09-09.md`.
- [x] **Ofício C10 à Defesa Civil de Gaspar escrito (07/09/2026)** — `docs/oficios-prontos.md`,
  pronto para copiar. Quatro perguntas, todas com a evidência junto: **(1)** a régua do Itajaí-Açu
  saiu da tabela de monitoramento entre 31/08 e 07/09 — continua ativa, e em que endereço? É a
  **única** fonte de nível do Açu em Gaspar; **(2)** o Plano de Contingência põe atenção em 5,00 m e
  a legenda da estação 21 em 6,00 m — qual vige? (a primeira rua alaga a 6,20 m, então a diferença é
  1,20 m de margem contra 20 cm); **(3)** qual a referência de nível do histórico `/enchentes` —
  hipótese de ser a mesma do CEOPS/FURB, pelo centímetro entre 6,19 e 6,20 m; **(4)** os **onze**
  registros cuja data só fecha com o ano da linha de cima, com a tabela linha a linha. O ofício
  **não pede correção**: diz que se forem cheias locais de Gaspar entram como estão, e que a única
  coisa que não dá para fazer é escolher por conta própria.
- [x] **⚠️ A lista das "próximas 5 ruas a alagar" de Gaspar mostrava três ruas — quatro cotas
  duplicadas.** A conferência dos **1.615** pontos que a página da Defesa Civil publica contra os
  **1.619** do repositório achou quatro linhas repetidas: Petúnia (6,20 m), Costa Rica (6,20 m),
  Hilberto Gaertner (6,25 m) e Sertão Verde (6,34 m) entraram **duas vezes** — uma pela consulta rua
  a rua do CEOPS/FURB de 2017 (só nome e cota) e outra pela camada do Google My Maps de 2020 (nome,
  bairro, ponto e coordenada). Mesma medição, mesmo centímetro, mesma referência. **Não era ruído de
  contagem:** as quatro estavam no fundo da escala da cidade, e `proximas()` conta LINHAS — com o rio
  abaixo de 6,20 m a lista das *próximas 5 a alagar* gastava cinco lugares em **três ruas**, duas
  delas repetidas, e empurrava a rua seguinte para fora. A lista que existe para dizer quem alaga
  primeiro escondia uma rua. As quatro saíram e `valida_cota_de_rua_duplicada` passa a barrar o caso,
  com regra estreita de propósito: rua comprida **tem** dois pontos na mesma cota (a Adolfo Radunz
  alaga a 9,55 m na esquina da Macaé e depois da casa nº 105, e são **143 pares assim**), então só é
  barrado o par em que uma das linhas **não tem ponto** — sem ponto ela não pode ser outro ponto.
  Gaspar: 1.619 → 1.615 — e esse 1.615 **batia com a fonte por engano**, ver o item seguinte.
- [x] **🔴→✅ O conflito das cotas de Itajaí foi ABERTO e FECHADO — pelo PDF, não por escolha.**
  A busca externa trouxe uma **"Tabela 13"** do PLANCON de Itajaí que divergia das nossas nove
  réguas DC, cadastradas pela **Tabela 11 da versão 17 (22/12/2025)**. **Nenhum número foi trocado**
  enquanto o conflito esteve aberto, porque não havia lado seguro: em seis réguas a outra leitura
  avisaria *antes*, em duas a nossa avisa antes, e "a mais conservadora de cada" montaria uma escala
  que **nenhum dos documentos publica**. Em 08/09 o PDF da v17 foi lido direto: tem **68 páginas e
  doze tabelas**, a de níveis é a **Tabela 11, página 23**, e **não existe Tabela 13 nele**. Os
  **11 de 11 valores batem exatamente** com o cadastro. A outra leitura é de **outra edição** — e a
  diferença não é só de valores: nela a **DC-09 é "Ribeirão Ariribá"**, na v17 é **"Ribeirão da
  Murta"**. *Rio diferente para o mesmo código*: as estações foram **remanejadas entre edições**, e
  uma cota de edição antiga pode estar amarrada a outro curso d'água. **Regra que fica: valor do
  PLANCON de Itajaí só entra com a VERSÃO do documento junto.** A hipótese de 07/09 ("é a mesma
  tabela revisada", porque DC-02 coincidia em dois de três) estava **errada** e ficou registrada
  como erro — indício fraco lido como forte. A leitura da outra edição **continua guardada** nas
  nove réguas, com teste travando que a apaguem: é a prova do remanejamento. Descartado o 1,70 m da
  DC-01 que veio de imprensa: nenhuma das leituras oficiais traz esse valor.
- [x] **Ituporanga: a escala é oficial, e é de outra régua — as duas coisas ao mesmo tempo.** A
  SPDC/SC determina que o monitoramento oficial saia da **83250000** (ANA/EPAGRI, via SIG²A-SPEHC ou
  Gestor PCD/ANA), com atenção > 1,40 / alerta > 1,90 / emergência > 2,60 m. Isso **não** reabilita a
  83250000 como régua do nosso pino — ela segue a 9,59 km e drenando 1.650 km² contra 1.170 km². O
  dado passa a dizer as duas coisas: não é a nossa régua, **e** é a régua do aviso; rio não exige que
  a régua do alerta esteja dentro da cidade. `cotas_m` continua vazio por um motivo preciso: as cotas
  são da 83250000 e a nossa leitura vem da DCSC-00039 — gravá-las ali criaria o par régua↔cota errado.
  **O que destrava virou uma pergunta só:** coletar a 83250000 pelo caminho que a própria SPDC indica.
- [x] **Dois elos do Açu saíram da lista de busca: não são tempo de trânsito.** Com a série estadual,
  todos os elos ficaram **mensuráveis** — e mensurável não é o mesmo que **significativo**. Dos seis
  que faltavam no Açu, quatro são roteamento de verdade (`rio-do-sul → lontras`, `lontras → ascurra`,
  `ascurra → indaial` no tronco, e `rio-dos-cedros → timbo` dentro do Benedito). Os outros dois —
  **`ibirama → rio-do-sul`** e **`timbo → indaial`** — são **afluente lateral → tronco**: ali não há
  viagem. O pico do tronco vem da cheia que desce o tronco; o do afluente, da chuva na sub-bacia
  dele. O vão entre os dois é coincidência de hidrogramas, muda de valor e até de **sinal** a cada
  cheia. Mesma família do `indaial → blumenau`, e mesma conclusão: **nem outra fonte nem uma cheia
  medida resolvem, porque a grandeza não existe.** Novo `tipo_do_elo` classifica pela topologia
  canônica, e a auditoria passa a fazer **duas** perguntas — "adianta procurar?" e "adianta medir?".
  A lista de busca caiu de 9 para **7**. **E dois motivos impressos estavam errados:**
  `rio-dos-cedros → timbo` levava "timbo tem relógio próprio" quando é justamente a viagem pelo
  Benedito que esse relógio representa, e `guabiruba → brusque` levava "brusque tem relógio próprio"
  estando os dois no **Mirim**, onde a marca não vale — o tipo já tinha sido corrigido antes, mas o
  texto continuava saindo. Dez testes; dois antigos guardavam o comportamento errado e foram
  corrigidos com o motivo escrito.
- [x] **Os elos de trânsito do Mirim ficaram mensuráveis — pelo horário, nunca pelo valor.** Os três
  elos `vidal-ramos → botuvera → guabiruba → brusque` são a lógica que a Defesa Civil de Brusque usa
  de fato, e **nenhum podia ser medido**: Botuverá e Guabiruba não têm régua municipal, então nenhuma
  cheia futura produziria o par de horários. O que destrava é uma observação simples — **tempo de
  trânsito se mede entre horários, e horário não depende do zero da régua**: um máximo é um máximo em
  qualquer datum. A rede estadual publica Botuverá e Vidal Ramos, e `coleta_nivel_sc.py` já vinha
  acumulando esses números em `nivel-sc-AAAA-MM.ndjson` **sem que nada os lesse**. Agora
  `extrair_picos.py --serie-estadual` lê essa série, mapeia a cidade pelo `codigo_dcsc` e descarta
  reservatório (datum próprio). **A fronteira está em código, não em comentário:** toda leitura nasce
  com `so_horario=True`; `--serie-estadual` **exige `--limiar`** (aplicar cota municipal ao número
  estadual é o erro que já medimos — Indaial a 5,98 m estadual num dia sem chuva contra emergência
  municipal de 5,50 m) e **recusa `--escrever`**, porque gravar `pico_m` em zero estadual poria no
  `enchentes.json` um número que parece régua municipal e não é. Achado de passagem: o glob `*.ndjson`
  do leitor municipal vinha varrendo também as séries de chuva e a estadual, cuspindo um aviso por
  linha — ruído que ensina a ignorar avisos. Oito testes, um deles medindo o vão de 2 h entre dois
  picos sintéticos de Vidal Ramos e Botuverá.
- [x] **A auditoria de lacunas dizia que NENHUMA cidade tem leitura ao vivo — e sete têm.** A coluna
  "Leitura ao vivo" só é preenchida quando o auditor roda com `--ao-vivo <ultimo.json>`. Sem isso ela
  saía **`—`** para as 19 cidades, indistinguível de "medido e ausente", e o documento passava a
  afirmar uma falta que não existe. O aviso até existia — **mas só no terminal**, que rola e some,
  enquanto o documento é o que fica no repositório e o que alguém lê meses depois. Consequência
  prática: **Taió, Rio do Sul, Blumenau, Itajaí (nos dois rios), Vidal Ramos e Brusque** estavam na
  lista de busca "ofício à Defesa Civil pedindo o endpoint" **sem precisar estar**. Agora coluna não
  medida sai **`?`**, o documento carrega o aviso com o comando certo, e a lista de busca diz "não
  medido" em vez de acusar cidade nenhuma. Regenerada com a leitura real: **"sem leitura ao vivo"
  caiu de 19 para 12 cidades** e deixou de ser o buraco nº 1. Cinco testes, montados sobre o auditor
  de verdade e não sobre fixture à mão — fixture inventado sai da forma real sem avisar, que é o
  mesmo tipo de mentira silenciosa que este item corrige.
- [x] **🔴 Brusque avisava 1,80 m TARDE — a escala do município apareceu.** O portal da Defesa Civil
  de Brusque publica, na legenda da estação "Ponte Estaiada – DCSC", **atenção 3,00 m** (ou chuva
  > 6,00 mm) e **emergência 5,00 m**. O cadastro tinha `atencao: 4,80` e `inundacao: 6,00`. Entre
  3,00 e 4,80 m a tela dizia **normal** enquanto a Defesa Civil já declara **atenção**. É o mesmo
  erro de Indaial em nova roupa: os 4,80 m nunca foram um limiar de aviso — eram a cota em que a
  **Av. Beira-Rio começa a alagar**, gravada no campo `atencao` por ser o único número que existia.
  **O par régua↔cota, que estava "NÃO provado", ficou provado:** três leituras do mesmo minuto —
  1,27 m na página da Ponte Estaiada, 1,27 m na rede estadual (DCSC-00019) e 1,28 m na nossa coleta
  — são a mesma régua; Brusque não opera régua própria, a Ponte Estaiada é repasse do DCSC.
  A troca **reconcilia** o que a ressalva anterior estranhava: a Defesa Civil declarar atenção com a
  régua em 3,49 m deixa de ser enigma com um limiar de 3,00 m. E **uma segunda evidência caiu no
  colo**: a Av. Beira Rio / Maria Scarpa Formonti (3,76 m, levantada no local depois da cheia de
  2023) estava **excluída do aviso** por ficar abaixo do piso de 4,80 — um ponto real descartado
  como implausível. Com atenção em 3,00 m ela cai entre atenção e emergência, que é onde uma
  marginal deve mesmo alagar: voltou ao aviso. A cota nunca esteve errada; a escala contra a qual
  era medida é que estava. Continua valendo da ressalva antiga que a Defesa Civil lê Vidal Ramos →
  Botuverá → Brusque e a **tendência**, não uma régua sozinha.
- [x] **⛔ E a armadilha que NÃO foi seguida: as cotas do Salseiro não são as de Vidal Ramos.** O
  mesmo portal publica "Salseiro – Vidal Ramos" com escala completa (atenção 3,00 / emergência
  4,50) — justo o que falta na única cidade cuja leitura chega fresca e ainda assim fica cinza no
  mapa. Mas a ANA já respondeu ao ofício C9 que a **SALSEIRO fica a 6,8 km** da nossa régua e drena
  **286 km²**: é o vínculo por nome de município que `codigo_ana_nao_e` recusou, voltando por outra
  porta. Três sinais a mais: a estação está **parada desde 18/04/2026** e mesmo assim serve o número
  sob o rótulo "situação de NORMALIDADE"; não aparece na tabela das 22 do portal, só por URL direta;
  e o gatilho de chuva de **35,00 mm** destoa dos 6,00 mm da Ponte Estaiada e do Belchior de Gaspar.
  O motivo ficou escrito no dado, com teste — senão o mesmo achado convida ao mesmo erro no mês que
  vem. O que resolve de verdade é perguntar as cotas da DCSC-00024 à Defesa Civil de Vidal Ramos.
- [x] **Um erro em qualquer componente apagava o telefone da Defesa Civil.** Sem limite de erro, o
  React desmonta a árvore INTEIRA quando um componente lança — e a árvore inteira inclui a
  `FaixaEmergencia`, cujo comentário diz o que estava em jogo: *"se alguém abrir o site em pânico e
  ler uma coisa só, que seja esta: o número da Defesa Civil"*. Um gráfico do recharts com dado
  inesperado, um canvas sem contexto 2D, um JSON que mudou de forma — qualquer um deles apagava o
  199 da tela. Agora há `LimiteDeErro`, e ele fica **em volta do conteúdo, nunca em volta da
  faixa**: o que cai é a tela, e a mensagem manda para AlertaBlu / Defesa Civil em vez de pedir
  desculpa. Dois testes travam a posição (a faixa antes do limite; as rotas dentro dele).
- [x] **O 199 agora aparece antes de o JavaScript rodar.** Em 3G a tela ficava branca por segundos
  enquanto o bundle baixava, e branco não informa nada. O `index.html` passa a trazer, em HTML
  estático dentro do `#root`, a faixa de emergência, o aviso de que o site não é alerta oficial e um
  `<noscript>` apontando para o AlertaBlu — visível no primeiro byte pintado, e última coisa na tela
  se o bundle falhar de vez. O React apaga tudo isso ao montar, sem script para limpar. Cinco testes
  travam essas garantias.
- [x] **Acessibilidade e compartilhamento.** Link *"Pular para o conteúdo"* como primeiro elemento
  focável (antes eram cinco abas para atravessar no teclado a cada página); `preconnect` para o host
  de tile que o mapa realmente usa, com teste que varre o código e cai se o provedor mudar sem
  atualizar o `index.html`; `viewport-fit=cover` mais `env(safe-area-inset-*)` nos controles do
  mapa, que em paisagem no iPhone ficavam parcialmente cobertos pelo notch — e o que sumia era o
  controle, não a decoração. **Tags Open Graph/Twitter ficaram de fora** por decisão do Jefferson;
  o teste que as acompanhava virou condição de entrada, para o dia em que voltarem: cartão que
  anuncia nível de rio tem de repetir que o site não é alerta oficial e trazer o 199.
- [x] **⚠️ E o 1.615 que "batia" com a fonte batia por engano — dois erros se anulando.** Ao tirar as
  quatro duplicatas, Gaspar caiu para 1.615, o mesmo número que a página publica, e tratei isso como
  confirmação. Não era. Do levantamento de 2020 chegaram ao cadastro **1.613 dos 1.615**, e os outros
  dois registros vinham de fontes que o KML não tem (Rua Lino, da consulta de 2017; Rua Santa Isabel,
  do Plano de Contingência). Faltavam dois e sobravam dois — o total certo é **1.617**. Os que
  faltavam, *Rua Cerena Dellandrea 251* (9,73 m) e *Rodovia Jorge Lacerda, "Sem referência"*
  (9,77 m), nunca entraram porque a identidade de um ponto era `(cidade, rua, ponto, cota)` e cada um
  colidia com um vizinho de mesmo rótulo e mesma cota — **a 42 m e a 331 m de distância**. Na Jorge
  Lacerda o "ponto" é o texto `Sem referência`: preenchimento, não endereço, e no mapa aquilo é um
  trecho de rodovia sem marcador. **Quando a fonte dá coordenada, a coordenada é o ponto**; o texto é
  rótulo de tela. `chave()` passa a incluí-la e `como_registro` a carrega do KML em vez de deixá-la
  para um cruzamento posterior por nome. O teste de identidade em `teste_cotas_ruas.py` era ele
  próprio quem chamava os dois de duplicata — corrigido, com teste nominal exigindo que os quatro
  pontos (os dois recuperados e os dois que os mascaravam) coexistam.
- [x] **⚠️ Defeito meu, achado ao escrever o ofício: eram 49 registros de Gaspar, viraram 48.** O de
  **23/11/2013 (7,80 m)** entrou marcado como `pareamento: "confere"`, e o único evento próximo era
  `blumenau 2013` — granularidade de **ano**, que o site **nunca** pareia. A minha
  `par_mais_proximo` media só a distância: um registro de ano cobre 365 dias, então tudo cai "a zero
  dias" dele. Corrigido (ano não conta, e a própria cidade também não, que seria circular), com três
  testes, e o registro saiu da base. Um afetado de 49 — mas era um registro publicado com selo de
  conferido que o site jamais confirmaria.

- [x] **Fechado em 10/10/2026: Gaspar tem fonte ao vivo de novo.** A régua "Rio Itajaí-Açu" voltou à página da estação 21. O Actions a coleta desde 04/10 (`coletar-gaspar.yml`, branch `coleta-gaspar`; última leitura de 10/10, 1,74 m às 11h58), e a série tem 72 leituras desde 10/09. A irregularidade da estação segue no item da cadência. Texto original: **⛔ Gaspar está sem NENHUMA fonte de nível ao vivo, e ficou seis dias sem ninguém perceber
  (07/09/2026).** Diagnóstico fechado com o Jefferson, cruzando a VPS, este ambiente e o navegador
  do celular dele. **Duas coisas juntas, e a segunda decide:** (1) o host
  `defesacivil.gaspar.sc.gov.br` dá **timeout de 30 s** na VPS enquanto a mesma página abre normal
  num celular no Brasil — **medido em 15/09/2026 (B10): é filtro, não rota.** Do mesmo servidor e
  nos mesmos minutos, `monitoramento.defesacivil.sc.gov.br` (200 em 0,69 s),
  `defesacivil.itajai.sc.gov.br` (200 em 4,35 s) e `www.ana.gov.br` (302 em 0,74 s) respondem
  normalmente. O Brasil é alcançável da VPS; Gaspar e Brusque não são; (2) **a página foi
  reformulada** (rodapé: *"Desenvolvido por DEXTAK"*) e a régua **"Rio Itajaí Açu Gaspar" SAIU
  DELA**. Em 31/08 marcava **3,85 m**; hoje a tabela tem sete linhas e nenhuma é o Açu — entraram
  três barragens estaduais (números de **altitude de reservatório**: 273,75 / 350,44 / 388,07) e
  saíram três pluviômetros locais. **Mesmo com a rede funcionando não haveria o que coletar.** E não
  há plano B: a API estadual declara `tem_nivel_do_rio=false` para a DCSC-00005, e a ANA 83840000
  encerrou em 12/2021 **sem sucessora**. A cidade tem **1.617 cotas de rua e 48 picos** e o site não
  consegue dizer em que nível o rio está — o pino fica cinza, que é o honesto. **O que resolve:**
  perguntar à Superintendência de Gaspar se a régua mudou de endereço, ou pedir o endpoint.
- [x] **O vigia consertado: uma fonte que morre não fica mais invisível (07/09/2026).**
  `saude_coleta.py` comparava com a **rodada anterior**, não com o cadastro — de propósito
  (*"Blumenau está cadastrada e nunca vem, e um vigia permanentemente vermelho ensina quem opera a
  ignorá-lo"*). O raciocínio continua valendo, mas a consequência não estava prevista: quando Gaspar
  sumiu em 01/09 ele reclamou **uma vez**, e na rodada seguinte a estação já não estava na lista da
  anterior — **seis dias** de silêncio enquanto o cron insistia a cada 15 min. Agora há **memória
  rolante de 3 dias** (`MEMORIA_DIAS`): quem nunca veio não é cobrado, quem veio ontem continua
  sendo, e quem passa do prazo é esquecido para o estado não crescer nem o vermelho virar eterno. A
  saída explícita é `ESTACOES_APOSENTADAS` — **o silêncio passa a ser decisão escrita e datada**, e
  cada entrada precisa do motivo e de uma linha `SAI DAQUI quando…`, com teste exigindo as duas. A
  régua de Gaspar entrou aposentada; o que a tira de lá é a resposta ao ofício C10. **A migração do
  estado antigo carimba tudo com agora** — carimbar com "ontem" acusaria sumiço falso na estreia,
  deixar vazio faria o vigia estrear cego. Onze testes novos, mais conferência contra o `ultimo.json`
  publicado: migração com Gaspar aposentada não cobra, régua viva sumida ontem é acusada, e a mesma
  sumida há quatro dias é esquecida.
- [x] **Gaspar: 49 registros importados, 21 segurados — a coluna do ANO está desalinhada em dois
  trechos da fonte (07/09/2026).** A tabela chegou pelo celular do Jefferson (a página é
  inalcançável daqui e da VPS): **70 linhas, 1852–2023**. Gaspar sai de **zero** picos para **49** —
  a maior entrada única já feita na base. **O achado:** 21 registros não pareavam, e as duas
  hipóteses óbvias foram refutadas no conjunto ("mês um a menos" conserta 6 e quebra 38; "ano
  deslocado uma linha" conserta 12 e quebra 29). Mas **onze dos acertos casam com dia e mês
  IDÊNTICOS** a um evento já cadastrado em outro ano — ~1/365 por caso — e ficam em **dois trechos
  contíguos** da tabela. Data imprecisa de registro antigo não produz onze igualdades exatas: é
  coluna que escorregou uma linha. **Por isso não entram:** se o ano está errado, o pico de 8,43 m
  publicado em 1939 é o de 1943, e parear Gaspar-1939 com Blumenau-1939 cruzaria águas de cheias
  diferentes. Não dá para saber daqui se escorregou só o ano ou a data inteira. As duas linhas que o
  levantamento já estranhava (`09/11/2011` e `09/06/1983`) **estão assim na página** — não era erro
  de transcrição.
- [x] **A importação NÃO destravou a previsão Blumenau → Gaspar, e a surpresa é instrutiva.** São
  **48 pares no mesmo evento e ZERO utilizáveis**: Gaspar é `régua`, Blumenau é IBGE ou nulo, e a
  previsão pareia igual com igual — corretamente, porque 20 cm de datum é erro que ninguém vê.
  Funciona **Gaspar × Indaial (9 pares, ambos régua)**. **Consequência:** resolver o datum de
  Blumenau ficou muito mais valioso — antes bloqueava correlação com uma cidade sem dado, agora
  bloqueia com uma que tem 48 picos e 1.617 cotas de rua, a 2 h a jusante no tronco.
- [x] **A trava dos meses pareados disparou 38 vezes, e medir provou que era propriedade da fonte.**
  `test_os_desalinhados_dos_dados_reais_sao_EXATAMENTE_os_conhecidos` reprovou — como devia. A
  premissa da trava é que as duas cidades registram os MESMOS eventos, e com Gaspar é falso: nos
  meses em que Gaspar registra, a mediana de Blumenau é **11,13 m** (mínimo 8,50); nos que não
  registra, **9,60 m** (mínimo 5,65). **Nenhum evento de Blumenau abaixo de 8,50 m tem par em
  Gaspar** — o menor pico da lista é 6,19 m e a primeira rua alaga a 6,20 m: é lista de cheias que
  ALAGARAM. Entrou `LISTAS_SO_COM_CHEIA_GRANDE` com o motivo medido, e três testes: exceção precisa
  de motivo, precisa continuar curta (máx. 3 cidades), e **a esparsidade tem de continuar verdadeira
  no dado**. Ruído de 38 avisos é como uma trava morre — deixando de ser lida. Detalhe em
  `docs/GASPAR-IMPORTACAO.md`.
- [x] **Corrigi a minha própria auditoria: os "10 elos de trânsito faltando" não são 10 coisas a
  procurar (07/09/2026).** A primeira versão de `docs/LACUNAS-DE-DADOS.md` listou os dez numa tabela
  chapada, sob o título "os elos que faltam" — lê-se como lista de tarefas. Fui à fonte: **nove
  faltam por falta de fonte, e um não é tempo de trânsito nenhum.** O `indaial → blumenau` tem as
  DUAS pontas na Tabela 7.5.1 da JICA, e a diferença é **+0 h** nas cheias de 5 e 10 anos e **−1 h**
  nas de 25 e 50 — porque o Rio Benedito entra entre as duas e **adianta** o pico de baixo.
  Preencher um positivo ali diria a quem está em Blumenau que tem horas que não tem. Os outros nove
  faltam por dois motivos que agora saem escritos: a JICA **não lista** Lontras, Ascurra, Rio dos
  Cedros, Vidal Ramos, Botuverá nem Guabiruba; e Timbó, Ibirama e Brusque têm **relógio próprio** —
  o pico vem da chuva na sub-bacia, então o número da tabela não é tempo de roteamento. A
  classificação é **derivada** de `transito.json` (novos campos `relogio_proprio` e
  `cidades_na_tabela`, versão legível por máquina do que a prosa já dizia), não escrita à mão. **Erro
  meu no caminho, travado por teste:** a primeira classificação olhava `relogio_proprio` sem checar
  antes se a cidade está na tabela, e marcou `guabiruba → brusque` como relógio próprio — o relógio
  próprio de Brusque vale em relação ao **Açu**, e Guabiruba é vizinha dela no **Mirim**.

- [x] **Brusque: a pergunta estava errada, não a resposta (07/09/2026).** Eu vinha procurando "a cota
  de alerta de Brusque". A cheia de 31/08–01/09/2026 diz que essa pergunta não tem resposta: a Defesa
  Civil declarou **atenção** com a régua de Brusque em **3,49 m** (Vidal Ramos 3,31 · Botuverá 4,86) e
  **manteve "atenção"** no dia seguinte com Brusque em **5,04 m**, depois de um pico de 5,74 m com
  alagamentos nas áreas previstas. A mesma palavra cobriu 3,49 e 5,04 — e a nossa `atencao` de 4,80 m
  cai **entre** as duas. Consequência que a tela carrega: em um momento o site pinta **mais calmo**
  que a Defesa Civil e em outro **mais grave**, nos dois casos por motivo estrutural. A Defesa Civil
  olha **Vidal Ramos → Botuverá → Brusque** e a tendência — a lógica montante → jusante que este
  projeto quer construir, e cujos dois elos estão entre os que faltam em `transito.json`. Gravado em
  `cotas_ressalva`; **nenhuma cota foi mudada**, e não se inventa `alerta`. O que NÃO se conclui: que
  4,80 m está errado — 3,49 m foi a régua quando um estado de BACIA foi declarado, não um limiar de
  Brusque.
- [ ] **Gaspar: 71 registros de 1852 a 2023 na página oficial, com uma armadilha que vira teste.** A
  fonte traz **`20/11/1855 → término 24/11/9855`**. O importador **não pode** virar 9855 em 1855 em
  silêncio: preserva o original e marca a data como anômala — é a classe de erro que este projeto
  persegue, o conserto invisível que apaga a prova de que a fonte errou. Ressalva anterior de pé: a
  data publicada é de **início do evento**, não do pico, e não calibra trânsito. Gaspar tem hoje
  **zero picos**, então esses 71 seriam a maior entrada única já feita na base.
- [ ] **83690000 é reconciliação de VERSÕES, não um offset.** Documento da ANEEL registra que a ANA
  informou revisão dos dados fluviométricos da estação, **incluindo a curva-chave**, dados **pós-2008
  não consistidos**, e área de drenagem divergente que a ANA **alterou no HidroWeb em março de 2016**.
  Estudo da UNIVALI dá **9.850 km², ~66% da bacia**, e lembra que estação de curva-chave deve ficar
  fora da influência da maré. Baixar a série e comparar picos sem saber de qual versão cada valor veio
  produz resultado que parece limpo e não é. ⚠️ **A área não se funde:** o inventário dá 9.790 km² para
  a **83520000 WARNOW** (sucessora) e a UNIVALI 9.850 km² para a **83690000** — estações diferentes,
  e a área da 83690000 mudou de cadastro em 2016. Guardar lado a lado.
- [x] **Maré: a fonte está definida, com uma correção.** **Fechado em 08/10/2026:** `data/mare-itajai.json` traz a tábua do CHM de 2026 inteira, de 01/01 a 31/12, com 876 preamares, importada por `scripts/importar_mare_chm.py`. O fim de 30/09 não vale mais. Porto de Itajaí é a **tábua nº 52, p. 166–168**
  do CHM para 2026. A Marinha **comercializa a edição completa**; o que é aberto é o produto de dados
  **por estação**. Não presumir que exista um PDF gratuito da edição inteira. A tábua atual acaba em
  **30/09/2026**.
- [ ] **🔴 Indaial COMPDEC ↔ DCSC-00006: a busca voltou vazia, e isso se registra.** Nova rodada com
  DCSC-00006, SDC-SC, COMPDEC, datas de out/2023, API e combinações **não recuperou o valor histórico
  simultâneo**. Continua `COMPDEC 05/10/2023 08:00 = 5,27 m` contra `DCSC-00006 = desconhecido`. **O
  offset não vai ser fabricado.** O caminho deixa de ser busca textual e passa a ser API/backend do
  monitoramento estadual, arquivo histórico, ou ofício. Detalhe em
  `docs/PESQUISA-2026-09-07-TERCEIRA-RODADA.md`.

- [x] **Brusque ganhou `codigo_ana`, e o que faltava não era da ANA (07/09/2026).** O candidato
  83900000 BRUSQUE (PCD) estava travado pelo `falta`: *"o nosso `codigo_dcsc` de Brusque é NULL — os
  51 m são até a DCSC-00019, que este repositório nunca afirmou ser este pino"*. A resposta estava
  dentro de casa, em dois lugares independentes: o pino de Brusque cai a **3,5 m** da DCSC-00019 em
  `data/brutos/dcsc-estacoes-coordenadas-bacia-itajai.json`, e `scripts/coleta_nivel_sc.py` **já lia**
  DCSC-00019 como `brusque` para publicar a leitura ao vivo do site — a ligação existia em CÓDIGO e
  não estava no DADO. Com o elo escrito, a 83900000 fica a **≤ ~55 m** do pino por desigualdade
  triangular; está gravado como **limite, não ponto**, porque a coordenada da estação continua não
  transcrita. **Vidal Ramos, Botuverá e Guabiruba estavam na mesma situação** e ganharam
  `codigo_dcsc` junto: o Mirim inteiro estava fora do `CODIGO_DCSC_ESPERADO`, a trava que impede o
  código sumir em silêncio — valia só para o Açu. Novo teste exige que o pino de TODA cidade com
  `codigo_dcsc` caia a menos de 50 m da estação; passa nas treze.
- [x] **As oito estações da ANA foram lidas — Ituporanga fechou, quatro "nãos" ficaram provados
  (07/09/2026).** `scripts/ana_inventario.py` rodou **na VPS**, porque este ambiente tem
  `*.ana.gov.br` bloqueado. Todas as oito são fluviométricas. **Ituporanga = 83145140 DCSC
  BARRAGEMSUL JUSANTE**, a 45 m do pino — mas a série é **curta (desde 10/2020)** e a régua lê água
  **amortecida pela barragem**. **A armadilha era a outra:** a 83250000 se chama ITUPORANGA, é
  fluviométrica e tem 97 anos de escala (1929) — e fica a **9,59 km**, drenando 1.650 km² contra os
  1.170 da nossa. Gravada como `codigo_ana_nao_e`. **Quatro nãos:** Indaial × WARNOW (3,95 km — e a
  antecessora já ficava a 4,1 km, ou seja **a estação da ANA em Indaial nunca foi a nossa**),
  Botuverá × BOTUVERA-MONTANTE (3,47 km), Ilhota × ILHOTA-JUSANTE (1,18 km) e Taió × BARRAGEM OESTE
  (4,35 km). **Sobrou uma decisão:** Ibirama × 83440000 a **476 m** — nem os 10 m de Gaspar nem os
  6,9 km de Blumenau; resolve olhando o Hercílio, cujo traçado não está em `data/rios/`. **A
  ressalva de Rio do Sul encolheu:** a 83094000, que fica a 35 m da nossa régua, **encerrou a escala
  em 08/2005** — para o presente não há escolha a fazer. Dois sinais de cadastro frágil nela: área
  igual à do Açu e início de escala em **1800-01-01**, que não é data. Detalhe em
  `docs/CODIGOS-ANA-PENDENTES.md`.
- [x] **Um defeito meu, achado na saída do próprio script.** A distância saía com
  `f"{d:,.0f} m"`, e a execução real imprimiu **`4,350 m`** para 4.350 metros. Em português a
  vírgula é separador **decimal**: lê-se 4,35 m. Erro de mil vezes, e na direção que faz estação
  distante parecer colada na régua — o vínculo errado que o script existe para impedir. Os
  vereditos estavam certos (a comparação usa o número), a leitura é que enganava. Agora acima de
  1 km sai em km, com vírgula decimal, e nunca há separador de milhar.
- [x] **A trava do código ANA passou a medir contra DUAS referências, valendo a mais perto.** Ela
  media só contra o traçado do rio, e reprovou a 83145140: 45 m do pino, **21,4 km** do traçado
  PARCIAL do Itajaí do Sul. A estação não está em outro rio — o rio é que não está desenhado. A
  primeira correção mediu só contra o pino e reprovou **Blumenau**, onde o problema é o oposto: o
  pino é régua de **chuva** a 3 km do talvegue, e a 83800002 está a 6,94 km dele e a **49 m** do
  traçado. A pergunta é uma só ("esta estação é de outro curso d'água?") e cada referência falha num
  caso diferente. Três testes por sabotagem travam os dois casos e o buraco que a regra do mínimo
  poderia abrir.
- [x] **A lista do que falta agora é medida, não lembrada (07/09/2026).** `scripts/auditar_lacunas.py`
  cruza `estacoes.json`, `enchentes.json`, `transito.json` e `cotas-ruas.json` e escreve
  `docs/LACUNAS-DE-DADOS.md`: sete camadas por cidade e a lista de busca ordenada por impacto.
  Reexecutar em vez de editar o documento à mão. **O que a primeira execução mediu:** 12 das 19
  linhas do eixo **sem leitura ao vivo** (só Itajaí, Blumenau, Rio do Sul, Brusque, Taió e Vidal
  Ramos publicam); 6 cidades **sem cota nenhuma** e 5 com **cota incompleta**; **149 picos e ZERO
  com hora**, o que mantém `transito.json` como tabela de projeto e deixa `calibrar_transito.py`
  sem o que calibrar; 13 cidades **sem nenhum pico**; **10 elos de trânsito faltando** na topologia — os
  trechos que existem PULAM cidades (`rio-do-sul → indaial` salta Lontras e Ascurra), e entre Rio
  do Sul e Blumenau não há um único elo consecutivo; **2.613 cotas de rua sem coordenada** (Blumenau 2.023 e Rio do Sul 555 — aparecem na
  busca por nome, não no mapa); **41 registros de Blumenau com `referencia: null`**, que é a
  REGRA_REFERENCIA_BLUMENAU em número; e a **tábua de maré acabando em 30/09/2026**, sem altura.

- [x] **Os três códigos ANA estão CONFERIDOS no HidroWeb (06/09/2026).** 83800002 = **BLUMENAU (PCD)**,
  83300200 = **RIO DO SUL - NOVO**, 83050000 = **TAIÓ** — todas fluviométricas. Responde a pergunta 2 do
  ofício C6 sem esperar a ANA. Gravado como `codigo_ana_verificado` + `codigo_ana_nome`. **Também
  confirmado:** as datas de `enchentes.json` estão certas (o máximo mensal de Blumenau cai exatamente em
  09/07/1983 e 07/08/1984), e o **"NOVO" de Rio do Sul não é quebra de série** no nosso período — a
  estação cobre 1978–2026 sem nenhum ano faltando. ⚠️ **Falta a COORDENADA** das três: sem ela o vínculo
  cidade↔estação continua por NOME, e a regra nº 1 pede coordenada.
- [ ] **⛔ O teste da REGRA_REFERENCIA_BLUMENAU NÃO pôde ser executado — e o motivo agora é medido.** O
  teste previa ler o pico de 09/07/1983 e 07/08/1984 no HidroWeb. **Mas para 1983 e 1984 o HidroWeb só
  tem MÉDIA DIÁRIA**; leitura instantânea só começa em **1989**, conferido ano a ano. O que há: **15,19 m**
  (1983) e **14,85 m** (1984), contra 15,34 e 15,46 do cadastro — mas **média do dia contra pico
  instantâneo são grandezas diferentes**, e comparar as duas é o mesmo erro de natureza que o projeto
  recusa em outros lugares. **A regra continua valendo, agora por motivo medido e não por falta de
  tentativa.** **E há um achado que precisa de explicação antes de qualquer conversão:** em set/2011 — o
  evento que originou a regra — a série **consistida** de Blumenau dá **8,47 m no dia 9**, enquanto o
  **bruto do mesmo dia às 07:00 marca 12,48 m**, e nenhum dos dois é 12,80 nem 13,00. A série consistida
  do HidroWeb **não captura a cheia** e não serve como árbitro do datum. (Rio do Sul no mesmo evento
  fecha: 12,32 consistido e 12,39 bruto, ambos no dia 9 — o problema é específico de Blumenau.)
  **O que resolve, e é a próxima busca de maior valor:** o **INVENTÁRIO da estação 83800002**, que traz
  latitude, longitude, altitude e a **COTA DO ZERO DA RÉGUA** — essa última responde o datum
  **diretamente**, sem comparar picos, e de quebra fecha a lacuna de coordenada do C6. Ver
  `docs/HIDROWEB-BLUMENAU-E-RIO-DO-SUL.md`.

- [x] **TRÊS coisas diferentes se chamam "cota", e agora há trava medida (06/09/2026).** O app do
  ArcGIS de Itajaí publica 3.434 pontos chamados **"Cotas de Inundação"**, campo **`cota`** — e não é
  cota de rua: são **lâminas**, de **0 a 2,86 m, mediana 0,60**, quanto a água subiu naquele endereço.
  **Cota de rua é o NÍVEL DO RIO em que a rua alaga**; e há ainda a **cota altimétrica** (terreno,
  0,15 a 370 m). Se as lâminas entrassem em `cotas-ruas.json` porque "as duas têm cota", o site diria
  *"a sua rua alaga com o rio em 0,60 m"* — nível em que o rio está quase sempre. **A separação é
  medida:** as 4.588 cotas de rua do cadastro têm mínimo **3,11 m** (Blumenau 7,40 · Gaspar 6,20 ·
  Brusque 3,76 · Rio do Sul 3,11) e **nenhuma abaixo de 3,00**; as lâminas, nenhuma acima de 2,86. As
  faixas **não se tocam**, e `valida_cota_de_rua_nao_e_lamina` põe o piso no vão entre elas, com escape
  declarado (`cota_baixa_conferida`). Sabotagem conferida.
- [ ] **O ArcGIS de Itajaí: metade já era nossa, e o que falta é o melhor.** Conferido feição a feição:
  as **357 manchas** do `historico_inundacoes` são **duplicata** do que já temos pelo GeoItajaí — as dez
  camadas batem, inclusive as 32 partes de 2011 e as 155 de 2015 —, então o arquivo de 1,9 MB **não foi
  acrescentado**. **Duas correções ao levantamento:** 2014-06 **não é evento novo** (está em
  `inundajunho2014.geojson` desde o início, mesmas 55 feições), e os **5.237 pontos cotados também já
  estão** no repositório, com `_meta` avisando que são altura de terreno. **O que é genuinamente novo e
  ainda falta:** as **3.434 lâminas por endereço** (363 KB — o achado, e nenhuma outra cidade da bacia
  tem), as **17.120 curvas de nível a 1 m** (456 MB, paginar na VPS), os **57.418 lotes** (geocodificação
  por lote) e as **129.296 edificações com número de pavimentos** (a orientação em enchente é subir de
  andar). E `Hidrografia_Trecho_Drenagem`, provável fonte dos ribeirões Murta e Canhanduba que faltam no
  traçado. ⚠️ **Acentuação corrompida na origem** (mojibake latin1→utf8): corrigir no processamento.
- [ ] **⛔ O DATUM VERTICAL do terreno de Itajaí não está declarado.** Nem as curvas de nível nem os
  pontos cotados dizem o datum; o CRS horizontal é EPSG:31982, o vertical não está em lugar nenhum. **Sem
  ele nada disso vira "até onde a água chega"** — subtrair o nível da régua DC-01 de uma cota altimétrica
  é o erro de referência que o projeto já cometeu em Ilhota, Brusque e na série de Blumenau. Dois
  caminhos: perguntar ao GEOItajaí/COMPDEC o datum e o offset para o zero de cada régua DC, ou **derivar
  empiricamente** cruzando mancha por faixa de lâmina com curva de nível do mesmo evento — se a mancha de
  "0,41 a 0,60 m" de out/2015 acompanha a curva de 3 m, o offset sai da comparação. Ver
  `docs/ITAJAI-ARCGIS-INVENTARIO.md`.
- [ ] **Um terceiro app do ArcGIS de Itajaí apareceu, e não dá para saber o que é daqui.** Jefferson
  trouxe `webappviewer/index.html?id=4e097e762ffc484e84648905f0d75347` — **não é** nenhum dos dois já
  catalogados (`131634ab…` das lâminas por endereço, `0a0f5df5…` do histórico). **O proxy deste ambiente
  bloqueia `arcgis.itajai.sc.gov.br`** (`CONNECT tunnel failed, 403`), então nada foi inferido: id de app
  não diz o que o app mostra, e chutar aqui seria inventar fonte. **Um minuto de navegador responde:**
  F12 → Rede → filtrar `rest/services` e ver **qual serviço ele consome** — se for `historico_inundacoes`
  já temos o bruto inteiro; se for pasta nova, é fonte nova. E olhar se **alguma camada tem campo de
  nível de RÉGUA**, que é o bloqueio das manchas ao vivo. ⚠️ Número entre 0 e 3 é **lâmina**, não cota de
  régua — o app da prefeitura chama a lâmina de "cota". Detalhe em `docs/ITAJAI-ARCGIS-INVENTARIO.md`.
- [ ] **⚠️ A coleta automatizada do ArcGIS de 08/09 FALHOU inteira, e o relatório dela não diz isso.**
  Os **seis arquivos** que produziu são todos `*_ERROR.json`, e a tabela de camadas veio com cabeçalho e
  **nenhuma linha** — zero registros. Mas o texto ao redor afirma o contrário: *"o serviço declara
  EPSG:4326, limite de 1000 registros e dez camadas"*, *"os `*_metadata.json` preservam esquema e
  campos"* (não existe nenhum `*_metadata.json`, existem `*_metadata_ERROR.json`) e um título
  *"Conteúdo histórico confirmado"* cuja lista de dez camadas **é o que este repositório já tem desde
  06/09** — conhecimento anterior reapresentado como achado. **Nada entrou em `data/`; não havia o que
  entrar.** Ela também **não olhou o app que motivou a coleta** (`4e097e76…` não aparece no relatório) e
  trouxe um **segundo id não catalogado**, `03542d8f541c4392bc542b01ca979c6d` — possivelmente o item de
  web map que o outro app consome, mas isso é hipótese, não achado. **O que destrava é barato: os seis
  `*_ERROR.json`.** Só o `.md` foi trazido, e é ele que não diz *por que* falhou — `499 Token Required`
  vira ofício, `403` de saída vira refazer de outra rede, 404 vira corrigir a URL. Coisas opostas.
  ⛔ E o "próximo alvo" proposto (procurar a "Tabela 13" no ArcGIS) **é caçada encerrada e no lugar
  errado**: a Tabela 13 é de outra **edição do PDF do PLANCON**, não uma camada de ArcGIS. Detalhe em
  `docs/ITAJAI-ARCGIS-INVENTARIO.md`.
- [x] **A auditoria de lacunas mandava procurar duas coisas que já estavam achadas.** Dois buracos
  falsos, o mesmo defeito: **(1)** o auditor lia só o `cotas_m` do NÓ da cidade, e por isso dizia
  *"Itajaí: sem cota nenhuma"* — de uma cidade cujas **onze réguas** citam o PDF do PLANCON por URL e
  cujos onze valores foram conferidos, 11 de 11, contra a v17. O `cotas_m` vazio da cidade está
  **certo**: Itajaí não tem uma escala, tem onze, e um número só ali seria mentira; errado era ler o
  vazio como buraco. A coluna passa a ter **três estados** (`sim` · `11×` · `—`) — achatar os dois
  primeiros num `—` era o que criava o buraco. **(2)** O item da maré mandava *"procurar a tábua anual
  do CHM"*, que a rodada 2 já tinha achado: ela cobre outubro, novembro e dezembro de 2026. **Não é
  busca, é importação** — a parede da FONTE é 31/12/2026, e 2027 é espera, não busca. Nada foi gravado
  em `data/` nos dois casos: a correção é no relatório, e inventar uma "cota de Itajaí" para calar o
  auditor seria o erro oposto. "Sem cotas de atenção/alerta" caiu de 12 para 10 cidades. **Por que
  importa mais do que parece:** buraco falso gasta o tempo de quem procura e ensina a desconfiar da
  lista inteira — que é o contrário do que uma lista de busca serve para fazer.
- [x] **A busca da série da ANA não eram doze buscas iguais — cinco já estavam feitas.** O item 5 da
  auditoria listava as doze cidades sem `codigo_ana` sob um título só. **Quatro já tiveram a busca
  feita e RECUSARAM a estação achada**, com distância medida e motivo gravado: Indaial (`83520000
  WARNOW`, 3,95 km), Ilhota (`83870001 ILHOTA-JUSANTE`, 1,18 km), **Vidal Ramos** (`83892990
  SALSEIRO`, 6,8 km) e Botuverá (`83892998 BOTUVERA-MONTANTE`, 3,47 km). Mandar "procurar a estação de
  Vidal Ramos" sem dizer que a SALSEIRO já foi achada e recusada **convida a trazer de volta a mesma
  estação** — que é exatamente como um pareamento errado entra, e o projeto já pagou por isso duas
  vezes (Brusque e o próprio Salseiro). Agora a recusada é **nomeada na tabela**, de propósito, para
  não voltar. E **Ibirama não é busca, é DECISÃO**: a candidata `83440000` está a 476 m, a distância
  já foi medida, e o que falta é critério — o traçado do Hercílio, que não está em `data/rios/`.
  Restam **7 buscas de verdade**. Mesma divisão que o item 7 já fazia para os elos de trânsito.
  Achado de brinde: cortar o motivo no primeiro `.` partia a coordenada `-27.38547` ao meio e
  imprimia `(-27` numa tabela sobre coordenadas — **número mutilado parece dado**, e é pior que
  número nenhum. `primeira_frase()` corta em `. ` e tem teste.
- [x] **🔴 Uma divergência de Brusque tinha virado registro, e o ranking das cheias saía errado.** O
  10,30 m de 1984 estava no arquivo **duas vezes**: como registro solto `1984` e como divergência
  dentro do registro `1984-08` (10,50 m) — com a fonte dizendo, ela mesma, *"valor anterior deste
  repositório"*. Alguém moveu o valor para `divergencias`, que é o que o `CLAUDE.md` manda
  (*"não criar dois registros para o mesmo evento"*), e esqueceu de apagar a linha original.
  **O estrago não é a contagem, é a ORDEM:** o evento fantasma empurrava tudo abaixo dele uma
  posição. A cheia de **2011 aparecia como 3ª maior de Brusque quando é a 2ª**, e a de **17/11/2023
  como 4ª quando é a 3ª** — que é exatamente o número que a imprensa da cidade usa e que o morador
  lê. **Corroboração independente:** Jefferson trouxe uma matéria de `omunicipio.com.br` intitulada
  *"enchente desta sexta-feira é terceira maior registrada em Brusque"*; das nossas cheias de Brusque
  só 17/11/2023 é sexta-feira **e** candidata a terceira maior — e ela só bate com o jornal **depois**
  da correção. (O domínio está bloqueado pelo proxy deste ambiente; a matéria **não foi lida**, e
  **nenhum valor foi alterado por causa dela** — a duplicata se provou pela evidência interna.)
  `valida_divergencia_que_virou_registro` passa a barrar o padrão, e um teste trava as quatro
  primeiras posições de Brusque. 197 → 196 registros; nenhum número mudou, um sumiu de onde estava
  duplicado.
- [x] **🔴 Quatro escadas de cota neste repositório, e nenhuma amarrada às outras.** Achado aplicando
  ao enchentes uma lição do repo **Premercado**, que a aprendeu em produção: *o mesmo indicador tinha
  duas contas com o mesmo nome e elas divergiam em silêncio* — "RSI 64,6" num painel e "RSI 67,2" no
  outro, mesmo ticker, mesmo instante. A grandeza duplicada aqui é **a faixa de aviso**, que pinta a
  cor da tela e decide se o bot toca, e ela é calculada em quatro lugares: `alerta_cotas.FAIXAS`,
  `bot.ORDEM_COTAS`, `validar_dados.ORDEM_DAS_FAIXAS` e `tempoReal.CHAVES_QUE_PINTAM`. **As contas nem
  usam o mesmo critério:** o bot escolhe a faixa pela POSIÇÃO na escada, o site escolhe pelo MAIOR
  VALOR — só coincidem enquanto o cadastro for monotônico, o que um terceiro arquivo garante.
  **Divergência VIVA:** `monitoramento` não está na escada do bot, então em **Taió** (monitoramento
  5,00 m, atenção 7,00 m) o pino acende no site e o bot fica calado — e Taió estava em **4,54 m**, 46
  cm abaixo. Nada mudou de comportamento: o silêncio virou `alerta_cotas.NAO_DISPARAM_AVISO` com o
  motivo escrito. **Jefferson decidiu em 08/09/2026 manter o bot calado em monitoramento** — é a fase
  que a COMPDEC OLHA, não a que anuncia, e avisar ali gasta a atenção que a noite da cheia vai
  precisar. A tela continua PINTANDO, e isso está certo: cor é informação para quem já está olhando,
  aviso é interrupção que vai atrás da pessoa — não precisam do mesmo limiar. **Divergência aparente, resolvida pela evidência:** o bot e o
  validador ordenam `inundacao` e `emergencia` de formas opostas — e a pergunta é **mal formada**,
  porque são **o mesmo degrau com nomes municipais diferentes**: Rio do Sul e Blumenau chamam o topo
  de "inundação", todo o resto de "emergência", e nenhuma cidade usa os dois. `teste_escadas_de_cota.py`
  amarra as quatro, com tripwire para o dia em que alguma cidade publicar os dois.
- [x] **`ruff` na CI, com a config e o raciocínio emprestados do Premercado.** O repo não tinha lint de
  Python. A config de lá é estreita **de propósito** — *"uma checagem que reprova código correto ensina
  todo mundo a ignorá-la"* —, e foi por isso que aquele repo ficou três meses sem lint nenhum. Rodada
  aqui: **30 achados e nenhum `except:` nu**, que é o que mais importaria num coletor de cron (engole
  SIGTERM junto). Vinte corrigidos automaticamente; dos três restantes, um era **falso positivo em
  espírito** — o `import requests` do `coleta_mares.py` É a sonda de disponibilidade, o `ImportError`
  é o objetivo — e ficou com `noqa` e o motivo. Os outros dois eram linha morta.
- [x] **🔴 Nenhuma verificação do repositório sabia dizer se o site MONTA.** Em 08/09 o `npm run build`
  passou, os **494 testes** passaram, e o site abriu no celular mostrando só isto: *"Emergência: ligue
  199… Carregando os dados dos rios…"*. Aquele "Carregando" é a **casca estática do `index.html`** — o
  texto que existe antes de o React montar. **Naquele caso a causa era o endereço** (o site usa
  `HashRouter` e o link foi passado sem o `#`), não um defeito do código — mas o buraco que ele revelou
  é real: um import circular, um erro em tempo de módulo ou um asset com caminho errado derrubariam o
  site inteiro **com todas as luzes verdes**. `web/testes-navegador/fumaca.mjs` carrega o build num
  Chromium e falha se a casca continuar na tela, se o **199** sumir, se uma rota profunda não renderizar
  a cidade, ou se qualquer asset **do próprio site** falhar. **Roda com a rede externa cortada** — não
  depende de o runner alcançar o GitHub, e de quebra prova que a tela sobrevive sem dado ao vivo, que é
  o que precisa acontecer numa noite de cheia. **A guarda foi provada mordendo:** sabotei o caminho do
  bundle (o bug real do dia) → 7 falhas, com o nome do asset quebrado; e injetei exceção em tempo de
  módulo → 2 falhas. *Uma primeira tentativa de sabotagem quebrou a COMPILAÇÃO, o `dist` não foi
  refeito e o teste passou contra o build antigo — falso verde da sabotagem, não do teste, e o motivo
  de a prova ter sido feita no `dist` e não no fonte.*
- [x] **✅ Salseiro × Vidal Ramos: a recusa deixou de ser argumento e virou MEDIÇÃO.** Desde 01/09 o
  repositório recusava vincular a estação `83892990 SALSEIRO` (EPAGRI/CIRAM) à nossa régua de Vidal
  Ramos, e o `docs/fontes-tempo-real.md` dizia o que resolveria: *"coordenada da estação ou duas
  leituras a menos de 30 min uma da outra"*. O **boletim 155 de 08/09** deu a segunda leitura.
  **Salseiro às 08:00 = 1,72 m; a nossa Vidal Ramos às 07:51 = 2,42 m.** Nove minutos de distância,
  **diferença de 0,70 m** — e desta vez o rio não confunde: **38 leituras hoje com amplitude de 1 cm**,
  então não é "parte régua e parte subida" como na tentativa de 31/08. São réguas diferentes, medido.
  **Por que a armadilha convida:** Salseiro é localidade **rural de Vidal Ramos**, e a EPAGRI publica a
  estação sob o nome do município — o rótulo é administrativo, não afirma qual é *a* régua da cidade.
  ⛔ **E os 0,70 m NÃO são fator de conversão:** uma medição, num nível só, entre réguas a 6,8 km, não
  descreve a relação delas na cheia — que é justamente quando alguém teria a ideia de converter. Serve
  para provar que são diferentes; não serve para ligá-las. Seis testes travam a ressalva, inclusive um
  que confere que o bruto do boletim continua em `data/brutos/`: medição sem a fonte guardada é
  afirmação, não prova.
- [x] **A escala da SALSEIRO existe, é oficial, e não é de Vidal Ramos.** A página de detalhes da
  estação publica normalidade < 3,00 m, atenção > 3,00 m e emergência > 4,50 m. É a tentação perfeita —
  Vidal Ramos está **sem cota nenhuma**, a escala existe, e tem o nome do município do lado. E é errada:
  no mesmo dia as duas réguas leram **1,72 m** (Salseiro) e **2,42 m** (a nossa) com nove minutos de
  diferença, então aplicar 3,00 m à nossa leitura pintaria **atenção** num estado do rio que a própria
  Salseiro ainda chama de normalidade. **Cota pertence a uma régua, não a um município.** Os números
  ficam registrados **com o dono**, e há teste que cai se 3,00 ou 4,50 aparecerem como cota de Vidal
  Ramos em qualquer lugar do cadastro.
- [x] **A série histórica da 83892990 foi pedida e veio VAZIA — resultado negativo, guardado.** O bloco
  registrava a oportunidade: *"vale pedir a série histórica — para o histórico do rio, jamais para as
  cotas da sede"*. O botão "Baixar série histórica" devolveu **233 bytes**: cabeçalho (`data`,
  `historico`, `chuva`, `cota`, `manual`) e **nenhuma linha**. Guardado assim mesmo em `data/brutos/`,
  porque **resultado negativo não guardado vira a mesma busca daqui a um mês** — e há teste que cai se
  o arquivo passar a ter linha, para o texto mudar junto. O caminho que resta para o Mirim a montante de
  Brusque é o **HidroWeb**, não este exportador.
- [x] **⚠️ Armadilha da fonte: a página não envelhece o dado.** A tela mostrava *"Estação em situação de
  NORMALIDADE"* em faixa **verde**, com "Nível do Rio: 1,39 m" — e a última medição era de **18/04/2026
  10:00**, quase **cinco meses** antes. O verde não some com a idade; a data fica só no título. No mesmo
  dia o boletim da EPAGRI publicava 172 cm para a **mesma estação** às 08:00 — o número não é o mesmo nos
  dois sistemas. Qualquer coleta futura dali tem de **exigir carimbo fresco e recusar sozinha**, que é o
  que este site já faz com as próprias leituras e o oposto do que essa fonte faz.
- [ ] **⚠️ O ArcGIS de Itajaí pode estar com ESCRITA aberta ao público — verificar e comunicar.** **Verificado em 10/10/2026, só com leitura (`docs/ARCGIS-ITAJAI-EDICAO-2026-10-10.md`):** o `historico_inundacoes/FeatureServer` abre sem login e declara `Query,Create,Update,Delete,Uploads,Editing,Extract` no serviço e nas 10 camadas (áreas atingidas de 1983 a 2011, cotas de 2011 a 2015), sem controle por autor. Escrita não testada. **Falta:** decidir se comunica, contra a orientação de 14/09 de não oficiar Itajaí. Texto original: O
  script `coleta_inundacoes_itajai.mjs` que Jefferson trouxe avisa no cabeçalho que o
  `historico_inundacoes/FeatureServer` **expõe `Create, Update, Delete, Editing`**. Não foi possível
  conferir daqui (o proxy bloqueia o domínio) e não constava em lugar nenhum deste repositório. Se for
  verdade, **qualquer pessoa poderia alterar ou apagar as manchas históricas de Itajaí** — o registro de
  onde a água chegou em 1983, 1984, 2001, 2008 e 2011. **Verificar lendo `…/FeatureServer?f=json`**, que
  lista as capabilities sem exercer nenhuma, e **comunicar ao GEOItajaí/COMPDEC**. ⛔ **Não testar
  escrita em serviço de produção alheio**, em nenhuma hipótese. Efeito colateral: se a edição é aberta,
  o bruto de 06/09 vira **cópia de segurança de um acervo alterável na origem** — mais uma razão para
  não trocar as nossas manchas pelas de lá.

- [ ] **⛔ OS PICOS DE ITAJAÍ PODEM NÃO EXISTIR PUBLICADOS — busca feita em 06/09/2026, resultado
  negativo.** Era o único passo que destravava as manchas ao vivo. **Tudo que circula com metro nas
  datas das dez manchas é régua de BLUMENAU**: 15,34 (1983), 15,46 (1984), 11,02 (2001), 11,52 (2008),
  10,51 (2013), 10,18 (2014), 10,03 (2015). A *"Itajaipedia"* **copia a série de Blumenau** apesar do
  nome; a estação ANA de Itajaí (**02648008**) é **pluviométrica**, não régua de rio; e **não há código
  fluviométrico da barra** no cadastro (há RdS 83300200, Blumenau 83800002, Brusque 83900000,
  Ituporanga 83250000, Luiz Alves 83880000). O JICA lista Itajaí em 1983 com 40 mil atingidos e **a
  célula de nível vazia**; a tese Fachi usa a mancha da DC de Itajaí com hidrograma de
  **Indaial/Blumenau**. **Isto é diferente de "ainda não procuramos".** Quem tem o número, se alguém
  tem, é a **Defesa Civil de Itajaí** — ofício, não busca. **A busca virou trava:**
  `valida_pico_copiado_de_outra_cidade` recusa pico de uma cidade igual ao de outra no mesmo evento,
  porque os números de Blumenau estão a um copiar-e-colar de distância, com o nome do evento certo ao
  lado; gravar 15,34 m como pico de Itajaí aplicaria a régua de uma cidade a 70 km rio acima. Sabotagem
  conferida: um registro de Itajaí copiado de Blumenau reprova o validador. **Achado no caminho:** a
  primeira versão da trava lia `nivel_m`, campo que não existe em `enchentes.json` (é `pico_m`) — ela
  passava em silêncio e nunca poderia disparar. Guarda que não morde é pior que guarda nenhuma.
- [ ] **⚠️ NOVE cidades pintam cor no mapa e sete não declaram de qual régua são as cotas.** **Atualização de 08/10/2026:** restam duas. O `validar_dados.py` acusa só Ilhota e Taió; Taió segue com a régua das cotas em aberto (ver `regua_das_cotas_id`). Medido em
  06/09/2026. A regra nº 1 do projeto — não aplicar a cota de uma régua à leitura de outra — existia em
  palavras e **não havia campo onde ser conferida**; as **dezesseis** estações ao vivo têm `regua: null`.
  O caso com nome é **Rio do Sul**: as cotas 4,50/5,50/6,50 são da **Ponte Dom Tito Buss** e a leitura
  chega como **Estação MKS** (`conferir_par_regua.py`) — réguas de nome diferente, e **é esse par que
  pinta a cor do mapa**. Preenchido `regua_das_cotas` onde a fonte NOMEIA a régua (Rio do Sul e Brusque,
  Ponte Estaiada), e `valida_regua_das_cotas` passa a **avisar** as que faltam. **Aviso e não erro de
  propósito:** virar erro reprovaria as nove de uma vez e o conserto seria apagar cota — tirar cor do
  mapa de uma cidade durante cheia é decisão de quem mantém o projeto, não efeito colateral de
  validador.

- [x] **Brusque entrou no mapa de ruas — mostrando a cota, sem afirmar o estado (05/09/2026).** As 348
  ruas georreferenciadas dela aparecem com a cota em que cada uma começa a alagar, e o mapa **não diz
  quais já alagaram**: as cotas são da **Ponte Estaiada** (provado — cota + lâmina = 8,96 m, o pico de
  17/11/2023, em 183 dos 184 pontos com lâmina) e as **duas estações ao vivo de Brusque têm
  `regua: null`**. Comparar as duas seria usar o metro de outro lugar. **Mudei de posição sobre
  esconder:** ficar invisível não protege ninguém — some com o levantamento e não impede a conta, que a
  pessoa faz de cabeça com o número do pino ao lado. Os dois motivos de "sem estado" agora são
  distintos e a tela diz qual é: `sem-leitura` se resolve na próxima coleta, `regua-nao-provada` só com
  ofício. **Tentei destravar de verdade e não deu:** os nove registros de Brusque em `enchentes.json`
  têm `nivel_m: null`, então não há pico nosso para comparar com os 8,96 m.
- [ ] **⚠️ INCONSISTÊNCIA ACHADA, e a decisão é do Jefferson: a tela da cidade JÁ COMPARA as cotas de
  Brusque com o nível ao vivo.** O `CotasDeRua` não olha `cotas_verificado` — só a idade da leitura —,
  então em `/mirim/brusque` o site diz "faltam X m de subida" usando exatamente o par que o mapa se
  recusa a usar. Ou o mapa está rígido demais, ou o cartão está frouxo demais; as duas coisas não podem
  valer ao mesmo tempo. **Não mexi no cartão**, porque tirar de lá é remover um recurso publicado, e
  isso é decisão de quem mantém o projeto. O ofício à COMPDEC de Brusque (qual régua a leitura ao vivo
  publica?) resolve os dois de uma vez.

- [x] **As 1.613 cotas de rua de Gaspar entraram no mapa ao vivo (05/09/2026).** Era o item de maior
  valor que já tinha o dado no repositório, e o que de fato aproveita o zoom: cada ponto é uma rua, e
  **cheio** quer dizer que o rio já passou da cota dela. A conta é aritmética pura — cota levantada
  menos nível medido —, sem modelo no meio. **Quatro travas, cada uma com sabotagem que a derruba:**
  (1) **só onde o par cota↔leitura foi provado**: hoje só Gaspar; **Brusque, que tem 348 ruas
  georreferenciadas, fica de fora** porque a régua da leitura ao vivo não é a das cotas dela —
  coordenada não é passaporte, e `cotas_verificado` ausente é "ninguém conferiu ainda", não "pode";
  (2) **só de perto** (≤ 8 km na tela), porque 1.613 pontos no zoom da bacia viram nuvem e nuvem
  lê-se como **mancha de inundação**, que é outra coisa; (3) **sem leitura do rio, sem estado** — o
  ponto não afirma nada, já que "não sei" não é "não alagou"; (4) **dois estados, nunca degradê por
  metro**, com cor fora da paleta de faixa e do violeta do bruto, porque rua alagada não é faixa de
  rio. O **vazio entre os pontos continua vazio**, e o painel diz isso com todas as letras. A tabela
  é carregada sob demanda: quem abre o mapa só para ver o nível não baixa 4.572 registros.

- [x] **O Monitor abre por cidade: `/monitor/:cidadeId` (05/09/2026).** A tela da cidade já existia,
  mas o mapa dela é uma janela fixa — sem zoom, sem satélite, sem arrastar. Agora há um endereço
  próprio que abre **o mesmo Monitor** já enquadrado na cidade, com o painel dela aberto, e a tela da
  cidade leva para lá. **Reaproveitar em vez de duplicar foi a decisão de segurança:** o mapa ao vivo
  decide cor por faixa, velocidade por nível e o que cada régua pode afirmar; duas implementações
  disso divergem com o tempo, e o dia da divergência é o dia em que a mesma cidade aparece verde numa
  tela e laranja na outra. **O enquadramento mostra 24 km**, calculados da largura da bacia e não
  cravados, para caber a cidade **e os vizinhos de montante e jusante** — a cheia vem de cima, e
  enquadrar só o município esconderia o trecho de onde a água está chegando. Aplica-se **uma vez**:
  depois o zoom é de quem mexe, senão o mapa seria arrancado da mão da pessoa no meio da cheia.
  **Cidade sem coordenada, ou id errado no endereço, abre na bacia inteira** — não se inventa posição,
  e mapa em branco é pior que mapa sem zoom. Cinco sabotagens (posição inventada, zoom cravado, zoom
  abaixo de 1, lat/lon trocados, enquadramento apertado), cada uma reprova.

- [x] **Tocar no TRECHO DO RIO abre a cidade daquele trecho (05/09/2026).** Antes, só o pino respondia
  — e o pino é pequeno. Quem está numa cheia encosta no **rio**, perto de onde mora; a tela não fazia
  nada e parecia travada. A ordem do toque agora vai do alvo mais preciso para o mais largo: régua
  (14 px) → pino (26 px) → trecho (18 px), e o painel que abre é **o mesmo** do toque no pino, com o
  botão "Abrir {cidade} →". **A resposta é a cidade que PINTOU o trecho**, não a mais próxima em linha
  reta: quem encosta num trecho laranja quer saber de quem é aquele laranja, e a mais próxima poderia
  ter outra faixa e contradizer a cor debaixo do dedo. Trecho cinza não devolve chute. **Para isso o
  corte de trecho passou a ser por (faixa, âncora)**, e não só por faixa — duas cidades vizinhas na
  mesma cor formavam UM trecho, e a metade de baixo devolveria o nome da de cima. **Achado no caminho,
  anterior a este trabalho e agora documentado:** `trechoDoPonto` devolve índice de SEGMENTO, então o
  trecho entre duas cidades é pintado pela de **montante** e a **última cidade do rio não pinta nada**
  — quem colore a foz é a penúltima. Não mexi nisso: muda cor de mapa de cheia e é decisão sua. Está
  em `docs/kikikuru.md`. **Cinco sabotagens**, entre elas uma que só foi pega depois de o teste passar
  a montar a CENA de verdade em vez de `Trecho` à mão — a terceira vez nesta sessão que a folga estava
  no teste, não no código.

- [ ] **⛔ AS MANCHAS AO VIVO ESTÃO BLOQUEADAS POR DADO: Itajaí tem ZERO picos no cadastro.** Pedido:
  "quando os rios encherem, a mancha aparece no mapa", começando por Itajaí. As **dez manchas de
  Itajaí (1983–2015) já existem** e já são navegáveis por evento em `/itajai`. O que não existe é o
  número que as liga ao nível de hoje: todas têm **`pico_registrado: null`**, porque `enchentes.json`
  tem **Blumenau 113, Rio do Sul 9, Brusque 9, Taió 1, Timbó 1 e Itajaí 0**. Sem o pico do evento não
  há o que comparar com a leitura, e dizer *"o rio está em 3,20 m, então a área alagada é esta"* seria
  inventar a correspondência — com o erro caindo para o lado de fazer alguém se sentir seguro fora da
  mancha. **Segunda trava, que sobrevive à primeira:** Itajaí tem **onze réguas com zeros diferentes**,
  então não basta o pico do evento, é preciso o pico **naquela régua**. **Feito agora:** o mecanismo
  (`web/src/logica/manchasPorNivel.ts`) está pronto e **escuro** — separa "o rio já passou disto" de
  "ainda não", recusa comparar réguas diferentes, recusa pico sem régua, recusa tratar "sem leitura"
  como "abaixo de tudo", e fala sempre no **passado** (*"em 2011 o rio marcou 3,05 m e a água cobriu
  esta área"*, nunca "vai cobrir"). Oito testes e três sabotagens; **um dos testes trava o próprio
  bloqueio**, afirmando que hoje nenhuma mancha tem pico — no dia em que os picos entrarem ele cai, e
  cair é a notícia boa. **Ação:** levantar os picos de Itajaí **com a régua de cada um** (Defesa Civil
  de Itajaí, CEPSUL/ICMBio, imprensa de 1983, 1984, 2001, 2008, 2011, 2013, 2014 e 2015). É trabalho
  de fonte, não de código. Plano completo em `docs/PLANO-MANCHAS-E-TELA-POR-CIDADE.md`.

- [x] **⛔ O Itajaí do Sul não estava desenhado — a cabeceira maior faltava no mapa (05/09/2026).**
  Achado por Jefferson no Monitor em produção: **Ituporanga a 27,99 km** e a **Barragem Sul a 31,33 km**
  de qualquer linha, flutuando sobre o satélite. Pior que o pino fora do lugar: a linha que passa perto
  delas **é o Itajaí do Oeste**, então o mapa lia `Taió → Ituporanga → Rio do Sul` **em série** — a fila
  que o projeto desmontou nos dados, voltando pela porta dos fundos no desenho, que é o que o morador lê
  primeiro. **Causa raiz, medida, em duas camadas da mesma omissão:** o bruto do Overpass tem **50 ways
  do Oeste e ZERO do Sul** (a consulta nunca o pediu), e o `RIOS` do conversor só listava Oeste e Açu. O
  nome do arquivo escondeu: `itajai-acu.geojson` contém **tronco + Oeste**, então Taió cai em cima dele e
  tudo parecia certo. **É a terceira vez que esta mesma omissão aparece** — antes foram os ribeirões de
  Itajaí e o vão do Canhanduba. **Feito:** o traçado do Sul saiu da captura da Asthon que já estava em
  `data/brutos/` (35 pontos) e entrou no mapa, com crédito próprio (não é OSM) e `cobertura: PARCIAL`
  gravada no arquivo — são 10,5 km, desenham as duas cabeceiras **chegando à confluência** e **não**
  alcançam Ituporanga, 21 km acima. **E travado:** `valida_pinos_no_tracado` cobra cada cidade a menos de
  1 km do traçado de algum rio dela, com exceções **nomeadas, com motivo e teto próprio** — piorar uma
  exceção também reprova. **A trava achou um segundo caso na primeira execução: Guabiruba, a 4,24 km** do
  Mirim e longe de tudo — ela fica no **Ribeirão Guabiruba**, não desenhado, e o `coleta_nivel_sc.py` já
  dizia por outro caminho que a leitura dela é "implausível **para o ribeirão**". **Falta** (precisa de
  rede, o Overpass responde 403 no sandbox): baixar o trecho Ituporanga→Rio do Sul e o Ribeirão Guabiruba
  — a consulta pronta está em `docs/TRACADO-ITAJAI-DO-SUL.md`. Sair de `LONGE_ACEITO` é a prova de pronto.

- [x] **O bloco do Monitor deixou de calar sobre o que o cadastro já sabia (05/09/2026).** Conferência
  item a item depois de a árvore entrar: três coisas estavam nos dados, com fonte, e não na tela.
  (1) **Os rios que entram no tronco SEM régua** — o **Benedito** (pelo AIBH 2021; medido em 06/10/2026:
  4,6 km abaixo da régua de Indaial, ver `docs/TRACADOS-AFLUENTES-2026-10-06.md`) e o **Luís Alves** (em Ilhota, ponto ainda a confirmar, e a tela diz isso).
  Sem eles, quem lia o mapa concluía que entre Ascurra e Indaial nada entra; entra a sub-bacia inteira do
  Benedito, e a ausência de pino é falta de régua, não falta de água. (2) **A área de drenagem de cada
  barragem**, com as **duas delimitações lado a lado** quando divergem (Oeste: 851 km² na rede estadual
  contra 1.042 no JICA Vol. II). (3) **A chuva que enche cada reservatório** — 80 mm na Oeste contra
  154 na Norte, que é a razão física de a Oeste ter vertido em 2001 e 2010 e a Norte não.
  **A mesma classe de folga apareceu de novo, e de novo no teste:** a função que escreve a área morava no
  `.tsx`, onde teste nenhum a alcança, e a sabotagem que fundia as duas numa média (946,5 km², número que
  fonte nenhuma publica) não quebrava nada. Foi para `logica/arvoreDaBacia.areaEmTexto`, e passou a quebrar.
  **Continua fora, por falta de fonte no repositório:** municípios de formação a montante de cada barragem,
  percentual da bacia que cada uma controla, a reforma da Sul de 2025 e o primeiro vertimento da Norte
  em out/2023.

- [x] **Pinhal e Rio Bonito entraram — como barragens LOCAIS, não como as de contenção (05/09/2026).**
  O PLANCON de Rio dos Cedros cita duas barragens no município (`docs/cotas-municipais/rio-dos-cedros.md`):
  **Pinhal** (Alto Cedros) e **Rio Bonito** (Palmeiras), no Rio dos Cedros, que desagua no Benedito — ramo
  do Benedito, **nunca** tronco do Açu. **O risco era somá-las às três estaduais** e a tela passar a dizer
  que a bacia tem cinco barragens de contenção: tem três, e só elas amortecem a cheia do Açu. Por isso
  `hidraulica.json` ganhou `tipo` (`contencao_estadual` × `local`), a home lista só as de contenção, e o
  Monitor mostra as locais em bloco próprio dizendo o que elas não são. **O que a fonte não diz não foi
  gravado:** área, volume, ano e comportas ficaram de fora, e elas usam `no_municipio` (onde ficam) em vez
  de `a_montante_de` (o que fica abaixo da parede) — este último afirmaria posição em relação à régua da
  Praça Matriz que o PLANCON não dá. O validador recusa barragem sem `tipo`, barragem local com
  `a_montante_de`, e recusa que o conjunto de contenção deixe de ser exatamente Oeste, Sul e Norte.
  **Uma sabotagem achou folga no teste, não no código:** desligar o filtro de contenção no `dados/carregar`
  não quebrava nada, porque o teste tinha uma cópia própria do filtro. O filtro foi para
  `logica/arvoreDaBacia.barragensDeContencao`, onde o teste o alcança, e a sabotagem passou a quebrar.

- [x] **A home ensinava o caminho errado da água — corrigido em 05/09/2026.** O cartão do Açu afirmava
  `Taió e Rio do Sul → Ibirama → Indaial → Blumenau → Gaspar → Ilhota → Itajaí`: uma **fila** em que
  **Ibirama** era elo do tronco (fica no **Rio Hercílio**, atrás da Barragem Norte, e entra no Açu só
  depois de Rio do Sul), **Taió** encabeçava a seta como se o Açu começasse lá (o Açu **nasce** na
  confluência das duas cabeceiras, em Rio do Sul) e **Lontras e Ascurra**, que SÃO tronco, não existiam.
  A tela `/acu` já era árvore desde 02/09; a home ficou para trás porque a linha era **texto fixo** no
  `Inicio.tsx`. Achado numa captura de tela do celular. **Era o erro mais grave daquela tela**, porque o
  aviso "não compare metros" estava certo enquanto o mapa mental da água estava errado. Agora as linhas
  saem do `estacoes.json` (`logica/descricaoDoRio.ts`), rotuladas pelo que cada uma é — **Tronco**,
  **Cabeceiras**, **Entram de lado**, **Barragens** —, e o Mirim ganhou **Guabiruba**, que o texto fixo
  omitia. Nenhuma tela pode mais divergir da outra nem de `docs/TOPOLOGIA-CANONICA.md`.
- [x] **A árvore da bacia inteira entrou no Monitor, com as três barragens (05/09/2026).** Bloco "De onde
  vem a água" abaixo do mapa (`componentes/ArvoreDaBacia.tsx`, lógica em `logica/arvoreDaBacia.ts`):
  cada cabeceira com o seu rio e a sua barragem, a confluência onde o Açu nasce (com a coordenada da
  fonte), o tronco, e os afluentes laterais com a barragem de cada um. As três estaduais vêm do
  `hidraulica.json` (JICA) com ano, volume e número de comportas — a **Norte** com os `2 com comporta +
  5 sem` que a distinguem. Campo novo `a_montante_de` diz a cidade **com régua** logo abaixo de cada
  parede (Taió, Ituporanga, Ibirama), e o validador aborta se ela não existir no rio **ou se duas
  barragens reivindicarem a mesma cidade** — a trava que pegou "Norte acima de Taió" numa sabotagem.
  **O bloco não mostra nível de barragem, de propósito:** cota de reservatório é altura acima do mar
  (Taió: 17 m de lago com 5 m na régua do centro) e, ao lado da régua urbana, pintaria emergência falsa.
  Operação (comportas) tem bloco e mapa próprios. Quatro sabotagens conferidas, cada uma derruba testes.

Em ordem de impacto.

### Quanto do mapa está apagado, e o que acende cada pedaço

Medido em 04/09/2026 por `scripts/conferir_cobertura.py` contra o `ultimo.json`
publicado. **Cinza não é defeito** — é o site se recusando a afirmar o que não
mediu. O que a tabela dá é o TAMANHO da recusa, para ordenar a quem pedir o quê:

| rio | animado | apagado |
|---|---|---|
| Itajaí-Açu | 184 de 323 km — **57%** | 139 km |
| Itajaí-Mirim | 50 de 186 km — **27%** | 136 km |

| km cinza | causa | como destrava |
|---|---|---|
| **122,3 km** | sem leitura **e** sem cota | Lontras, Ascurra, Botuverá, Guabiruba — as duas coisas |
| **84,2 km** | **sem cota** | **Vidal Ramos** tem nível ao vivo (2,51 m) e falta só o limiar — um número acende 45% do Mirim |
| **69,3 km** | **sem leitura** | Ilhota (36,4), Gaspar (16,9), Indaial (16,0) — têm cota oficial, e **três bloqueios diferentes** (abaixo) |

**"Sem leitura" não é um problema só — são três**, e confundi-los manda o
trabalho para o lugar errado (04/09/2026):

| cidade | a leitura existe? | o que trava de verdade |
|---|---|---|
| **Gaspar** 16,9 km | **SIM, pública** — estação 21 da DC, 1,83 m em 04/09 08:05 | **alcance**, não publicação: `defesacivil.gaspar.sc.gov.br` dá timeout da VPS (medido em 31/08, 01/09 e 04/09). `coleta_gaspar.py` já lê essa tabela e tem `--arquivo` para quem alcança de dentro da região. |
| **Indaial** 16,0 km | só no mapa da rede estadual | falta **fonte de leitura municipal** — a COMPDEC publica cota (6,00 m) e não publica nível |
| **Ilhota** 36,4 km | **não existe** | falta a **régua da própria cidade**. A DC-11 fica na divisa mas é de Itajaí, com zero próprio — usá-la seria misturar réguas |

O maior retorno por pedido continua sendo **a cota de Vidal Ramos** — um único
limiar acende 45% do Mirim —, mas o caminho mudou: **o `panel` da Asthon foi
capturado em 04/09 e NÃO tem a cota** (`band_thresholds`, `attention_level` e
`overflow_cota_m` vêm `null` para aquela régua, que publica só o nível, 2,50 m).
A hipótese está refutada, não pendente; ver `docs/API-ASTHON-COMPLETA.md`. O que
resta é a **EPAGRI** (ofício C5) ou a COMPDEC de Vidal Ramos. Depois vem
**Gaspar**, que é a mais barata das três acima: cota oficial no lugar, leitura
pública, e só um caminho de rede entre as duas.


- [x] **O último trecho do caminho até o morador passou a ser medido — 04/09/2026.** O site lê nível de rio por `raw.githubusercontent.com` (`web/src/dados/serie.ts`, `tempoReal.ts`, `nivelSc.ts`), e **ninguém vigiava dali para a frente**: o `saude_coleta.py` lê os arquivos LOCAIS da VPS e responde "a coleta rodou?" e "a fonte publicou?" — nenhuma das duas cobre `VPS → branch tempo-real → raw → navegador`. Se esse trecho travar, a coleta segue verde e o morador vê nível velho. A lacuna apareceu quando outra sessão leu um arquivo publicado "quase 7 horas atrasado" e concluiu que o `raw` serve cache de CDN. **Não reproduz:** três rodadas de medição deram 6, 13 e 15 minutos de idade — que é a idade esperada de um arquivo publicado a cada 15 min —, e a API do GitHub (que não usa o mesmo cache) devolveu o topo do branch no **mesmo segundo** do conteúdo que o `raw` entregou. Mais: a regra proposta ("nunca verificar deploy pelo `raw`") trataria como estorvo de verificação o que, se fosse verdade, seria **defeito de produção** — o site lê pelo mesmo `raw`. E um sintoma desses tem duas causas que uma leitura só não separa: cache do CDN, ou publicação da VPS travada. Em vez de adotar a regra, entrou a medição: **`scripts/conferir_publicado.py`** lê três relógios no mesmo instante (o que o `raw` entrega, o que a VPS gerou, e o topo do branch pela API) e responde `CAMINHO VIVO` / `PUBLICAÇÃO PARADA` / `CACHE DO RAW` / **`NÃO DÁ PARA DIZER`** quando a API não responde — porque escolher entre as duas causas mandaria consertar a metade errada do caminho. Travado por `scripts/teste_conferir_publicado.py` (21 testes, com cada limiar sabotado). **Rodar na VPS**, onde a API do GitHub é alcançável: `python3 scripts/conferir_publicado.py`. Triagem completa em `docs/TRIAGEM-CACHE-RAW-E-v8.9.md`.

- [x] **As cotas de rua de Gaspar e Brusque ganharam coordenada — 04/09/2026.** Um documento de viabilidade afirmava "Brusque e Gaspar 100% georreferenciadas" e recomendava colorir as ruas no mapa a partir disso. Conferido: o `cotas-ruas.json` consolidado **não tinha campo de coordenada nenhum** — elas existiam só nos brutos e ninguém as tinha trazido. Era pré-requisito silencioso de "colorir as ruas", e um mapa construído sobre o pressuposto teria pintado a rua errada. `scripts/juntar_coordenadas_cotas.py` fez a junção, com método medido antes de escolhido: **Gaspar por alinhamento de sequência** (a ordem do bruto foi preservada — as duas sequências casam em 3 blocos contíguos, 1.613 de 1.613, com só 2 pontos que a consolidação descartou — e é a ordem que resolve as 42 ruas repetidas), **Brusque por chave `(rua, cota)`** (a ordem se perdeu: o alinhamento casa 1 de 350; a chave casa 348). **1.961 linhas ganharam `lat`/`lon`**, e só elas mudaram — nenhum outro campo foi tocado. **Duas linhas de Brusque ficaram sem, de propósito:** "General Osório, 7,87" tem dois pontos reais a ~330 m e uma linha só no consolidado; escolher um seria pintar 330 m de rua errada. **O bruto `brusque-mymaps-cotas.json` (3.688 pontos, com coordenada) fica proibido** pelo motivo que o `_meta` dele mesmo dá — *"NÃO IMPORTADO: o campo `cota` não pôde ser identificado como nível de régua"* —, porque coordenada boa não redime cota não verificada; o script recusa por nome, com teste. **Blumenau e Rio do Sul seguem sem coordenada** e há teste travando isso: não há bruto georreferenciado para elas, e geocodificar por nome sem revisão manda o morador para a rua homônima do outro bairro. Travado por `scripts/teste_juntar_coordenadas_cotas.py` (19 testes, com a guarda de troca de linha sabotada — as duas nuvens são disjuntas por ~10 km, então coordenada de uma cidade dentro da nuvem da outra aborta).

- [x] **Gaspar: o par cota↔leitura foi PROVADO — 04/09/2026.** O teste que faltava foi executado de dentro da região: `/estacao/ver/21` e `/monitoramento` mostram **1,92 m no mesmo instante** (04/09 12:46), e o município publica **apenas duas estações de nível** — `/ver/21` **Rio Itajaí Açu Gaspar** e `/ver/73` **Ribeirão Belchior Central** (0,00 m). O que fecha o argumento não é só os números baterem: é a **ausência de uma segunda régua no Açu**. O modo de falha de Rio do Sul foi cota de uma régua com leitura de outra, as duas no mesmo rio; em Gaspar não existe essa segunda, e as cotas do Plano são do fluxograma "MONITORAMENTO RIO ITAJAÍ AÇU". Com uma régua só, cota e leitura não têm como se referir a pontos diferentes. **Consequência:** o `BLOQUEIO_NAO_PINTAR` de Gaspar cai, e com as 1.613 cotas de rua já georreferenciadas (acima) Gaspar passa a ser **a primeira cidade que pode ter as ruas coloridas por cota × nível**. Correção do que eu mesmo escrevi horas antes, quando dei Gaspar como bloqueada. **Ressalva que permanece:** o Plano não nomeia o ponto nem publica o zero da régua — o par está provado, o zero não está documentado. **Achado junto:** o Ribeirão Belchior Central é a 2ª estação de nível de Gaspar, confirmando o padrão do baixo vale (Gaspar, Ilhota e Itajaí monitoram ribeirões à parte, por represamento); as cotas dele **não foram lidas** — abrir `/estacao/ver/73`.

- [x] **✅ RESOLVIDO em 07/09/2026 (commit b3cd56b), e a pendência abaixo ficou desatualizada por dez dias.** O par cota↔leitura de Brusque **foi provado**: três leituras do mesmo minuto — 1,27 m na página da Ponte Estaiada, 1,27 m na rede estadual (DCSC-00019) e 1,28 m na nossa coleta. A Ponte Estaiada é repasse do DCSC; Brusque não opera régua própria de rio. Com isso `cotas_verificado` virou `true` e as 350 cotas de rua de Brusque passaram a poder ser comparadas com o nível ao vivo. ⚠️ **Correção de 17/09/2026, minha:** eu disse aqui que as duas entradas de Brusque em `estacoes_tempo_real` declaravam `regua: null` e que faltava preenchê-las. **O campo `regua` não existe nessa lista** — o `null` era do `.get()` sobre chave ausente, não do dado. E a segunda entrada, 'Brusque Estação Guarani', é `tipo: pluviometro`: não tem régua de rio para declarar. A prova do par já estava registrada onde devia, na cidade (`regua`, `regua_das_cotas`, `cotas_verificado`, `fonte_cotas`). O comentário do `cotasNoMapa.ts`, esse sim, estava falso e foi corrigido. **O que o dia rendeu de verdade:** o rótulo da régua era só "Ponte Estaiada", e esse nome identifica DUAS estações no portal de Brusque — a 79 (DCSC-00019, 3,00/5,00, a que pareia com a nossa leitura) e a 4 (ANA, 4,00/7,00, zero próprio). A ambiguidade já custou um erro no PR #241. Passou a ser **"Ponte Estaiada – DCSC"**, com `regua_nota` explicando as duas. O texto original fica abaixo como registro.
- [ ] **Brusque entra na fila do par cota↔leitura — descoberto em 04/09/2026, e corrige um "pode ir".** Com as coordenadas no lugar (acima), o passo seguinte seria colorir as ruas de Brusque por cota × nível. O documento de viabilidade dizia que Brusque "pode entrar já". **Não pode**, e falha pela condição que o próprio documento impõe: `cotas_verificado` de Brusque é **`false`** e `fonte_cotas` é **`null`** — as cotas de referência 4,80/6,00 nunca foram conferidas em fonte oficial. Pior, a **régua das cotas de rua está bem provada** (Ponte Estaiada: o `_meta` do bruto registra cota + lâmina = 8,96 m, o pico de 17/11/2023, em **183 dos 184** pontos com lâmina) enquanto a **régua da leitura ao vivo não está identificada** — as duas estações de Brusque em `estacoes_tempo_real` têm `regua: null`, e a leitura (1,45 m em 04/09 19:35) vem do `coleta_itajai.py`, isto é, da página da Defesa Civil **de Itajaí**. É a MESMA página em que a leitura de Rio do Sul apareceu como "Estação MKS" enquanto a cota era da "Ponte Dom Tito Buss". Ali o `conferir_par_regua.py` acabou provando **mesma régua** — o ponto não é que a página erre, é que **ninguém sabia**, e a resposta só veio de medir. Colorir 348 ruas sobre um pareamento não provado multiplica o risco rua a rua, e Brusque só parecia liberada porque o número dela não chama atenção. **A segunda fonte existe e já está mapeada:** a ficha `docs/cotas-municipais/brusque.md` registra o portal próprio da Defesa Civil de Brusque, `https://defesacivil.brusque.sc.gov.br/monitoramento`, com **6 réguas de nível minuto a minuto** e a câmera da ponte estaiada. É a página da régua a que as cotas pertencem — exatamente a outra ponta que o `conferir_par_regua.py` precisa. **Ação:** capturar essa página de dentro da região ou da VPS, cadastrar o par e rodar; se os dois números baterem, as 348 ruas de Brusque destravam. **Por que não foi feito agora:** o portal não responde deste ambiente (`connect_rejected`, igual ao de Gaspar — os dois usam a mesma stack DEXTAK), e escrever o leitor da página sem ver a página seria inventar a estrutura dela. O `conferir_par_regua.py` de hoje só sabe ler o painel da Asthon (`stations[].level_m`); Brusque vai precisar de um leitor próprio, escrito contra o HTML real, como o `coleta_itajai.py` foi. Mesmo caminho de Gaspar. **Nada foi colorido**, e as duas cidades georreferenciadas seguem bloqueadas pela mesma pergunta que trava Rio do Sul.

- [x] **A trava de maré das nove réguas de Itajaí foi MEDIDA — 05/09/2026.** Rodado na VPS sobre o ndjson mestre (17 estações, 6 dias). O cadastro trava DC-01 a DC-09 com **o mesmo texto** — *"oscilação de maré maior que a distância até a cota"* —, e a série diz que essa frase é literalmente verdadeira em **duas**: **DC-01** (oscila 0,99 m/dia contra 0,16 m de folga, 45% de maré, **26 travessias em 5 dias** sem enchente) e **DC-04** (0,82 contra 0,51, 51% de maré). As duas ficam travadas com razão. **Mas "a medição não confirma a trava" não quer dizer "destravar"** — as sete restantes são três situações diferentes, e destravá-las juntas repetiria o erro de travá-las juntas: (a) **DC-02 e DC-07** oscilam bem abaixo da folga, não são maré e as travessias são curtas — destravar é seguro; (b) **DC-03 e DC-06** *são* maré (45% e 51%), mas a oscilação é **menor que a folga** e a maré não alcança a cota — o motivo cadastrado é falso, a trava não; (c) ⛔ **DC-05, DC-08 e DC-09 têm a cota baixa demais**: ficam **46,8 h, 25,5 h e até 47,5 h acima da cota por travessia**. Destravá-las acenderia um aviso que não apaga, que é o defeito já conhecido de Rio do Sul — amarelo que nunca apaga é amarelo que ninguém mais vê. O que essas três pedem é **conferir a cota com a COMPDEC**, não destravar. A **DC-09** é o caso mais delicado: **9 cm de folga** e 42% de maré, falhando os dois critérios por muito pouco nas duas direções. **DC-11**, que hoje dispara, **não é maré** (40%) — isto corrige a medição anterior por correlação, e o teste de frequência é o melhor dos dois (foi construído para eliminar o falso positivo que a correlação dava, apontando "MARÉ" em Taió, a 200 km do mar) —, mas oscila 0,85 m contra 0,25 m de folga, com 7 travessias e uma de 45,5 h: é candidata ao mesmo problema de cota, não a uma trava de maré. **Nada foi alterado**; mudar quem dispara aviso é decisão de quem mantém o projeto. Detalhe e recomendação em `docs/MEDICAO-MARE-2026-09-05.md`. Independente da trava, o `motivo_sem_alerta` das nove precisa deixar de ser o mesmo texto para todas.
- [x] **Rio do Sul: eu li errado, e a correção veio de dentro do meu próprio número — 05/09/2026.** Eu havia escrito que a cota de 4,50 m está "abaixo do leito normal" e que a pergunta ia para a Defesa Civil de Rio do Sul. **Errado nas duas pontas.** O relatório do `medir_mare.py` diz **"1 travessia"**, e uma travessia é o rio cruzando de BAIXO para cima — se a cota estivesse abaixo do leito, seriam **zero**, porque o rio começaria a janela já acima. Escrevi "o rio nunca desce até a cota" ao lado do número que prova o contrário. **O que realmente aconteceu:** a janela de 6 dias caiu inteira dentro do evento de 01/09 (pico **6,78 m**, 22 cm da marca oficial de enchente) e do **esvaziamento controlado** que veio depois — em 05/09 o sistema estava com **12 de 12 comportas abertas**, reservatórios em 34% e 38%. O aviso ligado naqueles dias **não era falso**: havia cheia de verdade. Conferido contra o nosso próprio registro, que é o que dá confiança: `docs/TAIO-E-BARRAGEM-OESTE.md` anotou a Barragem Oeste em **17,2 m com 7 de 7 abertas** em 03/09 20:41, e a leitura de 05/09 dá **15,00 m com 7 de 7** — **−2,2 m em 36 h**, duas sessões independentes. **O erro do site não é a cota: é não mostrar o estado do sistema.** Um rio a 5,4 m com as comportas abertas significa o oposto de 5,4 m com elas fechadas — fechadas e subindo, a barragem está segurando e o pior pode vir; abertas e estável, o pico já passou. Detalhe em `docs/RIO-DO-SUL-COMPORTAS.md`.
- [x] **A lacuna do "estado das comportas" foi FECHADA — 05/09/2026.** `docs/AUDITORIA-JICA-2011.md` registrava que "não implica que o site da Asthon exponha estado de cada comporta — isso continua lacuna". O endpoint `public.asthon.com.br/public/dams?city_id=4214805` traz `comportas[].aberta` **por comporta**, mais `montante_m`, `jusante_m`, `percent_use` e `vertido`, para as **duas** barragens e sem autenticação. A API de Taió (Uniparking) já dava `comportasAbertas` como texto `"N de 7"` só para a Oeste; o `dams` cobre o sistema todo. O JICA aponta que a previsão de Rio do Sul não serve na prática porque a DEINFRA não informa a **vazão** de saída — ela continua não informando, mas o número de comportas abertas é o proxy operacional mais próximo, e está publicado.
- [x] **As barragens estão NO MAPA, comporta a comporta, com animação — 05/09/2026.** No Monitor (bacia inteira) e no mapa do Açu da tela da cidade, cada barragem vira um marcador na **coordenada que a própria API publica**: uma parede de aço com as comportas em fila. É a **terceira animação do mapa**, e ela significa **operação, não nível**: comporta **aberta** mostra a água atravessando; **fechada** é bloco parado. **Leitura velha não anima nenhuma** — o "cinza não corre" da correnteza aplicado à comporta, com o mesmo limite do coletor (60 min). Cor **própria**, nunca a de faixa: segurar e soltar são operação normal, e laranja ali diria perigo. O nível da barragem em metros **não aparece no mapa** (zero próprio; há teste barrando o vazamento). A Sul flutua a **20 km** do rio desenhado mais perto — a cabeceira do Itajaí do Sul não tem traçado — na coordenada exata, com o rótulo carregando a informação. Só nos mapas do Açu e da bacia. Regra registrada em `docs/kikikuru.md`; lógica pura em `web/src/logica/barragensNoMapa.ts` com 13 testes; pintura em `desenharBarragens` no motor.
- [ ] **A BARRAGEM NORTE (José Boiteux, Rio Hercílio) NÃO vem pela Asthon — e o `city_id` não é o que parecia. Conferido em 05/09/2026.** A bacia tem **três** barragens de contenção; o site mostra **duas**. Na VPS, `dams?city_id=4207106` (Ibirama) devolveu **`[]`**; em seguida `dams?city_id=4202404` (**Blumenau**) também devolveu **`[]`**. O segundo resultado refuta a leitura que o coletor tinha da API: Blumenau fica a jusante das **três** barragens, então, se o endpoint devolvesse "barragens a montante da cidade", Blumenau traria ao menos a Oeste e a Sul. Não trouxe nada. Logo `city_id` é **cadastro do município cliente** da Asthon, não hidrologia — e o cliente é a Defesa Civil de Rio do Sul, que cadastrou as duas que a afetam. A Norte só viria se algum município cliente a tivesse cadastrado, e não se sabe qual, nem se existe. **O que mudou por isso:** (1) `CITY_IDS` ficou só com Rio do Sul — consultar cidade que devolve vazio a cada 15 min é pedido vazio mais aviso permanente no log, e aviso que ninguém lê mais é aviso perdido; (2) o coletor **avisa** quando uma cidade devolve `[]`, porque antes lista vazia parecia coleta saudável; (3) `_meta.cobertura` do `ultimo_barragens.json` declara que **são duas das três** — quem lê *"12 de 12 comportas abertas"* precisa saber que a terceira não está no arquivo; (4) o comentário do coletor, que afirmava a hidrologia, foi corrigido para dizer o que os dados mostraram. **Pista que resta:** o feed estadual (DCSC) publica o **nível do reservatório** da Norte (a página de Gaspar mostrou *"Barragens Norte, Oeste e Sul — 265,90 · 351,81 · 392,62 m"*, altitude, não régua), mas o código DCSC dela não está em `coleta_nivel_sc.py` e nível de reservatório **sem comportas não diz operação** — não serve para o mapa. As comportas da Norte, se publicadas, estarão na Defesa Civil de **José Boiteux** ou na **DEINFRA**, que opera as três; é assunto de ofício. O JICA registra que ela tem *"2 com comporta + 5 sem"*, configuração diferente — **não inventar** coordenada nem contagem.

- [x] **O estado das comportas está NA TELA — 05/09/2026.** O dado que o `coleta_barragens.py` traz agora chega ao morador. `web/src/dados/barragens.ts` lê `ultimo_barragens.json` do branch `tempo-real` (adicionado ao `publicar_tempo_real.sh`, mesma regra opcional dos outros: JSON quebrado não sobe), e `EstadoDasBarragens.tsx` mostra, **dentro do cartão "Agora"** da tela da cidade: quantas comportas estão abertas, quais estão fechadas quando é parcial, e o percentual do reservatório. Aparece em **Taió** (Oeste), **Ituporanga** (Sul) e **Rio do Sul** (as duas, por ser onde as cabeceiras se encontram) — mapa conferido contra os `ramo` do cadastro por teste, para não envelhecer se a topologia mudar. **Duas coisas ficaram DE FORA de propósito:** (1) **o nível da barragem em metros** — a régua dela tem zero próprio (339 m de altitude na Oeste), e pôr "14,66 m" ao lado dos "5,24 m" do rio convidaria a comparação que é o erro central do projeto; o que atravessa sem datum é o estado das comportas e o percentual; (2) **qualquer veredito sobre a cheia** — "o pico já passou" depende da tendência do rio, não da comporta. O texto afirma só o que o estado da comporta sustenta sozinho ("a barragem está soltando água"), e a ressalva vem no mesmo bloco, não em rodapé: *"isto diz o que a barragem está fazendo, não se a cheia passou"*. **Nenhuma das duas cores é de alarme** — segurar e soltar são estados normais de operação, e pintar "soltando" de vermelho faria a manobra correta parecer emergência. Comporta sem o campo `aberta` conta como **fechada**, a mesma regra do coletor: "não sei" não pode virar "soltando água". 13 testes.

- [x] **O coletor das barragens existe — `scripts/coleta_barragens.py`, 05/09/2026.** O corpo foi capturado na VPS e o leitor escrito **contra ele**. As duas barragens saem com nível, capacidade e **comporta a comporta**. E o corpo real trouxe uma armadilha que nenhuma descrição adiantava: **`montante_m` é ALTITUDE, não régua** — 353,66 m na Oeste, 392,58 na Sul, metros acima do nível do mar. A leitura da régua é `nivel_m` (14,66 e 22,58), e a relação é **exata nas duas**: `nivel_m = montante_m − gauge_zero_m`. Pior, é conflito de **palavra** entre duas fontes nossas: `docs/TAIO-E-BARRAGEM-OESTE.md` chama de "montante" o que esta API chama de `nivel_m`. O coletor grava os dois com nomes que não se confundem (`altitude_montante_m` e `nivel_na_regua_da_barragem_m`). Mais três armadilhas, todas com teste: `measured_at` vem em **UTC com Z** (gravar como local envelheceria a leitura em 3 h na tela); `percent_use` **não** é sempre `capacidade_atual/capacidade_maxima` — bate na Oeste e diverge 0,057 pp na Sul, então vale o publicado e a divergência fica registrada; e `vertido` vem **0 nas duas com 12 comportas abertas**, então **não é a vazão de saída** — gravado cru, significado marcado como desconhecido. O `comportas_abertas` da fonte é derivado: o coletor conta **pela lista** e avisa se discordarem, e comporta sem o campo `aberta` conta como **fechada** ("não sei" não pode virar "esvaziando"). 20 testes, três guardas sabotadas. **Falta pôr no cron** e publicar junto do resto do tempo real.
- [x] **O esvaziamento confirmado por três leituras, a última nossa — 05/09/2026.** Barragem Oeste: **17,2 m** (03/09 20:41, registro anterior) → **15,00 m** (05/09 08:19) → **14,66 m** (05/09 14:05, coleta própria). **−2,54 m em 41 h com 7 de 7 comportas abertas**, ainda caindo. Na Sul, no mesmo instante: 22,58 m, 5 de 5 abertas, 35,5% da capacidade. As **doze** comportas do sistema abertas e os dois reservatórios abaixo de 36% — é esvaziamento controlado, e nenhuma outra explicação cabe nos três pontos.
- [ ] **⚠️ A faixa de alerta de Rio do Sul parece ser MÓVEL — confirmar com a COMPDEC.** **21/09/2026: quarta escala** (5,00/6,00/7,00) no portal de Itajaí para a DCSC-00013, registrada em `cotas_divergencia` de Rio do Sul e não adotada. A pergunta à COMPDEC é uma só, com as quatro. Duas notícias com 16 dias de diferença dizem que a Defesa Civil **ajusta a faixa por evento**: em 15/08, *"reduziu a cota de alerta… nova faixa entre 5,50 e 6,50 m"*; em 31/08, *"a faixa fica entre 6,5 e 7,5 m"*. **Confiança `media` — é imprensa**, não foi gravado em `estacoes.json` e não deve ser até confirmar. Se confirmada, a consequência é grande: o `band_thresholds` da API (4,50 / 5,50 / 6,50) seria **cadastro**, não a faixa operacional do dia, e o site **não deveria dizer "ALERTA" com base nele** para Rio do Sul.
- [x] **Suprimir cor de alerta durante esvaziamento declarado — NÃO implementado, decisão de quem mantém.** **Decidido em 21/09/2026: NÃO suprimir.** A cor fica a do nível; o bloco da barragem acrescenta o estado "esvaziando" (comportas abertas, rio parado ou baixando) ou "vertendo com o rio subindo" — `logica/esvaziamento.ts`, com o teste que a pendência pedia: comportas abertas com o rio subindo nunca viram "esvaziando". A regra proposta é: comportas abertas **e** nível estável ou caindo → mostrar número e contexto, sem cor de alerta. ⚠️ **Suprimir alarme é a direção perigosa.** Antes de existir, precisa de teste provando que comportas abertas **com o rio subindo** continuam alarmando — senão a regra apaga o aviso justamente quando a barragem está vertendo numa cheia nova.
- [x] **O último trecho até o morador foi CONFERIDO no ar — 05/09/2026.** `conferir_publicado.py` rodou na VPS e deu **CAMINHO VIVO** nos três arquivos que o site lê: conteúdo com 13 min, topo do branch `tempo-real` com 13 min, e os dois batendo (`4b3709cf`). Confirma o que a medição daqui já indicava e fecha a dúvida sobre o cache do `raw`: não há atraso de CDN — o caminho `VPS → branch → raw → navegador` está saudável. A API do GitHub é alcançável da VPS (daqui dá 403), então o script dá o veredito completo lá.
- [x] **A maré medida do CIRAM entrou em produção — 05/09/2026.** `coleta_mare_ciram.py` rodou na VPS: **189 medidas** em Balneário Camboriú, última às 23:00 com **66,3 cm (0,663 m) e residual +18,3 cm**, idade 29 min. Florianópolis e Imbituba também respondem. E **Itajaí devolveu 384 linhas sem nenhuma maré observada** — confirmação independente, agora na nossa própria coleta, de que não há maré medida em Itajaí hoje. O carimbo em Brasília e a conversão cm→m funcionaram no dado real (23:00 local contra 02:29 UTC dá os 29 min corretos).

- [ ] **⚠️ Cotas de Rio do Sul vão mudar — obra de Melhorias Fluviais (em licitação, 2026).** O AIBH do Itajaí-Açu (2021) descreve o projeto estadual de rebaixamento do leito + comporta de controle no trecho **Rio do Sul–Lontras**; o usuário informou (02/09/2026) que a obra **não foi executada e está em licitação** neste ano. Quando sair, ela **muda a curva-chave** (mesma vazão → nível menor na régua), põe o nível de cheia sob **operação de comporta**, e **quebra a série histórica** de Rio do Sul — que é o ponto onde nasce o Açu e a primeira referência do tronco, logo afeta previsão a jusante. **Ação:** acompanhar a licitação (Defesa Civil de SC); ao concluir, revalidar as cotas (4,50/5,50/6,50/abrigos 7,00) com a Defesa Civil de Rio do Sul, pedir a **nova curva-chave**, e marcar em `enchentes.json` uma **quebra de série** ("antes/depois das melhorias") para os picos de Rio do Sul. Já anotado na `observacao` de Rio do Sul (`estacoes.json`). Detalhe em `docs/AIBH-ITAJAI-ACU.md` §3.
- [x] **Onde o Benedito entra no tronco — CORRIGIDO EM 06/10/2026: 4,6 km ABAIXO da régua de Indaial.** O
  nó comum do OSM entre o Rio Benedito e o Itajaí-Açu fica no centro de Indaial, e `achar_confluencias.py
  --gravar` substituiu o texto abaixo (decisão do Jefferson; `docs/TRACADOS-AFLUENTES-2026-10-06.md`). A
  leitura abaixo tomou "entre os municípios" por "a montante da régua". Registro histórico:
  **Onde o Benedito entra no tronco — resolvido por fonte oficial.** O AIBH do Itajaí-Açu (CEDRO+ENGERA para o IMA, 2021) descreve o "trecho entre Ascurra e Indaial, a montante da confluência com o Rio Benedito, ~14 km": o Benedito entra **entre Ascurra e Indaial, a montante de Indaial** — confirma o diagrama da topologia e corrige a suposição antiga ("entre Indaial e Blumenau"). É fato geográfico descritivo (não a conclusão de cheia do estudo, que é de fonte interessada e não se usa). Gravado em `_topologia.afluentes_rios` e no `desagua_em` do Timbó. **Falta o Luís Alves** (antes/depois da régua de Ilhota): segue para o `achar_confluencias.py` na VPS — o `converter_tracado_rios.py` e a query do Overpass já foram estendidos para baixar `luiz-alves.geojson`.

- [x] **Distância AO LONGO DO RIO no `transito.json` (não mais só a reta).** `scripts/medir_distancia_rio.py` monta os segmentos soltos do traçado OSM num grafo e caminha pela água (Dijkstra), gravando `km_rio` como CONTEXTO — **sem mexer nos tempos**, que seguem do estudo JICA (dividir por velocidade suposta seria inventar precisão). Onde as duas pontas estão no traçado: Rio do Sul→Indaial 85,8 km, Gaspar→Ilhota 16,9 km, Ilhota→Itajaí 33,2 km — sinuosidade de **1,2 a 2,0×** a reta e velocidade implícita 3–9 km/h, coerente com o JICA. Fica de fora quem está longe do traçado (Blumenau, coordenada da estação ~3 km do talvegue) ou em braço não mapeado (cabeceiras). Travado por `scripts/teste_medir_distancia_rio.py`.
- [x] **Ponto exato onde o Luís Alves entra** (antes/depois da régua de Ilhota). **Medido em 08/10/2026: depois da régua de Ilhota, 4,4 km abaixo dela pela água** (−26,87302, −48,78871, toque 0 m no OSM). A gravação do `ponto_exato` está no PR em rascunho, por decisão do Jefferson; o desenho leva só o trecho ligado ao Açu, porque o OSM tem uma lacuna de ~7,8 km no meio do rio (`docs/TRACADOS-AFLUENTES-2026-10-06.md`). Antes: O Benedito já está resolvido (acima, pelo AIBH); o Luís Alves ainda não. Caminho pronto: na VPS, rebaixar o traçado do afluente (a query do Overpass em `docs/fontes-tempo-real.md` já inclui o Luís Alves), rodar `converter_tracado_rios.py` (gera `luiz-alves.geojson`) e `achar_confluencias.py --gravar` — que acha a confluência por geometria (ponto de menor toque com o tronco) e usa o grafo do tronco (Dijkstra) para dizer entre quais cidades cai, com guarda "não toca". Travado por `scripts/teste_achar_confluencias.py`.
- [x] **Cidades de OUTROS rios pintavam o Açu — corrigido em 04/09/2026.** `cidadesDoRio('itajai-acu')` devolve as 14 cidades do cadastro, e o mapa transformava TODAS em âncora, encaixando cada uma no ponto mais próximo do traçado. Seis não estão no tronco, e três estão em **outros rios**: medido — **Timbó 8,22 km** (Rio Benedito), **Rio dos Cedros 16,60 km**, **Ituporanga 28,03 km** (cabeceira Sul, que nem é desenhada), **Trombudo Central 10,56 km**, **Ibirama 2,62 km** (Rio Hercílio). Encaixadas à força, elas pintavam trechos do rio principal com a faixa da régua DELAS — o que o próprio `estacoes.json` proíbe em palavras ("a cheia delas não é a mesma que desce o rio principal"). **A direção perigosa é a calma:** Timbó verde enquanto o Açu sobe deixaria um trecho VERDE num rio subindo. Agora `RioParaCena.eixo` diz quem pode pintar — tronco mais cabeceiras paralelas, do cadastro — e uma guarda geométrica de 5 km barra a cabeceira cujo rio não foi desenhado (Ituporanga). **As de fora continuam como PINO:** o nível delas é informação boa. O limite é 5 km e não 1 porque a régua de **Blumenau** fica a 3,0 km do talvegue — a coordenada publicada é a da ESTAÇÃO —, e apertá-lo calaria a cidade com 97 registros desde 1852; há teste travando os dois lados disso. Ver `web/src/logica/eixoPinta.test.ts`.
- [x] **O Ribeirão Canhanduba não chegava no Itajaí-Mirim — RESOLVIDO em 04/09/2026.** `conferir_afluentes_chegam.py` mediu o vão: **578 m**, com o traçado morrendo na várzea. A busca por nome nunca o fecharia, e o motivo apareceu quando `baixar_vao_canhanduba.py` consultou o Overpass por **caixa** e encadeou por **conectividade**: o trecho final **não se chama Canhanduba — chama-se Rio Conceição** (3 vias, ~650 m). A cadeia é confiável porque são 650 m de canal para 578 m em linha reta — sinuosidade 1,12, normal em várzea; uma cadeia vagando seria muito mais longa. Entrou como **rio próprio** (`rio-conceicao`), não fundido: o OSM lhe dá outro nome, e juntar os dois faria o arquivo afirmar que 650 m de Conceição são Canhanduba. Agora `ribeirao-canhanduba chega em itajai-mirim (via rio-conceicao) a 0 m`, e as onze réguas seguem a menos de 0,5 km do curso delas. O conferidor passou a seguir cadeia, com a trava de que encostar num curso **também cortado** não vale — senão dois afluentes cortados se validariam um ao outro. Detalhe em `docs/tracado-ribeiroes.md`.
- [x] **Três cursos de Itajaí faltavam no mapa — RESOLVIDO em 04/09/2026.** Com as onze réguas virando pontos no Monitor, quatro caíam longe de qualquer rio desenhado: **DC-08 Rio do Meio 4,41 km**, **DC-03 SEMASA 2,32 km**, **DC-07 Portal I 2,25 km** e **DC-09 Bairro Murta 0,87 km**. Faltavam porque a consulta original do Overpass pediu só `waterway=river`, e ribeirão é `stream` e canal é `canal`. A consulta rodou na VPS, `converter_tracado_rios.py` gerou `ribeirao-murta`, `ribeirao-canhanduba` e `mirim-canal-retificado` em `data/rios/` (commit `72037eb`), e a medição fechou: **as onze réguas a menos de 50 m** do curso delas — DC-08 a 0,00 km, DC-03 a 0,03, DC-07 e DC-09 a 0,01 —, cada uma casando com o curso que o cadastro diz. **O tronco nunca esteve errado:** a DC-11, na margem do meandro da Volta de Cima, seguia a 0,09 km antes e depois, e a "linha reta" que aparecia num recorte era o meandro cortado pela moldura do gráfico. O teste deixou de guardar o retrato das quatro e passa a cobrar a regra — nenhuma régua sem curso desenhado —, então apagar um geojson volta a falhar dizendo qual régua flutuou. Detalhe em `docs/tracado-ribeiroes.md`.
- [x] **Completar o traçado das duas cabeceiras pelo Overpass, para virarem mapa.** **Fechado em 08/10/2026:** o Itajaí do Sul está em `data/rios/itajai-do-sul.geojson` (OSM de 06/10/2026, 21 trechos). O Itajaí do Oeste entra no traçado do Açu (`itajai-acu.geojson`); a falha de 2,1 km medida na auditoria dos vínculos (`docs/VINCULOS-DOS-TRACADOS.md`, no #518) foi fechada em 08/10/2026 (`docs/VAO-ITAJAI-DO-OESTE.md`). A confluência já saiu (ver Concluído), mas `data/brutos/rio-do-sul-rios-tracados.geojson` cobre só o trecho perto de Rio do Sul: o "Itajaí do Sul" tem **10,6 km** e o "Itajaí do Oeste" **9,9 km** — não são os cursos que vêm de Ituporanga e de Taió. Serviu para o ponto, **não serve como traçado de mapa**, e por isso continua em `data/brutos/`, não em `data/rios/`: desenhar esse pedaço como se fosse o rio afirmaria geografia errada na tela. Completar pelo Overpass como os outros. Ver `docs/API-ASTHON-COMPLETA.md`.

- [x] **A tela do Açu deixou de afirmar uma fila falsa — virou árvore.** O `/acu` mostrava `Taió → Rio do Sul → Ibirama → Apiúna → Indaial → …` como se a água descesse nessa sequência. Não desce: Taió (Itajaí do Oeste) e Ituporanga (Itajaí do Sul) são **cabeceiras paralelas** que se juntam em Rio do Sul; **Ibirama fica no Rio Hercílio** (afluente lateral, não elo); e **Apiúna** era estação de altitude (DCSC-00178 "(H)"), não régua de rio — saiu do eixo, **Ascurra** (DCSC-00003, confirmada no tronco por Overpass) entrou. Verificado em mapa + Overpass 02/09/2026. No `estacoes.json`, `ordem` do Açu virou `null` e a posição passou a `ramo` + `ordem_no_ramo`; `_topologia` guarda a `tronco_sequencia` (Rio do Sul → Ascurra → Indaial → Blumenau → Gaspar → Ilhota → Itajaí), as cabeceiras e os afluentes. A tela desenha três blocos (cabeceiras / tronco / afluentes), com seta de tempo só no tronco — e **o `/rios` do bot mostra os mesmos três blocos** (o Mirim segue em fila). **O validador (`scripts/validar_dados.py`) passou a ABORTAR** se a fila global voltar, se faltar `ramo`/`ordem_no_ramo`, se um `codigo_dcsc` sumir ou se uma régua sem aviso não disser o motivo — travado por `scripts/teste_validar_dados.py`. Fonte única: `docs/TOPOLOGIA-CANONICA.md`.

- [x] **A sequência das réguas DC aparece nas telas de rio.** As 11 coordenadas vieram dos marcadores do `Mapa.php` da Defesa Civil de Itajaí (`scripts/preencher_coordenadas_dc.py`), a `ordem_descida` foi gravada por `scripts/ordenar_estacoes_itajai.py` (projeção no traçado) e a lógica de agrupar por curso, ordenar montante → foz e tratar o par co-locado já existia em `logica/reguas.ts` — **mas só a tela de Itajaí a usava**. As telas de rio (`/acu`, `/mirim`) chamavam `ReguasDaCidade` sem `agrupadoPorCurso`, e as réguas saíam numa lista achatada, em que a de Limoeiro, 26 km rio acima, encostava na do estuário. **O que faltava era um guard:** `mostrarGrupos = grupos.length > 1` descartava, junto com o subtítulo redundante do curso, também a ORDEM e os braços — e na tela de rio há sempre um curso só (`reguasComCota` já filtra por rio), então nunca entrava. Separado em dois: o subtítulo só com mais de um curso; a ordem, os braços e o par co-locado, sempre. No Mirim, Itajaí agora sai **DC-10 (Limoeiro)** → *"daqui para baixo o rio se divide em dois braços paralelos"* → **braço do curso antigo** (DC-05, DC-06) e **braço do canal retificado** (DC-03, DC-04), com a ressalva de que DC-06 e DC-04 ficam no mesmo ponto e não há ordem entre elas. No Açu, DC-11 → DC-02 → DC-01. Os ribeirões (Murta, Canhanduba) já ficavam fora do eixo, porque `reguasComCota` filtra por rio.
- [x] **Abrigo mais próximo na tela de Itajaí (45 abrigos com coordenada).** `data/abrigos-itajai.json` traz os 45 abrigos oficiais (nome, endereço, capacidade, zona), reproduzível por `scripts/coleta_abrigos_itajai.py` (ArcGIS público da Prefeitura). A tela de Itajaí ganhou a seção **"Abrigo cadastrado mais próximo"** (`AbrigoMaisProximo`): a pessoa usa a localização do próprio aparelho e o site mostra os 3 mais próximos por distância real (`logica/abrigos.ts`, com teste). **Decisões de segurança gravadas no dado e na tela:** `situacao`/`lotacao` da fonte foram **deixados de fora de propósito** (cadastro, não estado atual — evitam virar "aberto agora"); a distância é dita **em linha reta, não a pé**; o abrigo sem nome não entra na sugestão; e a ressalva vem primeiro — **quem ativa abrigo e manda evacuar é a Defesa Civil (199)**. A localização fica no aparelho, não é enviada.
- [x] **Conferir a cota do DC-10 (Bairro Limoeiro, Itajaí-Mirim) na Defesa Civil de Itajaí.** **Fechado em 10/10/2026:** conferida em 19/09/2026 (`cotas_verificado: true` da DC-10). As cotas 8/9/10 m são as do Plano v17, Tabela 11, e o portal novo publica as mesmas; a identidade da régua foi provada pela coordenada. Na cheia de 01/09 a régua passou de 8,00 m (8,33 m), coerente com um zero alto. Texto original: No cadastro (`data/estacoes.json`), a régua DC-10 tem cotas de referência **atenção 8,0 / alerta 9,0 / emergência 10,0 m** — muito acima das outras réguas do Mirim em Itajaí (1,5–3 m) e do próprio nível lido (≈4,6 m num dia calmo). Ou a régua do Limoeiro tem o zero bastante deslocado (é régua própria, plausível — Limoeiro fica bem a montante), ou os limiares estão errados no cadastro. Enquanto não confere na fonte oficial, **a faixa do DC-10 não é confiável** — o bot mostra o metro com a idade, mas a classificação de faixa dessa régua pode estar deslocada. Verificar na página da Defesa Civil de Itajaí (mesma fonte das outras DC) e, se for o caso, corrigir `cotas_m` de `DC-10` — com teste travando. Achado na análise das onze réguas DC (02/09).
- [ ] **EPAGRI/CIRAM: a fonte que pode fechar os `codigo_ana` que faltam.** O Boletim n° 150/2026 da Equipe de Hidrologia (em `data/brutos/`) publica **código ANA** por estação — é a primeira fonte do projeto que faz isso, e é o código que destrava a série histórica no HidroWeb, que é o que falta para Vidal Ramos, Taió e Ituporanga terem cota. Traz três estações da bacia que não temos: `83105000` Alfredo Wagner/Saltinho, `83892990` Vidal Ramos/Salseiro e `83029900` Taió/Barragem Taió Montante. **RESOLVIDO EM PARTE (06/09/2026): o Salseiro NÃO é Vidal Ramos.** Quem respondeu foi a ANA, não a EPAGRI: o inventário público publica a coordenada que faltava, e a `83892990 SALSEIRO` fica a **6,8 km** da nossa régua, drenando 286 km² — mesmo município, estação diferente. Gravado em `estacoes.json` como `vidal-ramos.codigo_ana_nao_e` e travado por teste; ver `docs/INVENTARIO-ANA.md`. **O que continua aberto neste item são os LIMIARES por faixa** que a EPAGRI publica e que faltam a Taió, Ituporanga e Vidal Ramos — é só por isso que o ofício C5 segue de pé. Registro de como estava: **Nada foi atribuído:** a nossa régua de Vidal Ramos chama-se "Vidal Ramos" (Asthon, `owner_id: DCSC`, `-27.38547, -49.35812`) e a da EPAGRI chama-se "Salseiro", sem coordenada publicada — mesmo município não é mesma estação, e o teste que resolveria não fecha porque as leituras estão a 6 h uma da outra, com o rio subindo. Destrava pelo **"Rios On-Line"** da EPAGRI — mapeado pelo navegador em 01/09. O `robots.txt` libera, e a fonte é a mais promissora que o projeto achou para as cabeceiras: publica código ANA e **classifica cada estação em faixas** (os limiares que faltam a Taió, Ituporanga e Vidal Ramos existem do lado da EPAGRI). Mas o endpoint das estações (`POST .../estacoesMapa`, bacia do Açú = código 8) exige um header `Authorization` injetado em runtime — não o cookie. Dá para achá-lo lendo o bundle na VPS, mas é frágil: endpoint interno muda no próximo build. **O caminho principal virou o ofício C5** à EPAGRI (`sshidrosc@epagri.sc.gov.br`, rascunho pronto em `docs/pendencias-navegador-e-oficios.md`), pedindo o acesso documentado e a relação código ANA ↔ coordenada — que resolve o Salseiro e, se vierem os limiares, dá cota às três cidades. Detalhe técnico em `docs/fontes-tempo-real.md` (seção EPAGRI). **Três armadilhas registradas em `docs/fontes-tempo-real.md`:** os níveis estão em **centímetros** (254 = 2,54 m); o boletim é foto das 06:00 e diz "15 de 15 em normalidade" num dia em que às 23:35 Rio do Sul estava acima da cota de inundação — nunca pode aparecer como estado atual; e não traz cota de referência, então não dispara aviso.
- [x] **DC-11 é de Itajaí, não de Ilhota — resolvido pelo Plano de Contingência.** A estação `Rio Itajaí-Açu – Santa Regina (Volta de Cima)` estava cadastrada como `ilhota`, e a leitura dela disparava "Ilhota chegou à cota" no bot (aconteceu na cheia de 31/08, 3,38 m contra 3,00 m). A Tabela 11 do Plano da COMPDEC Itajaí (p. 23) a lista como estação **de Itajaí**, e a p. 12 põe Santa Regina e Volta de Cima na **ZONA 1 da Defesa Civil de Itajaí** — localidades do município, no extremo a montante, junto à divisa. Corrigido: DC-11 passa a `itajai` (é a única das onze réguas de Itajaí que fica acima da maré, por isso dispara aviso). **Consequência:** Ilhota fica sem nível ao vivo — como Gaspar antes do Plano —, porque nunca teve régua própria; a DC-11 na divisa é de Itajaí, com zero próprio. O aviso que saía com o nome de Ilhota estava errado e agora sai como Itajaí (Santa Regina). Testes no site e no `gaspar_estadual.py` travam a atribuição.
- [x] **Pino sem número dizia nada — corrigido em 04/09/2026.** Quando a cidade não tem leitura municipal nem bruto estadual, o pino mostrava **só o nome**, e duas situações muito diferentes ficavam idênticas na tela: **Gaspar** tem cota oficial (5/6/7 m), régua conhecida e estação cadastrada (`DCSC-00005`) — o que falta é a fonte publicar, e há ofício pendente —, enquanto **Guabiruba** não tem régua nenhuma no cadastro. Pino mudo em Gaspar faz quem mora lá concluir que o site não cobre a cidade dele, quando o que falta é um dado que alguém pode ir buscar. Agora o pino diz **"sem leitura"** (há régua, a fonte está calada) ou **"sem régua"** (não há instrumento). Nenhuma das duas se lê como "está tudo bem", que era o risco do nome sozinho. Conferido na tela renderizada. Ver `web/src/logica/pinoSemNumero.test.ts`.
- [ ] **A trava de maré é larga demais em pelo menos duas réguas — PRIMEIRA MEDIÇÃO em 04/09/2026.** **Proposta de 08/10/2026, aguardando a decisão do Jefferson** (`docs/PROPOSTA-TRAVA-ESTUARIO-2026-10-08.md`, 36 dias, régua a régua). **10/10/2026:** o motivo da trava de DC-03 e DC-06 conferido e não sustentado (a maré as deixa a 0,5 e 0,4 m da atenção; só a cheia levou a DC-03 à cota), e DC-07/DC-08 com régua e zero conferidos (`docs/AUDITORIA-TRAVAS-ITAJAI-2026-10-10.md`):
  - manter travadas DC-01, DC-04 e DC-09 (maré forte, 124 a 453 mensagens em 36 dias) e a DC-02 (série parada);
  - destravar, com histerese, DC-03, DC-05 e DC-06, que juntas mandariam 26 mensagens, todas em cheia;
  - DC-07 e DC-08 depois de escolher a cota (PLANCON ou portal).

  O motivo da trava de DC-05 e DC-08 ("46,8 h e 25,5 h acima da cota sem cheia") era a própria cheia de 01/09. Hoje a DC-08 (2,28 m) e a DC-05 (1,71 m) estão acima da atenção, travadas. Nada foi aplicado. As nove réguas de estuário de Itajaí estão com `alerta_automatico: false`, posto por julgamento sobre três leituras. Medindo a **série publicada** (`serie-recente.json`, janela de 48 h, 3 dias) as três dos ribeirões se separam com clareza:

  | régua | amplitude diária | folga até atenção | travessias | assinatura |
  |---|---|---|---|---|
  | **DC-07** Portal I | **0,01 m** | 0,67 m | 0 | **não é maré** |
  | **DC-08** Rio do Meio | **0,04 m** | 0,77 m | 0 | **não é maré** |
  | **DC-09** Bairro Murta | **0,40 m** | 0,34 m | 0 | **é maré** — oscila mais que a folga |

  Bate com a geografia: a DC-09 fica junto da confluência com o Açu; a DC-07 sobe o Ribeirão da Murta e a DC-08 fica bem ao sul. O motivo cadastrado nas nove é o mesmo texto ("variou mais de 50 cm em três horas"), mas **duas delas variam 1 e 4 centímetros por DIA** — herdaram a trava, não a mediram. Enquanto estiverem travadas, ribeirão urbano subindo **não dispara aviso e não pinta cor**, que é a direção perigosa: enxurrada ali é rápida.

  **Nada foi destravado**, e não deve ser por esta medição: (a) são só 3 dias, o mínimo do `medir_mare.py`, e a janela pode não conter maré de sizígia, quando a amplitude é maior; (b) a série publicada agrega por CIDADE, então as duas réguas da Murta foram separadas por um vão limpo de 0,22 m entre patamares — bom como diagnóstico, não como base para mudar quem alarma; (c) mudar quem dispara aviso é decisão de quem mantém o projeto.

  **Ação:** rodar `scripts/medir_mare.py` na VPS, onde a série `.ndjson` traz o campo `estacao` e separa régua a régua sem heurística, depois de mais dias. Se confirmar, destravar DC-07 e DC-08 — e decidir junto se o curso delas passa a **correr** no mapa, porque correnteza significa faixa (`web/src/logica/afluenteNaoCorre.test.ts` falha de propósito para forçar essa decisão).

- [ ] **PROVAR O PAR COTA↔LEITURA — a regra que três achados independentes exigiram no mesmo dia (04/09/2026).** Cota e leitura quase sempre vêm de páginas ou endpoints **diferentes**, e nome igual não prova régua igual. Três coisas convergiram nisto: (a) **Rio do Sul** — 88 de 88 leituras das últimas 48 h **acima** da cota de atenção, mínimo 0,83 m acima, porque a cota 4,50/5,50/6,50 é da **Ponte Dom Tito Buss** e a leitura vem da **Estação MKS**, outra régua, por outra página (a da Defesa Civil de *Itajaí*); (b) **as onze de Itajaí** — a página que o coletor lê (`/monitoramento/nivel-rios`) **não publica cota nenhuma**, conferido no `coleta_itajai.py`: as cotas vêm do Plano de Contingência, fonte diferente da leitura; (c) o `analisar_asthon.py` já registrava, desde antes, que as faixas de Dom Tito Buss aparecem **copiadas** em quatro outras réguas, com a regra "aplicar a cota de uma régua a outra cria alarme onde não há e cala onde há". **O método que fecha:** ler as duas fontes no MESMO instante e comparar o número — igual, é a mesma régua. **Nada foi alterado**: mudar quem dispara aviso é decisão de quem mantém o projeto, e as opções estão levantadas. O caso mais urgente é o Rio do Sul, onde a cabeceira do Açu fica **permanentemente amarela** no mapa — e amarelo que nunca apaga é amarelo que ninguém mais vê.

- [ ] **A DC-11 (Santa Regina) alarma e pinta, com 0,37 m de folga — e não foi medida.** **Proposta de 08/10/2026, aguardando a decisão do Jefferson:** `docs/PROPOSTA-DC11-AVISOS-2026-10-08.md`. Com 36 dias de série, a DC-11 sente a maré (correlação 0,91, fator 0,69). A folga é a distância da cota à mediana da janela (0,30 m em 36 dias), não uma propriedade da régua. Pela regra de hoje, a régua mandaria 112 mensagens em 36 dias. A recomendação é histerese de 0,30 m na descida: 52 mensagens, sem atrasar a subida, e o mapa não muda. Travar o aviso apagaria a cor do Açu no Monitor. A DC-02 não serve de alternativa: a série fica parada (1,53 m por 48 h com chuva). Nada foi aplicado. Simulação em `scripts/simular_avisos_mare.py`. É uma das duas réguas de Itajaí que **não** estão travadas (a outra é a DC-10), então dispara Telegram e recebe cor. Em 04/09/2026 marcava 2,63 m contra cota de atenção 3,00. Fica na Volta de Cima, ~10 km da foz — dentro do alcance da maré, na mesma faixa em que a DC-09 oscila 0,40 m/dia. **MEDIDA em 04/09/2026 — é de maré, e a afirmação do cadastro está errada.** O `medir_mare.py` rodou na VPS: 458 leituras em 6 dias, oscila **0,85 m/dia** contra **0,20 m** de folga, com **7 travessias da cota em 3 dos 6 dias**. Só isso não bastaria — a bacia estava descendo de uma cheia real na janela, e o script **não distingue maré de cheia** (mede amplitude e travessias, e chama as duas de "oscila"; num evento ele recomendaria travar régua que estava alarmando certo, que é o erro na direção que mata). A prova veio por outro caminho: tirando a média móvel de 13 h de todas as séries, some a recessão e sobra a oscilação rápida — e a da DC-11 correlaciona **+0,92 com a DC-09** e **+0,79 com a DC-03** (maré), contra **+0,09 com Blumenau** e **+0,17 com a DC-10** (rio acima). A parte rápida dela é maré: **0,33 m de pico a pico contra 0,20 m de folga**. Isso contradiz o `nota_cidade` do cadastro, que afirma ser ela "a única das onze que fica acima da maré (rio de verdade), por isso dispara aviso". Uma leitura ao vivo independente (04/09, 13h41) mediu **0,18 m** de folga, batendo com os 0,20. **A cota em si está bem documentada** (Plano v17, Tabela 11, `nome_no_plano` batendo) — o que está errado é a classificação, não o número. **Nada foi alterado.** Ver também a pendência do par cota↔leitura, acima. Contexto antigo, que continua valendo: Estava escrito aqui que "a série publicada junta as três réguas do Açu em Itajaí". Junta mesmo — mas essa é a `serie-recente.json`, o recorte que o SITE lê, e **não é o arquivo que o `medir_mare.py` lê**. Ele lê o **ndjson mestre**, que sempre guardou `estacao`, e chaveia por ela: as três saem separadas, e a DC-11 mede contra a cota DELA (3,00 m), não contra uma emprestada. Provado por `scripts/teste_medir_mare.py::AsTresReguasDoAcuEmItajaiSaoSEPARADAS`, que monta um ndjson com as três e cobra três medidas distintas — e falha se o script voltar a chavear por cidade. **O bloqueio real é banal: o ndjson mora na VPS**, e este ambiente não o tem. Um comando resolve, e o resultado fecha a pendência:

```bash
python3 scripts/medir_mare.py            # todas as réguas, com veredito
python3 scripts/medir_mare.py --json     # para colar aqui
```

Se a DC-11 for de maré, hoje é a única régua que pode tocar o alarme à toa: em 04/09/2026 marcava 2,63 m contra cota de atenção 3,00, e fica na Volta de Cima, ~10 km da foz — na mesma faixa em que a DC-09 oscila 0,40 m/dia. O `medir_mare.py` **sugere**, não decide: mudar quem dispara aviso é decisão de quem mantém o projeto.
- [ ] **Pedir à prefeitura de Itajaí as cotas por endereço.** O REST do ArcGIS foi sondado (`scripts/sonda_cotas_ruas.py` e `2`): a raiz abre sem token, com 108 serviços, mas a pasta `defesacivil` responde `499 Token Required` — é lá que o app "Cotas de Inundação" busca. O que é público em `historico_inundacoes` são as dez camadas de mancha, com 48/58/55/155 feições nas de 2013 a 2015: exatamente os arquivos do GeoItajaí que já estão no repositório. Ou seja, a cota por endereço de Itajaí **não é fonte aberta** — vira ofício, não código.
- [ ] **Perguntar à Prefeitura o que é a camada `Hidrografia_Terreno_Sujeito_Inundacao`.** Os 110 polígonos chegaram e somam **38,7 hectares**, com o menor tendo 4 m² — contra 7.086 ha da mancha de 1983. Não é "a área inundável de Itajaí", seja lá o que for. Fica fora da tela até haver dicionário de dados; virou o item 3 do ofício C2. Detalhe em `docs/tela-itajai.md` e `scripts/analisar_itajai_arcgis.py`.
- [ ] **"Meu ponto" na tela de Itajaí — bloqueado por referência, não por trabalho.** A especificação da tela pede comparar a elevação do terreno com o nível do rio para dizer "faltam Z m para a água chegar aqui". **Essa subtração não pode ser feita:** a elevação é altura acima do nível do mar (0,15 a 370 m) e o nível das estações DC é leitura na régua de cada uma, com zero próprio e não publicado. O resultado teria duas casas decimais e nenhum significado — e pareceria medido. Destrava com a cota por endereço do ArcGIS (ofício C2) ou com o zero de cada régua DC em relação ao mar. Detalhe em `docs/tela-itajai.md`.
- [ ] **Conferir se a estação DC-11 (Santa Regina, 3,00/4,00/5,00) existe no Plano de Contingência.** Uma especificação recebida a cita entre as estações de Itajaí; nosso cadastro tem DC-01 a DC-10 mais a DC-00. Se existir, é dado que falta — mas entra pela leitura do Plano, não pela transcrição da especificação.
- [ ] **Vidal Ramos: já tem nível ao vivo, falta a cota.** A régua da API Asthon **está na tela** desde 01/09 (`scripts/coleta_asthon.py`, ver Concluído): nível ao vivo com a idade à vista, faixa cinza. O que resta é a **cota de referência** (atenção/alerta) da régua — sem ela o número aparece e não dispara nada. Taió e Ituporanga, ao contrário, **não** têm régua de cidade na Asthon: têm as barragens Oeste e Sul, nível de reservatório na escala do próprio barramento, que nunca pintam faixa de cidade. Ver `scripts/analisar_asthon.py`. **O caminho Asthon FECHOU (04/09/2026).** O `panel` foi capturado na VPS, que alcança o host, e a régua de Vidal Ramos (`bd65df3e-a5e3-4760-a879-56df0fb90787`) vem com `band_thresholds`, `attention_level`, `overflow_cota_m` e `river_name` todos **`null`** — publica o nível (2,50 m às 11:35) e nenhuma cota. Não é captura incompleta: é ausência do campo na fonte, e a afirmação de que o endpoint "resolve o datum do Alto Vale para 21 réguas" está **refutada** para a única régua da bacia que importava. **Não repetir a consulta.** Restam a **EPAGRI** ("Rios On-Line" classifica por faixas — ofício C5) e a COMPDEC de Vidal Ramos. Continua sem gravar nada: o único número público é 3,50 m de transbordo (imprensa, 2015), e gravá-lo como cota faria Vidal Ramos e 84 km a jusante saírem **verdes** abaixo dele — cinza diz "não sei", que é a verdade. Ver `docs/API-ASTHON-COMPLETA.md`.
- [ ] **Cotas de rua de Itajaí.** As cotas por RÉGUA chegaram (Plano de Contingência); faltam as por rua, e a sondagem acima mostrou que elas não estão em fonte aberta. Itajaí segue sendo a cidade com manchas de inundação no repositório e nenhuma cota de rua. **Não usar `Relevo_Ponto_Cotado_Altimetrico` para preencher isso:** o campo `cota` dele é altura do terreno acima do nível do mar, não nível de régua. Mesmo nome, grandeza oposta.
- [x] **Mapa base do OpenStreetMap: carga sob pedido.** O chunk já era `lazy`, mas o componente era renderizado na primeira pintura — então **todo** visitante de `/itajai` baixava o Leaflet e puxava tiles, quisesse o mapa ou não. Medido: **161 kB de JS + 17 kB de CSS** (≈54 kB comprimidos), mais o GeoJSON do evento (até 175 kB no de 1984), mais os tiles. Agora o mapa entra por um botão. Isso custava duas vezes no mesmo momento: atrasava o número que a pessoa veio buscar, no celular e na rede pior, e multiplicava o tráfego nos tiles públicos numa noite de enchente — exatamente quando o site não pode cair. **Ainda em aberto:** medir o tráfego real depois de uma cheia e, se preciso, passar a um provedor de tiles ou servir os próprios; e reduzir o refetch ao trocar de evento, que hoje refaz `fitBounds` e busca outro conjunto.
- [ ] **Resolver a referência altimétrica de Blumenau** — teste no HidroWeb (estação 83800002, cotas de 09/07/1983 e 07/08/1984) ou resposta da FURB. Enquanto não sair, a regra bloqueante do `CLAUDE.md` vale: o site rotula cada ponto e recusa parear referências diferentes, ao custo de a previsão Rio do Sul → Blumenau ficar em "dados insuficientes".
- [ ] _(opcional)_ Seletor régua/IBGE nos gráficos de Blumenau, aplicando ±0,20 m só para visualizar. Só vale a pena se a verificação acima demorar — o gráfico já mostra a referência de cada ponto e avisa quando mistura.
- [ ] **Levantar os picos de Itajaí de 1983, 1984, 2001, 2008, 2011, jul e set/2013, jun/2014 e out/2015.** As manchas de inundação desses nove eventos já estão no repositório, mas nenhuma tem o nível do rio correspondente — a legenda do mapa fica sem dizer "isto foi com o rio em X m", que é o que tornaria a mancha comparável com o nível de hoje.
- [ ] **Conseguir as tabelas de cota de rua que faltam.** Rio do Sul e Blumenau saíram (ver Concluído). Brusque e Gaspar saíram também, pelos KML das respectivas Defesas Civis (ver Concluído). Resta **Itajaí** (ArcGIS fechado por token — ofício à prefeitura), que segue sendo a única cidade com manchas de inundação no repositório e nenhuma cota de rua. Hoje são **4.572 pontos**: 2.023 de Blumenau, 1.617 de Gaspar, 555 de Rio do Sul e 377 de Brusque.
- [x] **Coletar a API pública Asthon de Rio do Sul — feito para Vidal Ramos.** `public.asthon.com.br`, `city_id 4214805`. Das 29 estações do Alto Vale, `analisar_asthon.py` já dizia que **só Vidal Ramos** serve como régua de cidade; as demais são barragem (reservatório), altitude ou a cota da Ponte Dom Tito Buss (4,50/5,50/6,50) copiada para outra régua. `scripts/coleta_asthon.py` coleta Vidal Ramos por lista fechada de `station_id`, converte o carimbo de UTC para Brasília e é fiado no `coleta_niveis.py` (ver Concluído). Taió e Ituporanga **não** saem por aqui (só barragem) — seguem pela pendência do HidroWeb/ofício. As barragens ficam anotadas como sinal antecipado de cheia (subiram +12 m em 48 h em 01/09), nunca como nível de cidade.
- [ ] **Conferir as cotas de Blumenau contra o PDF oficial de 2014** (Farol Blumenau, bloqueia robôs — pelo navegador). As 1.938 estão como `confianca: media`; onde os dois baterem, ganham respaldo oficial, e onde divergirem vale o mecanismo de `divergencias`. O definitivo é a FURB, com entrega prevista para **novembro de 2026**.
- [ ] **Cota de referência de Vidal Ramos e Ituporanga — Taió saiu.** Taió ganhou as faixas do Plano de Contingência da COMPDEC em 04/09 (ver Concluído). Restam duas, e por motivos diferentes: **Ituporanga** não apareceu no levantamento de 41 municípios (não há arquivo dela); **Vidal Ramos** apareceu, mas a COMPDEC **não publicou tabela** — o que existe é comportamento observado (transborda "acima de 3 m" segundo a Defesa Civil citada pela imprensa em 2015, ~3,50 m num levantamento do mesmo ano, ~3,80 m de teto em eventos recentes). Não foi gravado: número de imprensa sobre comportamento não é faixa de acionamento, e a cabeceira do Mirim sobe em minutos — errar para cima ali é caro. Ver `docs/cotas-municipais/vidal-ramos.md`.
- [ ] **Rio do Sul mede os TRÊS rios — coleta ligada em 10/10/2026 (arquivo próprio, `coleta_riodosul_rios.py`); falta calibrar e decidir se mostra.** A Ponte BR 470 (Oeste) apareceu no painel da Asthon. `docs/reguas-rio-do-sul.md`. O portal e a API mostram régua no Açu (Ponte Dom Tito Buss), no Itajaí do Sul (Ponte Ricardo Kanitz, e ainda a Ponte Hannelore Hartmann Eyng) e, pelo portal, no Itajaí do Oeste (Ponte BR 470 — esta ainda **não confirmada** na API). Hoje o `coleta_asthon.py` traz só uma. É o **melhor ponto de calibração da bacia**: as duas entradas e a saída medidas na mesma cidade, com minutos de diferença, contra a proporção de área de drenagem conhecida (Sul 1.164 km² × Oeste 851 km², 58%/42%). Detalhe, ressalvas de comparabilidade e as perguntas para a Defesa Civil em `docs/reguas-rio-do-sul.md`.
- [ ] **AlertaBlu: destravar com dois comandos, não com argumento.** O coletor que chegou pronto continua fora, e agora há um argumento a favor dele — buscaria só assets (`/static/data/*.json`) e a página pública `/p/enchentes`, não as páginas do painel que o `robots.txt` restringe. O argumento é bom e **não é verificação**; quem o trouxe também marca a checagem como pendente. São **dois** bloqueios: o `robots.txt` nunca foi lido, e o servidor manda **cadeia de certificado incompleta** (`unable to get local issuer certificate`) — o segundo impede o primeiro. Os comandos estão em `docs/fontes-tempo-real.md`. **Nunca desligar a verificação de TLS**: abriria a coleta para qualquer um no caminho injetar nível de rio.
- [x] **Trazer `blumenau-enchentes-registradas-alertablu.json` para o repositório — a análise já está pronta esperando.** **Feito em 02/10/2026, pelo HTML original da sétima rodada** (o script lê a página direto): veredito `so_ate_o_ultimo_rotulado` — a lista reproduz a Tabela 4 até 2001, nada a julga depois, e o CEOPS fica +0,20 m acima dela em 2011. **Não converter.** O primeiro veredito ("subtrair 0,20 m") estava errado e foi travado com teste; ver `docs/fontes-academicas.md`. Texto original da pendência: É a tabela oficial de 102 enchentes de Blumenau (1852–2024), da página `/p/enchentes`. `scripts/conferir_blumenau_alertablu.py` roda no instante em que o arquivo aparecer e devolve um dos quatro vereditos: o AlertaBlu está em IBGE, está na régua, **muda com a época** (e aí não se converte nada), ou há uma terceira referência. Ele compara os pares rotulados IBGE com os sem rótulo em vez de tirar uma mediana só — é aí que o caso difícil se esconde, e é o que os indícios apontam: 1880, jul/1983 e ago/1984 batem ao centavo com o rótulo, e set/2011 fica 0,40 m fora.
- [x] **Cotas de régua de Gaspar — resolvidas pelo Plano de Contingência.** A cidade tinha 1.618 cotas de rua e nenhuma cota de régua; nada disparava aviso lá. O fluxograma do item 4.2.3 do Plano (p. 25) publica as quatro faixas: **0 a 5 m NORMALIDADE, 5 a 6 m ATENÇÃO/ALERTA, 6 a 7 m ALERTA/ALARME e ACIMA DE 7 m RESPOSTA**. Entraram como `atencao` 5,00 / `alerta` 6,00 / `emergencia` 7,00 — `emergencia` e não `inundacao` porque 7,00 m é a fase de resposta do Plano, e a primeira rua alaga 80 cm antes, a 6,20 m. **A margem é real:** a atenção fica 1,20 m abaixo da primeira rua, o oposto de Brusque. **Duas armadilhas no caminho:** o fluxograma é uma imagem que escreve "7 a 8 metros", e o PDF pinta por cima uma caixa opaca com "Acima de 7 metros" — vale o que o documento mostra, a faixa não tem teto; e o Plano **não nomeia o zero da régua**, então o que sustenta tratá-la como a mesma das cotas de rua é a coerência entre três publicações da mesma Defesa Civil, conferida por `scripts/conferir_gaspar_plano.py`: 24 das 26 vias do quadro do Plano batem ao centavo com o cadastro do KML, e a leitura de 31/08 (3,85 m) cai na normalidade do mesmo fluxograma. **O que sobrou é outra coisa:** ver o item da leitura de Gaspar, abaixo.
- [ ] **Nível de Gaspar: há cota, a leitura É PÚBLICA, e o que falta é ALCANÇAR o host.** Com as faixas cadastradas, o aviso automático passa a funcionar no instante em que houver um número. A tentativa óbvia é ler Gaspar pela rede estadual (`DCSC-00005`), contornando o host do município. **Três medições dizem que ainda não dá:** (a) no snapshot de 01/09/2026 03:09Z a estação **não devolveu nível** — trouxe chuva (77,2 mm/24h) e mais nada; (b) a rede não está num zero só — Ilhota vem **10,67 m** onde a nossa régua marca **3,34 m**, 7,33 m de diferença, e no dia anterior foram 7,09 m, enquanto Brusque bate (4,48 × 4,42); (c) as faixas de Gaspar são 5/6/7 m, e um deslocamento desse tamanho **cobre a escala inteira** — mostraria RESPOSTA com o rio no leito, ou normalidade com a água na rua. O que destrava é um **par medido**: nível estadual e leitura da tabela do município no mesmo instante. `scripts/gaspar_estadual.py` existe para juntá-lo e se recusa a propor o número para aviso enquanto `DESLOCAMENTO_CONHECIDO_M` for `None` — e também recusa par com mais de 30 min entre as duas leituras, porque numa cheia o rio sobe nesse tempo e a diferença sairia parte régua, parte subida. **Rodado na VPS em 01/09: a estação respondeu com carimbo fresco e sem valor de nível três vezes seguidas** (03:09, 03:24 e 03:33 UTC). Ela publica chuva, não régua — o mesmo que já valia para Blumenau (`DCSC-00026`, `rio_nivel: null`), a outra cidade da bacia com sistema municipal próprio. O caminho estadual está, na prática, fechado. **Correção de enquadramento (04/09/2026):** o que resta NÃO é pedir que Gaspar publique — a estação 21 da Defesa Civil publica, e foi lida em 04/09 às 08:05 marcando **1,83 m, NORMALIDADE**. O bloqueio é de **alcance**: `defesacivil.gaspar.sc.gov.br` dá timeout de conexão da VPS (medido em 31/08, 01/09 e 04/09; de dentro da região o navegador abre). Isso muda o pedido: o ofício C4 deixa de ser "publiquem o nível" e passa a ser **"por que o host recusa conexão de fora, e há endpoint ou espelho que aceite"** — junto com a pergunta da coluna "chuva atual" e a de Rua Lino × Rua Lírio. Enquanto isso, o caminho que já funciona é `coleta_gaspar.py --arquivo`: quem alcança salva o HTML e passa o arquivo, sem pedir nada ao servidor. **A legenda da própria página corrobora a cota** que veio do Plano: normal < 5,00 m, atenção > 5,00 m (ou chuva atual > 6 mm), emergência > 7,00 m — as duas pontas batem ao centavo com o fluxograma da p. 25, por publicações independentes da mesma Defesa Civil. **Divergem no meio:** a página **não tem faixa de alerta**, o Plano tem (5–6 atenção, 6–7 alerta). Ficamos com o Plano, que é o documento mais específico e o que dá a faixa intermediária — tirar o alerta só apagaria um degrau de aviso. Detalhe em `docs/fontes-tempo-real.md`.
- [ ] **Conferir "Rua Lino" × "Rua Lírio" com a Defesa Civil de Gaspar.** Nosso cadastro tem "Rua Lino" a 6,57 m, vinda do estudo do CEOPS pela imprensa; o KML oficial tem "Rua Lírio" com mínima de exatamente 6,57 m e nenhuma "Rua Lino". Provavelmente é a mesma rua com erro de transcrição, mas "provavelmente" não apaga registro — os dois ficam até alguém confirmar.
- [ ] **Pedir a planilha da Defesa Civil de Brusque — a 2ª etapa do levantamento.** O KML original chegou e a camada de 2023 foi importada (ver Concluído), mas ela cobre só os pontos atingidos até 8,96 m; a 2ª etapa, dos pontos não atingidos em 2023, continua sem fonte pública. A camada **"Cotas de Cheia 2011"** do mesmo arquivo segue **recusada**, agora com uma evidência a mais: cruzando as duas camadas por vizinho mais próximo, os oito pares a menos de 30 m diferem em +2,04 m na mediana, até +5,36 m — não é a mesma grandeza. Detalhe em `docs/cotas-de-ruas.md`.
- [x] **Ler as células da Tabela 7.5.1 no PDF, p. A-80 — a existência já está confirmada.** **Lida em 02/10/2026** (sétima rodada: página extraída e render em `data/brutos/pesquisa-picos-2026-09-24/rodada7/originais/`): as 20 células da matriz e a coluna de 5 anos batem uma a uma; nenhum `horas_min`/`horas_max` mudou. Ver `docs/JICA-2011-VERIFICADO.md`. Texto original da pendência: A tabela **existe**: Volume III-A (Hydrology), p. A-80, "Largest Discharge Peak Time from each City, by Return Period", cobrindo as doze cidades. Os três números do Volume II são o **resumo** dela. A matriz por período de retorno está gravada em `transito.json._meta`, mas veio de **auditoria interna, não de leitura direta do PDF** — a extração truncou por volta da p. A-50. O que a sustenta é reprodução: ela gera, uma a uma, as seis células que já estavam gravadas por caminhos independentes. **Confirmar na p. A-80 antes de usar as células para MUDAR `horas_min`/`horas_max`.** Baixar `openjicareport.jica.go.jp/pdf/12043584_01.pdf`.
- [ ] **Pedir à DEINFRA a vazão de saída das barragens Oeste e Sul.** O próprio JICA aponta isso como a causa de a previsão de Rio do Sul não funcionar: *"DEINFRA, the operator of the Oeste dam and Sul dams… has not recorded and informed the outflow discharges"*. É confirmação institucional, não limitação de modelo. A API de Taió dá o **estado das comportas**, que é o proxy mais próximo — mas não a vazão. Novo ofício.
- [x] **Capacidades de vazão por cidade (JICA, Tabelas 3.6.3 e 3.6.4) — JÁ GRAVADAS** em `data/hidraulica.json`, bloco `capacidade_de_vazao`, com o `_ressalva_de_intervalos` que registra o próprio JICA dando números diferentes para a mesma cidade em figuras diferentes (Gaspar 4.000–6.000 numa, 5.100–6.000 noutra). A pendência ficou marcada como aberta por engano até 04/09/2026. Dizem quanto o canal aguenta antes de transbordar e a que período de retorno corresponde: **Rio do Sul 1.220 m³/s e Itajaí 2.000–3.000 — ambos ~5 anos**, os pontos mais frágeis da bacia; Indaial 5.700 (>50 anos), o mais robusto. Confirma por outra grandeza o que o site já mostra por cota. O Mirim na foz aguenta **300 m³/s (<5 anos)**.
- [ ] **Gravar a declividade por trecho (JICA, Tabela 3.6.2) e ponderar a janela por ela.** Itajaí→Blumenau é **1/20.000** (quase plano) e a confluência do Norte→Lontras é **1/85** (íngreme). A onda acelera no meio e arrasta no fim — é a razão física de a interpolação linear por distância ser ruim, e o argumento que faltava contra ela. Junto: *"the riverbed elevation in Blumenau city is lower than the mean sea level"*.
- [x] **Três pontos de curva-chave da cheia de 2008 (JICA) — JÁ GRAVADOS** em `data/hidraulica.json`, bloco `curva_chave_2008`, com guarda no validador (nível plausível, vazão positiva): Blumenau H=11,5 m → Q=4.200 m³/s · Timbó H=8,0 → 710 · Indaial H=6,0 → 3.100. São os primeiros pontos H→Q que o projeto tem.
- [ ] **Gravar a divisão 2/3 canal × 1/3 curso antigo do Mirim (JICA, seção 3.5).** Resposta direta para a topologia ramificada da foz. Junto vem uma controvérsia registrada em documento oficial: o canal retificado *"had caused an increase of flood discharge in the downstream reaches in Itajaí city"* — pode ter agravado a jusante.
- [ ] **Gatilho COMPOSTO de Gaspar — bloqueado por AMBIGUIDADE DA FONTE, não por trabalho.** A legenda de `/estacao/ver/21` diz que a atenção dispara por nível **ou chuva atual > 6 mm** — Gaspar pode entrar em atenção com o rio baixo, e nenhuma outra cidade da bacia tem isso. Investigado em 04/09 e **não implementado**, por dois motivos concretos: (1) **"chuva atual" não existe no nosso vocabulário** — a coleta principal guarda `min10/h1/h12/h24/h48`, e mapear "atual" para uma delas seria escolher por conta o que dispara aviso; (2) no próprio feed de Gaspar aquele campo **não é chuva atual** em parte das estações: três pluviômetros da "DC. GASPAR" publicam 42, 100 e 108 mm com a **última hora em zero**, o que é impossível. Ligar o gatilho hoje alarmaria todo dia, e alarme falso ensina a desligar o aviso — o dano que o `alerta_cotas.py` existe para evitar. **O que já foi feito:** a conferência de coerência passou a valer para Gaspar (ver Concluído), então as leituras ruins ficam marcadas e a régua oficial do rio, que é onde o gatilho se apoiaria, sai **coerente**. **O que destrava:** perguntar à Defesa Civil de Gaspar o que a coluna "chuva atual" acumula (10 min? o dia?) e qual das nossas janelas corresponde. Entra no mesmo ofício da "Rua Lino × Rua Lírio".
- [ ] **Trazer os 69 picos históricos de Gaspar (1852–2023) — falta o ARQUIVO.** `docs/GASPAR-DADOS-NOVOS.md` descreve `gaspar-historico-enchentes.json`, baixado do `/enchentes` da Defesa Civil, mas ele **não veio nos envios** e o site é inalcançável deste ambiente. Fecharia a lacuna "Gaspar sem nenhum registro". Junto vem uma regra que precisa entrar com os dados: a **retificação do canal na divisa Blumenau/Gaspar em 1986** (Santos & Pinheiro, Rev. Bras. de Geomorfologia, 2002) mudou a relação nível↔vazão — 55 eventos antes, 14 depois, e o maior pós-1986 é 9,80 m contra 12,56 m em 1880. **Nunca comparar pico pré e pós-1986**; é o mesmo tipo de quebra que a obra de Rio do Sul vai exigir.
- [ ] **Abrigos de Gaspar com cota própria — falta o ARQUIVO.** 28 abrigos, 14 com o nível do rio a partir do qual são atingidos (6 a 15 m). Nenhuma outra cidade publica isso. ⚠️ **Unidades incompatíveis**: Gaspar conta FAMÍLIAS, Itajaí VAGAS, Rio do Sul PESSOAS — nunca somar, e não converter por média. E a abertura é decisão da Defesa Civil evento a evento: a tela pode mostrar a lista com cota e situação, **nunca** mandar alguém para um abrigo.
- [ ] **Estado das COMPORTAS das barragens Oeste e Sul — lacuna que quebra previsão.** Coletamos o nível das barragens, não o estado das comportas. A Barragem Oeste tem **dois regimes**: retendo (amortece a chuva de montante) e **vertendo** (a água passa direto, e a Defesa Civil de Taió registrou "vertendo em mais de 1 metro"). Correlação calibrada num regime **subestima drasticamente** o outro — provável parte das correlações fracas no Alto Vale, junto com a topologia em árvore. Verificar se o `dams` da Asthon traz comportas. Ver `docs/TAIO-E-BARRAGEM-OESTE.md`.
- [ ] **Portal da Defesa Civil de Taió — não explorado.** É o 5º dos **só 5 portais municipais** da bacia (Itajaí, Blumenau, Rio do Sul, Gaspar, Taió); as outras 18 cidades dependem só da rede estadual, que dá nível bruto sem cota — **é por ausência de fonte municipal que `usar_para_cota=false` atinge tanta cidade, não por limitação do coletor**. Buscar cotas, histórico, abrigos e o estado das comportas. Pico conhecido: 12,11 m em 09/10/2023. Ver `docs/PORTAIS-POR-CIDADE.md`.
- [ ] **Exportar as cotas de rua de Rio do Sul pelo próprio site.** `index.php?r=soscota-rua/tabela` tem 555 itens e botão "Exportar Dados" — é a fonte exata dos nossos dados, e exportar é melhor que raspar. No mesmo menu, "Planilha Histórica Rio" fecharia o histórico da cidade.
- [ ] **Correlação oficial Blumenau↔Gaspar do CEOPS/FURB.** Existe estudo publicado que estendeu a série de Gaspar usando os picos de Blumenau "através de uma correlação", com períodos de retorno por Gumbel. **É exatamente a previsão a jusante que o projeto tenta construir**, já feita por quem tem a série completa e com método declarado. Pedir no ofício à FURB: o coeficiente e as cotas por período de retorno.
- [ ] **Gaspar tem ribeirões que REPRESAM — a janela de chegada não captura.** A Defesa Civil orienta quem tem cota entre 6 e 7 m a **esperar** antes de mover móveis, por efeito de remanso: o nível sobe por bloqueio de saída dos ribeirões somado à água do Alto Vale, não só pela onda do rio principal.
- [ ] **Responder às perguntas em paralelo — adiado de propósito (31/08/2026).** O `rodada()` responde em sequência, um POST bloqueante por vez, então a vazão é `1 ÷ latência do POST`: a 150 ms dá **~400 respostas por minuto**. O custo de CPU é irrelevante (1 ms em média; 9 ms no pior caso, `/rua`, que varre as 2.543 cotas), e o `getUpdates` traz 100 por chamada, o que não aperta. O total diário sairia em centenas de milhares — número que engana, porque ninguém pergunta do rio distribuído ao longo do dia: **todo mundo pergunta na mesma hora**. O que decide é o pico, e 400/min atende ~4.000 perguntas numa janela de 10 minutos de enchente. Acima disso forma fila; nada se perde, mas a pessoa espera. Como o teto do próprio Telegram é ~30 mensagens/s para chats diferentes, o envio em paralelo multiplicaria isso por 3 ou 4 sem esbarrar em limite externo. **Fica para quando o uso real justificar** — hoje não há medição de demanda que sustente a mudança.
- [ ] **Aviso automático para mais de um destino.** Hoje o aviso de cota vai para um único `TELEGRAM_CHAT_ID` do `.env`: o bot responde a quem pergunta, mas só alerta **uma** pessoa ou grupo. Um morador de Gaspar que nunca abriu o bot não recebe nada às três da manhã. Virar lista de inscritos traz consequências que o `bot.py` já registra: limite de envio do Telegram, gente recebendo aviso de cidade onde não mora, e responsabilidade sobre quem **não** recebeu.
- [x] **Chuva de mais onze cidades, da Defesa Civil de SC.** `coleta_chuva_sc.py` traz `chuva.acumulado` das estações da bacia — Blumenau, Ibirama, Apiúna, Botuverá, Guabiruba, Vidal Ramos, Taió, Ituporanga, Gaspar, Indaial e Ilhota. O `robots.txt` de lá libera tudo (`Disallow:` vazio). **Só chuva:** a mesma resposta traz `rio_nivel`, e ele não serve — Ilhota vinha 10,34 m enquanto a nossa régua marcava 3,25 m, as estações `(H)` trazem valores na casa das centenas, e não vem cota por estação, então nada disso poderia virar aviso. Milímetro, ao contrário de metro de régua, é a mesma grandeza em qualquer lugar.
- [ ] **Blumenau publica de três em três horas, e isso não é problema nosso.** Em 31/08/2026 a estação vinha com carimbo de ~3 h enquanto as outras treze da página de Itajaí estavam entre 18 e 29 min. A suspeita era de atraso de repasse. **Conferido no AlertaBlu, a fonte primária: ele mostra o MESMO valor com a MESMA idade** — 5,11 m há 3 h. A cadência é da estação, não do caminho; a nossa coleta está fiel. Consequências: (a) não há fonte pública mais fresca de Blumenau, e a tela mostrando "há 3 h" está certa; (b) coletar direto do AlertaBlu **não** melhora o frescor — continua valendo por ser fonte primária e ter série horária histórica, mas deixou de ser urgente; (c) o valor não é ignorável nem substituível, só velho, e a idade ao lado é a informação honesta. **Fechado (04/09):** a tela agora marca quando a leitura não é do agora **e** o rio subia quando ela foi tirada. O selo do nível passa a dizer, embaixo da idade, *"e subindo 20 cm/h quando mediu — o rio deve estar mais alto agora"*. Só nessa combinação: com leitura fresca o número já é o estado atual, e com o rio descendo ou parado o número velho erra para o lado seguro — subindo, ele erra para baixo, que é o lado que machuca. A `tendencia()` saiu de dentro do gráfico (`LinhaDoTempo`) para `dados/serie.ts`, com teste próprio, porque deixou de ser rótulo de linha e virou critério de leitura: o limiar de 2 cm/h separa movimento de ruído de sensor. Verificado no navegador nos dois casos (subindo → avisa; descendo, mesma idade → não avisa).
- [ ] **Nível das cidades que faltam.** A Defesa Civil de SC não resolve: sem cota por estação, nenhuma leitura vira aviso, e o "nível" que ela publica não é a mesma grandeza entre estações. Blumenau, em particular, vem com `rio_nivel: null` de lá — depende do AlertaBlu, hoje barrado por cadeia de certificado incompleta no servidor deles. Detalhe em `docs/fontes-tempo-real.md`.
- [x] **Série de chuva acumulada**, como já se fazia com o nível. Ela vivia só no `ultimo.json`, sobrescrito a cada rodada: quinze minutos depois o dado tinha sumido — e isso com os 29 pluviômetros de agora, não os 15 de antes. Vai para `data/tempo-real/chuva-AAAA-MM.ndjson`, separado do nível porque são grandezas com campos diferentes, e guarda as janelas e a marca de coerência: leitura incoerente entra **marcada**, não descartada, senão vira "não choveu" para quem ler a série meses depois. Falta ainda o que a torna útil: **parear a série com os picos**, que só dá depois de meses de coleta.
- [ ] **Aguardar a Defesa Civil publicar a maré.** O endpoint `ajax/mares.php` respondia `{"tides":[],"astronimical_tides":[]}` em 30/08/2026 — o gráfico do próprio site fica em branco nesse estado. O coletor já está escrito para o formato certo e passa a encher sozinho quando a fonte voltar. Enquanto isso, a tela da foz aceita a tábua digitada.
- [ ] **Levantar picos de Itajaí (foz).** **25/09/2026, quinta rodada: os dois primeiros registros** — máximos de set/2011 nas estações telemétricas nº 1 (Açu, 3,20 m) e nº 3 (Mirim, curso antigo, 4,29 m) da tese de Valdeir D. da Silva (UEM, 2017), com `referencia: null` e confiança baixa por decisão do Jefferson: a tese não diz qual DC de hoje é cada estação, então a mancha não acende, o painel "quanto falta" recusa e o chat lista por estação sem eleger "a maior". Na mesma rodada, Rio dos Cedros 27/11/2022 (7,29 m, PLANCON 10.7). Falta: identidade estação 2011 ↔ DC de hoje e as outras cheias. Até 24/09 não havia registro nenhum — a tela da foz não estima altura nenhuma sem eles. **24/09/2026:** duas rodadas de pesquisa web não acharam pico por régua; a tabela de 09/09/2011 17h30 (Alcatéia GEMAT) é leitura, com piora prevista na maré seguinte — não entrou. Na mesma rodada entraram 14 picos (Trombudo Central, Botuverá, Timbó, Rio dos Cedros e a tabela histórica de Taió), todos `baixa` por régua não declarada. Ver `docs/PICOS-FALTANTES.md`. **Depois, no mesmo dia:** picos das séries da ANA extraídos por `scripts/picos_ana_vale.py`, e os 5 maiores de Ituporanga, Ibirama, Apiúna e Ilhota entraram no zero da ANA (confiança baixa, decisão do Jefferson). Em Taió, régua municipal e ANA 83050000 ficam a menos de 10 cm uma da outra de 2015 a 2023 — ver `docs/HIDROWEB-VALE-2026-09-24.md`.
- [x] **Nível ao vivo nas cidades com mais de uma régua.** Itajaí tem onze réguas com zeros diferentes, e o site se recusava a eleger uma como "o nível de Itajaí" — o que é certo, esse número não existe —, mas o efeito era a **cidade da foz aparecer sem número nenhum** enquanto o dado estava ali. Agora saem todas, lado a lado, cada uma com o nome e com a cota **dela**. O aviso de que não se comparam vem antes dos números, não em rodapé. O pareamento é pelo **título exato** que a fonte publica, nunca por prefixo de código: conferido contra o arquivo publicado, 14 de 14 casam. Isso importa porque a DC-10, no Limoeiro, usa 8/9/10 m enquanto as do estuário usam 1,0 a 3,0 m — o mesmo 6,75 m é "abaixo de tudo" numa e alarme em outra. A previsão a jusante e a busca "minha rua" continuam desistindo com várias réguas, que é a REGRA BLOQUEANTE item 4. O `extrair_picos.py` **já estava resolvido** e eu afirmei o contrário sem conferir: ele tenta primeiro a cota da PRÓPRIA estação, e as dez réguas de rio de Itajaí têm a sua desde o Plano de Contingência — todas são analisadas. A única recusa é a DC-00, pluviômetro puro sem régua, e recusar ali é o certo.
- [ ] **Registrar o horário do pico** (campo `hora`, `HH:MM`) nos eventos. Só 2 dos 116 têm. É o que troca o hidrograma de projeto da JICA por medição de cheia real, em `calibrar_transito.py`.
- [x] **Conferir o registro de 1911 de Rio do Sul — RESOLVIDO em 19/09/2026: é OUTUBRO, como em Blumenau.** A hipótese de erro de mês era a certa, e não foi adotada por ser plausível: foi adotada porque o Jefferson leu a tabela do Histórico de Cheias da Defesa Civil de Rio do Sul e ela diz **"1911 outubro, 12,20 m"**. O "maio" era erro da transcrição à mão de 30/08. Registro corrigido para `1911-10`, com nota; a pendência saiu de `_meta.pendencias`; o aviso do validador sumiu sozinho (agora os **8 de 8** anos compartilhados com Blumenau alinham o mês). O par 1911 (12,20 → 16,90) passa a existir para a correlação — e a correlação continua **não** publicando altura (ver "O que os dados sustentam").
- [ ] Levantar picos de Gaspar, Ilhota, Indaial, Apiúna e Ibirama — hoje sem nenhum registro.
- [ ] Confirmar a posição de Guabiruba no eixo do Itajaí-Mirim (entrou pelo relatório-fonte, ainda sem carta oficial).
- [ ] Solicitar acesso à API da ANA (hidro@ana.gov.br) e conferir as rotas em `ana_hidroweb.py`, que ainda não foram validadas contra a API real.
- [ ] Verificar os códigos ANA já cadastrados (`verificado: false` em Taió, Rio do Sul e Blumenau).
- [ ] Localizar estações do Itajaí-Mirim e das cidades do Açu ainda sem `codigo_ana`.
- [ ] **Levantar cota de atenção e de alerta de Brusque — a maior lacuna do Itajaí-Mirim.** A cota de 4,80 m cadastrada como atenção é o nível em que a **Av. Beira-Rio, marginal ao rio, já começa a alagar**: a própria fonte a chama de "cota de inundação da via". Ela está como atenção porque é o primeiro sinal e porque a alternativa era avisar só a 6,00 m, depois de a água estar na rua. Mas **não existe faixa de aviso antes do primeiro alagamento**: em Brusque o aviso começa quando a água já está numa via, e num rio de resposta rápida como o Mirim é onde mais falta margem. Outros pontos alagam entre 5,46 m e 5,80 m, sem cota exata publicada — e a importação de 31/08/2026 achou pior: um ponto da **Av. Beira Rio esquina com Maria Scarpa Formonti, no Limoeiro, alaga a 3,76 m**, com 5,20 m de lâmina em 2023. São **1,04 m abaixo** da cota de atenção da cidade, ou seja, naquele ponto a água chega mais de um metro antes de o aviso tocar. O ofício C1 em `docs/pendencias-navegador-e-oficios.md` pede exatamente isso. Enquanto não vier, o site **e agora o bot** dizem o que 4,80 m significa, em vez de mostrar só o número.
- [ ] Levantar cotas de atenção/alerta/inundação das demais cidades; hoje só Rio do Sul, Blumenau e Brusque têm — e Brusque só a de inundação.
- [ ] Descobrir por que **Blumenau não aparece na coleta**. A cidade tem as três cotas cadastradas, mas a estação não vem no `ultimo.json` (o analisador já prevê o caso: "Blumenau às vezes vem vazio"). Enquanto não vier, a cidade com a série histórica mais longa do projeto fica sem aviso e sem nível ao vivo.

## Concluído

- [x] **Modo aplicativo — instalar no celular (D5, 03/10/2026).** Manifesto, ícones e service worker próprio (sem biblioteca). Rede primeiro: com internet nada muda; sem internet o site abre com a última cópia e o último nível guardados, com a hora da medição e o aviso "Sem conexão" (o 199 continua na faixa). Atrás do Cloudflare Access: manifesto com `crossorigin="use-credentials"` e nada de desvio/login guardado. "Há uma versão nova do site · Atualizar agora" quando o service worker muda. Interruptor em `web/public/pwa.json`. Convite "Ter o site como aplicativo" no Início (botão no Android, instrução no iPhone). Testes: `swRegras.test.ts` e `testes-navegador/pwa.mjs` (na CI), que simula sem rede, sessão vencida e o interruptor. Falta conferir a instalação num celular real atrás do Access (roteiro em `docs/PUBLICACAO-E-ACESSO.md`).
- [x] **Front-end, versão 2 (03/10/2026, decisões D1–D7 do Jefferson).** Fora do Monitor: faixa do 199 presa no topo ("não substitui a Defesa Civil") e aviso completo numa folha na primeira visita e no fim de toda página (D1); navegação embaixo no celular (Minha cidade · Rios · Monitor · Itajaí), em cima no desktop. Início = **Minha cidade** (escolhida e guardada no aparelho), com o cartão "Agora": faixa com o nome da Defesa Civil (D6), número grande, seta de tendência só quando a série descreve a leitura (D7), frase "está X acima / faltam Y", régua desenhada com as cotas da cidade, Mandar no WhatsApp sem link (D4). Página da cidade em abas (Agora · Minha rua · Histórico · Fontes; a marca antiga mais próxima só no Histórico, D3). Rio em lista compacta agrupada (cabeceiras · tronco · afluentes). Tema escuro automático, letra maior ("A A"), animações discretas em CSS que param com movimento reduzido. O Monitor ficou com a casca antiga (D2, opção ③), travado por `trava-monitor.mjs` e pela guarda de arquivos na CI. Saíram `DiagramaRio` e `NivelAoVivo`, substituídos por `ListaRio` e `CartaoAgora`. O PWA (D5) veio logo depois, no item acima.
- [x] **Front-end, PR 1 da proposta unificada: correções sem risco (03/10/2026).** O número ao vivo tem a cor da faixa da cidade (antes ficava vermelho a partir de qualquer cota: Blumenau a 3,72 m, em monitoramento, aparecia em vermelho). As cotas da página da cidade usam `rotuloCota` ("Atenção", "Alerta Máximo", em vez de "ATENCAO"/"EMERGENCIA"). No diagrama do rio, os links das fontes saíram de dentro do botão do cartão (HTML inválido; o leitor de tela não chegava a eles) e, com a observação da régua, ficam em "Fontes e detalhes técnicos", recolhido; na página da cidade, "Detalhes técnicos desta régua", recolhido. Contraste da migalha corrigido. `/acu` no celular: de ~25 mil para ~17,7 mil px. Monitor não foi tocado; nenhum dado mudou.
- [x] **Prompt para outras IAs, versão 3.8 (03/10/2026).** `docs/PICOS-FALTANTES.md` §6: o item 11 deixa de pedir a troca de régua de Blumenau (respondida pela FURB) e passa a pedir uma terceira fonte publicada para os picos de 1929–1983, onde a Tabela 4 e a planilha da FURB discordam em 0,20–0,30 m; o item 4 registra que o boletim de setembro ainda não saiu em 03/10/2026; o 15, o 403 da Marinha; a lista "já tenho" ganha a planilha e o boletim; a regra de Blumenau cita as três referências.
- [x] **Décima rodada de pesquisa, incremental (03/10/2026).** Sem picos novos. O Boletim Hidrometeorológico da SEMAE/SDC-SC de setembro/2026 não está publicado (a página lista até 07/2026, sem 04 e 05/2026); a tábua de marés de 2027 da Marinha não pôde ser conferida (HTTP 403, Cloudflare). Originais em `data/brutos/pesquisa-picos-2026-09-24/rodada10/`; ver `docs/PICOS-FALTANTES.md` §17.
- [x] **Cheias da planilha do Cordero cadastradas (03/10/2026, decisão do Jefferson).** Quatro de jul–ago/1983 (sem referência: trecho em disputa com a Tabela 4, fora da comparação) e 08/10/2023 (9,49 m, régua de hoje). A de 26/05/2010 entrou como divergência da cheia de 26/04/2010, que é quase certamente a mesma (2 cm de diferença, mês e dígitos trocados). Blumenau: 124 → 129 registros; o painel "quanto falta" compara com 58 e deixa 71 de fora.
- [x] **Blumenau convertida para a régua de hoje — só os 57 de certeza alta (03/10/2026, decisão do Jefferson).** `scripts/converter_blumenau.py --aplicar` (20 testes) somou 0,20 m ao IBGE e 0,40 m à régua antiga, conforme a FURB, guardando em cada registro o valor publicado, a referência e a justificativa. 1880 vira 17,30 m; 1983, 15,54 m; 2008, 11,92 m; set/2011, 13,00 m. Os 67 restantes (60 em disputa entre a Tabela 4 e a planilha do Cordero, 4 inferidos, 3 pendentes) ficam como estavam e fora da comparação. O painel "quanto falta" e o bot passam a comparar Blumenau só com os 57, dizendo quantos ficaram de fora; o validador refaz a conta de cada convertido (`valida_conversoes`). Sem mais perguntas ao Prof. Cordero. Ver `docs/CONVERSAO-BLUMENAU.md`.
- [x] **Proposta de conversão de Blumenau para a régua de hoje (02/10/2026, SIMULAÇÃO).** `scripts/converter_blumenau.py` (13 testes) classifica os 124 registros pela referência em que foram publicados (IBGE +0,20 m; régua antiga +0,40 m; régua nova +0) e gera `docs/CONVERSAO-BLUMENAU.md`, sem gravar nada no JSON. 57 registros saem com certeza alta; 60 de 1929–1983 ficam **em disputa** porque a Tabela 4 publicada e a planilha do Cordero discordam em ~0,20–0,30 m; 4 inferidos e 3 pendentes (janela da troca de régua em 2013 e uma leitura de 2026 sem régua). Aplicar depende de decisão do Jefferson.
- [x] **FURB confirma: a régua de hoje em Blumenau está em GPS (02/10/2026, 19:33).** O Prof. Cordero respondeu que "a régua atual já está na referência gps": a cheia de set/2011 levou as réguas com o talude, e a nova foi instalada no pilar da ponte, já em GPS (= IBGE + 0,20 m = régua antiga + 0,40 m). A data exata ele não lembra (a planilha marca 2013). É a resposta da FURB que a regra bloqueante prevê; remover a regra e converter continua sendo decisão do Jefferson. Segundo agradecimento enviado, com a correção do link (sem link). Ver `docs/fontes-academicas.md` e `docs/oficios-prontos.md`, C25.
- [x] **Aviso do gráfico de Blumenau corrigido (02/10/2026, pedido do Jefferson).** Dizia que a série longa (IBGE) estava "20 cm acima da régua", o que só vale para a régua antiga. Com a planilha do Prof. Cordero, o aviso passa a dizer que o IBGE fica **20 cm abaixo da régua de hoje** (a nova lê 40 cm acima da antiga), com o exemplo de 1983: 15,34 m IBGE ≈ 15,54 m na régua atual. A tabela do gráfico mostra o rótulo como "IBGE (régua antiga + 0,20 m = régua de hoje − 0,20 m)" (`textoDaReferencia`, com teste). Nenhum dado foi convertido.
- [x] **Nota de set/2011 em Blumenau corrigida (02/10/2026, pedido do Jefferson).** Dizia que os 13,00 m do CEOPS estavam no IBGE. Pela fonte (Cordero), são 12,60 m na régua antiga, 12,80 m no IBGE e 13,00 m em GPS (a régua nova, de hoje). O valor adotado (12,80 m) e o campo `referencia` não mudaram.
- [x] **A planilha do Prof. Cordero chegou (02/10/2026).** `Picos-Blumenau-1888-2024-IBGE-GPS.xls` (83 cheias, 1852–2024, colunas IBGE e GPS/régua nova) guardado em `data/brutos/furb-cordero-2026-10-02/` com transcrição e sha256. Fecha o sentido da troca: a **régua nova lê 0,40 m mais alto** que a antiga e já é a referência GPS = IBGE + 0,20 m (marcada em 2013 na planilha). A lista do AlertaBlu está na régua antiga em 2008–2011 e na nova de 2014 em diante, e as leituras de hoje ficam 0,20 m **acima** do IBGE (1983: 15,34 m IBGE = 15,54 m na régua de hoje). A planilha **diverge da Tabela 4 publicada** em 1911–1928 (datas trocadas de linha) e em 1931–1983 (valores quase sempre 0,25 m abaixo). Vale a Tabela 4, e a dúvida iria ao Cordero (Cancelado em 03/10/2026, decisão do Jefferson: **sem mais perguntas ao Prof. Cordero**.) Nada foi convertido; a regra bloqueante fica até decisão do Jefferson. Ver `docs/fontes-academicas.md`.
- [x] **A chuva voltou ao mapa do Monitor, só o acumulado de 24 h (02/10/2026, pedido do Jefferson).** O pino de cada cidade mostra uma linha, `24 h: X mm`, em qualquer zoom, inclusive na vista da bacia inteira, onde antes a chuva sumia. Sem 1 h, sem 12 h e sem idade no mapa; as três janelas, a estação e a idade da medição continuam no painel da cidade. Como o pino não mostra a idade, leitura de mais de 3 h (ou do futuro) sai como `24 h: — mm`, nunca com o número antigo. Zero medido continua `0 mm`, diferente de `—`. Onde a bacia está apertada, o planejador de rótulos ainda pode abrir mão da chuva de uma cidade para não cobrir o rio.
- [x] **Prompt para outras IAs, versão 3.7, e nona rodada (02/10/2026).** A pesquisa externa revisou o prompt (sobre o arquivo v3.6 anterior à oitava rodada) e não obteve originais. As melhorias dela — numeração do FORMATO, registro datado do que ainda não foi publicado, espelho/cache identificado, SHA-256 e status HTTP por arquivo, ZIPs independentes, privacidade — entraram por cima da nossa v3.6 atualizada, sem perder os ajustes da oitava rodada. Barragem Oeste: pistas de 99,3 / 99,96 / 100 hm³ sem original, guardadas no prompt. `docs/PICOS-FALTANTES.md` §16.
- [x] **Oitava rodada de picos conferida nos originais (02/10/2026).** Pacote `cheias_itajai_fontes_2026-10-01` (21 arquivos) em `data/brutos/pesquisa-picos-2026-09-24/rodada8/` com manifesto; quatro duplicatas de rodadas anteriores ficaram só com o hash e quatro PDFs grandes como extrato. Nenhum pico novo. Rio dos Cedros 2014 (8,96 m) ganhou a régua pelo relatório do CEOPS/FURB de 2016 ("régua limnimétrica" da estação telemétrica, 72,408 m, recorrência ~50 anos), e a pendência do dia da crista foi **corrigida de 09/06 para 10/06** — o registro de 15 em 15 min passa por duas meias-noites, não uma. Documentados: faixas da Sala de Situação ANA/Epagri por estação da ANA, em cm (apoio à leitura do 1519 de 1983 como 15,19 m); Tabelas A2.3/A2.4 do Plano de Bacia; o sistema novo de Rio do Sul (jul/2026). Ver `docs/PICOS-FALTANTES.md` §15.
- [x] **Prompt para outras IAs, versão 3.6 (02/10/2026).** `docs/PICOS-FALTANTES.md` §6 atualizado com a sétima rodada, as decisões de 02/10 e a resposta da FURB: saem a Tabela 7.5.1 do JICA (lida) e a referência da Tabela 4 de Blumenau (a FURB respondeu "IBGE"); Ascurra e Guabiruba passam a pedir só as cheias anteriores à série da Defesa Civil de SC (abr/2023 e nov/2022); entram o sentido e a data da troca de régua de 2011 em Blumenau, a régua dos eventos pendentes de Gaspar e Indaial, a curva cota × volume da Barragem Oeste pós-alteamento e as páginas que só apareceram em resumo de busca (Rio dos Cedros 2023, cota de Vidal Ramos). A lista "já tenho" e a de horas de crista conhecidas foram atualizadas.
- [x] **Decisões da sétima rodada aplicadas (02/10/2026).** Blumenau out/2023 passa a 10,76 m em 12/10 (lista oficial do AlertaBlu), com o 10,61 m do g1 e o 10,75 m do Mesorregional em divergências. Brusque 1984 passa a 10,30 m (Defesa Civil via O Município, confiança média), com o 10,5 m antigo em divergências. **Ascurra ganha o primeiro pico**: 01/09/2026, 10,13 m às 05:10 (hora de Brasília), DCSC-00003 — Ponte do Beber, `referencia: régua`, confirmado pela ND. Gaspar 09/10/2023 e 09/09/2011 e Indaial 04/10/2023 vão para `data/eventos-pendentes-regua.json`: guardados com fonte, motivo e condição para migrar, e **fora** de recordes, comparação, gráficos e propagação, porque nem o site nem o bot leem o arquivo (teste trava). `validar_dados.py` confere a estrutura e acusa o mesmo evento nos dois arquivos. Cadastro 384 → 385.
- [x] **Sétima rodada de picos conferida nos originais (02/10/2026).** Pacote "rodada 3" do Jefferson (77 originais + relatório) em `data/brutos/pesquisa-picos-2026-09-24/rodada7/` com manifesto; quatro PDFs grandes ficaram só com o hash e as páginas citadas como extrato. Entraram 8 registros: sete enchentes de Blumenau que a lista oficial do AlertaBlu tem e o repositório não tinha (2009, 2014, 2017 e quatro de out–nov/2023; `referencia: null`, a lista não declara régua) e Botuverá 22/07/2026 (4,80 m às 13h, baixa). Horas de crista em sete registros (Blumenau 2008, 2013, 2015, 2023; Rio do Sul out e nov/2023; Brusque nov/2023) e divergências do CEOPS (Esboços, Tabela 3) e da imprensa em Blumenau, Rio do Sul, Taió, Brusque e Indaial — nenhum valor adotado mudou. **Tabela 7.5.1 da JICA lida na p. A-80: bate.** **A lista do AlertaBlu chegou e não autoriza converter**: `conferir_blumenau_alertablu.py` lê o HTML, e duas falhas que davam "subtrair 0,20 m" na série inteira foram corrigidas com teste (pareava cheias diferentes do mesmo mês; estendia a 2008–2024 uma medida que só vai até 2001). Cadastro 376 → 384; validador 0 erros e 47 avisos (sumiu o de Rio do Sul set/2009, que ganhou par); 101 scripts de teste e 626 testes do site verdes. Ver `docs/PICOS-FALTANTES.md` §14.
- [x] **Prompt para outras IAs, versão 3.5 (30/09/2026).** `docs/PICOS-FALTANTES.md` §6 passa a pedir, além dos picos, o que destrava a previsão e o tempo de chegada: de que régua é o histórico de Rio do Sul e as listas de Blumenau (régua ou zero do IBGE, mais as cotas da ANA 83800002 em 09/07/1983 e 07/08/1984), a hora das cristas nas grandes cheias, as cotas que faltam (Ibirama, Apiúna, Botuverá, Guabiruba, Vidal Ramos, Lontras), a tábua de marés de 2027, a página A-80 do JICA 2011 (Tabela 7.5.1) e a definição da capacidade das barragens Oeste e Sul. As prioridades 3 e 4 foram atualizadas com a sexta rodada.
- [x] **Captura bruta das fontes de todas as cidades (28/09/2026).** `scripts/capturar_fontes.py` (24 testes) captura, pelo GitHub Actions, o portal de Itajaí, Taió, Rio do Sul (Asthon e barragens), Gaspar, Ituporanga, AlertaBlu e o documento de Indaial, com robots.txt antes de cada host, User-Agent do projeto e TLS verificado; `--remontar` traz os corpos de volta pelo log só se o sha256 conferir. Primeira captura em `data/brutos/captura-fontes-2026-09-28/`: doze de treze responderam 200, todos os coletores leram o formato de hoje, e o robots.txt do Google recusou Indaial. Achados em `docs/CAPTURA-FONTES-2026-09-28.md`.
- [x] **Portal de Itajaí conferido de novo, agora por captura reproduzível (27/09/2026).** O ambiente das sessões de código recebe 403 do proxy para o host, e até hoje o corpo só chegava salvo à mão. O fluxo `.github/workflows/capturar-portal-itajai.yml` baixa as quatro páginas com o User-Agent do projeto, só com leitura no repositório, sobe os HTML como artefato e imprime no log o resumo por estação e o corpo em gzip+base64 com sha256. Roda no push que altera o próprio arquivo, e manualmente depois de estar no main. Resultado: onze réguas iguais às de 19/09 (a 0 m, mesmas cotas, leituras atuais), o coletor lê sem ajuste; campo novo `historico_monitoramento`; moldura "Situação atual em Itajaí" fora do HTML servido; Brusque, Blumenau e Rio do Sul seguem sem coordenada. Corpos em `data/brutos/itajai-portal-rios-municipio-*-2026-09-27.html` com manifesto; 7 testes novos em `teste_coleta_itajai_portal.py`.
- [x] **Sexta rodada de picos conferida nos originais (27/09/2026).** Pacote v3.4 do Jefferson (33 originais + relatório) em `data/brutos/pesquisa-picos-2026-09-24/rodada6/` com manifesto. Entraram 8 registros, todos régua não declarada: Trombudo Central 2011 (5,58 m às 06h — "5,58 cm" no original), 2013 (3,10) e 2022 (3,00); Lontras 29/11/2023 (6,41 m às 01h); Vidal Ramos 22/09/2013 (4,32); Rio dos Cedros 1911, 1983 e 1984 (tabela em imagem da Defesa Civil). Divergências da Autoridade Portuária de Itajaí (set/2013) em Rio do Sul, Indaial, Apiúna; Brusque 2013 ganhou o dia 22/09 e fonte; Taió 2013–2017 ganhou os valores do Orli e uma pendência (a tabela do Estudo parece ter deslocado um ano: o 9,38 "de 2013" é o 9,38 de 2014 do Orli e da ANA); Timbó 2014 ganhou o 9,12 da AMVE. **Cruzamentos que barraram:** os dois "picos de Vidal Ramos" de 2023 são a Salseiro (o 3,47 às 05h15 é idêntico à série de 15 min da DC de Brusque); Ituporanga 2013 (5,82) não é a ANA; e a nota do porto mostra Brusque 7,61 m municipal contra 5,72 m na ANA em 2013 — as duas réguas não coincidiam em 2013. Gaspar 2013 (8,03) fica para decisão, porque um registro sem `referencia` pararia a comparação da cidade no site. Cadastro 368 → 376; 626 testes do site e validador verdes. Ver `docs/PICOS-FALTANTES.md` §13.
- [x] **Velocidade de subida da cheia de 11–12/09/2026, em cm/h (23/09/2026).** `scripts/subida_cheia.py` (13 testes) lê o ndjson da cheia e dá, por régua, base, crista, subida total e a maior subida em 1 h e 3 h por interpolação, mais os saltos suspeitos listados. Resultado em `docs/eventos/2026-09-11-12-CHEIA-DA-BACIA.md`: a hora mais rápida foi o começo da tarde de 11/09 em quase toda a bacia (chuva simultânea, não onda); **Blumenau 62 cm/h às 18h**, Brusque 62, Vidal Ramos 56, Taió 50, Rio do Sul 35 (a mais lenta e a primeira a cristar); **DC-10 Limoeiro 95 cm/h** e 5,10 m de subida; nas réguas de estuário a subida mistura maré e fica etiquetada. A branch `vps/cheia-2026-09-11-12` repete um arquivo que já está no `main` e partiria de um `main` antigo: sem PR, pode ser apagada.
- [x] **Chat local do histórico, sem IA e sem API, nas páginas dos rios (22/09/2026).** Pacote e especificação do Jefferson (`docs/CHAT-LOCAL.md`): uma caixa em `/acu` e `/mirim` que responde só com os JSONs de `data/` — escolhe a intenção por palavras-chave, busca o registro e preenche um modelo de frase, sempre com a fonte; pergunta sobre agora/hoje/previsão recebe o texto fixo do 199 antes de qualquer outra coisa; o que não entende vira "não entendi" com exemplos clicáveis. `web/src/chat-local/` (motor reescrito para o TS estrito, carregador, componente com CSS Modules, 15 testes com os dados reais). **Nenhum JSON novo em `data/`**: três dos cinco do pacote já estavam em `data/brutos/` byte a byte, o quarto (cotas diárias da ANA do Mirim, 1,2 MB) entrou ao lado dos zips de que deriva depois de reproduzido sem diferença; enchentes, trânsito e estações são reaproveitados do carregamento do site. Os JSONs do chat só descem quando a caixa se aproxima da tela. Decisão de mai/2018 de Rio do Sul aplicada (confiança baixa, nota do mês duvidoso). Cinco testes de navegador novos (20–24). 622 testes do site verdes.
- [x] **As cinco cheias de Brusque da régua da ANA entraram em `enchentes.json` (22/09/2026, decisão do Jefferson).** 01/11/1961 ≥ 7,89 m · 26/12/1978 ≥ 8,00 · 12/07/1983 ≥ 7,54 · 01/10/2001 ≥ 7,45 · 22/10/2015 ≥ 7,72, todas leituras de 07h/17h da 83900000 (HidroWeb, bruto em `data/brutos/hidroweb-mirim-2026-09-22/`), com `pendencia` dizendo que a crista não foi medida e a nota com a média consistida do dia e o zero (da ANA, que coincide com o municipal em 2019–2021 e não se sabe desde quando). Sem a chave `referencia`, como os outros 23 de Brusque: `cenarioAnterior` trata chave ausente e `null` como escalas distintas, e a cidade pararia de comparar — o teste do site pegou isso na primeira rodada. Cadastro 271 → 276, Brusque 23 → 28. Testes de contagem atualizados; validador 0 erros / 37 avisos; site 607 testes e build verdes.
- [x] **HidroWeb no Mirim: quatro réguas e seis pluviômetros da ANA (1929–2026) chegaram, foram conferidos e ficaram em `data/brutos/hidroweb-mirim-2026-09-22/` (22/09/2026).** O Jefferson exportou do HidroWeb e entregou os derivados; `scripts/hidroweb_csv.py` lê o formato largo (uma linha por mês, uma coluna por dia) e reproduz os três — **cotas 165 947/0, chuva 69 087/0, picos 32 de 34** (os 2 são sub-picos a menos de 5 dias de um maior). Achados em `docs/HIDROWEB-MIRIM-2026-09-22.md`: **os "recordes" de Brusque (14,44 m em 1944, 13,47 em 1958, 12,04 em 1978) são erros de digitação** que a consistência da ANA corrige na média e deixa na leitura; duas leituras duvidosas de Salseiro (2020, 2023) foram arbitradas pela série de 15 min da DC de Brusque (1,49 m); **a 83900000 é a régua municipal de Brusque ao centímetro em 2019–2021** (590 × 5,90; 568 × 5,68), mas 07h/17h perde a crista nas cheias grandes (2011: 890 × 10,03; 1984 e 2008 em branco); **antecedência Botuverá-M → Brusque ≤ 14 h em 32 de 34 eventos, Salseiro → Brusque ≤ 14 h em 27 de 34**; nov/2008 no Mirim: Botuverá 334 mm e Brusque 287 mm em 4 dias contra 54 em Vidal Ramos, o que dá sentido aos 160 mm do JICA. 19 testes. Nada entrou em dado.
- [x] **A chuva horária do INMET (2006–08/2026, quatro estações) chegou, foi conferida e ficou em `data/brutos/` (22/09/2026).** O Jefferson baixou do portal dadoshistoricos e entregou horária, diária e um JSON de acumulados por evento do Atlas. `scripts/inmet_chuva.py` reproduz os dois derivados a partir da horária — **diária 26 787/0, JSON 1 054/0 em mm e cobertura** — e mostra que a coluna `suspeito` é exatamente "zeros em sequência de ≥ 20 dias" (pluviômetro parado). Achados em `docs/INMET-CHUVA-2026-09-22.md`: Indaial calou em **jun/2025** (a "Pane" da LAI); Rio do Campo é a menos confiável (8 776 h de zero travado); **nov/2008 em Indaial: 246,6 mm em 21–24/11, 145,2 no dia 23, 567,4 no mês**, com Ituporanga em 46 mm — a pendência do JICA ganha âncora; os 17 `chuva_mm` de Rio do Sul desde 2008 ficam na ordem de grandeza do INMET (só mai/2018 destoa); os 7 protocolos do JSON fora da base canônica são todos de Ibirama, que a base de 20 municípios não inclui. 23 testes. Nada entrou em `enchentes.json`.
- [x] **A LAI ao INMET (C8, `21210.009435/2026-61`) foi respondida em 22/09/2026, no último dia do prazo.** Texto integral e leitura em `docs/LAI-INMET-2026-09-22.md`. **Quatro** EMAs na bacia — A817 Indaial (**pane**, desde 07/2006), A861 Rio do Campo e A863 Ituporanga (03/2008), A868 Itajaí (06/2010) —, com coordenadas que batem com o catálogo lido em 02/09 e altitudes novas; a caixa de 02/09 incluía A870 e A806, que o INMET não conta na bacia. **API só com ACT** entre instituições (o 204 vazio de 02/09 era política); até 60 req/min por token, termos "mediante ACT". **Dados brutos, sem flag**: suspeito é isolado antes de publicar, falha vem como `9999`/`Null`/branco. Sem ACT ficam a Tabela de Dados do portal (tela, 180 dias) e o **BDMEP**. Nada entrou em dado; recurso não cabe (acesso concedido); INMET segue fora do tempo real, agora por decisão informada. `docs/coletores-cemaden-inmet.md` atualizado. Domínios do INMET não respondem deste ambiente.
- [x] **O relatório de novembro de 2008 veio do `prevencao-itajai` antes de o repositório ser arquivado (22/09/2026).** Decisão do Jefferson. `docs/ANALISE-2008-ITAJAI.md` traz o texto original sem alteração (commit `4572e6e`, 30/08/2026) e, antes dele, a leitura contra o que este repositório já conferiu: Blumenau 11,52 m bate; **Indaial "~6,0 m" diverge do 5,04 m do cadastro** (que já estava em dúvida); **Timbó "~8,0 m" não tem registro de 2008 aqui**; os "15+ m" de 1983/84 são IBGE; a chuva do JICA no texto (236 mm) não bate com a auditoria do JICA daqui (121–144 mm de média de bacia, 575 em Blumenau) — pendência de leitura, não erro. **Vítimas:** o texto (imprensa/JICA) contra o Atlas de Desastres, município a município — Blumenau 24 = 24; Gaspar 19 × 16; Ilhota 23 × 26; Itajaí 2 × 5; Rodeio 4 × 0. Total do Atlas nas vinte cidades: 78 mortes, 31 388 desabrigados, 52 366 desalojados em 15 decretos. Nada foi "corrigido": quem usar um número escolhe a fonte e cita. **Nada entrou em `enchentes.json`, `estacoes.json` ou `transito.json`.** Alerta de encosta, mapa de risco por rua e rotas de fuga ficam registrados como o que 2008 ensinou e este site não cobre. Os JSONs do `prevencao-itajai` ficam lá: eram rascunhos de 30/08 já superados aqui.
- [x] **Os corpos de Blumenau (3) e Rio do Sul (4) no portal de Itajaí chegaram — e o padrão fechou: três municípios, três estações, ZERO coordenadas (21/09/2026, tarde).** `data/brutos/itajai-portal-rios-municipio-{3-blumenau,4-rio-do-sul}-2026-09-21.html`, salvos pelo Jefferson. **Blumenau:** uma estação `PADKND` ("Estação AlertaBlu PADKND"), fonte "AlertaBlu PADKND — Nível do rio", sem coordenada, cotas 4 / 6 / 8 — **iguais às do cadastro**, que vêm do próprio AlertaBlu (referência cruzada, anotada em `cotas_divergencias`); a série republicada tinha um buraco de 03:05Z a 06:00Z. **Rio do Sul:** uma estação `DCSC-00013`, fonte "Rio do Sul", sem coordenada, cotas **5 / 6 / 7 — uma QUARTA escala** para a cidade, além das três de `cotas_pendencia`; registrada em `cotas_divergencia` de Rio do Sul, **não adotada** (a adotada segue 4,50/5,50/6,50 da API Asthon, a mais baixa e a que se pode reler). E o campo `tendencia` do portal dizia "estavel" com a própria série caindo 69 cm em 12 h: o coletor nunca o lê, e agora há teste dizendo por quê. Nenhum dos três municípios pode ser ligado por `coleta_itajai_portal.py` (identidade por coordenada); todos recusados por `parse()`. Testes contra as três capturas.
- [x] **O lote de decisões de 21/09/2026, executado (21/09/2026, tarde).** (1) **Frescor de Blumenau no site**: `compararCheias.ts` passou de `frescor` (180 min para todas) a `frescorDaCidade` (Blumenau velha aos 120), alinhado ao bot; teste novo. (2) **Gaspar 1911**: conferir na fonte; NÃO corrigir nem reforçar a data enquanto a linha da tabela não for capturada. O registro ganhou `pendencia` (campo novo, documentado em `_meta.campos`) e o `pareamento` passou de "confere" para "sem par", porque o "confere" vinha do rio-do-sul 1911-05 errado — a data e os 12,42 m não foram tocados. (3) **Blumenau set/2011**: 12,80 m segue adotado (coerente com os 13,00 m do CEOPS/IBGE pelos 0,20 m documentados); os 12,60 m ficam em `divergencias`, agora atribuídos à tabela oficial da Defesa Civil de Blumenau, não à imprensa. (4) **Gaspar set/2011**: não associar ao pico de 31/08; manter 6,75 m e tratar setembro como possível segundo evento, pendente da tabela oficial de 71 registros — `pendencia` no registro. (5) **`PainelPrevisao`** apagado: continuava desligado e sem consumidor. (6) **Busca "minha rua"**: cada resultado mostra "fonte N · confiança X" e a identificação completa vai numerada num `<details>` abaixo da lista, uma vez por fonte. (7) **José Boiteux**: entra só como afluente lateral do Hercílio, nunca no tronco, e só depois de fonte que confirme a ligação topológica — segue pendente por isso. (8) **Esvaziamento declarado**: a cor de alerta NÃO é suprimida; o bloco da barragem ganha o estado **"esvaziando"** (comportas abertas com o rio a jusante parado ou baixando) e **"vertendo com o rio subindo"** no caso oposto — `logica/esvaziamento.ts`, com teste que trava a direção perigosa. (9) **Ofícios C13, C11 e C24 aprovados**; C13 ganhou a quarta pergunta, sobre a coordenada ausente da DCSC-00019; o envio externo exige confirmação do Jefferson no momento de enviar; continua proibido ofício ao município de Itajaí. (10) Capturas aprovadas: `municipio_id=3` e `=4` do portal de Itajaí; prioridade máxima segue sendo a referência de Blumenau via FURB ou HidroWeb.
- [x] **Rio do Sul: 52 picos entraram em `enchentes.json` por decisão do Jefferson; 12 ficam preservados e pendentes (21/09/2026, meio-dia).** Decisão, na íntegra: opção (a), os 57 candidatos, sem corte em 1992 nem em 8 m ("cortes seriam artificiais; ausência de chuva antiga não invalida o pico"); os 7 segundos picos NÃO entram (quase todos só têm mês, e a unicidade é por rio, cidade e data), e ficam na conversão bruta, nunca como `divergencias`, porque são cristas diferentes; nas 5 colisões de mês dentro dos 57 entra o maior. **Resultado: Rio do Sul de 13 para 65**, 219 → 271 registros no total. `riodosul_historico.plano_de_inclusao()` aplica a decisão e grava o plano no JSON convertido; `importar_riodosul_historico.py` lê o plano e grava — ensaio sem `--escrever`, idempotente, conflito aborta, nunca apaga. Campos novos `chuva_mm` e `dias_de_chuva` só onde a fonte deu. **Guardas:** 24 avisos novos do validador ("não tem evento de indaial/blumenau no mesmo mês"), todos nomeados em `DESALINHADOS_CONHECIDOS` com o motivo — limiar de magnitude das fontes de jusante, não erro de data; 13 → 37 avisos, 0 erros. Contagem de referências atualizada (131 sem referência, 65 de Rio do Sul). Atlas refeito com 271 picos: Rio do Sul com 1 confirmado (18/05/2024), lacunas de 33 para 16, jul/2014 ainda lacuna. 9 testes novos. Detalhes em `docs/RIO-DO-SUL-HISTORICO-2026-09-21.md`.
- [x] **A tabela INTEIRA de Rio do Sul chegou: 77 registros, 13 já cadastrados, 57 candidatos — e nenhum entrou (21/09/2026, manhã).** O Jefferson salvou a página "Histórico de Cheias" no navegador (`data/brutos/riodosul-historico-cheias-2026-09-21.html`, como veio). `scripts/riodosul_historico.py` lê a tabela pelo `html.parser`, converte cada linha com a precisão que a fonte dá ("12 de julho" → `2024-07-12`, "Julho" → `2024-07`), `-` vira null e não zero, valida (duplicata exata, nível ausente, data ilegível, empate no mesmo ano, faixa plausível) e reconcilia com `enchentes.json` **sem escrever nele** (teste trava). **Resultado:** 77 linhas válidas, zero avisos; **os 13 cadastrados têm todos a sua linha com o mesmo nível**, nenhum sem par; **57 candidatas a inclusão** (as maiores: mai/1931 10,18; jun/1927 e fev/1966 10,00; nov/1961 9,75; **jun/2014 9,42**; **mai/2022 9,34**; **out/2001 9,10**; 18/05/2024 8,97) e **7 segundos picos** em meses já cadastrados (nov/2023 tem quatro cristas). Três lacunas grandes do Atlas em Rio do Sul (mai/2022, out/2001, jun/2014) têm pico na tabela; jul/2014 (6 498 desalojados) **não tem linha** — fica anotado. Só 4 das 77 linhas têm dia; a chuva só existe de 1992 em diante. 22 testes, incluindo a captura real. **Inclusão só com o "sim" do Jefferson**, e por script. Relatório completo em `docs/RIO-DO-SUL-HISTORICO-2026-09-21.md`; JSON convertido ao lado do HTML.
- [x] **O CORPO de `?municipio_id=2` do portal de Itajaí chegou: Brusque, uma estação, SEM coordenada (21/09/2026, manhã).** `data/brutos/itajai-portal-rios-municipio-2-brusque-2026-09-21.html`, salvo pelo Jefferson. O `data-page` diz `municipioId 2`, uma estação `DCSC-00019` ("Estação MKS DCSC-00019"), `fonte "Brusque"`, **latitude e longitude null**, 1,97 m em 2026-09-21T11:00Z, tendência descendo, `atualizacao_esperada_segundos 600`, e a terceira escala **lida no corpo**: atencao_m 3,5 · alerta_m 5 · emergencia_m 6 (registrada em `cotas_divergencia` de Brusque, agora "conferido por mim"). **Brusque continua desligada por um motivo medido, não por falta de captura:** a identidade em `coleta_itajai_portal.py` é provada por coordenada, e o portal não a publica. A **armadilha da moldura está confirmada no corpo**: a página de Brusque traz "Situação atual em Itajaí — Normalidade — 18/09/2026, 17:35" enquanto o cartão diz 21/09 08:00. Por isso o coletor ganhou `municipio_da_carga()` e `conferir_municipio()` — município pedido, `props.municipioId`, `municipio_id` de cada estação e `fonte` têm que concordar — e `parse()` **recusa a página inteira** quando o `municipioId` não é o de Itajaí. Cidade nunca se infere pelo domínio. 8 testes novos contra a captura. Blumenau (3) e Rio do Sul (4) seguem sem corpo capturado.
- [x] **A rodada canônica do Atlas aconteceu, e a base inteira cruzou com os 219 picos (21/09/2026, manhã).** O Jefferson baixou o CSV no navegador e rodou `atlas_desastres.py --arquivo` na VPS, com 13214: `data/desastres/` ganhou `fonte.json` (v1.1, 1991–2025, publicação 06/08/2026, sha256, importado em 21/09 10:53Z), **507 ocorrências** nas vinte cidades (215 enxurradas, 193 chuvas intensas, 81 inundações, 18 alagamentos) e 166 episódios. **Cruzamento:** Rio do Sul 18/11/2023 (13,04 m) virou **provável, −2 dias** (chuvas intensas reconhecida em 16/11, 18 969 desalojados), como previsto; Brusque saiu de 19 "sem correspondência" para 1 (8 confirmados, 5 prováveis); Taió out/2023 provável, Timbó set/2011 confirmado. **Achados:** Rio do Sul 13/10/2023 (11,86 m) **continua sem registro no Atlas** — a base inteira não tem Rio do Sul em out/2023, e o pico fica; Blumenau 17/11/2023 (9,14 m) idem; out/2023 é um episódio de **nove dias entre decreto e crista** em Blumenau, Gaspar e Brusque (divergentes 04/10 × 13/10), o exemplo mais limpo de que `data_evento` não é pico. **378 lacunas**, e as três maiores do vale são de **Itajaí** (set/2011 com 45 630 desalojados, fev/2008 com 25 511, nov/2008 com 18 208 desabrigados), que tem 30 ocorrências e zero picos. Gaspar set/2011 (23 039 desalojados) é lacuna porque o pico cadastrado é de 31/08: conferir na página oficial de Gaspar. Nenhuma altura mudou. Tabelas em `docs/ATLAS-DESASTRES-2026-09-21.md`.
- [x] **`atlas_desastres.py` ganhou `--dry-run` e as três verificações que faltavam (21/09/2026, noite).** Do "Plano seguro" do Jefferson. `--dry-run` lê, filtra, verifica e imprime o resumo inteiro **sem gravar nada** em `data/desastres/` (teste trava que o diretório nem é criado). **Evento fora da cobertura** que o nome do arquivo declara (1991–2025) é descartado com aviso listando os protocolos; **valor negativo** falha alto em `numero()`, como texto já falhava; **versão diferente da anterior** (`versao_mudou()`: nome, versão, publicação e sha256 contra o `fonte.json` gravado) avisa alto o que mudou, sem bloquear, porque base nova é esperada. Nove testes novos, incluindo o `main()` de ponta a ponta. Comando da rodada segura em `docs/ATLAS-DESASTRES-2026-09-21.md`. Nenhum dado mudou.
- [x] **Os 13 picos de Rio do Sul, um a um, contra o Atlas — e as classes que faltavam (21/09/2026, noite).** Pedido do Jefferson: janela de ±5 dias e classes confirmado / provável / divergente / fora da cobertura. `atlas_correspondencias.py` ganhou **fora da cobertura** (pico anterior ao `periodo` que o recorte declara, 1991–2025 por padrão — jul/1983, 13,58 m, é isto, e não "sem correspondência"), **divergente** (ocorrência na mesma cidade entre 6 e 30 dias: não vira par, a linha diz qual e a quantos dias), `outras_no_periodo` (set/2011 em Rio do Sul tem enxurrada em 08/09 e inundação reconhecida em 12/09; as duas ficam) e **lacunas**, o caminho inverso (ocorrência oficial sem pico por perto: onde procurar régua, nunca registro). **Rio do Sul:** 7 fora da cobertura, 4 provável (mês) — set/2011 (enxurrada em registro e inundação reconhecida no mesmo mês), set/2013, out/2015 e jun/2017 (os três reconhecidos) —, e os dois de 2023 sem correspondência **no recorte**, porque o recorte exclui 13214 e é como chuvas intensas que o S2ID tem nov/2023 (com o CSV bruto, 18/11 vira provável, −2 dias). Nenhum confirmado porque os picos até 2017 só têm mês. **Geral:** Blumenau passou de 109 "sem correspondência" para 14 + 93 fora da cobertura; 3 divergentes (Blumenau e Gaspar em ago/2011, Blumenau set/2013). **192 lacunas**, 29 em Rio do Sul: jul/2014 (6 498 desalojados), out/2001 (2 885 desabrigados) e mai/2022 (2 300 desalojados) são as primeiras a procurar na tabela municipal inteira. 9 testes novos. Tabela completa e o estado dos oito pontos do plano em `docs/ATLAS-DESASTRES-2026-09-21.md`.
- [x] **O Atlas vira camada de "ocorrências oficiais", sem tocar em altura nenhuma — os cinco pontos do Jefferson em código (21/09/2026).** `scripts/atlas_correspondencias.py` cruza os picos de `enchentes.json` com as ocorrências do Atlas por **janela de ±5 dias**, guardando data do pico, data do Atlas, diferença em dias e classificação (`confirmado` ≤ 1 dia, `provável` ≤ 5, `provável (mês)`, `sem correspondência`, `sem base`); só COBRADE 12100/12200/12300/13214; escreve **apenas** `data/desastres/correspondencias.json` (teste trava que não toca `enchentes.json`, `estacoes.json`, `transito.json`). `ficha_da_fonte()` registra versão v1.1, cobertura 1991–2025, publicação 06/08/2026, nome original e data da importação em `data/desastres/fonte.json` — só na rodada canônica com o CSV bruto. **Contra os recortes recebidos (219 picos × 245 ocorrências):** confirmado 9 (nov/2008 em Blumenau, Gaspar e Indaial; out/2001, abr/2010, mai/2024 Blumenau; mai/1992, fev/1997 Gaspar; set/2011, mai/2022 Indaial), provável 5, provável (mês) 6, sem base 2, sem correspondência 197 — os 109 de Blumenau são esperados: a série vem de 1852 e o Atlas de 1991, e os recortes excluem 13214. 16 testes novos + 3 da ficha. Análise em `docs/ATLAS-DESASTRES-2026-09-21.md`.
- [x] **O recorte do Atlas de Desastres chegou pelo lado do Jefferson, e Itajaí ganhou o roteiro de datas (21/09/2026).** O firewall do Atlas recusou a VPS e este ambiente, e os dois JSONs vieram de fora: `data/brutos/atlas-desastres-recorte-itajai-{acu,mirim}-2026-09-21.json`, guardados **como vieram** (COBRADE 12xxx, sem 13214; esquema por rio, não o do nosso script). Conferido: **todos os códigos IBGE batem** com o cadastro do Cemaden; Açu 93 episódios em 12 cidades, Mirim 31 em 4; out e nov/2023 presentes. **Itajaí, que tem zero picos, tem 18 datas de desastre reconhecido** no Atlas, de 1995 a nov/2023, com set/2011 em 3 215 desabrigados e 45 630 desalojados. É data de decreto, não nível: **nada entra em `enchentes.json`** por isto. É onde procurar os boletins com régua. **Indaial depois de 2022 não aparece** porque out/2023 foi registrada como *chuvas intensas*, que o recorte exclui — o motivo de o nosso script incluir 13214. Análise completa em `docs/ATLAS-DESASTRES-2026-09-21.md`. Falta o CSV bruto para a saída canônica e reproduzível. **Rodada contra a base inteira, fechada no mesmo dia:** 76.190 registros nacionais, 70 colunas, mais de 210 mil linhas físicas; 9.108 de SC; **50 de Rio do Sul, 39 hidrológicos** (16 inundações, 14 enxurradas, 5 chuvas intensas, 4 alagamentos); nenhum protocolo duplicado, nenhuma data inválida; a soma reproduziu os totais do painel do Atlas para SC. **Veredito:** o Atlas confirma ocorrência, COBRADE, danos e reconhecimento, **não contém altura e começa em 1991** — não valida 1983 nem pico antigo nenhum, e os picos de Rio do Sul seguem vindo da tabela municipal. As datas do Atlas são o começo do decreto, não a crista (17/11/2023 → 16/11; 18/05/2024 → 19/05; 12/07/2024 → 08/07): "mesmo episódio provável", nunca correspondência automática.
- [x] **O Atlas de Desastres recusou a VPS com HTTP 200 — e o script guardou a página de bloqueio como se fosse a base (21/09/2026).** Primeira rodada contra a fonte real, na VPS: o firewall do `atlasdigital.mdr.gov.br` respondeu *"The requested URL was rejected. Please consult with your administrator"*, com **0 bytes** de dado e status 200. O `atlas_desastres.py` de então confiou no status, gravou o HTML em `data/brutos/` e só caiu ao ler o cabeçalho — e, pior, numa segunda rodada diria *"Usando cache"* em cima do lixo. **Agora a prova de que o arquivo é a base é o CONTEÚDO, nunca o status:** `parece_a_base()` recusa HTML, arquivo vazio e cabeçalho sem as colunas esperadas; um download recusado **não deixa nada para trás** (nem `.part`), e um cache envenenado é recusado com o motivo e a saída, em vez de usado em silêncio. **Seis testes**, incluindo a página de bloqueio real. **O que não mudou, de propósito:** o `User-Agent` continua o do projeto. Trocar por um de navegador para passar pelo firewall seria fingir ser outra coisa, e o CLAUDE.md manda o contrário. O caminho é **baixar no navegador** e rodar com `--arquivo`. Este ambiente também não alcança o host (403 no proxy), então a rodada real ainda não aconteceu.
- [x] **O limiar de leitura velha passou a ser por cidade: Blumenau tem 120 min, as outras 180 (20/09/2026).** Apareceu no teu pino de Blumenau, logo depois do conserto anterior entrar. **Não é rigor extra, é a cadência da fonte:** o AlertaBlu publica de hora em hora, então uma leitura de 2 h já é a segunda que deixou de chegar; numa fonte de 15 em 15 min as mesmas 2 h são oito perdidas, e o limite de 3 h ainda faz sentido. O site já separava os dois com `MIN_VELHA_BLUMENAU`; o bot não, e ficava **1 h mais permissivo justamente na cidade de série mais longa da bacia**. Agora `limite_de_idade(cidade)` decide, e a virada de Blumenau é nos 120 min exatos, com teste. ⚠️ **O próprio site não é coerente nisto, e fica registrado:** `camadaBlumenau.ts` e a cor do mapa usam `frescorDaCidade` (120), mas `compararCheias.ts` usa `frescor` (180). O bot ficou com o limite **mais estrito nos dois usos**, que é o lado seguro — o erro passa a ser calar cedo demais em vez de falar tarde demais. Alinhar o `compararCheias.ts` aos 120 fica como pendência pequena. **Quatro testes**, incluindo o caso que discrimina: aos 150 min a mesma leitura é velha em Blumenau e fresca em Indaial.
- [x] **🔴 O pino falava no PRESENTE usando leitura de 6,9 dias — o bot e o site discordavam da mesma regra (19/09/2026).** Achado no teu pino de Indaial. A resposta trazia 🟠 *"Acima da cota de Alerta (4,00 m)"* e *"8,70 m — 23/09/1880 (4,60 m **acima do nível de agora**)"*, e as duas frases afirmavam onde o rio está AGORA a partir de um número de quase uma semana. **O lado do erro é o que pesa:** se o rio subiu desde a medição, a segunda promete **4,60 m de folga que ninguém mediu**. O bot **já sabia a regra e aplicava em um lugar só** — a `/previsao` recusa a conta com leitura velha e escreve que *"com leitura velha o 'agora' é falso"*, com limiar de **180 min**. O site também: `compararCheias.ts` descarta leitura `velha` e `reguasNoMapa.ts` tira a cor com `motivoSemCor: "leitura velha demais para dizer a faixa"`. Faltava na faixa e no bloco de cheias do bot, que é o que chega no celular durante a chuva. **Agora:** um limiar só (`IDADE_VELHA_MIN`, os mesmos 180 min do `MIN_VELHA` do site), e a ausência é **dita**, não omitida — *"Sem faixa: esta leitura é velha demais para dizer em que cota o rio está"* e *"Cheias antigas não entram aqui: Indaial só tem leitura de há 6,9 dias, velha demais para dizer onde o rio está agora"*. **Três decisões que evitam estragar o que funcionava:** (1) a trava de idade é a **quinta e última** — cidade sem `cotas_verificado` devolve `None` como sempre, e só quem TERIA faixa cai na sentinela, senão Rio do Sul anunciaria que perdeu uma faixa que nunca teve; (2) leitura **sem carimbo de hora** também é velha, porque *"não sei quando isto foi medido"* não pode virar *"é o nível de agora"*; (3) a guarda mora em `porque_sem_comparacao`, de onde o bloco de cheias **e** o de rua já tiram o motivo — os dois calam pela mesma razão e com a mesma frase, e não voltam a divergir. Com leitura fresca **nada muda**: há teste medindo isso, e a virada é nos 180 min exatos. **Nove testes**, incluindo o pino de Indaial reproduzido nas duas idades. ⚠️ Em Indaial leitura velha é o **normal**: a régua dos fundos da Celesc é `FONTES_MANUAIS`, um documento preenchido à mão durante os eventos, com até 568 dias entre registros.
- [x] **Corrigir 1911 em Rio do Sul derrubou um par de Gaspar — dois erros que se confirmavam (19/09/2026).** Achado ao rodar a suíte inteira depois da troca. O registro de Gaspar de **29/05/1911 (12,42 m)** pareava `"confere"` com o `rio-do-sul 1911-05` — e o `1911-05` era o erro de transcrição à mão. Com Rio do Sul em outubro, o par de Gaspar caiu: o mais perto passa a estar a **125 dias**. Pesa mais que um aviso a mais por dois motivos. **(1)** A linha de 1911 de Gaspar está **dentro de um dos dois trechos que o próprio importador já documenta como suspeitos de coluna escorregada** (as linhas de 1927 a 1911) — e o `"confere"` que ela exibia vinha de dado errado do nosso lado, tapando justamente essa suspeita. **(2)** Blumenau (02/10, 16,90 m) e Indaial (02/10, 8,50 m) registram outubro; Gaspar, que fica **a jusante dos dois**, registra maio. Ou é outro evento, ou a data de Gaspar escorregou. **Não mexi no registro de Gaspar:** o valor está em `enchentes.json` e trocar data de medição é decisão tua, com a fonte na mão. O que mudou foi o código parar de afirmar um par que não existe — `pareamento` passou a `"sem par"`, com o candidato e a distância escritos na nota, e os testes foram reescritos (eram "seis dos oito controles pareiam"; são cinco). **Vale para o ofício a Gaspar:** é mais uma linha do trecho suspeito com evidência independente contra, e agora dá para citá-la nominalmente.
- [x] **Atlas Digital de Desastres entra como ROTEIRO DE DATAS — e sem `pandas` (19/09/2026).** `scripts/atlas_desastres.py` recorta a base consolidada do S2ID (Sedec/MIDR + Ceped/UFSC, 1991–2025) para as **vinte** cidades da bacia e agrupa os registros em episódios: em que dias houve desastre reconhecido, com os danos declarados. Serve para saber **onde procurar nível de rio** e para não deixar passar evento que o projeto nunca registrou. **Não vira cheia:** decreto municipal não mede régua, e há teste travando que este script não escreve em `enchentes.json`, `estacoes.json` nem `transito.json`. **Três coisas mudaram em relação ao script que o Jefferson mandou**, e as três com motivo: (1) **`pandas` saiu** — nenhum outro script deste repositório o importa, ele não está instalado aqui, e a conversão automática de número é armadilha conhecida NESTE projeto (foi `pandas.read_html` lendo `2,09` como `209` que custou a leitura do portal de Brusque); `csv` + `float()` explícito falha alto em vez de converter errado, e `numero("não informado")` levanta em vez de virar 0, porque dano desconhecido não é "nenhum dano"; (2) o bruto vai para **`data/brutos/`**, não `data/raw/` — o repositório já tem uma convenção e duas apodreceriam; (3) o download passou a **identificar o projeto no `User-Agent`** e a respeitar o intervalo entre chamadas, como o CLAUDE.md manda para toda fonte. **O que a fonte limita, e está escrito no cabeçalho:** a tipologia não separa cheia de rio (nov/2008 em Itajaí está como *Enxurrada*; out/2023 quase toda como *Chuvas intensas*, por isso 13214 entra por padrão), a cobertura antiga é subnotificada (29% dos municípios em 2013, 88% em 2024) e a base **começa em 1991** — 1983 e 1984 não aparecem. **19 testes** contra um CSV sintético que reproduz as armadilhas da fonte: latin-1, quebra de linha dentro das aspas, COBRADE com `.0`, protocolo repetido, data inválida, UF de fora. **Os vinte códigos IBGE foram conferidos contra `data/cemaden-rede-observacional-sc.json`**, que não veio do Atlas (o código do Cemaden começa pelos sete dígitos do IBGE): vinte de vinte. **Ainda não rodou contra a base real** — o host do Atlas recusa este ambiente, e a saída em `data/desastres/` não está commitada. Três cidades do nosso cadastro ficam fora do recorte e estão nomeadas com motivo em `FORA_DO_RECORTE` (Ibirama, Rio dos Cedros, Trombudo Central): ausência ali é recorte, não ausência de desastre.
- [x] **Fechamento da auditoria de 19/09/2026 arquivado e conferido contra o repositório.** `docs/AUDITORIA-2026-09-19-fechamento.md`, sexto documento do dia. Rio do Sul fechou (item acima). Dos outros cinco blocos: **Brusque** trouxe o parâmetro `?municipio_id=2` e uma terceira escala de cotas (as duas viraram pendência; nada adotado); **Itajaí** confirmou que não há declaração municipal substituindo o Plano v17, então as quatro cotas divergentes e a decisão de cadastro ficam como estão, e o boletim original de 09/09/2011 às 17h30 continua não recuperado; **Gaspar** mediu 1,45 m às 18h01 de 19/09 contra 1,32 m às 18h03 de 18/09, o que não declara cadência; **Taió e Timbó** seguem sendo perguntas documentais, sem contato enviado; **INMET e Cemaden** foram conferidos no Informa.BR e obrigaram a reescrever o C24 — ele perguntava o que o Cemaden já tinha respondido em 10/09, e o repositório tratava aquela resposta como se fosse só a planilha. Nenhum ofício foi enviado, nenhuma cota mudou, e a única medida que entrou em dado foi a de Rio do Sul, por decisão do Jefferson.
- [x] **Rio do Sul: fonte identificada, quatro picos novos, três datas corrigidas — e uma que NÃO foi trocada, com o motivo escrito (19/09/2026, noite).** O Jefferson conferiu a tabela do Histórico de Cheias da Defesa Civil de Rio do Sul contra os nove registros: **9 de 9 níveis iguais, 3 datas diferentes**. Cada data teve destino próprio, pela regra que ele deu — *"se o dia veio de outra fonte, descobrir qual antes de trocar; se não há outra fonte, adotar a tabela"*: **1911-05 → 1911-10**: o "maio" entrou no commit `9ae8f87` sem fonte, e a tabela diz outubro, igual a Blumenau (02/10) — trocado. **2023-10-07 → 2023-10-13**: o "07" também entrou sem fonte, e a própria nota do registro desmentia o dia ("9,5 m já caracterizava enchente no dia 7" — leitura de subida, não crista); a tabela diz 13, a DCSC-00013 cristou às 04:30 de 13/10 (11,94 m) e Blumenau registra 13/10 — trocado. **2023-11-18 ficou 18, com `data_na_fonte: 2023-11-17`**: aqui HÁ outra fonte para o 18, e ela é medição — a DCSC-00013 marcou 13,18 m às **00:20 de 18/11**, e a telemetria da ANA (83300200, baixada em 15/09) mostra 13,06 m ainda subindo às 22:00 de 17/11 e 13,09 m já descendo às 02:00 de 18/11: a crista foi na virada da noite, e as duas datas descrevem a mesma cheia. Trocar para 17 apagaria a hora que as réguas mediram; manter sem dizer esconderia a tabela. Ficou o 18 com o 17 gravado, e a divergência de valor com a ANA (13,14 m, piso e não crista) continua como estava. **Os campos novos** (`fonte_rotulo_anterior`, `data_na_fonte`) estão em `_meta.campos`; o validador não os conhece de propósito — são proveniência, não medida. **Sete testes novos** travam a fonte, os treze, o rótulo antigo nos nove, as três datas e a saída da pendência de 1911. `npm run build` e a suíte do site não mudaram: o site lê `referencia: null` como "não declarada", que é o que a tabela diz.
- [x] **O portal de Brusque tem 15 estações, duas regras de servidor — e uma delas pode ser a NOSSA régua de Vidal Ramos.** O Jefferson leu o JS e escreveu um coletor; o repositório absorveu o que ele descobriu: o **`POST ?validar`** antes do download, o **teto de um ano** por pedido (por isso a Salseiro veio em dez fatias), e a armadilha do `pandas.read_html` que lê `2,09` como `209`. As **quinze estações** com as cotas que o portal publica estão em `docs/PORTAL-DC-BRUSQUE-ESTACOES-2026-09-08.md` **com proveniência e sem entrar em `estacoes.json`** — cota só pinta depois do par provado. **Um erro meu corrigido:** no #241 rotulei a estação **4** como "par provado"; o par (1,27/1,27/1,28 m) foi com a **79, Ponte Estaiada – DCSC**. A 4 é a *Ponte Estaiada – ANA*: **mesmo nome, outra régua** — agora com teste. E o `ver/21` que o cadastro cita é do portal de **Gaspar**: mesma plataforma, ids que se repetem entre municípios; id sozinho não é identidade, host + id é. **A pista do dia:** a estação **3, "Vidal Ramos"**, separada da Salseiro. Se for o repasse da **DCSC-00024** — como a 79 é da DCSC-00019 —, o histórico dela desde 2018 é o histórico da **nossa** régua, a primeira série longa que Vidal Ramos teria. Gravado como `candidata_historico_portal_brusque`: **pista, não vínculo**. O que decide é o mesmo teste da 79, três leituras do mesmo minuto. E mesmo provado o par, o 3,00/5,00 do portal **não vira cota** sem saber de quem é a escala — portal de Brusque, cidade de Vidal Ramos. **Do script dele, o que não entra como está:** `situacao()` pinta por tabela (o gesto que o #233 recusou), `drop_duplicates` fica com a primeira linha e pode perder valor para um `0,00`, User-Agent "uso pessoal", e sem robots.

- [x] **A Salseiro pelo portal de Brusque: oito anos de 15 em 15 minutos, e o PRIMEIRO trânsito com hora nas duas pontas.** O Jefferson baixou pelo botão *histórico* da estação 31 dez arquivos `.xls` (HTML): **22/05/2018 → 18/04/2026, 226.910 carimbos**, verbatim em `data/brutos/brusque-dc-salseiro-31-historico-2018-2026.tar.gz` (760 KB). O `_2` é o vazio de 233 bytes do #233 — a estação **parou em 18/04/2026 10:00**, a mesma leitura que a página mostra em verde. **⚠️ A armadilha da fonte:** `cota = 0,00` é **leitura ausente**, não rio seco — `1,20 → 0,00 → 0,00 → 0,00 → 0,00 → 1,19` na primeira linha, e **49% de todas as linhas**. Um `min()` ingênuo diria que o Mirim seca toda semana; `scripts/analisar_salseiro_brusque.py` faz zero virar `None`, com teste que usa essa primeira linha. **156 buracos de pelo menos um dia**, o maior de 35. **O que ela é e não é:** a Salseiro **não é a régua de Vidal Ramos** (6,8 km, 0,70 m medidos) e o máximo da série — **4,83 m em 17/11/2023 13:30**, acima da *emergência* da própria Salseiro — **não** é nível de Vidal Ramos. Mas o Jefferson apontou o que vale mais: para **tempo de trânsito** importa a **hora**, não o metro, e como **relógio a montante** ela é a primeira fonte do projeto com resolução de minutos — a ANA, no mesmo dia, provou entregar só dia. **O par:** Brusque **15/12/2020 20:45** (4,95 m, um dos dois registros com `hora`) ← Salseiro **2,73 m às 13:15** = **7,5 h**. Gravado em `transito.json._meta.medicoes`, **não** em `horas_min/max`: é **um** evento (o calibrador exige três, entre *cidades*), e **57% da janela está ausente** — 2,73 m é o maior valor que *sobreviveu*, então 7,5 h é **teto plausível, não medida**. O outro registro com hora (23/06/2022) **não tem par**: a Salseiro está inteiramente ausente na janela, e fica escrito para ninguém procurar de novo. **O segundo par está a uma pergunta:** 17/11/2023, Brusque 8,96 m **sem hora** na base, Salseiro 4,83 m às 13:30 — falta só a hora do pico em Brusque. **E um bug meu que esta fonte expôs:** o auditor contava hora procurando `":"` no campo `data` — ISO, nunca tem — e dava **0 por construção**; repeti *"196 picos, zero com hora"* o dia inteiro em cima disso. **Eram 2**, no campo `hora`, que o calibrador já lia certo. Corrigido, auditoria regenerada com a coluna ao vivo preservada. 17 testes no parser; dois deles travam que o `_meta.medicoes` guarda as ressalvas e que o elo Brusque → Itajaí **não mudou**.

- [x] **Sonda do download de histórico da Defesa Civil de Brusque — endpoint lido do formulário pelo Jefferson, sem disparar nada.** `POST /estacao/baixar-historico` com `codest`, `inicio`, `fim`; o `codest` é o id de `/estacao/ver/<id>` (Salseiro 31, Botuverá 18, Ponte Estaiada 4, Guarani 23). **O formato da resposta é desconhecido** — CSV, XLS ou HTML —, e por isso é sonda e não coletor: no mesmo dia, a série da ANA ensinou que o formato decide tudo. **Robots.txt é porteiro**, com a mesma régua que barrou o AlertaBlu — host sem robots é liberado, erro de rede **não** é. Tenta o formato de data nativo e o brasileiro e **para em dois**: a telemetria da ANA custou onze chamadas, e insistir além disso é chutar parâmetro. O bruto sai com extensão **`.bruto`** de propósito — nomear de `.csv` o que pode ser HTML de erro é o primeiro passo para tratar erro como dado. ⚠️ **Sondar não é vincular:** o rótulo da estação 31 carrega a recusa (*6,8 km, 0,70 m medidos*) e o da 4 diz que o par com a leitura de Brusque **foi provado** — para a saída nunca sugerir pareamento por nome. **O que o Jefferson apontou, e vale mais do que ele colocou:** esta fonte é de **resolução fina** (leituras de 10 em 10 min), e para **tempo de trânsito** Vidal Ramos → Botuverá → Brusque o que importa é a **hora do pico, não o metro** — então a diferença de zero entre a Salseiro e a nossa régua **não desqualifica** a Salseiro para essa calibração. É a primeira fonte candidata a atacar o **item 3 da auditoria** (196 picos, só 2 com hora — e esses 2 estavam invisíveis para o auditor por um bug que este mesmo dia consertou), que a ANA acabou de provar que não resolve. Doze testes, sem rede.

- [x] **❌ A telemetria da ANA não entrega nada — e o inventário da MESMA API discorda disso.** O item 1 da auditoria (**doze cidades com o pino cinza**) dependia da série telemétrica ter nível ao vivo. **Onze chamadas, todas vazias:** cinco estações na `HidroinfoanaSerieTelemetricaAdotada/v1`; quatro variantes de data e range (sem `Data de Busca`, ontem, `DIAS_7`, `DATA_ULTIMA_ATUALIZACAO`); mais a `Detalhada/v1` e a `Adotada/v2`. Todas com *"Não houve retorno de registros"* e `items: []`. ⚠️ **E o inventário afirma o contrário:** para a `83900000` (BRUSQUE PCD) diz `Tipo_Estacao_Telemetrica: 1`, `Operando: 1`, telemetria de **1996-05 até aberta** — o mesmo para a `83800002` (BLUMENAU PCD). O cadastro diz que transmite; o endpoint não devolve uma leitura. **O que NÃO se conclui:** que a API não tem telemetria. Três explicações continuam de pé e este ambiente não as separa — credencial sem permissão (a rota `OAUthPermissoes/v1`, que responderia, devolve **HTTP 400**), combinação de parâmetros não encontrada, ou estações não repassadas por esse canal. **Continuar chutando parâmetro seria o oposto do que o próprio documento ensina**, então parou aqui: o próximo passo é **ofício à ANA** com o conflito nomeado, estação e data junto — trabalho de ofício, não de código. A sonda guarda o negativo e continua útil: é o teste que se refaz em **uma execução** quando a resposta vier. **O item 1 da auditoria segue como estava** — o pedido continua sendo o endpoint que a página de monitoramento de cada município já consome. A ANA **não** é atalho para acender os pinos cinzas.

- [x] **A análise do inventário virou script com teste — porque a versão colada no terminal MENTIU POR OMISSÃO.** A sonda trouxe **1.808 estações de SC, 69 campos cada**. A primeira análise foi um heredoc colado, e ela **quebrou no meio da lista** num `i.get(chave, "")[:7]`: quando a chave **existe com valor `None`**, o `.get` devolve `None` e o default nunca entra. A saída parou **antes** de chegar às estações do Itajaí e parecia dizer que a bacia não tem estação de nível — quando o que houve foi um crash. **Análise que morre no meio mente por omissão**, e o dado real da ANA é cheio de campo nulo, então isso aconteceria de qualquer jeito. `scripts/analisar_inventario_ana.py` responde as três perguntas com `texto()`, que **nunca fatia `None`**; há teste que roda o relatório inteiro sobre estações com todos os períodos nulos e exige que ele **chegue ao fim**. **Segunda correção, no filtro:** a caixa de coordenadas sozinha trouxe **Tijucas, Itapocu e Cubatão** — bacias vizinhas caem dentro dela. O filtro passou a ser coordenada **E** nome do rio, com teste que reprova uma estação do Tijucas se ela voltar a passar por Itajaí. **Terceira, numa afirmação minha:** eu tinha apresentado o campo `UF_Estacao` incoerente como armadilha; a medida diz **1 registro em 1.808** (CGH ANIL JUSANTE, UF `SC`, coordenada em **Minas Gerais**). Caso isolado, não defeito sistêmico — fica **medido** para não virar lenda em nenhuma das duas direções. Os rótulos da saída marcam **RECUSADA** nas cinco estações que estão em `codigo_ana_nao_e`, com teste: listá-las sem isso convidaria ao pareamento que o Salseiro quase fez em Vidal Ramos. 17 testes.

- [x] **Uma SONDA para os dois alvos que a API deixou abertos — de propósito, não um coletor.** `scripts/sonda_ana_api.py` chama `HidroInventarioEstacoes` (UF = SC) e `HidroinfoanaSerieTelemetricaAdotada`, mede e **imprime**: quantos itens, os campos de um item, uma amostra. **Não escreve em `estacoes.json` nem em `enchentes.json`** — há teste que cai se o nome de qualquer um dos três JSONs aparecer no código dela. O único arquivo que grava é o **bruto do inventário**, em `data/brutos/`, porque bruto é evidência e o projeto agora tem guarda que cobra evidência citada. **Por que sonda:** no mesmo dia, a `HidroSerieCotas` ensinou que o formato da resposta decide tudo — a série de rótulo melhor apagava uma cheia de 4 m. Escrever coletor contra formato suposto repetiria o erro de olhos fechados. **As duas perguntas que ela responde numa execução:** (1) quais estações da ANA existem em SC e o que a API diz de cada uma — é o que fecha a pendência do `ana-inventario-2026-09-07.json`, hoje declarado em `BRUTOS_PENDENTES`; (2) a série telemétrica tem **nível ao vivo** para estações da bacia — o item 1 da auditoria, o que mais escurece o mapa, com **doze cidades de pino cinza**. ⚠️ **Sondar não é vincular:** quatro das cinco candidatas são recusas escritas em `codigo_ana_nao_e`, e a conferência de régua continua sendo outra etapa — é assim que o Salseiro quase entrou como régua de Vidal Ramos. Doze testes, entre eles os que travam que ela não grava no projeto, que as rotas são as da spec e que resposta vazia não é confundida com sucesso.

- [x] **A API da ANA abriu — e a primeira coisa que ela entregou foi uma armadilha de 4 metros.** Acesso concedido em 08/09/2026. A rota e os parâmetros que o `ana_hidroweb.py` chutava desde julho estavam **certos**, confirmados contra a spec em `/api-docs`. **O achado sério está na forma da resposta:** uma consulta devolve **várias linhas para o mesmo mês**, e elas são séries diferentes — médias diárias (`Mediadiaria: 1`) e leituras da régua em hora fixa (`Mediadiaria: 0`, 07h e 17h). Em **setembro de 2011 na 83800002 (Blumenau)**, a série **consistida** (`nivelconsistencia: 2`, a que qualquer um escolheria por parecer a melhor) mostra o rio **descendo suavemente** a partir do dia 8 — 885, 847, 809, 771, 733 cm — enquanto a **leitura das 07h do dia 9 marca 1248 cm**. A cheia que a base registra em 12,80 m **não existe** na série consistida. **Quem a importasse como histórico gravaria o pico em 8,85 m: quatro metros a menos, na direção de fazer alguém se sentir mais seguro do que estava, embrulhados no rótulo de maior qualidade.** `pico_do_mes()` só olha linhas de leitura e **recusa** quando não há nenhuma, dizendo por quê — devolver um float solto seria convidar alguém a guardá-lo como pico. Oito testes com os valores reais daquela execução. **Duas ressalvas gravadas junto:** a leitura é **piso, não pico** (duas por dia, e a das 17h do dia 9 está ausente); e a cota vem em **centímetros**, como string.

- [x] **❌ A API da ANA NÃO destrava a referência de Blumenau — resultado negativo guardado.** O `como_remover` da `REGRA_REFERENCIA_BLUMENAU` mandava testar no HidroWeb as cotas de 09/07/1983 e 07/08/1984. **Feito, e não resolve:** para jul/1983 a API devolve **uma** linha e para ago/1984 **duas**, e todas são de **média diária**. Não há leitura da régua naqueles meses, e média diária não decide 0,20 m de datum quando ela mesma pode errar 4 m. As lacunas contra a nossa base confirmam que é **amostragem e não datum**, porque não são iguais: **0,15 m** em 1983 (cheia de semanas, média perto do pico) e **0,61 m** em 1984 (cheia rápida) — um deslocamento de datum seria o mesmo nos dois. A regra bloqueante **continua de pé**, e o `como_remover` foi reescrito para não mandar ninguém repetir a busca já feita: o que falta é a resposta da FURB ou uma fonte com o **pico instantâneo**. Três testes travam o registro do negativo.

- [x] **A auditoria prometia hora do pico onde não há.** O item 5 dizia *"cada estação conferida traz série inteira de cota, **com hora** — resolve os itens 3 e 4 juntos"*. A metade da hora era falsa e mandava a auditoria para o alvo errado: a `HidroSerieCotas` é **diária** (uma linha por mês, `Cota_01`…`Cota_31`). O item 3 — **196 picos, só 2 com hora** — **não sai daqui**, e o `calibrar_transito.py` continua sem o que calibrar. Corrigido no gerador, com a data e o motivo.

- [x] **`scripts/configurar_ana.sh` — grava a credencial da ANA sem ela passar por tela, histórico ou `ps`.** O cadastro na API saiu em 08/09/2026 (e-mail da Telemetria/ANA, com o link `ana.gov.br/hidrowebservice/swagger-ui.html` — a mesma `ANA_BASE_URL` que o `ana_hidroweb.py` já usava por padrão). **Três armadilhas, e as três estão travadas por teste:** (1) **`carrega_env` usa `os.environ.setdefault`, então a PRIMEIRA ocorrência da chave vence** — e o `.env.example` traz `ANA_SENHA=` vazio; acrescentar a senha no fim deixaria a linha vazia ganhando e o script diria *"não estão no ambiente"*, erro que **parece credencial errada e não é**. O script substitui no lugar e remove duplicata preexistente. (2) **Um bloco colado com `read` dentro é armadilha**: o terminal já tem o resto do texto no buffer e o `read` consome a próxima linha da colagem em vez de esperar — a senha iria para a tela e para o histórico, exatamente o que se queria evitar. Por isso é **arquivo**, não bloco para colar. (3) O leitor faz `.strip().strip("'\"")`: senha entre aspas ou com espaço nas pontas chega **diferente** ao script e falharia como se estivesse errada — a gravação **confere o que o `carrega_env` entrega** e recusa na hora, comparando por tamanho e prefixo de `sha256`, **sem imprimir a senha**. Os valores viajam por ambiente, nunca por argumento (argumento apareceria no `ps`), e o `.env` fica em `600`. Seis testes, entre eles um que falha se a senha vazar para a saída.

- [x] **A foz decide pelo rio acima — e a grandeza nem é o nível.** Segundo caso trazido pelo Jefferson: *o Porto de Itajaí para quando os rios estão cheios em Blumenau e nas cidades anteriores*. **Confirmado por busca, e é o MESMO evento** que o repositório já tinha registrado em Brusque: a Autoridade Marítima fechou o canal na tarde de **segunda 31/08/2026**, com o Itajaí-Açu a **7,15 m em Blumenau** (alerta local 6,00 m), e reabriu com restrições na **quinta 03/09/2026 às 11h30** — três dias. ⚠️ **O critério NÃO é cota nenhuma de Itajaí: é a velocidade da CORRENTEZA no canal** (a imprensa cita 2 nós para navios de menos de 280 m). Correnteza e nível são grandezas diferentes e se descolam justamente na foz, onde a maré empurra a régua para os dois lados — por isso nenhuma cota daqui reproduz essa decisão, e nenhuma deve ser inventada para tentar. Fica gravado com `confianca: media`: os sites estão bloqueados pelo proxy e **o aviso oficial do Porto não foi lido**; o que falta para virar dado é o critério da Capitania (limite em nós por porte) e uma série de fechamentos com data, que permitiria **medir a antecedência real** entre o nível a montante e o fechamento do canal. **Trava junto:** teste que cai se os 7,15 m — que são da régua de **Blumenau** — aparecerem como cota de Itajaí.

- [x] **A tela de Itajaí se desmentia: dizia "não tem cota" logo abaixo das onze escalas.** Achado ao escrever o aviso da foz. A página mostrava o painel das onze réguas DC, cada uma com atenção/alerta/emergência, e em seguida o parágrafo *"Esta cidade ainda não tem cota de acionamento no cadastro… o site não a pinta nem dispara aviso por ela"*. **As duas metades eram falsas para Itajaí:** as cotas existem, estão nas réguas (a DC-01 usa 1,16/1,36/1,56 e a DC-10 usa 8/9/10, zeros diferentes), e o site **pinta por régua**. Era a mesma leitura errada que a auditoria de lacunas já tinha corrigido no papel — *"com a escala nas RÉGUAS, não na cidade; não é buraco"* — e que a tela continuava fazendo. Agora, cidade com réguas com cota diz o certo: **as cotas estão em cada régua, um número só para a cidade seria falso, e a cor sai da régua**. Teste por sabotagem: removido o ramo novo, o teste cai nomeando o caso.

- [x] **A ressalva das cotas chega à TELA — cinco cidades tinham uma, e nenhuma aparecia.** Do apontamento do Jefferson: *algumas cidades mudam de estado prevendo a descida da água das cidades de cima, mesmo com o nível daqui baixo*. **O projeto já sabia disso** — está em `cotas_ressalva` de Brusque desde 07/09, com o evento medido: na cheia de 31/08–01/09/2026 a Defesa Civil declarou **atenção** olhando **Vidal Ramos → Botuverá → Brusque** e a tendência, não a régua de Brusque sozinha. **E a tela não lia esse campo, nem nenhum irmão dele.** Cinco cidades carregavam ressalva no cadastro (`cotas_ressalva`, `cotas_pendencia`, `cotas_m_por_que_vazio`) e **zero** chegavam a quem abre a página — ressalva que não aparece é ressalva que não existe, porque quem lê a cor decide sem ela. Agora há `cotas_aviso_publico`: texto **curto, para morador**, renderizado **antes** da lista de cotas (depois seria rodapé, e o que ele diz é justamente que os números podem não bater com o que a Defesa Civil declara). Três cidades o têm, por dois motivos diferentes: **Brusque**, que opera por bacia e pode declarar atenção antes de o número daqui subir; **Ituporanga** e **Vidal Ramos**, cuja escala publicada é de **outra régua** (9,6 km e 6,8 km, com zero próprio) — sem dizer por quê, a ausência de cor parece ausência de rio. **O guarda não obriga a mostrar, obriga a decidir:** cidade com ressalva tem `cotas_aviso_publico` **ou** `cotas_aviso_publico_nao_precisa` explicando por que é interna (Ascurra, instrução de cadastro; Indaial, já dito no cartão "Agora" por outro caminho — aviso repetido é aviso descontado). Erro se tiver os dois, ou se o texto público passar de 420 caracteres, ou se citar campo/arquivo do projeto: **em cheia ninguém lê parágrafo de auditoria**. **Achado de tabela:** a `cotas_ressalva` de Brusque estava **desatualizada havia um dia** — citava *"a nossa `atencao` de 4,80 m"* e que o site pintava mais **calmo** que a Defesa Civil, e as duas coisas venceram na mesma data em que foram escritas, quando os 4,80 m (cota de alagamento da Av. Beira-Rio) saíram e a escala municipal de 3,00/5,00 m entrou. Reescrita para o que ainda vale, apontando para `cotas_substituidas_em_2026_09_07`; há teste que cai se a versão vencida voltar. **Falseamento conferido:** removendo o render, dois testes do site caem (*"a tela renderiza o aviso"* e *"o aviso vem ANTES da lista"*); tirando o aviso de Brusque, o validador nomeia a cidade. Seis testes no site, oito no validador.

- [x] **A regra de "mesma régua" estava na prosa e não no código — e três recusas passariam batido hoje.** Quatro blocos `codigo_ana_nao_e` invocavam *"o limite de 1 km que o projeto usa para dizer 'mesma régua'"*. Esse limite existia com **outro trabalho**: o `LIMITE_PINO_KM` mede a estação contra o **menor** entre o traçado do rio e o pino da cidade — pergunta *"esta estação está num rio?"* e reprova coordenada errada ou rio errado. **A medida é constrangedora:** das quatro estações recusadas, **três ficam a menos de 60 m do traçado do próprio rio da cidade** — WARNOW 0,06 km, ILHOTA-JUSANTE 0,04 km, BOTUVERA-MONTANTE 0,04 km. Ligadas hoje, o validador **aprovaria as três em silêncio**; a recusa morava só na cabeça de quem leu a distância. E é justamente esse o erro que o projeto quase comete o tempo todo: não "rio errado", mas **outro ponto do rio certo** — o Salseiro a 6,8 km da sede de Vidal Ramos, a BOTUVERA-MONTANTE a 3,47 km, a WARNOW a 3,93 km, cada ponto com o seu zero. `LIMITE_MESMA_REGUA_KM` passa a medir a estação **contra o pino**, com exceção nomeada e datada (`PINO_LONGE_DA_REGUA`) — só Blumenau, cujo pino é a coordenada da DCSC-00026, estação de **chuva**, a 6,94 km da régua; e a exceção **vence sozinha** se deixar de ser usada. **O corte de 1,0 km não foi escolhido agora:** é o que os dados já separavam — vínculos aceitos todos abaixo de 0,6 km (Ituporanga 0,04 · Rio do Sul 0,43 · Taió 0,56), recusas todas acima de 1,1 km (Ilhota 1,18 · Botuverá 3,47 · Indaial 3,93 · ITUPORANGA 9,53), e **nada** entre 0,6 e 1,1 km. ⚠️ **Passar no guarda não prova "mesma régua"** — está escrito em código, com o contraexemplo vivo: a candidata de Ibirama está a **476 m**, passa, e **continua indecidida** até o traçado do Hercílio dizer se há confluência entre os dois pontos. Tratar o número como prova refaria, com outra roupa, o erro que ele existe para achar. **Falseamento conferido no repositório real:** ligando as três estações recusadas, o validador nomeia as três com a distância medida; desfeito, 0 erros. Sete testes, entre eles o que derruba Blumenau se a exceção sumir e o que cai se alguém vincular Ibirama sem o Hercílio.

- [x] **A auditoria varreu as evidências CITADAS, e uma não existia.** Os JSONs de `data/` citam 106 caminhos como prova — brutos, PDFs, docs. **105 existiam. Um não:** `data/brutos/ana-inventario-2026-09-07.json`, citado em **cinco** blocos, e justamente o que sustenta **quatro recusas de código ANA** (Indaial/WARNOW, Ilhota/ILHOTA-JUSANTE, Botuverá/BOTUVERA-MONTANTE, Ituporanga/ITUPORANGA) e **um vínculo** (Ituporanga). Ele foi gerado na VPS — este ambiente tem `*.ana.gov.br` bloqueado — e nunca commitado; os números vieram da **saída transcrita** da execução. **As recusas continuam certas**, e `docs/CODIGOS-ANA-PENDENTES.md` já registrava a pendência num item só. **O que estava errado era a frase:** cinco blocos diziam *"Bruto: <caminho>"* como quem diz "está ali, confira", para um arquivo que ninguém pode abrir — e o bloco `codigo_ana_nao_e` é exatamente o mecanismo que impede um pareamento errado de voltar. Recusa que não dá para reconferir é recusa que alguém escreveu, não recusa provada. Os cinco textos passaram a dizer que o arquivo **não está no repositório**, de onde vieram os números e o que fecha a pendência. **O guarda (`valida_brutos_citados`) fecha a porta para a próxima:** bruto citado e ausente é **erro**, a menos que esteja declarado em `BRUTOS_PENDENTES` com o motivo; e a declaração **vence sozinha** — se o arquivo chegar e a exceção continuar de pé, também é erro, junto com a ordem de limpar o aviso dos textos, senão o JSON passa a mentir ao contrário. Pendência sem nenhum JSON citando vira aviso ("perdeu o dono"). **Falseamento conferido no repositório de verdade:** citando um bruto inexistente em Botuverá, o validador sai com *"é citado como evidência em 1 lugar(es) … e NÃO existe"*; desfeita a sabotagem, 0 erros. Sete testes, cinco deles por sabotagem em repositório de mentira.

- [x] **O vigia passou a notar "cor sem alarme" — a conferência mapa × alarme roda sozinha, de hora em hora.** O script existia; faltava alguém rodá-lo. Agora `saude_coleta.py` o chama junto das outras checagens, e uma discordância entre os dois caminhos vira **falha com nome de cidade** no Telegram, em vez de esperar alguém lembrar de conferir. Foi assim que Blumenau ficou muda: o mapa pintava a faixa certa e o alarme recusava a cidade inteira, e **cor na tela parece aviso funcionando**. Mesma disciplina das outras checagens do vigia: **falhar em conferir nunca vira acusação** — sem o script, sem cadastro ou com erro de leitura, o veredito é ok com a ressalva no detalhe, porque alarme falso ensina a ignorar o alarme verdadeiro. Quatro testes.

- [x] **Conferência automática entre o MAPA e o ALARME — a falha do Blumenau não volta em silêncio.** O buraco existiu porque os dois são **caminhos separados**: a cor sai do `faixaDaCidade` no navegador, o Telegram sai do `alerta_cotas.py` na VPS. Cada lado, sozinho, estava coerente — e **nenhum teste unitário pegaria**, porque a falha só existe na discordância entre eles. `scripts/conferir_mapa_e_alarme.py` (novo) compara os dois contra o `ultimo.json` **publicado** e cobra uma regra: cidade com cota de acionamento no cadastro **e** leitura fresca que pode virar faixa **tem de ser vigiada** pelo alarme; recusa só passa se estiver numa lista **fechada** de motivos aceitos. **"A cidade tem mais de uma régua" ficou deliberadamente FORA dessa lista** — aceitá-lo às cegas reabriria exatamente o buraco do Blumenau, e há teste travando isso. **Falseamento conferido:** voltando o `alerta_cotas` a contar linhas, o script sai com código 1 e nomeia *"blumenau — cotas {atencao: 6.0, alerta: 6.5, inundacao: 7.4}"*; com o conserto, sai 0. Outro teste compara o vocabulário de cotas que pintam com o do `web/src/logica/tempoReal.ts`: se os dois divergirem, o script deixaria de cobrir justamente a cota que o mapa pinta e ele não conhece. **A lição que ele encerra em código:** cor na tela parece aviso funcionando, e não é.

- [x] **BLUMENAU ESTAVA SEM AVISO AUTOMÁTICO NENHUM — falha silenciosa, achada e consertada.** A cidade com **97 registros históricos desde 1852**, a mais documentada do projeto, não disparava Telegram em cota nenhuma. O motivo: desde que o **AlertaBlu** entrou como fonte de **resgate**, Blumenau aparece **duas vezes** no `ultimo.json` — a primária da Defesa Civil de Itajaí e o resgate, ligadas por `resgate_de`. O `alerta_cotas.resolver` contava **linhas**, via *"a cidade tem mais de uma régua e a cota cadastrada é por cidade"* e **recusava as duas**. **Nada denunciava:** o mapa continuava pintando a cor certa, porque a tela usa outro caminho; só o Telegram calava. Apareceu rodando `alerta_cotas.py --seco` contra o `ultimo.json` **publicado** — o tipo de conferência que a inspeção de código não substitui. **O conserto tem três partes, e as três importam:** (1) conta **réguas**, não linhas, usando o `regua_de` que o vigia já usava — a função mudou-se para o `comum.py` para os dois darem a MESMA resposta, porque foi a divergência entre eles que criou o buraco; (2) vigia **uma leitura por régua, a mais nova** — com a contagem certa e sem isso, Blumenau passaria a avisar **duas vezes** pela mesma travessia, que é o outro jeito de gastar o alarme; (3) o **estado** passa a ser guardado pela régua, não pelo título da linha — quando a primária esfria e o resgate assume, o título muda, e o estado órfão faria a travessia ser avisada de novo a cada troca de fonte. O `desfazer` (rollback quando o Telegram recusa) recebeu a chave certa junto do aviso: com a chave errada, uma travessia recusada ficaria registrada como avisada e **o aviso nunca mais sairia**. Sete testes, entre eles o caso das onze réguas de Itajaí, que **não** são resgate e seguem distintas. Falseamento conferido: voltando a contar por título, dois falham.

- [x] **As réguas de Itajaí viraram tocáveis: cada uma abre o painel dela.** Elas apareciam como pontos desde o #146 e não abriam nada — o toque continuava pegando o pino da cidade. Agora o teste de acerto da régua vem **antes** do da cidade, com raio **menor** (14 px contra 26): é isso que torna a DC-01 alcançável ao lado do pino de Itajaí, enquanto um toque largo continua pegando a cidade. O painel mostra o **nome do lugar**, o nível com a idade, **as cotas DAQUELA régua** — não as da cidade, porque em Itajaí os zeros são diferentes (a DC-01 usa 1,16/1,36/1,56 e a DC-10 usa 8/9/10) — e, quando não há cor, **o motivo por extenso**: omitir a razão faria a ausência parecer falta de dado, e aqui o dado existe; o que não afirmamos é a faixa. Um painel por vez, porque dois no mesmo canto se cobrem. A régua em foco ganha anel, como o pino de cidade selecionado.

- [x] **A faixa de MONITORAMENTO existe na tela — Taió deixou de aparecer verde no nível em que a COMPDEC já monitora.** Era a pendência aberta pelo conserto do alarme falso: recusar o vermelho falso tinha deixado Taió em "abaixo da atenção" (verde) entre 5,00 e 7,00 m, faixa que o Plano de Contingência do município chama de **MONITORAMENTO** — e cuja emergência é 9,00 m. Verde era certo sobre a cota e **mudo sobre a fase**. Agora há faixa própria, entre normal e atenção, com **cor, rótulo, velocidade de correnteza e posição na legenda** próprias. **Não é remapear degrau:** mapear `monitoramento` para `atencao` era a opção que o projeto recusou ao gravar os dados — nome de fase não se rebatiza, e chamar de atenção o que a COMPDEC chama de monitoramento afirmaria um aviso que ninguém deu. A cor (`#a3c93a`) é mais clara **além de** mais amarela que o verde, para a diferença sobreviver a quem não distingue verde de amarelo; a correnteza corre a 0,45 (entre 0,35 normal e 0,6 atenção), porque neste mapa a velocidade **significa** o nível e acelerar mais diria um perigo não declarado. Conferido contra a leitura real: Taió a **5,63 m** (04/09, 03:12) sai de `normal` e vira `monitoramento`, com 7,10 → atenção, 8,10 → alerta e 9,10 → emergência intactos. **O que NÃO mudou, de propósito:** o `alerta_cotas.py` continua começando a avisar na **atenção**. O mapa mostra a fase; o Telegram toca no que a COMPDEC declara como aviso — misturar os dois gastaria o alarme numa faixa em que a própria Defesa Civil só observa. `observacao_cota` (Ibirama) e `ativacao_plancon` (Timbó) continuam **sem** pintar: são observação de decreto e gatilho de gabinete, não fase de escala — promovê-las seria o mesmo remapeamento recusado.

- [x] **Gaspar saiu do cinza: a leitura municipal passou a chegar ao site.** Gaspar tinha **cota verificada** (5/6/7 m, do Plano de Contingência, com o PDF no repositório) e **coletor próprio** desde antes — e mesmo assim aparecia cinza e parada no mapa, porque a leitura ia só para `ultimo_gaspar.json`, que o site não lê. É o mesmo elo que faltava a Taió: o coletor existia, o caminho não. Agora `coleta_niveis.py` a traz para o `ultimo.json`, no molde do Asthon e do Taió (fonte à parte, exceção engolida — o cron encadeia com `&&`, e uma tabela municipal fora do ar não pode levar junto a publicação de todas as cidades), respeitando o `robots.txt` como o coletor próprio já fazia. **A escolha da linha é por IGUALDADE, não por semelhança**, e esse é o cuidado central: a mesma tabela publica `RIBEIRÃO BELCHIOR CENTRAL` com **1,68 m** — nível **plausível**, de outro curso — e `PLU. - ALTO GASPARINHO`, cujo nome contém "gaspar". Pego por engano, o Belchior faria Gaspar aparecer **"normal" com 1,68 m enquanto o Açu estivesse em 6 m**: silêncio no lugar de alarme, que é o pior desfecho deste projeto e o único que nada no sistema recusaria (1,68 passa na régua de plausibilidade). Oito testes travam a seleção, entre eles a leitura **real** de 31/08 (3,85 m, que cai em normalidade contra as cotas do Plano) e o falseamento: trocando a igualdade por `"gaspar" in rótulo`, três falham. **Ressalva registrada no código:** o Plano não nomeia o ponto nem publica o zero da régua, então a correspondência é entre duas publicações da mesma Defesa Civil sobre o mesmo rio — Gaspar tem uma régua só no Açu, mas se a Superintendência responder que são pontos diferentes, é o `leitura_da_cidade` que muda.

- [x] **As onze réguas da Defesa Civil de Itajaí viraram pontos no mapa do Monitor.** A foz aparecia como **um** pino azul de "várias réguas" — e os **ribeirões da Murta e do Canhanduba**, onde a enxurrada urbana acontece, não apareciam em lugar nenhum, embora as leituras chegassem frescas a cada quinze minutos. Agora cada régua com coordenada vira um ponto próprio, com o código e o nível ao lado. **A armadilha, e é grave: NOVE das onze têm `alerta_automatico: false`** — são réguas de **estuário**, e o cadastro registra por extenso que a oscilação da maré é maior que a distância até a cota (em 30/08/2026 essa faixa variou **mais de 50 cm em três horas sem enchente nenhuma**). Pintá-las pela cota deixaria o mapa **laranja duas vezes por dia, na maré** — e quem vê isso todo dia aprende a ignorar a cor, inclusive no dia em que ela for verdadeira. Então elas aparecem como **anel vazado**, com o número e a idade, e **sem cor de perigo**: mostrar o número sem a cor não é meia informação, é a informação inteira com a única parte que não sabemos afirmar removida. É a mesma regra que o `alerta_cotas.py` já usava para não tocar o Telegram com a maré — agora ela chega ao mapa. **DC-10 (Limoeiro) e DC-11 (Santa Regina) recebem cor**, pela cota **delas**, porque não têm a ressalva. O tom do anel é o azul-água da família do pino "várias réguas", **fora** da escala verde/amarelo/laranja/vermelho, que é o que separa "aqui tem medição" de "aqui tem perigo". Seis testes em `logica/reguasNoMapa.ts`, um deles contra os **dados reais** (trava que são 11 com coordenada e 9 de maré, e falha se o cadastro mudar em silêncio); o vocabulário de cotas é o mesmo fechado do `faixaDaCidade`, então `monitoramento` não vira vermelho aqui também.

- [x] **O Monitor da bacia ganhou fundo de mapa: Escuro, Satélite e Mapa.** A pendência estava aberta desde 03/09 como opção (b) do `docs/CAMADAS-DE-MAPA.md` — "exige desenhar tiles no canvas **ou** trocar o motor por Leaflet". Resolvida por um terceiro caminho, mais barato: **tiles no próprio canvas, sem Leaflet e sem mexer na projeção**. O que destravou foi medir em vez de supor: a dúvida era se tile Mercator alinharia com a projeção equirretangular do canvas, e alinha — na latitude central as duas têm a **mesma proporção** (o `cos(27°) = 0,89101` do enquadramento é o fator que o Mercator aplica ali), sobrando só a curvatura: **1,20 px de erro máximo num canvas de 900 px** (0,13%), medido na bacia inteira. Cada tile é desenhado na caixa que a própria `projetar` devolve para os cantos dele. **O teste que sustenta é de alinhamento**, não de forma: o pixel onde o mapa desenha Blumenau, Itajaí, Rio do Sul e Brusque tem de cair dentro do tile que geograficamente as contém — e falha se o Mercator virar conta linear (conferido: 14.848 px de desvio). **Escuro continua padrão por função, não por estética:** fundo com textura concorre com as faixas de alerta, e o satélite degrada justamente o dado mais delicado — o cinza "sem leitura" some contra a mata. Por isso sobre imagem entra **contorno escuro sob todos os traços, o cinza inclusive**, e a mancha do mar sai (a imagem já diz onde é água). **Atribuição é condição de licença:** fica visível e troca com a camada, com teste travando que ela vem de `FUNDOS[fundo]` e não de texto fixo; outro teste recusa qualquer URL do Google, cuja licença não permite embutir tiles. Tile que falha some sem derrubar nada (o chão escuro aparece), o cache vive entre renders para não repedir o mosaico a cada tique, e janela absurda devolve zero tiles em vez de travar o navegador numa noite de chuva. **Não foi possível ver com os olhos:** o ambiente de desenvolvimento bloqueia os três hosts de tile, então a verificação visual fica para o GitHub Pages.

- [x] **A régua manual de Indaial parou de ser cobrada como sensor — 15/09/2026.** Era a falha crônica
  que mascarava as outras. A régua dos **fundos da Celesc** não vem de sensor: vem de um **Google Docs
  que a Defesa Civil de Indaial preenche à mão** (vínculo institucional confirmado em 13/09, ver
  `docs/indaial-duas-reguas.md`). A última leitura que chegou é de **12/09 às 22h — o fim da cheia de
  11 e 12/09**: alimentaram durante o evento e pararam quando ele passou, que é como um registro de mão
  se comporta. Só que o `TOLERANCIA_FONTE_MIN` de 120 min foi calibrado na fonte **automática** mais
  lenta que já acompanhamos, então a régua ficava vermelha **duas horas depois de a chuva passar** e
  assim seguia até a cheia seguinte. E vigia sempre vermelho não é só ruído: foi esse vermelho que
  escondeu o aviso de código atrasado e deixou a VPS dois PRs atrás. Agora há `FONTES_MANUAIS`: a fonte
  não é cobrada por frescor, **mas a idade dela sai nos detalhes em toda rodada** — não cobrar não é
  esconder, e quem abre o vigia numa cheia precisa ver que a régua municipal está três dias atrás.
  Quatro coisas **não** mudaram, com teste cada uma: leitura sem horário continua falha (é defeito de
  formato, não silêncio normal); a fonte **sumir** do arquivo continua falha, pela memória rolante; a
  fonte automática parada continua falha; e o site segue recusando pintar leitura com mais de 180 min,
  então ninguém vê os 4,10 m de 12/09 como se fossem de agora. **Indaial não fica cega**: a
  DCSC-00006 (estadual, automática) publica normalmente — outro lugar e outro zero, nunca convertida.
- [x] **O bot responde ao PINO do Telegram, em duas camadas — 16/09/2026.** A pessoa manda a
  localização e recebe, quando existe cota levantada a menos de **300 m**, o ponto mais próximo
  (*"Bartolomeu Pruner — alaga a partir de 7,65 m"*) e, **sempre**, a régua da cidade mais próxima
  dentro de **25 km**, com a mesma resposta do `/nivel`. As duas juntas quando as duas existem: a de
  rua responde o que importa — *a água chega em mim?* —, a da cidade responde a pergunta seguinte,
  que é sempre *e onde está o rio agora*. **O pino era descartado em silêncio**: o laço exigia `text`
  e uma localização não tem `text`, então quem mandava onde estava não recebia nada. **Os 25 km saem
  da bacia**, não de gosto: as 20 cidades distam de 6,2 km (Brusque–Guabiruba) a 29,4 km
  (Taió–Trombudo Central) da vizinha mais próxima; com 25 km o miolo fica coberto e as isoladas não
  fingem cobrir quem está no meio do caminho. Fora do raio a resposta é **"você está fora da área que
  este projeto cobre"** — a régua de uma cidade a 66 km não diz nada sobre o rio ao lado de quem
  perguntou, e oferecê-la seria pior que o silêncio. ⚠️ **A resposta nunca diz "a sua rua"**: diz "o
  ponto levantado mais perto de você", com a distância em metros e a data do levantamento, porque a
  cota é de um **ponto** e quem julga se aquele ponto é a esquina de quem perguntou é quem perguntou.
  Hoje a camada de rua só acende em **Brusque** (348 cotas com coordenada, nov/2023) e **Gaspar**
  (1.615, abr/2020); nas outras 18 cidades não há cota com coordenada e sai só a camada da cidade.
  **O bloco de uma cota foi EXTRAÍDO do `/rua`** (`linhas_de_uma_cota`) em vez de copiado — as quatro
  ressalvas que ele carrega (cota nula, cota máxima, abrigo, `usar_para_aviso: false`) são o que
  impede uma frase assustadora de sair de um número não conferido, e duplicá-las seria repetir na mão
  o erro que o cadastro da rede estadual acabou de custar. A regra do `/rua` de **só comparar cidade
  de UMA régua** vale igual aqui. **Privacidade:** a coordenada é usada e não é gravada — o bot não
  registra conteúdo de mensagem, e localização não podia inaugurar um log. 17 testes.
- [x] **Boletim da EPAGRI conferido e RECUSADO como fonte de nível — 16/09/2026.** Chega por e-mail
  todo dia (n° 161 em 16/09) com o resumo dos níveis da bacia. Não entra: o corpo não traz números
  (a tabela fica num PDF em `ciram.epagri.sc.gov.br`), a cadência é diária contra os 10 min que já
  temos, e — o que decide — **a própria EPAGRI desautoriza os valores**. O de 16/09 classifica
  **Rio do Sul – Novo** em `ATENÇÃO` e ressalva na mesma linha que a estação *"não passa por
  manutenção desde junho de 2025, portanto, os valores de atenção podem não refletir adequadamente
  os níveis reais de cotas"*. É o mesmo junho de 2025 da resposta ao ofício C5: a manutenção da rede
  telemétrica inteira parou a pedido da ANA e ela está sendo desmobilizada. **A armadilha é de
  leitura** — quem vê "ATENÇÃO: Rio do Sul" e não lê o parêntese conclui que o Açu está subindo lá,
  e a nossa DCSC-00013 não acusava nada naquele dia. ⚠️ A ressalva **não** foi pendurada em registro
  nenhum nosso: a EPAGRI chama de "Rio do Sul – Novo" a estação **83270000** e o cadastro usa a
  **83300200** com o mesmo nome — dois códigos, um nome, e escolher seria inventar. A divergência de
  nov/2023 em `enchentes.json` segue intacta, por ser anterior a junho de 2025. O que fica é o
  relógio: o boletim ainda estava vivo em 16/09, e a carta C5 diz que ele acaba quando as estações
  forem removidas. Ver `docs/RESPOSTA-EPAGRI-C5-2026-09-09.md`.
- [x] **O teto de 30 dias da fonte manual foi MEDIDO e descartado — 16/09/2026.** A versão anterior
  punha um limite: "acima de 30 dias não está quieta, está abandonada". O documento de Indaial foi lido
  inteiro (57 datas) e o número não sobreviveu: os intervalos entre eventos são de **44, 45, 147, 172 e
  568 dias**. Trinta dias teriam gritado **cinco vezes** só nesse trecho — alarme falso, que é o que a
  mudança existia para evitar. E o buraco de **568 dias** diz mais que "o número está baixo": o
  documento passou **dezoito meses parado e voltou a ser alimentado**, então o silêncio dele não informa
  nada sobre ele estar vivo. Não existe limiar de idade que separe "quieta" de "abandonada" nesta fonte,
  e um teto qualquer seria número inventado com cara de medida. O teto saiu; a idade continua saindo nos
  detalhes, por maior que seja. ⚠️ **O que fica descoberto, dito com todas as letras:** se a Defesa
  Civil de Indaial parar de usar o documento, nada acusa. O prejuízo é limitado — a régua automática da
  cidade segue publicando e o site recusa pintar leitura velha —, mas a escala municipal (3 / 4 / 5,5 m)
  só existe nessa fonte. **O mecanismo certo, não construído:** cobrar a fonte manual apenas **quando o
  rio está alto**. "Está subindo e ninguém alimentou o documento" é sinal; "não choveu e ninguém
  digitou" não é. Isso precisa de um limiar de nível, e portanto de decisão sobre qual régua o dispara.
  Achado de brinde: o documento tem erros de digitação no acervo antigo (`03/11/2033`, `30/10/2033`), o
  que confirma a decisão de 12/09 de **não importar o histórico inteiro** dele.
- [x] **Falha crônica não mascara mais falha nova no vigia — 15/09/2026.** Investigando por que a VPS
  ficou dois PRs atrás sem ninguém ser avisado, a resposta foi outra: **não existe deploy automático**
  (o `deploy.sh` é comando manual e o cron roda os coletores de `/opt` sem `git pull`), e o
  `avaliar_versao` **viu** e escreveu a linha certa. Quem falhou foi o aviso. O estado era **um
  booleano só para o vigia inteiro** (`falhando`), e a regra era "já falhava? só de 6 em 6 horas" —
  então um problema NOVO que chega com outro aberto **entra mudo**, porque não houve transição
  `ok → falha`. O vigia já estava vermelho por Indaial parada e Gaspar sumida, e o código atrasado
  virou mais uma linha no detalhe de um alerta sobre outro assunto. Agora o `Diagnostico` carrega a
  **chave** da checagem (`coleta`, `bruto`, `mapa_alarme`, `versao`) e o `deve_avisar` avisa na hora
  quando uma chave nova aparece, mantendo o silêncio de 6 h para as que já estavam abertas. A
  identidade é a chave, não o motivo: o motivo carrega minutos que mudam a cada rodada, e usá-lo
  faria toda rodada parecer novidade. **Segundo defeito no mesmo caminho:** a linha do `git pull`
  era presa ao `so_versao`, então aparecia com um problema e sumia com dois — some justamente quando
  a pessoa tem mais coisa na cabeça. A manchete continua escolhida por prioridade (coleta ganha do
  deploy), mas o conserto sai sempre que o código está atrasado. Granularidade por estação dentro da
  coleta ficou **de fora de propósito**: numa cheia as fontes piscam, e avisar a cada piscada ensina
  quem opera a ignorar o vigia. Doze testes novos, e a regra antiga foi rodada lado a lado com a
  nova sobre o cenário real para provar a diferença (antiga: não avisa; nova: avisa).
- [x] **O vigia passou a ver o deploy que não desembarcou.** Achado em 04/09/2026: o fio de Taió funcionava na mão e nunca chegava ao site. A causa não era o código — a VPS tem **dois checkouts**, e `crontab -l` mostra o cron da coleta rodando de **`/opt/enchentes-vale-itajai`** enquanto o trabalho manual acontecia em `/root`. Um `git pull` no segundo não muda nada no primeiro, e o teste feito à mão passa, dando a impressão de que o conserto está no ar. **O vigia não pegava, e não por bug:** ele compara cada coleta com a ANTERIOR, então enxerga régua que **sumiu** e é cego para régua que **nunca chegou** — um deploy que não desembarcou não perde nada, logo não acusa nada. Já tinha acontecido antes: o comentário do `ULTIMO_NIVEL_SC` registra o vigia cego por 13 h "na migração pro /opt". Agora `saude_coleta.avaliar_versao()` mede a distância do checkout até `origin/main` e **falha quando está atrás**, dizendo quantos commits e em qual diretório. **Falhar em CONFERIR nunca vira "atrasado"**: sem rede, sem git ou fora de um checkout, o veredito é ok com a ressalva no detalhe — alarme falso de deploy ensina a ignorar o alarme verdadeiro de cheia. E a **manchete do aviso muda**: com a coleta viva e só o código atrasado, o Telegram diz "🚚 O código no ar está atrasado" com o `git pull` do diretório certo, em vez de "🛠 A coleta de nível parou", que mandaria procurar defeito onde não há. Sete testes, com um git de mentira. **Atenção ao ler o README:** a linha do cron do vigia aqui embaixo cita `/root`, e a da coleta na VPS usa `/opt` — conferir sempre com `crontab -l`, que é a fonte de verdade.

- [x] **Taió chegou à tela: nível da cidade e o estado das comportas da Barragem Oeste.** O coletor existia desde 03/09 e **não tinha caminho até o site** — não estava no cron, não era importado pelo `coleta_niveis.py` e não era levado pelo `publicar_tempo_real.sh`. Agora o `coleta_niveis.py` o chama no molde do Asthon (fonte à parte, falha engolida: uma API municipal fora do ar **não pode** derrubar a publicação de todas as cidades, porque o cron encadeia com `&&`), e o publicador leva o `ultimo_taio.json` junto. O **nível** entra no `ultimo.json` e vira faixa de verdade — a régua do Centro é a que as cotas do Plano da COMPDEC descrevem, então sai com `usar_para_cota: true`, ao contrário do bruto estadual. As **comportas** não cabem em `leituras` (não são nível de rio) e vão no arquivo próprio: é o único dado de **operação de barragem** da bacia, e o JICA aponta a ausência dele como a causa de a previsão de Rio do Sul não funcionar. **Dois defeitos achados no caminho:** (1) com `set -euo pipefail`, um `[ -n "$X" ] && …` com X vazio na ÚLTIMA linha do grupo que monta a árvore faz o publicador **morrer antes de publicar, calado** — `bash -n` não pega, porque a sintaxe está correta; era risco latente com o `ultimo_nivel_sc.json` (que existe sempre na VPS) e viraria pane real com o de Taió, que só passa a existir depois da primeira coleta boa; (2) o `--seco` anunciava só o `serie-recente.json`, então o ensaio calava sobre três dos quatro arquivos. O novo `scripts/teste_publicar_tempo_real.py` roda o publicador de verdade num repositório de mentira, com e sem os opcionais, e **falha** se o `:` sumir. O `alerta_cotas.py` foi conferido e **já estava certo**: o `faixa_de` dele percorre um vocabulário fechado, então `monitoramento` não dispara Telegram — o lado Python já fazia o que o TypeScript passou a fazer no conserto anterior. **Falta a UI das comportas:** o arquivo vai ao ar e ninguém o lê ainda.

- [x] **O mapa deixou de gritar EMERGÊNCIA na fase mais branda de cinco cidades.** Achado em 04/09/2026 ao conferir por que tanta cidade aparece cinza. `faixaDaCidade` tomava a cota mais alta **alcançada** entre TODAS as chaves de `cotas_m` e mandava **todo nome desconhecido para a cor mais forte**. Como cada cidade guarda, além das fases, marcas que **não são gatilho**, o resultado reproduzido era: **Taió 5,05 m** (`monitoramento`) → vermelho, **Ibirama 3,05 m** (`observacao_cota`) → vermelho, **Lontras 9,25 m** (`seguranca_observada`) → vermelho, **Timbó 5,05 m** (`ativacao_plancon`) → vermelho, **Trombudo Central 8,76 m** (`inundacao_historica`) → vermelho. Taió mede o tamanho do erro: o Plano da COMPDEC chama 5,00 m de **monitoramento** e a emergência dele é **9,00 m** — quatro metros acima; a leitura real de 03/09 (5,25 m), que a home da Defesa Civil de Taió pintava de **amarelo**, sairia **vermelha** no nosso mapa. **O `estacoes.json` já dizia o contrário, em quatro cidades** — *"que o código ainda não desenha"* (Taió), *"chave que o código NÃO desenha"* (Lontras e Timbó), *"não dispara aviso nenhum"* (Trombudo Central): a intenção estava escrita no dado e era **falsa no código**. O conserto é um **vocabulário fechado** de chaves que pintam (`atencao`, `alerta`, `inundacao`, `emergencia`), aplicado **só na cor**; cidade sem nenhuma delas fica **cinza** — não verde, que leria como seguro, e não vermelha, que inventaria aviso que a Defesa Civil não deu. **Não é rebaixamento de risco:** a escala verdadeira continua inteira (Taió 7,10 atenção · 8,10 alerta · 9,10 emergência, travado por teste) e o número segue na tela pelo `NivelAoVivo`, que escreve *"acima da cota de monitoramento"* com o nome que a fonte deu. **Por que só apareceu agora:** o defeito estava latente porque nenhuma dessas cidades tem leitura que possa virar faixa — todas cinzas. Quem o acordaria é o coletor de Taió, que grava `usar_para_cota: true` e volta a funcionar no mesmo branch. A lacuna que fica (Taió "normal" entre 5,00 e 7,00 m) está em **Pendências**.

### Sessão de 04/09/2026

- [x] **Áreas de drenagem do JICA Vol. III-A — e a divergência muda de dono.** Entraram em `data/hidraulica.json` (bloco `areas_drenagem`): bacia total 14.933,2 km², seis sub-bacias e dezenove estações. **O achado não é a tabela, é o conflito que ela resolve:** o repo registrava as áreas das barragens como "JICA × API estadual" (Oeste 1.042 × 851; Sul 1.273 × 1.164). O Vol. III-A traz **851,2 e 1.165,4** — ou seja, **concorda com a API estadual a menos de 0,2% e discorda do próprio JICA Vol. II**. A divergência é INTERNA AO JICA, e o Vol. II é o lado isolado. Isso importa porque a `chuva_equivalente_mm` é armazenamento ÷ área: a da Oeste sai **79,7 mm** pelo Vol. II e **97,5 mm** pelo Vol. III-A — 22% de diferença num número que o repo usa para explicar por que aquela barragem enche. As três delimitações ficam gravadas lado a lado, e o validador passou a **abortar** se a nota sumir ou se alguém "corrigir" uma área em silêncio. Traz junto um número que fala direto com a previsão a jusante: **Rio do Sul 5.041 km² → Indaial 11.276 km²**, a área mais que dobra (Hercílio 3.354 + Benedito 1.500) — menos da metade da água que passa em Indaial veio de Rio do Sul, que é a razão quantitativa de esse par correlacionar mal.

- [x] **O projeto cresceu para além do eixo: Lontras, Timbó, Rio dos Cedros e Trombudo Central.** Quatro cidades com cota levantada entraram — cada uma no lugar que a **evidência** sustenta, não todas do mesmo jeito. **Lontras é tronco**, entre Rio do Sul e Ascurra, por duas fontes independentes: o JICA 2011 (Tabela 3.6.2) lista os trechos "confluência do Norte → jusante de Lontras" e "Lontras → Rio do Sul", e o levantamento municipal a descreve como jusante imediato de Rio do Sul — a obra estadual leva o nome do trecho. Foi a primeira mudança na `tronco_sequencia` desde que ela existe, e obrigou a renumerar `ordem_no_ramo` de seis cidades. **Timbó (Rio Benedito) e Rio dos Cedros são afluentes laterais**: o Benedito desagua perto de Indaial (AIBH + JICA), e o Rio dos Cedros desagua no Benedito — o PLANCON de Timbó monitora "o Benedito OU o Cedros", o que confirma que os dois chegam lá. **Trombudo Central entrou SEM posição na árvore**, de propósito: a fonte diz em que rio a cidade está, mas não onde esse rio encontra o eixo, e aqui não se inventa o lado — a tela a mostra em "Outros pontos", com a nota de que ainda não tem posição, em vez de fingir uma. **As cotas seguiram a mesma régua de honestidade:** só Rio dos Cedros tem escala de três fases, e ela mapeia uma a uma (o "alarme" do plano virou nosso `emergencia`, preservando posição e força). O 9,20 m de Lontras é **número de imprensa** e ficou em `seguranca_observada`; o 5,00 m de Timbó é **gatilho de ativação do gabinete**, não faixa de aviso, e ficou em `ativacao_plancon`; o 8,71 m de Trombudo é **marca histórica** e ficou em `inundacao_historica`. Nenhuma dessas três chaves é desenhada pelo código, então nenhuma pinta cor que a COMPDEC não declarou. Todas com `cotas_verificado: false`. **O validador pegou um conflito real no caminho:** Timbó estava ao mesmo tempo na árvore e em `afluentes_monitorados`, o mecanismo antigo para "tem régua mas não é elo do eixo" — ele abortou com "escolha um lugar só". Timbó saiu da lista antiga, e a observação da JICA que vivia lá (o pico de Timbó ocorre JUNTO com o de Rio do Sul, porque a chuva cai na sub-bacia do Benedito) foi levada para a cidade, não perdida. Conferido no navegador: cada uma das quatro caiu na seção certa do diagrama, sem erro de página.

- [x] **27 testes meus não estavam rodando no CI — e nada ficava vermelho.** O CI executa cada arquivo **direto** (`python3 teste_x.py`), não por descoberta. Quando o bloco `if __name__ == "__main__"` fica no MEIO do arquivo, ele roda no import e as classes definidas ABAIXO dele nunca chegam a existir. Foi o que fiz duas vezes nesta sessão, anexando classes ao fim de arquivos que já tinham o bloco: `teste_validar_dados.py` rodava **9 de 30** e `teste_coleta_gaspar.py` **38 de 44**. Entre os órfãos estavam os seis da coerência da chuva de Gaspar e os vinte e um do validador — testes que eu apresentei como proteção e que não protegiam nada. Descoberto por acaso, comparando a contagem das duas formas de rodar. O `ci.yml` já dizia a regra em comentário: *"um teste que não roda na CI é um teste que não existe"*. Agora existe `teste_todos_os_testes_rodam.py`, que confere as duas coisas: nenhuma classe depois do bloco `if __name__`, e **a contagem da execução direta igual à da descoberta** em todo arquivo — este segundo pega qualquer jeito de esconder teste, não só o do `__main__`. O total que o CI roda foi de **855 para 882**.
- [x] **Os dados hidráulicos do JICA em `data/hidraulica.json`.** Declividade por trecho (o trecho mais íngreme, **1/85**, fica no MEIO da bacia; o quase plano, **1/20.000**, é o de baixo — é o argumento físico contra interpolar a janela por distância), capacidade de vazão por cidade (**Rio do Sul 1.220 m³/s e Itajaí 2.000–3.000, ambos ~5 anos**, os pontos frágeis; Indaial 5.700, >50 anos, o mais folgado), as três barragens (a Oeste enche com **80 mm** de chuva sobre a bacia dela, metade do que a Norte precisa — por isso verteu em 2001 e 2010), os três pontos de curva-chave de 2008 e a divisão **2/3 canal × 1/3 curso antigo** do Mirim. **Três ressalvas da auditoria foram gravadas junto, não omitidas:** as áreas de drenagem das barragens **divergem** entre JICA e API estadual (delimitações diferentes — as duas ficam lado a lado, e há teste exigindo isso); o próprio JICA traz intervalos diferentes para Gaspar em figuras diferentes, que não se fundem; e o retorno de **8.400 anos** para 2008 **não foi confirmado** na fonte, então não foi gravado — o validador recusa se ele voltar como VALOR, mas permite citá-lo na prosa com a ressalva (o primeiro guarda que escrevi proibia a string e acusava o próprio texto que avisa para não gravar). **Achado de projeto:** a divisão do Mirim NÃO entrou em `_topologia`, porque é a presença desse campo que faz o validador tratar o rio como ramificado — o Mirim é fila, e teria quebrado inteiro. Há teste travando essa decisão.

- [x] **`coleta_taio.py`: o nível de Taió e o ESTADO DAS COMPORTAS da Barragem Oeste — a única fonte de comportas da bacia.** O relatório da JICA (2011, seção 4.2.2) aponta essa ausência como **a causa** de a previsão de Rio do Sul não funcionar: *"DEINFRA, the operator of the Oeste dam and Sul dams… has not recorded and informed the outflow discharges from the dams"*. A API municipal de Taió (Uniparking, **sem autenticação**) não dá vazão — ninguém dá — mas dá `comportasAbertas: "N de 7"`, que é o proxy operacional mais próximo e o que separa os dois regimes da Oeste: **retendo** (amortece a chuva de montante) e **vertendo** (a água passa direto). Correlação calibrada num regime subestima o outro, e é provável parte das correlações fracas no Alto Vale. Junto vem o nível do Centro, que fecha a lacuna de a cabeceira do Oeste só ter barragem. **A armadilha que o coletor existe para evitar:** o mesmo JSON traz `nivelCentro` (~5 m, a cidade) e `montante` (~17 m, o reservatório) — e a régua de plausibilidade do projeto **não pega** essa troca, porque 17,2 m cabe na faixa 0–25 m que ela aceita, enquanto a emergência de Taió é 9,00 m. Um coletor que lesse o campo errado pintaria emergência todo dia. A separação é estrutural, com teste travando. Outro cuidado: **não se converte fuso** aqui, ao contrário do coletor da Asthon — `dataUltimaAtualizacao` já vem em horário de Brasília, que é o contrato do `medido_em`; converter "para garantir" jogaria a idade 3 h fora. Dezoito testes contra a leitura real de 03/09 salva em `data/brutos/`, incluindo que `"0 de 7"` é dado BOM (barragem retendo) e não ausência, que `"8 de 7"` é recusado, e uma conferência cruzada: os 5,25 m caem na faixa de monitoramento do Plano — que é a cor que a home da Defesa Civil mostrava naquele instante. **Rodado contra o host na VPS (04/09) — e achou um bug do projeto inteiro, não de Taió:** a API respondia HTTP 400 com corpo vazio e sem `Content-Type`, assinatura de recusa na borda, antes da aplicação. O `curl` da mesma VPS respondia 200, o que fazia a linha de comando "provar" que estava tudo bem enquanto o coletor falhava. A causa era o nosso `USER_AGENT`: cabeçalho HTTP é ASCII, o `requests` codifica em **latin-1**, e o "ó" de "repositório" saía como o byte solto `0xF3` — inválido em UTF-8. O `curl`, num shell UTF-8, mandava dois bytes e passava. O teste que separou as três formas do mesmo caractere fechou o caso: UTF-8 dois bytes → 200, latin-1 um byte → **400**, só ASCII → 200. O `USER_AGENT` perdeu o acento e `scripts/teste_comum.py` trava o ASCII, na string e no byte que sai no socket. Valia para os **onze** scripts que importam de `comum.py`: as outras fontes toleravam o byte inválido, a de Taió não.

- [x] **A Tabela 7.5.1 da JICA EXISTE — e a "sobreposição" era mistura de períodos de retorno.** A questão que eu tinha deixado em aberto ontem foi resolvida na fonte: a tabela está no **Volume III-A (Hydrology), p. A-80**, com o título *"Largest Discharge Peak Time from each City, by Return Period"*, cobrindo as doze cidades; os três números do Volume II são o **resumo** dela. Ou seja, a recusa da reestruturação por interpolação estava certa e pelo motivo certo — as intermediárias têm tempo de fonte. **Mas o meu diagnóstico também estava errado, e do mesmo jeito:** eu comparei o 10 h de Indaial com o 7 h de Blumenau e conclui "sobreposição, não contradição". Os dois são de **colunas diferentes** — 10 h é o cenário de 5 anos, 7 h é o de 25/50. A regra correta não é "sobreposição é tolerável", é **nunca comparar célula de um período de retorno com outra**. Conferido célula a célula de onde saiu cada trecho gravado: os dois que "atravessam colunas" são exatamente as duas faixas afirmadas (7–10 e 14–17). **Segunda correção, esta no validador que escrevi ontem:** ele ABORTAVA quando o montante passava do máximo do jusante, sob a premissa de que é fisicamente impossível. Não é — nas colunas de 25 e 50 anos **Blumenau pica antes de Indaial** (+7 h contra +8 h), porque o Rio Benedito entra em Indaial e adianta o pico de baixo. Manter como erro **rejeitaria dado oficial verdadeiro**; virou aviso, e o aviso passou a nomear as três causas possíveis (mistura de coluna, afluente no meio, dado errado) em vez de sugerir defeito. A matriz ficou no `_meta` com a evidência declarada: as células vêm de auditoria interna, **não** de leitura direta do PDF — o que as sustenta é reproduzirem, uma a uma, seis valores já gravados por caminhos independentes.
- [x] **Gaspar: as duas fontes oficiais discordam, e a divergência ficou registrada em vez de escolhida em silêncio.** O Plano de Contingência (PDF no repositório, p. 25) põe a atenção em **5,00 m**; a legenda da estação no site da Defesa Civil põe a normalidade **abaixo de 6,00 m**. São do mesmo município e se contradizem na fronteira 5–6 m — meu enquadramento de ontem ("duas apresentações, não duas verdades") foi generoso demais. Adotado o **5,00 m**, que avisa mais cedo, com o 6,00 m gravado em `cotas_divergencias` com fonte, data e o porquê. O custo de escolher o outro lado é medido, não retórico: a primeira rua alaga a **6,20 m**, então a atenção a 6,00 deixaria **20 cm** de margem contra 1,20 m — e há teste travando a margem em pelo menos 1 m. Registrado também o **gatilho composto** da legenda (atenção por nível OU chuva acima de 6 mm), que só acrescenta aviso, com a explicação de por que ainda não dá para implementá-lo.

- [x] **Quatro cidades saíram de "sem cota nenhuma" para faixas oficiais: Taió, Ibirama, Ilhota e Indaial.** Chegou um levantamento de 41 municípios; ele foi tratado **fonte a fonte**, não em bloco. Entraram as quatro com documento nomeável: **Ibirama** é a mais forte — PLAMCON homologado por **decreto** (nº 5.431/2024, publicado no DOM/SC): observação 3,00 / atenção 3,50 / emergência 4,00 m. **Taió**: Plano de Contingência da COMPDEC, jan/2026 — monitoramento 5,00 / atenção 7,00 / alerta 8,00 / emergência 9,00 m. **Ilhota**: PLANCON 2025/2028 v016 — atenção 9,20 / alerta 10,00 / emergência 10,50 m. **Indaial**: 6,00 m, o único número que a COMPDEC publica. **As quatro com `cotas_verificado: false`**, porque nenhum dos PDFs está em `data/brutos/` e os domínios são inalcançáveis daqui — diferente de Gaspar, cujo PDF está no repositório e tem script que reconfere. **A regra que guiou o mapeamento:** nome de fase não se rebatiza. Taió tem CINCO fases para os nossos quatro nomes, e empurrar tudo um degrau faria a tela chamar de "atenção" o que a COMPDEC chama de monitoramento — afirmar um aviso que ninguém deu. O piso de 5,00 m ficou em `monitoramento`, e o de Ibirama em `observacao_cota`. Ilhota é o caso oposto: quatro fases para quatro nomes, uma a uma, então "prontidão" virou `alerta` — muda o nome, preserva a **posição e a força**, que é o que protege quem lê. **Indaial recebeu a ressalva mais dura:** os 6,00 m não são faixa de aviso, são o nível em que doze vias JÁ alagam; está gravado como `atencao` porque é o único número que existe, mas a observação diz com todas as letras que não é aviso prévio, é o começo — mesma situação de Brusque. **Ascurra foi RECUSADA:** a fonte é um post de Instagram da Prefeitura, e a escala (8,5–10,8 m) destoa de Indaial (6 m) e Rio do Sul (4,5–6,5) a ponto de o próprio levantamento avisar para não pintar sem confirmar a régua. Defeito achado e corrigido no caminho: o bot listava chave nova **no fim**, então "Monitoramento 5,00 m" saía depois de "Emergência 9,00 m" — uma escada que sobe e desce. As duas fases novas entraram em `ORDEM_COTAS` e ganharam rótulo. Cinco testes travam as cotas de Taió, inclusive contra o remapeamento de um degrau e contra emergência acima do maior pico conhecido (12,40 m em 2023). Os 41 levantamentos ficaram em `docs/cotas-municipais/`.

- [x] **O validador passou a conferir o MÊS entre cidades do tronco — e achou 1911.** A cheia desce o Açu em **7 a 10 h** (Rio do Sul → Blumenau), então duas cidades do tronco que registram o mesmo evento registram no mesmo mês com folga de sobra. Mês diferente não é imprecisão: são eventos distintos, ou uma data está errada. Nos dados reais, **1911 é o único desalinhado dos 8 anos compartilhados** — Rio do Sul em maio, Blumenau em 02/10, cinco meses de diferença; os outros 7 batem. Isso reposiciona a pendência: não é uma série com datas ruins, é **um registro isolado**. Três decisões que evitam alarme falso: a comparação é por **mês**, não por dia (a série de Rio do Sul é quase toda de precisão mensal — exigir o dia recusaria dado bom); o teste é "existe **algum** evento de jusante no mesmo mês", não "todos batem" (Blumenau tem 113 registros, vários por ano, e uma cheia de montante casa com UMA delas); e só entram cidades **do tronco** — cabeceira e afluente entram de lado, e comparar mês com elas afirmaria uma fila que a topologia nega. Vira **aviso, nunca erro**: a data pode estar certa e ser evento distinto, e quem decide é a fonte. Sete testes, incluindo que ano sem registro a jusante não conclui nada (ausência de dado não é desalinhamento) e que data só com ano é ignorada.

- [x] **O gráfico de picos passou a dizer que a régua não mede a encosta — o aviso que faltava sobre 2008.** O gráfico ordena enchentes por metro de rio, e o Vale tem um contraexemplo enorme: **novembro de 2008 é o 32º maior pico de Blumenau** nos nossos 113 registros, com **31 enchentes mais altas acima** (1880 marcou 17,10 m; 2008, 11,52 m) — e foi o evento mais letal da história da região. O motivo já estava no nosso próprio dado, na palavra da Defesa Civil de Blumenau: *"as mortes vieram sobretudo dos deslizamentos"*. Só que essa nota vivia dentro do `<details>` fechado, na coluna Fonte, entre 113 linhas — quem olhava o gráfico via a barra de 2008 mais baixa que a de 1983 e concluía "evento médio". **Era a conclusão exata que este projeto existe para não deixar acontecer.** Agora o aviso fica logo abaixo do gráfico, em vermelho (as outras ressalvas são âmbar: elas dizem que um número pode estar deslocado, esta diz que a lista inteira pode levar a pessoa a subestimar o que mais matou). O exemplo concreto — data, cota e posição — é **calculado dos dados em tela**, não escrito à mão, então acompanha a série. Duas decisões de honestidade: o aviso é **do gráfico, não de cada ponto**, porque marcar só os eventos cuja nota fala de deslizamento faria a AUSÊNCIA da marca dizer "aqui não houve" — e não sabemos isso de evento nenhum, já que não temos série de deslizamento; e um evento de encosta que também seja o pico mais alto **não** vira exemplo, porque aí não há inversão a denunciar. Seis testes na lógica pura, um deles travando que a nota de 2008 continua no `enchentes.json` — o aviso lê a fonte, não inventa.

- [x] **A chuva de Gaspar passou a ser conferida — e três estações não fecham.** O coletor de Gaspar lia as seis janelas de chuva e **nunca conferia se elas fechavam**; a checagem existia só no coletor de Itajaí. Agora vale para os dois, pela **mesma função** — `incoerencias()` ganhou o parâmetro `ordem` em vez de uma segunda cópia, porque regra duplicada é regra que diverge, e é sempre a cópia esquecida que passa a aceitar lixo. O que apareceu não é hipotético: na página real salva no repositório, **três pluviômetros da "DC. GASPAR" publicam `chuva atual` de 42, 100 e 108 mm com a última hora em ZERO**. Se aquilo tivesse caído agora, a última hora não poderia marcar zero — o campo não é chuva atual naquelas linhas, seja lá o que for. Isso importa porque a **atenção de Gaspar dispara com chuva acima de 6 mm**: um gatilho apoiado nesse campo alarmaria todo dia, e alarme falso ensina a pessoa a desligar o aviso justamente antes da noite em que ele importaria — o dano que o `alerta_cotas.py` existe para evitar. O dado incoerente **não é apagado**, só marcado (`chuva_coerente` + `chuva_incoerencias`), no mesmo vocabulário do resto da coleta. Seis testes, incluindo que janela ausente **não** conta como zero (buraco não é chuva zero) e um que trava o achado contra a página real: se a fonte se corrigir, o teste cai e a descoberta é revisitada. Achado que destrava o resto: a **régua oficial do rio** — a que a legenda do `/estacao/ver/21` descreve — sai **coerente**, então é nela que o gatilho por chuva vai se apoiar quando a ambiguidade da coluna for resolvida.

- [x] **Duas "correções" recebidas foram CONFERIDAS NA FONTE E RECUSADAS — as duas piorariam o aviso.** Chegaram como documentos de sessão, com ar de resolvido; a fonte primária desmente ambas. **(1) Gaspar 5/6/7 "está errado", trocar por 6/7 sem faixa de alerta.** Não está errado: o `data/brutos/gaspar-plano-de-contingencia.pdf`, item 4.2.3, p. 25, define **quatro** faixas — `0–5 normalidade · 5–6 atenção · 6–7 alerta · >7 resposta` —, `scripts/conferir_gaspar_plano.py` refaz a conferência (as 26 vias do quadro batem ao centavo) e há teste travando `{5.0, 6.0, 7.0}`. A legenda do site é a **vista operacional simplificada** do mesmo documento, não uma segunda verdade. Aplicar moveria a atenção de 5,00 para 6,00 m: o site avisaria **um metro mais tarde**, e a primeira rua alaga a 6,20 m. **(2) Reestruturar o `transito.json` por âncoras + interpolação**, sob a premissa de que "as cidades intermediárias não têm tempo medido". Elas têm: a Tabela 7.5.1 da JICA, gravada no `_meta`, dá valor para **todas** as do tronco, **é monotônica sozinha**, e os seis trechos gravados batem com ela no **máximo**, um a um. A proposta substituiria valor de fonte publicada por interpolação linear nossa — cuja premissa (velocidade constante) o próprio documento admite ser falsa — no horário que o morador lê. Os dois documentos entraram em `docs/` **com um aviso de verificação no topo**, para que uma sessão futura não os "aplique": guardar o documento sem guardar a conferência é como o erro volta.
- [x] **Validador de monotonia da janela de chegada — separando sobreposição de contradição.** A ideia veio do `JANELA-DE-CHEGADA.md` e é boa; a implementação compara o que de fato é **impossível** (`min_montante > max_jusante`, sem atribuição de tempos que satisfaça as duas janelas) e deixa a **sobreposição** como aviso. A diferença não é sutil: hoje a janela de Blumenau começa 3 h antes da de Indaial, que fica acima — mas 10 ≤ 10, então existe mundo consistente, e é o que o hidrograma afirma (as duas na mesma hora). Tratar isso como defeito é o que empurra alguém a trocar dado de fonte por interpolação. A busca de caminho **repete a do site** (`caminho()` do `transito.ts`: direto quando existe, senão busca em largura), porque validar um percurso que a tela não usa aprovaria dado que a tela mostra errado. Quatro testes travam as duas regras, o empate no limite e a paridade com a busca do site.
- [x] **Achados de 03/09 registrados como pendência acionável** (os que a fonte não contradiz): o gatilho **composto** de Gaspar (atenção por nível **ou** chuva > 6 mm — único na bacia, e só acrescenta gatilho), a quebra de **1986** na régua de Gaspar pela retificação do canal (Santos & Pinheiro, 2002 — nunca comparar pico pré e pós), os **dois regimes** da Barragem Oeste (retendo × vertendo, que quebra correlação calibrada num só), o portal de **Taió** não explorado, a exportação das cotas de rua de **Rio do Sul** pelo próprio site, e a **correlação Blumenau↔Gaspar do CEOPS/FURB**, que é a previsão a jusante já feita por quem tem a série completa. Os dois conjuntos de dados mais valiosos — 69 picos históricos e 28 abrigos com cota, de Gaspar — **não puderam ser importados: os arquivos não vieram nos envios** e o site é inalcançável deste ambiente.

### Sessão de 03/09/2026

- [x] **A coordenada de onde NASCE o Itajaí-Açu: `-27.2160314, -49.6483391`, em Rio do Sul.** A topologia canônica já afirmava o fato (as duas cabeceiras se juntam em Rio do Sul, verificado em OSM/Overpass); faltava o **ponto**. Ele saiu do traçado que a Defesa Civil de Rio do Sul publica pela API Asthon — e saiu mais forte do que se esperava: os três traçados (Itajaí do Sul, Itajaí do Oeste e Itajaí-Açu) **terminam/começam no MESMO vértice, ao dígito**, distância 0,0 m. A junção é **declarada pela topologia da fonte**, não inferida por nós medindo aproximação — e o novo `scripts/achar_confluencia_cabeceiras.py` **recusa** justamente por isso se o vértice deixar de ser compartilhado, em vez de devolver "o ponto mais próximo", que seria inventar precisão que a fonte não deu. **Conferência independente que fecha o caso:** o rumo de chegada de cada cabeceira bate com a geografia que o projeto tinha por OUTRA fonte — o Itajaí do Sul chega pelo **sul** (vem de Ituporanga), o Itajaí do Oeste pelo **oeste** (vem de Taió). Rumo trocado também é recusa: significaria arquivo com nomes trocados ou topologia nossa errada, e nenhuma das duas se resolve gravando. Nove testes, quase todos de **recusa** (traçado ausente, vértice solto, rumo errado, traçado gravado ao contrário, idempotência da gravação), mais a checagem de que a longitude encurtada pelo cosseno da latitude não faz um deslocamento norte-sul parecer leste-oeste no paralelo 27. O que **não** mudou: a cobertura do arquivo segue curta demais para virar traçado de mapa (10,6 km no Sul, 9,9 km no Oeste) — continua em `data/brutos/`, e a pendência de completar pelo Overpass segue aberta.
- [x] **Seletor de fundo no mapa de manchas: Escuro (padrão), Satélite e Mapa.** Implementa `docs/CAMADAS-DE-MAPA.md` na tela onde o ganho é maior e o esforço menor — a de Itajaí, que já usa Leaflet. O padrão continua **escuro por função**: qualquer fundo com textura concorre com a mancha, que é o dado da tela. Três pontos que não são detalhe: (1) **pane próprio** (`createPane('fundo')`, zIndex 180) — sem ele a troca exigiria `bringToBack()`, que joga a camada nova para trás das tiles antigas que o Leaflet mantém no DOM, e a tela não muda; (2) a **atribuição vive colada na URL** e troca junto com a camada, inclusive no crédito do rodapé, que antes creditava o OpenStreetMap fixo e ficaria **errado** com o satélite ligado — atribuição é condição de licença das três fontes; (3) sobre satélite o contorno da mancha vai a 1,4 px `#04141f` e o preenchimento a 0,72 de opacidade, porque o azul translúcido de 0,6 px some contra telhado e mata. Trocar de fundo **não rebaixa o GeoJSON** (até 651 kB por evento): repinta com `setStyle`. A escolha fica em `localStorage` dentro de `try/catch`, e a tela abre no padrão quando vier vazio ou bloqueado. **Nada de Google Maps/Earth** — a licença não permite embutir tiles em site próprio. Conferido no navegador a 320 px: as três camadas montam a URL certa (a do Esri com o `{z}/{y}/{x}` invertido, verificado contra a do CARTO no mesmo ponto), a atribuição troca nos dois lugares, o padrão abre em escuro, a preferência sobrevive ao recarregamento, os botões têm `aria-pressed` e foco visível de 2 px por teclado, e o seletor fica **acima** do mapa, sem cobri-lo. **As tiles em si não foram vistas:** os domínios de mapa estão bloqueados no ambiente de desenvolvimento — o que a própria especificação previa —, então o que se conferiu foi a URL, não a imagem.
- [x] **Guia "Monitor": a bacia INTEIRA em tela cheia, alta definição.** Nova aba `/monitor` que desenha **Itajaí-Açu + Itajaí-Mirim juntos** (e os afluentes, quando existirem no pacote) num `<canvas>` só, ocupando a largura toda, com `devicePixelRatio` até 3 e botão de tela cheia. O motor de desenho foi **extraído** para `web/src/logica/mapaMotor.ts` (compartilhado com o mapa de um rio) e `construirCena` passou a aceitar **vários rios**. Camadas, todas ligadas ao dado real (nunca ao instantâneo do `.md` de referência): faixa por régua + correnteza, **mar/maré** na foz, **chuva** recente por cidade (gota azul com mm), **idade** de cada leitura, **legenda** sempre visível. Toque numa cidade abre o cartão + atalho para a tela do rio; acesso por teclado/leitor via botões fora da vista; não é alerta oficial (199 na tela).
- [x] **Onda descendo até o mar + reprodução das 24 h.** Uma **onda** (crista azul-água) varre cada rio da nascente à foz — direção e movimento do "a água desce para o mar", por cima do leito colorido, sem afirmar nível (a faixa segue sendo o sinal; no cinza a crista é fraca). E uma **reprodução (playback 24 h)** no monitor: um play + barra que roda as últimas horas e **recolore o mapa** pela faixa de cada cidade naquele instante (via `serie-recente.json`, a leitura ATÉ o instante — nunca a futura); é o MEDIDO, não previsão; no passado a chuva some e ao fim volta ao vivo. Vale também no mapa de um rio (`/acu`, `/mirim`). `prefers-reduced-motion` congela tudo.
- [x] **Mar na foz, colorido pela maré (escala própria, nunca a de cheia).** Na foz do mapa (Itajaí, a leste), o `<canvas>` passou a desenhar o **MAR**, tingido pela **maré** numa escala **azul separada** das faixas de cheia. É uma distinção de segurança: **maré alta não é cheia** — as réguas do estuário são `alerta_automatico: false` porque a oscilação da maré é maior que a distância até a cota —, o que a maré alta faz é **travar o escoamento** do rio. `estadoMareAgora` (`web/src/logica/mare.ts`, com testes) lê a tábua (`data/mare-itajai.json`) e diz se a maré **sobe ou desce agora** e a que altura do ciclo; o azul segue a altura e um chip mostra "Mar · Maré subindo/baixando". **A tábua está vazia hoje**, então o mar aparece **cinza, "maré: sem dado"** — nada é estimado; acende quando `scripts/coleta_mares.py` preencher a tábua. Vale nas telas `/acu` e `/mirim` (as duas terminam em Itajaí).
- [x] **Mapa do rio virou um `<canvas>` animado (estudo do protótipo Grok, pedido "animação moderna bem intuitiva").** O mapa geográfico do rio deixou o Leaflet e passou a ser desenhado num `<canvas>` próprio: o mesmo traçado do OSM (`data/rios/*.geojson`) pintado por trecho na cor da faixa da cidade **a montante** (a mesma regra do diagrama), agora com a **correnteza animada** descendo no sentido do rio e **mais rápida onde o nível está mais alto** — a animação **significa o nível**, não enfeita. Trecho sem régua que o pinte fica **cinza e parado** (`VEL_FAIXA['sem-dado'] = 0`): não se anima uma água que não se mede. O sentido do fluxo é orientado pela espinha montante→jusante (os ways do OSM não vêm todos na ordem do rio), e a geometria pura ficou isolada e testada em `web/src/logica/mapaCanvas.ts` (projeção, orientação, trecho, movimento das setas). Extras: altura do mapa ajustada à proporção da bacia, **rótulos com anticolisão** (na foz amontoada, o nome da faixa mais grave ganha o espaço; o omitido reaparece no toque), `prefers-reduced-motion` congela o movimento, e botões fora da vista dão acesso por teclado/leitor de tela. **Honestidade preservada:** cor é faixa na régua da cidade, **nunca metro entre cidades**; o aviso de fonte segue na tela. **Ressalva medida:** o **Leaflet continua no pacote** porque o **mapa de manchas** de Itajaí (`MapaManchas`) depende dele (o fundo de ruas é essencial ali) — então a economia da dependência **não se realiza** enquanto aquele mapa não mudar; o ganho real é que `/acu` e `/mirim` **deixaram de baixar o Leaflet** (o chunk do mapa do rio caiu de ~160 kB para ~10 kB).

### Sessão de 01/09/2026 (durante uma cheia real na bacia)

- [x] **Tela do rio no estilo Kikikuru (JMA) — os quatro itens do brief, ver `docs/kikikuru.md`.** O rio deixou de ser pontos soltos e virou linha colorida por trecho, no diagrama linear e num **mapa geográfico** novo (Leaflet + traçado do OpenStreetMap em `data/rios/*.geojson`, ODbL): cada trecho ganha a cor da faixa da cidade **a montante**, encaixando as cidades no traçado por uma espinha montante→jusante. A **cor é ação, não enfeite**: cada faixa traz a frase que remete à Defesa Civil. Entraram também a **linha do tempo de 24 h** por cidade (`LinhaDoTempo`, gráfico da régua com as cotas como faixas, lê `serie-recente.json`) e a **reprodução da onda descendo** (`AnimacaoOnda`: um play que, a cada instante, pinta cada cidade pela faixa **dela** naquele momento — reprodução do que foi MEDIDO, nunca previsão; cinza onde não há leitura fresca). O **zoom troca a informação** (nomes das cidades só de perto; tocar numa cidade abre as cotas de rua e o abrigo dela), e no **desktop** o mapa fica numa coluna fixa à esquerda com os dados rolando à direita — no celular segue coluna única, o mapa sob o botão. A projeção de chegada a jusante já existia (`PainelSePicoAgora`) e foi apontada, não duplicada.
- [x] **Blumenau parou de sumir atrás de "várias réguas" — bug visto NA cheia.** A leitura primária (página de Itajaí, que veio velha) e o resgate do AlertaBlu (fresco) são a **MESMA régua** (ANA 83800002, mesmo zero); o site as tratava como duas, avisava que "não se comparam" e **escondia que Blumenau estava em inundação**. `leituraDaCidade` passou a agrupar por régua (`resgate_de ?? estacao`, o mesmo critério do vigia): primária + resgate colam numa régua só e vale a mais fresca. Só devolve "sem nível único" quando há réguas **distintas de verdade** (Itajaí, onze zeros diferentes). Quatro testes travam os dois lados.
- [x] **`data/faixas.json`: fonte única dos textos das faixas — e o site deixou de recomendar ação.** Os textos de faixa saíram do código para um JSON que o site lê (não podem mais divergir do canon). E aplicou-se o rigor da regra de responsabilidade: o site **descreve** a faixa e **remete** ("Siga a Defesa Civil", "ligue 199"), nunca recomenda ação. Caíram "Prepare o que levar", "procure lugar seguro" e "Fique atento e confira a cota da sua rua". Varredura de toda a interface: nenhuma outra recomendação sobrou (o que parecia — "Procure a sua rua" é rótulo de busca; "não espere… para sair de área de risco" é disclaimer — remete ao uso da tela ou à autoridade).
- [x] **Série das últimas 48 h publicada (`serie-recente.json`).** O navegador só tinha o `ultimo.json` (um instante); a série acumulada em ndjson é matéria-prima gitignorada, só na VPS. Agora `coleta_niveis.py` recorta as últimas horas de **nível** por rio e cidade e `publicar_tempo_real.sh` leva o arquivo junto do `ultimo.json` no branch `tempo-real`. É a base do slider e da animação. Só nível (chuva é outra grandeza); `medido_em` em hora de Brasília, sem fuso.
- [x] **Vidal Ramos com nível ao vivo (Asthon) — 11ª cidade coberta.** A cidade era uma das dez sem nível. `scripts/coleta_asthon.py` pega Vidal Ramos por **lista fechada de `station_id`** (barragem, altitude e cota copiada de Rio do Sul ficam de fora, como `analisar_asthon.py` já dizia), converte o `last_reading_at` de **UTC → Brasília sem fuso** na entrada, e é fiado em `coleta_niveis.py` no molde do resgate do Blumenau (falha nunca derruba a coleta). Confirmado ponta a ponta na VPS. **Sem cota de referência ainda**, então mostra o nível com a idade à vista e a faixa fica **cinza** — mostra, nunca dispara.
- [x] **Classificação da estação estadual de Gaspar (`DCSC-00005`) precisada.** A metadados do GraphQL estadual **declara** sensor de rio (`rio_nivel.value=true`), então não é pluviômetro puro; mas o **valor** de nível veio nulo em 3/3 observações — na prática publica só chuva. Os docs deixaram de dizer só "publica chuva, não régua" (que negava o sensor) e passaram a dizer as duas metades; a estação **não** entra em `estacoes.json`, porque registrar uma régua que nunca devolveu número seria cobertura aparente.

- [x] Scaffold do site (React + Vite + TypeScript strict) com as quatro telas e leitura direta dos JSONs de `data/`.
- [x] Diagrama linear do rio com cotas, fontes de tempo real e tempo de trânsito entre cidades.
- [x] Gráfico de picos históricos por cidade, com cor por confiança e tabela de fontes.
- [x] Lógica de previsão empírica com as travas de segurança descritas acima, coberta por 22 testes.
- [x] `scripts/validar_dados.py` e CI rodando validação, testes e build a cada push.
- [x] **Token do Telegram não vaza mais para o log.** Eram três caminhos, todos reproduzidos antes do conserto: o `erro na rodada` do laço principal, o aviso de falha ao registrar o menu, e — o pior — `--uma-vez`, que deixava o traceback do Python subir com a URL inteira. O token viaja no caminho da URL (`/bot<token>/getUpdates`), então qualquer erro de rede o carrega. Agora tudo passa por `notificador.sem_segredo()`, que apaga o token configurado **e** o que estiver entre `/bot` e a próxima barra — o que protege também log antigo, de antes de uma troca de token. 19 testes novos, incluindo uma guarda que lê o fonte e cobra a limpeza em todo `print` e `return` que leve um erro para fora.
- [x] **As três camadas do ArcGIS de Itajaí baixadas e analisadas.** `scripts/baixar_itajai_arcgis.py` trouxe do serviço público da Prefeitura, sem navegador, as 10 camadas de inundação, os 5.237 pontos cotados e os 110 polígonos de terreno. As contagens bateram com o previsto até nos detalhes. A análise devolveu **dois "não" e um "sim"**: não trocar as nossas manchas pelas do ArcGIS (mesma geometria, atributo derivado a mais, e perderíamos a licença MIT declarada); não mostrar o terreno sujeito a inundação (38,7 ha contra 7.086 ha da mancha de 1983 — 183 vezes menos que o nome promete); e sim à área atingida por evento, que três camadas publicam e confere com a geometria: 1983 = 7.086 ha, 1984 = 7.015 ha, 2001 = 3.425 ha.
- [x] **Tocar num ponto do mapa de Itajaí diz em quais enchentes ele ficou dentro da área atingida.** É a metade do "meu ponto" que não depende de referência altimétrica nenhuma — um fato sobre polígonos que já estavam no repositório, verdadeiro ou falso, não estimado. A outra metade (responder em metros) continua bloqueada, e o porquê está em `docs/tela-itajai.md`. "Nenhuma mancha" não vira "não alaga": a resposta negativa sai com a ressalva de que o levantamento cobre o que foi mapeado. Dez testes na lógica pura, incluindo o buraco de polígono e o vértice na altura exata do ponto.
- [x] **As cotas de Blumenau conferidas contra o PDF oficial — e o abrigo de cada rua.** Os 1.938 pontos de Blumenau tinham entrado por imprensa, em `confianca: media`. O PDF da Secretaria Municipal de Defesa Civil (111 páginas, 2.034 registros) chegou, e o cruzamento pelo mesmo ponto de cada rua deu **1.891 de 1.891 batendo ao centavo, zero divergências, deslocamento mediano 0,00 m**. As conferidas subiram para `alta`; **nenhum número mudou** — a operação confirma, não corrige. O PDF ainda traz o que a imprensa não trazia: **o abrigo de cada rua**, com código, que chegou a 2.018 dos 2.042 registros e agora sai no site e no bot logo abaixo da cota. A cota diz que é hora de sair; o abrigo diz para onde. Mais 104 pontos que só o PDF tem entraram. Blumenau: 1.938 → 2.042.
- [x] **Cotas de rua de Gaspar: 23 → 1.618, com `confianca: alta`.** O KML da Defesa Civil de Gaspar chegou com a mesma armadilha do de Brusque — uma conversão pronta que já gravava tudo como `referencia: "régua"`, sem evidência nenhuma. `scripts/analisar_kml_gaspar.py` testou a afirmação com o mesmo instrumento que recusou a camada de 2011 de Brusque, e desta vez ela passou por dois caminhos independentes: as **4 ruas em comum com o nosso cadastro batem todas ao centavo, e sempre no menor valor da rua** (em Brusque eram 4 de 13, com nove divergindo até 2,3 m), e as **duas listas que o estudo do CEOPS publicou saem na ordem certa e separadas** (medianas 6,63 m e 7,07 m, P por acaso = 0,0014), sem que nada no arquivo diga a que grupo cada rua pertence. O importador refaz a análise antes de gravar e recusa se o veredito mudar. Dezoito registros sem número foram substituídos pelas cotas oficiais; os cinco com número ficaram, porque são eles a prova de escala. Na época Gaspar seguia **sem cota em `estacoes.json`**, e os números respondiam "a partir de quanto minha rua alaga" sem disparar aviso; as faixas da régua chegaram depois, pelo Plano de Contingência (ver o item das cotas de régua de Gaspar, em Pendências).
- [x] **Cotas de rua de Brusque: 27 → 377, com `confianca: alta`.** O KML original do My Maps chegou e resolveu o que a conversão anterior tinha perdido: cada marcador da camada de 2023 traz o **nome** (a cota da régua) e a **lâmina d'água** medida em 17/11/2023, e os dois somam **8,96 m** — o pico daquele dia — em **338 dos 344 pontos** que publicam lâmina, ao centímetro. Não é inferência sobre a fonte, é aritmética contra um pico conhecido, e `scripts/importar_cotas_brusque.py` a refaz a cada execução e **recusa a importação inteira** se ela deixar de fechar. Seis pontos ficaram de fora por a própria conta não fechar — quando os dois números da fonte discordam não dá para saber qual está errado. A camada de 2011 segue recusada, e `scripts/teste_analisar_kml_brusque.py` foi **apertado**, não afrouxado. Achado junto: um ponto da Av. Beira Rio alaga a 3,76 m, 1,04 m antes da cota de atenção da cidade.
- [x] **Lista de Rio do Sul completa e conferida contra segunda fonte.** Duas leituras independentes da tabela oficial — a nossa, do portal (554 ruas, `alta`), e a transcrição da NSC Total (545 ruas, `media`) — batem em **538 de 538 ruas em comum, ao centavo, com zero divergências**. A conferência achou a rua que faltava: **Visconde de Cairu, 19,01 m**, que não é grafia de nenhuma outra. Rio do Sul fecha em **555**, que é o total que o portal declara. Refazível com `scripts/conferir_rio_do_sul_nsc.py` (16 testes).
- [x] Série histórica do relatório documental incorporada: 116 registros (97 de Blumenau desde 1852, 9 de Rio do Sul, 8 de Brusque, Taió e Timbó), cada um com fonte, confiança e divergências.
- [x] Eixo do Itajaí-Açu completo em `transito.json` a partir do estudo JICA, incluindo Ituporanga, Apiúna e os trechos entre Blumenau e a foz.
- [x] Painel de maré na tela da foz, com coletor da tábua oficial e cálculo de sizígia.
- [x] Nível ao vivo no site, com selo de idade e recusa de calcular chegada a partir de leitura velha.
- [x] Site publicado no GitHub Pages, com os dados validados antes de cada publicação.
- [x] **554 cotas por rua de Rio do Sul**, da tabela oficial da Defesa Civil — dez vezes tudo que havia. A tabela viaja dentro do pacote da aplicação do portal; o importador (`scripts/importar_cotas_rio_do_sul.py`) confere o `robots.txt` antes, mescla sem tocar em outra cidade e é idempotente. Duas cotas que a fonte publica abaixo do nível normal do rio entraram com `usar_para_aviso: false` — aparecem na busca com a ressalva e não movem alarme, pelo mesmo motivo das réguas de estuário de Itajaí. A tabela saiu do pacote inicial do site: com dez vezes mais dado, ele ficou menor (310 → 285 kB).
- [x] Cotas oficiais das onze réguas de Itajaí e da de Ilhota (Plano de Contingência da COMPDEC, v17), com as nove de estuário travadas contra aviso automático — e **visíveis na tela e no bot**: antes o site dizia "cotas de referência não levantadas" e o `/cotas` dizia "ainda não foram levantadas" para duas cidades cujas cotas estão publicadas. Os ribeirões da Murta e da Canhanduba aparecem na tela da foz; no painel `/rios` do bot cada um entra no rio em que deságua — **Murta no Itajaí-Açu, Canhanduba no Itajaí-Mirim** (conhecimento local, 02/09/2026; a confirmar no mapa de bacia do Plano da COMPDEC). Seguem réguas de estuário, sem aviso automático.
- [x] Registro das 14 estações de tempo real com o título exato da fonte, pronto para receber a cota de cada régua.
- [x] Bot de consulta no Telegram (`/nivel`, `/chuva`, `/previsao`, `/cotas`, `/rios`), com o encadeamento de trânsito amarrado ao do site por um gabarito compartilhado.
- [x] Chuva acumulada por cidade (1 h / 12 h / 24 h / 48 h), agregando os pluviômetros e recusando leitura que não fecha.
- [x] Aviso por Telegram quando um rio cruza cota, e vigia que percebe a coleta morrendo — ver **Avisos** abaixo.
- [x] Caminho completo para registrar cheias novas: coleta acumulada em formato enxuto, extração de picos com data e hora, e calibração dos tempos de descida a partir deles.

- Monitor municipal de Ascurra: `/municipal/ascurra` abre o mesmo mapa canvas do monitor regional, com indicadores locais, zoom, fundos e tela cheia. Dados e fontes ficam em `/municipal/ascurra/dados`. Polígonos de Ascurra e correspondência entre mancha e régua continuam pendentes; o traçado não representa área inundada.

- Ascurra: quatro setores oficiais de risco de inundação CPRM/2015 integrados como referência estática ao monitor. A relação entre manchas e cotas atuais continua pendente.

- Carta de suscetibilidade SGB/Ascurra (março de 2026) referenciada em Dados e histórico. Alturas da legenda relativas à água regular não são cotas da DCSC-00003; vínculo para seleção automática de manchas ainda pendente.

- AlertaBlu: corrigida cadeia TLS com intermediário Sectigo e raízes padrão, mantendo validação de domínio e certificado. Após merge, atualizar a VPS e testar `python3 scripts/coleta_alertablu.py`; política de resgate e horários permanecem iguais.

Chuva no monitor: o coletor estadual agora solicita h012 e inclui Ascurra, Timbó, Rio dos Cedros e Lontras pelos códigos já conferidos no cadastro de nível. A API aceitou a consulta em 11/09/2026. Após merge, atualizar a VPS e executar coleta_niveis.py e publicar_tempo_real.sh para preencher as novas janelas. Não há estimativa de chuva onde não existe leitura.

- Indaial: régua estadual DCSC-00006 identificada no monitor, separada da régua municipal dos fundos da Celesc; [conferência](docs/indaial-duas-reguas.md).
- Gaspar: estação 21 como alternativa à tabela; legenda atual 5/7 m e histórico público extraídos. Ver [endpoints e limites](docs/gaspar-estacao21-endpoints.md). Requer deploy do coletor na VPS.

- Blumenau: cartas FURB 2025 de 8–18 m no monitor, separadas dos eventos históricos; pino sem cor após duas horas. Conferência em docs/fontes-cheias-2026-09-12.md.

- **Concluído (12/09/2026):** recuperação dos níveis municipal e estadual pela API pública do GitHub quando o CDN retorna erro; carimbos preservados durante falha temporária. Rótulos distinguem várias réguas e instrumentos estaduais. Diagnóstico e pendência de Gaspar: [docs/reguas-sem-leitura-2026-09-12.md](docs/reguas-sem-leitura-2026-09-12.md).

- **Concluído (12/09/2026):** ponte de Gaspar pelo PC via SSH, com identidade e validade verificadas e integração à coleta normal da VPS. [Operação](docs/gaspar-ponte-pc.md). O transporte não renova a idade da medição municipal.

- **Concluído (12/09/2026):** ondas e correnteza compartilham autorização por trecho; cinza pode indicar apenas sentido ilustrativo, sem classificação. Direção incerta e aproximação ao estuário permanecem paradas. [Regras e limites](docs/ondas-neutras.md).

### Ondas nos meandros (13/09/2026)
A animação acompanha curvas sem exigir avanço de cada vértice na espinha.
Permanece o bloqueio conservador da foz; ver `docs/ondas-neutras.md`.

- Ondas ilustrativas habilitadas no trecho de Brusque no Mirim; segmentos
  atribuídos à cidade da foz continuam parados (`docs/ondas-neutras.md`).

### Referência visual DC-11 no monitor
O traçado do Açu a jusante de Santa Regina usa a faixa da DC-11, sem
transferir níveis ou cotas aos demais pinos. Limite cartográfico aproximado
pela espinha do mapa; não é mancha de inundação. Sem faixa válida fica cinza;
na reprodução histórica a referência não é aplicada. Mirim, canais e mar
continuam independentes.

### Açu até a foz — 13/09/2026
Removido o bloqueio visual em Ilhota. A espinha de movimento do Açu
se prolonga até a extremidade leste do traçado cadastrado, sem alterar
a espinha de cores, a referência DC-11 ou as réguas. Movimento ilustrativo
constante: a corrente real pode variar com a maré. Canais sem orientação
permanecem parados. Esta regra substitui o limite anterior em Ilhota.

Auditoria de 13/09/2026: comparadores e monitor usam um vocabulário compartilhado de cotas operacionais, sem marcas históricas ou administrativas. As faixas de Ibirama ficam pendentes de vínculo com a régua; Apiúna está cadastrada sem fonte ao vivo ativada. Detalhes em `docs/auditoria-cotas-operacionais-2026-09-13.md`.

O panorama de `alerta_cotas.py --seco` conta apenas leituras com horário válido e dentro da janela de atualização, usando a mesma seleção do disparador. Fontes antigas aparecem como aviso bloqueado, sem impedir a avaliação das demais réguas.

Correção da PR #327: DC-01, DC-07, DC-08 e DC-09 voltam às cotas adotadas do PLANCON v17, conforme a auditoria de 19/09/2026. Os valores capturados no portal em 13/09 ficam como divergência documental; avisos automáticos continuam bloqueados. Ver `docs/cotas-itajai-portal-2026-09-13.md`.
