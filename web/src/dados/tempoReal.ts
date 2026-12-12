/**
 * Busca a última leitura de nível publicada, em tempo de execução.
 *
 * Por que não vem do build: o site é estático, e um número embutido no pacote
 * tem a idade do último deploy. Numa cheia isso é inútil — e pior que inútil,
 * porque parece atual. A leitura é buscada quando a página abre.
 *
 * De onde vem: `scripts/coleta_niveis.py` grava `data/tempo-real/ultimo.json`
 * na máquina que coleta, e `scripts/publicar_tempo_real.sh` publica esse
 * arquivo no branch `tempo-real` do repositório. O `raw.githubusercontent.com`
 * serve com CORS aberto, então a página busca direto de lá, sem servidor
 * próprio no meio.
 *
 * Falhar aqui é normal e previsto: sem rede, sem coleta rodando ou com o
 * branch ainda inexistente, a tela simplesmente não mostra nível ao vivo. Ela
 * nunca inventa um.
 */
import { useEffect, useState } from 'react'
import { deBrasilia } from '../logica/tempoReal'
import { buscarPublicacao } from './publicacao'
import { ouvirAtualizacao } from './atualizar'

const PADRAO =
  'https://raw.githubusercontent.com/haohmarusc-glitch/enchentes-vale-itajai/tempo-real/ultimo.json'

/** Dá para apontar para outra fonte sem recompilar o código, via .env do Vite. */
// `import.meta.env` só existe sob o Vite; o runner de teste importa este
// módulo direto. Sem a guarda, o arquivo nem carrega fora da build.
export const URL_TEMPO_REAL = import.meta.env?.VITE_URL_TEMPO_REAL || PADRAO

/** Depois disso a página desiste: melhor sem número que travada esperando. */
const TEMPO_LIMITE_MS = 8000

export interface LeituraAoVivo {
  /** Código de estação com vínculo documental às cotas. */
  codigo?: string
  estacao: string
  rio: string | null
  cidade: string | null
  nivel_m: number
  /** Instante da medição. Null quando a fonte não publicou o horário. */
  medidoEm: Date | null
  /**
   * Título da régua PRIMÁRIA, quando esta leitura é um resgate (backup) dela.
   * Blumenau tem primária (página de Itajaí) e resgate (AlertaBlu) da MESMA
   * régua ANA 83800002 — os dois têm o mesmo zero e são a mesma régua. Sem
   * este campo, o site as via como duas réguas e escondia o nível atrás de
   * "várias réguas". O vigia já junta as duas por aqui (`resgate_de`).
   */
  resgateDe: string | null
  /**
   * A leitura entrou sem a conferência que a regra pede. Hoje só a PADKND de Blumenau, quando o AlertaBlu não
   * responde (`conferencia: "sem_alertablu"`, decisão do Jefferson de 12/12/2026). A tela diz isso.
   */
  semConferencia?: boolean
}

/** Janelas de acumulado publicadas pela fonte. Ela NÃO publica 6 h. */
export interface MilimetrosPorJanela {
  min10: number | null
  h1: number | null
  h12: number | null
  h24: number | null
  h48: number | null
}

export interface ChuvaAoVivo {
  estacao: string
  rio: string | null
  cidade: string | null
  mm: MilimetrosPorJanela
  medidoEm: Date | null
  /**
   * As janelas são encaixadas, então o acumulado tem de ser não-decrescente.
   * Quando a fonte publica série que não fecha — e ela publica —, isto vem
   * `false` e a tela mostra o problema em vez do número.
   */
  coerente: boolean
  incoerencias: string[]
}

export interface EstadoTempoReal {
  /** Falha de transporte/JSON; permite conservar o último dado sem renovar carimbos. */
  falhaEntrega?: boolean
  fonteItajaiOk?: boolean

