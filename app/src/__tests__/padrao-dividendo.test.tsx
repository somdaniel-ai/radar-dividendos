// Dividendo intercalar e final: a soma dos homólogos prevalece sobre as duas opções de "Dividendo anual".
import { renderToString } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import amostra from './amostra.json'
import { ContextoApp, type Contexto } from '../lib/contexto'
import { recalcular } from '../lib/calculos'
import { VistaAcao } from '../paginas/Acao'
import type { AcaoDetalhe, Parametros } from '../tipos'

const padrao = (amostra as any).padrao as Parametros
const hoje = (amostra as any).hoje as string
const casos = (amostra as any).casos as { ticker: string; base: any }[]
const base = casos.find(c => c.ticker === 'PEP.US')!.base

// NN Group (valores reais): final 2,50 em maio e intercalar 1,55 em agosto
const PD = {
  tipo: 'intercalar_final', a_confirmar: false, anual: 4.05, anual_regra_antiga: 3.1, por_confirmar: false,
  crescimento: 1.05, corte: null, corte_desde: null, homologo_ultimo: 1.38,
  lugares: [
    { homologo: '2026-05-25', valor_homologo: 2.5, prevista: '2027-05-25', base: 2.5, previsto: 2.625, estado: 'previsto' },
    { homologo: '2026-08-10', valor_homologo: 1.55, prevista: '2027-08-10', base: 1.55, previsto: 1.6275, estado: 'previsto' },
  ],
}
const nn = (pd: object = PD) => ({
  ...base, ticker: 'NN.NL', moeda: 'EUR', cambio_eur: 1, pagamentos_ano: 2,
  dividendo: { ...base.dividendo, ultimo: 1.55, ultimo_data: '2026-08-10', ttm: 4.05, anual: 4.05, metodo: 'padrao', padrao: pd },
  yields_historicos: { anos_disponiveis: 5, ultimo: { 5: 0.03 }, ttm: { 5: 0.05 } },
})
const comOpcao = (m: 'ultimo' | 'ttm') => ({ ...padrao, rendimento: { ...padrao.rendimento, metodo_dividendo_anual: m } }) as Parametros

describe('intercalar e final', () => {
  it('as duas opções do menu dão a soma dos homólogos', () => {
    for (const m of ['ultimo', 'ttm'] as const) {
      const a = recalcular(nn() as any, comOpcao(m), hoje)
      expect(a.dividendo.anual).toBeCloseTo(4.05)
      expect(a.dividendo.metodo).toBe('padrao')
    }
  })
  it('as ações normais continuam a seguir a opção', () => {
    expect(recalcular(base, comOpcao('ultimo'), hoje).dividendo.anual).toBeCloseTo(base.dividendo.ultimo * base.pagamentos_ano)
    expect(recalcular(base, comOpcao('ttm'), hoje).dividendo.anual).toBeCloseTo(base.dividendo.ttm)
  })
  it('o preço justo histórico usa a série dos 12 meses', () => {
    const a = recalcular(nn() as any, comOpcao('ultimo'), hoje)
    expect(a.preco_justo_historico).toBeCloseTo(4.05 / 0.05)
  })
  it('com um pagamento por confirmar, fica o menor das duas regras', () => {
    const a = recalcular(nn({ ...PD, por_confirmar: true }) as any, comOpcao('ultimo'), hoje)
    expect(a.dividendo.anual).toBeCloseTo(3.1) // 1,55 × 2 < 4,05
  })
  const pagina = (pd: object = PD, mais: object = {}) => {
    const det = { ...nn(pd), ...mais, historico_dividendos: [], precos: { semanal: [['2026-11-27', 40]], mensal: [['2026-11-30', 40]] } } as unknown as AcaoDetalhe
    const ctx = { aCarregar: false, erro: null, padrao, params: padrao, acoes: [], hoje, meta: null, favoritos: new Set<string>(),
      alternarFavorito: () => {}, notas: {}, gravarNota: () => {}, naCarteira: new Set<string>(), colunas: {}, gravarColunas: () => {},
      decisoes: {}, analises: {}, sessao: null } as unknown as Contexto
    return renderToString(<ContextoApp.Provider value={ctx}><MemoryRouter><VistaAcao dados={det} /></MemoryRouter></ContextoApp.Provider>).replace(/<!-- -->/g, '')
  }
  it('a nota separa "por confirmar" de "não apareceu"', () => {
    const [l0, l1] = PD.lugares
    const porConfirmar = pagina({ ...PD, por_confirmar: true, lugares: [{ ...l0, estado: 'por_confirmar' }, l1] })
    expect(porConfirmar).toContain('data-padrao-por-confirmar')
    expect(porConfirmar).not.toContain('data-padrao-excluido')
    const excluido = pagina({ ...PD, por_confirmar: true, lugares: [{ ...l0, estado: 'excluido' }, l1] })
    expect(excluido).toContain('data-padrao-excluido')
    expect(excluido).not.toContain('data-padrao-por-confirmar')
    expect(excluido).toContain('falha nos dados do Yahoo')
    expect(excluido).toContain('provavelmente incompleto')
  })
  it('empresa a ser comprada: aviso uma só vez, fora do ranking', () => {
    const texto = 'Empresa a ser comprada: o dividendo pode acabar. Compra pela EQT (estado: em curso; verificado a 30/11/2026). Fica fora do ranking e das sugestões.'
    const html = pagina(PD, { fora_do_ranking: 'a_ser_comprada', avisos: [{ codigo: 'a_ser_comprada', texto }] })
    expect(html.split('Empresa a ser comprada: o dividendo pode acabar.').length - 1).toBe(1)
    expect(html).not.toContain('Preço desatualizado')
  })
  it('ano em aberto aparece nos avisos', () => {
    const texto = 'Ano 2026 incompleto, por confirmar até 22/02/2027: falta o pagamento previsto para cerca de 24/11/2026.'
    expect(pagina(PD, { avisos: [{ codigo: 'ano_em_aberto', texto }] })).toContain('Ano 2026 incompleto, por confirmar')
  })
  it('a página da ação explica a regra e mostra cada pagamento', () => {
    const html = pagina()
    expect(html).toContain('data-nota-padrao')
    expect(html).toContain('Intercalar e final (soma dos homólogos)')
    expect(html).toContain('25/05/2027')
    expect(html).toContain('no máximo 5%')
  })
})
