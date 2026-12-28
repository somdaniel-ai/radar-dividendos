// A versão da conta das ações em que se confirmou um extraordinário.
//
// Os dados públicos nunca usam as decisões da conta. O motor calcula à parte essas ações e guarda-as
// no Supabase (migração 0006), onde só a própria conta as lê. A app troca-as na lista e na página da
// ação. Fica uma cópia no aparelho, para quando não há rede; é apagada ao terminar a sessão.
import type { SupabaseClient } from '@supabase/supabase-js'
import type { Acao, AcaoDetalhe } from '../tipos'
import { semTabela, type Decisao } from './sincronizar'

export const CHAVE_ANALISES = 'radar.analises'

export interface AnalisePessoal {
  ticker: string
  /** as decisões com que foi calculada */
  decisoes: { data: string; decisao: Decisao['decisao']; valor_extra: number }[]
  resumo: Acao
  historico: AcaoDetalhe['historico_dividendos']
  calculado_em: string
}
export type Analises = Record<string, AnalisePessoal>

const impressao = (xs: AnalisePessoal['decisoes']) =>
  xs.map(d => `${d.data}|${d.decisao}|${Number(d.valor_extra).toFixed(6)}`).sort().join(';')

/** Decisões por ação: { TICKER: [{data, decisao, valor_extra}] }. */
export function decisoesPorAcao(decisoes: Record<string, Decisao>): Record<string, AnalisePessoal['decisoes']> {
  const por: Record<string, AnalisePessoal['decisoes']> = {}
  for (const [k, d] of Object.entries(decisoes)) {
    const [ticker, data] = k.split('|')
    ;(por[ticker] ??= []).push({ data, decisao: d.decisao, valor_extra: d.valor_extra })
  }
  return por
}

/** 'minha' = calculada com as decisões atuais; 'espera' = há uma confirmação que ainda não entrou; null = pública. */
export function origemDe(a: AnalisePessoal | undefined, minhas: AnalisePessoal['decisoes'] | undefined): 'minha' | 'espera' | null {
  if (!minhas?.length) return null
  if (a && impressao(a.decisoes) === impressao(minhas)) return 'minha'
  return minhas.some(d => d.decisao === 'confirmar' && d.valor_extra > 0) ? 'espera' : null
}

// não dependem das decisões: vêm sempre dos dados públicos, que podem ser mais recentes
const DO_PUBLICO = ['preco', 'preco_eur', 'cambio_eur', 'variacao_dia', 'variacao_12m', 'cotacao_xtb', 'extremos', 'capitalizacao',
  'preco_qualidade', 'fora_do_ranking', 'desatualizado', 'atualizado_em', 'posicao_ranking', 'preco_agora_em'] as const

function trocar<T extends Acao>(publica: T, minha: AnalisePessoal): T {
  const out = { ...publica, ...minha.resumo } as unknown as Record<string, unknown>
  const pub = publica as unknown as Record<string, unknown>
  for (const k of DO_PUBLICO) {
    if (pub[k] === undefined) delete out[k]
    else out[k] = pub[k]
  }
  out.origem_pontuacao = 'minha'
  out.calculada_em = minha.calculado_em
  return out as unknown as T
}

/** A lista do radar com a versão da conta nas ações em que ela existe e está em dia. */
export function comMinhas(acoes: Acao[], analises: Analises, decisoes: Record<string, Decisao>): Acao[] {
  const por = decisoesPorAcao(decisoes)
  if (!Object.keys(por).length) return acoes
  return acoes.map(a => {
    const o = origemDe(analises[a.ticker], por[a.ticker])
    return o === 'minha' ? trocar(a, analises[a.ticker]) : o ? { ...a, origem_pontuacao: o } : a
  })
}

/** O mesmo para a página de uma ação (com o histórico de dividendos). */
export function detalheMeu(dados: AcaoDetalhe, analises: Analises, decisoes: Record<string, Decisao>): AcaoDetalhe {
  const [a] = comMinhas([dados], analises, decisoes) as AcaoDetalhe[]
  return a.origem_pontuacao === 'minha' ? { ...a, historico_dividendos: analises[dados.ticker].historico } : a
}

/** Lê as versões da conta; só descarrega se alguma tiver mudado. Sem a migração 0006: nenhuma. */
export async function lerAnalises(cliente: SupabaseClient, atuais: Analises): Promise<Analises> {
  const lista = await cliente.from('analises_pessoais').select('ticker, calculado_em')
  if (semTabela(lista.error)) return {}
  if (lista.error) throw new Error(lista.error.message)
  const linhas = lista.data as { ticker: string; calculado_em: string }[]
  if (linhas.length === Object.keys(atuais).length && linhas.every(l => atuais[l.ticker]?.calculado_em === l.calculado_em)) return atuais
  if (!linhas.length) return {}
  const tudo = await cliente.from('analises_pessoais').select('ticker, decisoes, resumo, historico, calculado_em')
  if (tudo.error) throw new Error(tudo.error.message)
  return Object.fromEntries((tudo.data as AnalisePessoal[]).map(x => [x.ticker, x]))
}