  situacao: 'carregando' | 'ok' | 'indisponivel'
  leituras: LeituraAoVivo[]
  chuva: ChuvaAoVivo[]
  /**
   * Falso só quando a COLETA da chuva falhou.
   *
   * Lista vazia com isto verdadeiro é "a fonte não publica pluviômetro nesta
   * cidade"; com falso é "não conseguimos buscar". As duas coisas apareciam
   * iguais na tela — e, no meio de uma chuva, "sem pluviômetro" lê-se como
   * "não está chovendo".
   */
  chuvaOk: boolean
  /** Quando a coleta rodou (não é quando o rio foi medido). */
  coletadoEm: Date | null
  fonte: string | null
}

const RE_SEM_FUSO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/

function leituraValida(bruta: unknown): LeituraAoVivo | null {
  if (typeof bruta !== 'object' || bruta === null) return null
  const l = bruta as Record<string, unknown>

  const nivel = typeof l.nivel_m === 'number' ? l.nivel_m : Number.NaN
  // Nenhuma régua da bacia chega perto de 25 m; fora disso não é nível de rio.
  if (!Number.isFinite(nivel) || nivel <= 0 || nivel >= 25) return null
  if (typeof l.estacao !== 'string' || l.estacao.trim() === '') return null

  let medidoEm: Date | null = null
  if (typeof l.medido_em === 'string' && RE_SEM_FUSO.test(l.medido_em)) {
    const d = deBrasilia(l.medido_em)
    medidoEm = Number.isNaN(d.getTime()) ? null : d
  }

  return {
    // `codigo` (ex.: DCSC-00003) identifica a régua quando a leitura vem da rede
    // estadual com cota própria; é por ele que referenciaAscurra.ts sabe que o
    // back-end já mandou a mesma régua e não a duplica.
    ...(typeof l.codigo === 'string' && l.codigo.trim() !== '' ? { codigo: l.codigo } : {}),
    estacao: l.estacao,
    rio: typeof l.rio === 'string' ? l.rio : null,
    cidade: typeof l.cidade === 'string' ? l.cidade : null,
    nivel_m: nivel,
    medidoEm,
    resgateDe: typeof l.resgate_de === 'string' ? l.resgate_de : null,
    ...(l.conferencia === 'sem_alertablu' ? { semConferencia: true } : {}),
  }
}

const JANELAS = ['min10', 'h1', 'h12', 'h24', 'h48'] as const

function mm(bruto: unknown): number | null {
  if (typeof bruto !== 'number' || !Number.isFinite(bruto)) return null
  // Chuva negativa não existe. O recorde brasileiro em 24 h fica bem abaixo de
  // 1000 mm; acima disso é defeito de sensor, não temporal.
  if (bruto < 0 || bruto > 1000) return null
  return bruto
}

function chuvaValida(bruta: unknown): ChuvaAoVivo | null {
  if (typeof bruta !== 'object' || bruta === null) return null
  const c = bruta as Record<string, unknown>
  if (typeof c.estacao !== 'string' || c.estacao.trim() === '') return null

  const cru = (typeof c.mm === 'object' && c.mm !== null ? c.mm : {}) as Record<string, unknown>
  const valores = Object.fromEntries(
    JANELAS.map((j) => [j, mm(cru[j])]),
  ) as unknown as MilimetrosPorJanela
  if (JANELAS.every((j) => valores[j] === null)) return null

  let medidoEm: Date | null = null
  if (typeof c.medido_em === 'string' && RE_SEM_FUSO.test(c.medido_em)) {
    const d = deBrasilia(c.medido_em)
    medidoEm = Number.isNaN(d.getTime()) ? null : d
  }

  const incoerencias = Array.isArray(c.incoerencias)
    ? c.incoerencias.filter((i): i is string => typeof i === 'string')
    : []

  return {
    estacao: c.estacao,
    rio: typeof c.rio === 'string' ? c.rio : null,
    cidade: typeof c.cidade === 'string' ? c.cidade : null,
    mm: valores,
    medidoEm,
    // Ausência do campo NÃO vale como "coerente": só o `true` explícito vale.
    coerente: c.coerente === true && incoerencias.length === 0,
    incoerencias,
  }
}

/** O `fetch`, injetável para o teste rodar sem rede. */
export type Transporte = (url: string, init: RequestInit) => Promise<Response>

