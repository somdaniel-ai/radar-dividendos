// Qualidade do preço na app: ações fora do ranking (preço desatualizado / já não negociada),
// aviso na página da ação e barras com histórico curto ou preço fora do intervalo.
import { renderToString } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import amostra from './amostra.json'
import { ContextoApp, type Contexto } from '../lib/contexto'
import { recalcular, type AcaoCalculada } from '../lib/calculos'
import { candidatas } from '../lib/meta'
import { Radar } from '../paginas/Radar'
import { VistaAcao } from '../paginas/Acao'
import type { AcaoDetalhe, Parametros } from '../tipos'

const padrao = (amostra as any).padrao as Parametros
const hoje = (amostra as any).hoje as string
const casos = (amostra as any).casos as { ticker: string; base: any }[]
const FORA = 'OMF.US'
const nota = 'Parece já não ser negociada: o último fecho é de 02/11/2026 (19 dias úteis antes das outras ações desta bolsa). Fora do ranking.'
const acoes: AcaoCalculada[] = casos.map(c => {
  const a = recalcular(c.base, padrao, hoje)
  return c.ticker === FORA ? { ...a, fora_do_ranking: 'nao_negociada', preco_qualidade: { estado: 'nao_negociada', nota } } : a
})

const ctx = {
  aCarregar: false, erro: null, padrao, params: padrao, acoes, hoje, meta: null,
  favoritos: new Set<string>(), alternarFavorito: () => {}, notas: {}, gravarNota: () => {}, naCarteira: new Set<string>(),
  colunas: {}, gravarColunas: () => {}, decisoes: {}, sessao: null,
} as unknown as Contexto
const desenhar = (el: React.ReactNode, c: Partial<Contexto> = {}) =>
  limpo(renderToString(<ContextoApp.Provider value={{ ...ctx, ...c }}><MemoryRouter>{el}</MemoryRouter></ContextoApp.Provider>))
function limpo(h: string) { return h.replace(/<!-- -->/g, '') }

describe('preço desatualizado: fora do ranking', () => {
  it('o Radar não a mostra', () => {
    expect(desenhar(<Radar />)).not.toContain(FORA)
  })
  it('mas aparece nos Favoritos e no separador Carteira', () => {
    expect(desenhar(<Radar soFavoritos />, { favoritos: new Set([FORA]) })).toContain(FORA)
  })
  it('a Meta de rendimento não a propõe', () => {
    expect(candidatas(acoes, { ...padrao.meta, nivel_minimo: 0 }).map(a => a.ticker)).not.toContain(FORA)
  })
})

describe('página da ação', () => {
  const base = casos.find(c => c.ticker === FORA)!.base
  const det = (extra: object) => ({ ...base, historico_dividendos: [], precos: { semanal: [['2026-11-20', 30], ['2026-11-27', 32.2]], mensal: [['2026-10-31', 31], ['2026-11-30', 32.2]] }, ...extra }) as unknown as AcaoDetalhe
  it('mostra o aviso de fora do ranking', () => {
    const html = desenhar(<VistaAcao dados={det({ fora_do_ranking: 'nao_negociada', preco_qualidade: { estado: 'nao_negociada', nota } })} />)
    expect(html).toContain('Parece já não ser negociada')
  })
  it('histórico curto: as barras dizem desde quando', () => {
    const html = desenhar(<VistaAcao dados={det({ precos_desde: '2026-07-17' })} />)
    expect(html.match(/data-historico-curto/g)?.length).toBe(3) // 52 semanas, 5 anos e desde sempre
    expect(html).toContain('histórico só desde 17/07/2026')
  })
  it('histórico longo: sem a nota', () => {
    expect(desenhar(<VistaAcao dados={det({ precos_desde: '2010-01-04' })} />)).not.toContain('data-historico-curto')
  })
  it('preço fora do intervalo: aviso em vez de uma percentagem absurda', () => {
    // a app recalcula a posição com o preço e os extremos: preço muito abaixo do mínimo
    const e = { max: 90, min: 80, max_aj: 90, min_aj: 80 }
    const html = desenhar(<VistaAcao dados={det({ extremos: { '52s': e, '5a': e, sempre: e } })} />)
    expect(html).toContain('preço fora do intervalo')
    expect(html).not.toContain('-395')
  })
})