export async function buscarTempoReal(
  sinal?: AbortSignal,
  transporte: Transporte = (url, init) => fetch(url, init),
): Promise<EstadoTempoReal> {
  const vazio: EstadoTempoReal = {
    situacao: 'indisponivel',
    leituras: [],
    chuva: [],
    chuvaOk: true,
    coletadoEm: null,
    fonte: null,
  }

  try {
    const corpo: unknown = await buscarPublicacao(URL_TEMPO_REAL, sinal, transporte)
    if (typeof corpo !== 'object' || corpo === null) return vazio

    const dados = corpo as Record<string, unknown>
    const leituras = Array.isArray(dados.leituras)
      ? dados.leituras.map(leituraValida).filter((l): l is LeituraAoVivo => l !== null)
      : []
    if (leituras.length === 0) return { ...vazio, fonteItajaiOk: dados.fonte_itajai_ok !== false }

    const coletado =
      typeof dados.coletado_em === 'string' ? new Date(dados.coletado_em) : null

    const chuva = Array.isArray(dados.chuva)
      ? dados.chuva.map(chuvaValida).filter((c): c is ChuvaAoVivo => c !== null)
      : []

    return {
      situacao: 'ok',
      fonteItajaiOk: dados.fonte_itajai_ok !== false,
      leituras,
      chuva,
      // Ausente = arquivo antigo, de antes da marca existir. Nesses, lista
      // vazia sempre significou "sem pluviômetro", então o padrão é verdadeiro:
      // só o `false` explícito diz que a coleta falhou.
      chuvaOk: dados.chuva_ok !== false,
      coletadoEm: coletado && !Number.isNaN(coletado.getTime()) ? coletado : null,
      fonte: typeof dados.fonte === 'string' ? dados.fonte : null,
    }
  } catch {
    // Rede fora, CORS, JSON quebrado: a tela segue sem nível ao vivo.
    return { ...vazio, falhaEntrega: true }
  }
}

/**
 * Uma busca, com o seu próprio limite de tempo.
 *
 * Existe separada do hook para poder ser testada sem DOM — e é aqui que morava
 * o defeito: o controle era criado UMA vez, ao montar a tela, com um
 * `setTimeout(abort, 8 s)` que nunca era cancelado no sucesso. Aos 8 segundos
 * o sinal virava abortado para sempre, e a busca de 5 em 5 minutos reusava o
 * mesmo sinal: a página mostrava o nível ao abrir e o perdia na primeira
 * atualização, sem voltar enquanto ficasse aberta.
 */
export async function buscarComLimite(
  limiteMs: number = TEMPO_LIMITE_MS,
  transporte?: Transporte,
  registrar?: (c: AbortController) => void,
): Promise<EstadoTempoReal> {
  const controle = new AbortController()
  registrar?.(controle)
  const limite = setTimeout(() => controle.abort(), limiteMs)
  try {
    return await buscarTempoReal(controle.signal, transporte)
  } finally {
    clearTimeout(limite)
  }
}


/** Busca uma vez ao abrir a página, e a cada `intervaloMin` enquanto ela ficar aberta. */
export function useTempoReal(intervaloMin = 5): EstadoTempoReal {
  const [estado, setEstado] = useState<EstadoTempoReal>({
    situacao: 'carregando',
    leituras: [],
    chuva: [],
    chuvaOk: true,
    coletadoEm: null,
    fonte: null,
  })

  useEffect(() => {
    let vivo = true
    // Um controle POR BUSCA.
    //
    // Havia um só, criado ao montar, com `setTimeout(abort, 8 s)` que nunca era
    // cancelado no sucesso: aos 8 segundos o sinal era abortado para sempre, e
    // a busca de 5 em 5 minutos reusava esse mesmo sinal. Ou seja, a página
    // mostrava o nível ao abrir e o PERDIA na primeira atualização, sem voltar
    // enquanto ficasse aberta. Quem deixa a tela aberta durante a chuva é
    // exatamente quem mais precisa dela.
    const emVoo = new Set<AbortController>()

    const buscar = async () => {
      let meu: AbortController | null = null
      const novo = await buscarComLimite(TEMPO_LIMITE_MS, undefined, (c) => {
        meu = c
        emVoo.add(c)
      })
      if (meu) emVoo.delete(meu)
      if (vivo) setEstado(anterior => novo.falhaEntrega
        ? { ...anterior, situacao: 'indisponivel', falhaEntrega: true }
        : novo)
    }

    void buscar()
    const relogio = setInterval(() => void buscar(), intervaloMin * 60_000)
    // "Atualizar as leituras" (chat): antecipa a próxima busca, sem mudar o intervalo.
    const pararDeOuvir = ouvirAtualizacao(() => void buscar())

    return () => {
      vivo = false
      clearInterval(relogio)
      pararDeOuvir()
      for (const c of emVoo) c.abort()
    }
  }, [intervaloMin])

  return estado
}

/**
 * TODAS as leituras de uma cidade naquele rio, sem eleger nenhuma.
 *
 * Itajaí tem onze réguas com zeros diferentes, e `leituraDaCidade` desiste —
 * corretamente, porque não existe "o nível de Itajaí". A consequência era a
 * cidade da foz, que recebe os dois rios, ficar SEM NÚMERO na tela enquanto o
 * dado existia. Aqui elas saem lado a lado, cada uma com o seu nome, para a
 * tela mostrar sem somar nem escolher.
 *
 * Quem precisa de UM número — a previsão a jusante e a busca "minha rua" —
 * continua usando `leituraDaCidade` e continua desistindo. Isso é a REGRA
 * BLOQUEANTE do CLAUDE.md, item 4.
 */
export function leiturasDaCidade(
  estado: EstadoTempoReal,
  rioId: string,
  cidadeId: string,
): LeituraAoVivo[] {
  return estado.leituras
    .filter((l) => l.rio === rioId && l.cidade === cidadeId)
    .sort((a, b) => a.estacao.localeCompare(b.estacao))
}

/**
 * TODAS as leituras de uma cidade, de qualquer rio ou ribeirão.
 *
 * `leiturasDaCidade` filtra por rio porque a maioria das telas é de um rio só.
 * Itajaí não é: ela recebe o Açu, o Mirim e dois ribeirões, e as onze réguas
 * dela estão espalhadas por esses quatro cursos. Pedir por rio devolveria um
 * terço da cidade — e a tela da foz existe justamente para olhar a cidade
 * inteira.
 */
export function leiturasDaCidadeEmTodosOsRios(
  estado: EstadoTempoReal,
  cidadeId: string,
): LeituraAoVivo[] {
  return estado.leituras
    .filter((l) => l.cidade === cidadeId)
    .sort((a, b) => a.estacao.localeCompare(b.estacao))
}

/**
 * Identidade da régua de uma leitura: a primária pelo título, o resgate pelo
 * título da primária que ele socorre. Primária + resgate da MESMA régua colam
 * na mesma identidade — é assim que o vigia também as junta.
 */
export function reguaDe(l: LeituraAoVivo): string {
  return l.resgateDe ?? l.estacao
}

/** A leitura mais recente de uma cidade, na régua de um rio. */
export function leituraDaCidade(
  estado: EstadoTempoReal,
  rioId: string,
  cidadeId: string,
): LeituraAoVivo | null {
  const candidatas = estado.leituras.filter((l) => l.rio === rioId && l.cidade === cidadeId)
  if (candidatas.length === 0) return null
  // Réguas DISTINTAS na mesma cidade (Itajaí tem onze, com zeros diferentes):
  // não dá para eleger "o nível da cidade". Mas primária + resgate da mesma
  // régua contam como UMA — senão Blumenau, socorrido pelo AlertaBlu, cairia
  // aqui e o site esconderia o nível atrás de "várias réguas".
  const reguas = new Set(candidatas.map(reguaDe))
  if (reguas.size > 1) return null
  // Uma régua só (talvez com backup): vale a leitura mais recente com carimbo —
  // "viva se qualquer das duas está fresca".
  return candidatas.reduce<LeituraAoVivo | null>((melhor, l) => {
    if (!l.medidoEm) return melhor
    if (!melhor || !melhor.medidoEm) return l
    return l.medidoEm.getTime() > melhor.medidoEm.getTime() ? l : melhor
  }, null) ?? candidatas[0]!
}
