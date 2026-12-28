// @vitest-environment happy-dom
// A versão da conta: quando se usa, o que se mostra e quando se apaga do aparelho.
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import { renderToString } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { recalcular } from '../lib/calculos'
import { ContextoApp, ProvedorApp, useApp, type Contexto } from '../lib/contexto'
import { CHAVE_ANALISES, comMinhas, detalheMeu, lerAnalises, origemDe, type AnalisePessoal } from '../lib/pessoais'
import type { Decisao } from '../lib/sincronizar'
import { VistaAcao } from '../paginas/Acao'
import { Radar } from '../paginas/Radar'
import type { Acao, AcaoDetalhe, Parametros } from '../tipos'
import amostra from './amostra.json'

const falso = vi.hoisted(() => ({ cliente: null as any }))
vi.mock('@supabase/supabase-js', () => ({ createClient: () => falso.cliente }))
;(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true

const padrao = (amostra as any).padrao as Parametros
const hoje = (amostra as any).hoje as string
const bases = (amostra as any).casos.map((c: any) => c.base) as Acao[]
const publica = bases.find(a => a.ticker === 'EIX.US')!
const outra = bases.find(a => a.ticker === 'PEP.US')!
const DATA = '2026-01-15'
const conf = (valor_extra = 0.5): Record<string, Decisao> => ({ [`EIX.US|${DATA}`]: { decisao: 'confirmar', valor_extra, em: '2026-11-01' } })
const minha: AnalisePessoal = {
  ticker: 'EIX.US', decisoes: [{ data: DATA, decisao: 'confirmar', valor_extra: 0.5 }],
  resumo: { ...structuredClone(publica), preco: 1, nome: publica.nome, dividendo: { ...publica.dividendo, num_extraordinarios: 1 } },
  historico: [{ data: DATA, valor: 1, extraordinario: true, parte_extraordinaria: 0.5 }] as AnalisePessoal['historico'],
  calculado_em: '2026-12-29T03:00:00+00:00',
}
const analises = { 'EIX.US': minha }

describe('que versão se usa', () => {
  it('só a que foi calculada com as decisões atuais', () => {
    const d = (valor_extra: number, decisao: 'confirmar' | 'rejeitar' = 'confirmar') => [{ data: DATA, decisao, valor_extra }]
    expect(origemDe(minha, d(0.5))).toBe('minha')
    expect(origemDe(minha, d(0.4))).toBe('espera') // mudou o valor
    expect(origemDe(undefined, d(0.5))).toBe('espera') // acabou de confirmar
    expect(origemDe(minha, undefined)).toBeNull() // desfez: volta logo à pública
    expect(origemDe(undefined, d(0, 'rejeitar'))).toBeNull() // rejeitar não muda contas
  })
  it('troca só essa ação e mantém o preço público, que pode ser mais recente', () => {
    const [a, b] = comMinhas([publica, outra], analises, conf())
    expect(a).toMatchObject({ origem_pontuacao: 'minha', preco: publica.preco, calculada_em: minha.calculado_em })
    expect(a.dividendo.num_extraordinarios).toBe(1)
    expect(b).toBe(outra)
    expect(publica).not.toHaveProperty('origem_pontuacao') // a original não muda
  })
  it('página da ação: histórico da conta, gráfico público', () => {
    const det = { ...publica, historico_dividendos: [], precos: { semanal: [], mensal: [] } } as unknown as AcaoDetalhe
    expect(detalheMeu(det, analises, conf()).historico_dividendos).toBe(minha.historico)
    expect(detalheMeu(det, analises, conf()).precos).toBe(det.precos)
    expect(detalheMeu(det, analises, {})).toBe(det)
  })
})

describe('ler da conta', () => {
  const cliente = (resposta: (colunas: string) => unknown) => {
    const pedidos: string[] = []
    return { pedidos, from: () => ({ select: async (c: string) => { pedidos.push(c); return resposta(c) } }) }
  }
  it('sem a migração 0006 não há versões nem erro', async () => {
    const c = cliente(() => ({ data: null, error: { code: 'PGRST205', message: 'x' } }))
    expect(await lerAnalises(c as any, analises)).toEqual({})
  })
  it('só descarrega tudo quando mudou', async () => {
    const c = cliente(() => ({ data: [minha], error: null }))
    expect(await lerAnalises(c as any, analises)).toBe(analises)
    expect(c.pedidos).toHaveLength(1)
    expect(await lerAnalises(c as any, {})).toEqual(analises)
    expect(c.pedidos).toHaveLength(3)
  })
  it('outro erro não se confunde com "não há versões"', async () => {
    await expect(lerAnalises(cliente(() => ({ data: null, error: { message: 'falha' } })) as any, analises)).rejects.toThrow('falha')
  })
})

describe('o que se mostra', () => {
  const desenhar = (el: React.ReactNode, extra: Partial<Contexto>) => {
    const acoes = comMinhas([publica, outra], extra.analises ?? {}, extra.decisoes ?? {}).map(a => recalcular(a, padrao, hoje))
    const ctx = { aCarregar: false, erro: null, padrao, params: padrao, acoes, hoje, meta: { gerado_em: `${hoje}T03:00:00+00:00`, erros: [] },
      personalizado: false, favoritos: new Set(), notas: {}, carteira: [], naCarteira: new Set(), colunas: {}, decisoes: {}, analises: {},
      sessao: { id: 'x', nome: 'teste', email: null, avatar: null }, precosAgora: null, ...extra } as unknown as Contexto
    return renderToString(<ContextoApp.Provider value={ctx}><MemoryRouter>{el}</MemoryRouter></ContextoApp.Provider>)
  }
  const det = { ...publica, historico_dividendos: [], precos: { semanal: [], mensal: [] } } as unknown as AcaoDetalhe
  it('Radar', () => {
    expect(desenhar(<Radar />, {})).toContain('data-linha-origem="publica"')
    const h = desenhar(<Radar />, { analises, decisoes: conf() })
    expect(h).toContain('data-linha-origem="minha"')
    expect(h).toContain('data-origem="minha"')
    expect(desenhar(<Radar />, { decisoes: conf() })).toContain('data-origem="espera"')
  })
  it('página da ação', () => {
    expect(desenhar(<VistaAcao dados={det} />, {})).toContain('data-origem-acao="publica"')
    expect(desenhar(<VistaAcao dados={det} />, { decisoes: conf() })).toContain('data-origem-acao="espera"')
    expect(desenhar(<VistaAcao dados={det} />, { analises, decisoes: conf() })).toContain('data-origem-acao="minha"')
  })
})

describe('a cópia neste aparelho', () => {
  let ctx: Contexto, desmontar: () => void, avisar: (ev: string, s: unknown) => void
  const sessao = { user: { id: 'u1', email: null, user_metadata: { user_name: 'teste' } } }
  const Espreitar = () => { ctx = useApp(); return null }
  const esperar = () => act(async () => { await new Promise(r => setTimeout(r, 30)) })

  function conta(s: unknown, signOut: () => Promise<unknown> = async () => ({ error: null })) {
    const linhas: Record<string, unknown[]> = {
      analises_pessoais: [minha],
      extraordinarios_decisoes: [{ ticker: 'EIX.US', data: DATA, decisao: 'confirmar', valor_extra: 0.5, decidido_em: '2026-11-01' }],
    }
    falso.cliente = {
      auth: { onAuthStateChange: (f: typeof avisar) => { avisar = f }, getSession: async () => ({ data: { session: s } }), signOut },
      from: (t: string) => {
        const r = Promise.resolve({ data: linhas[t] ?? [], error: null })
        const q: any = { select: () => q, order: () => q, range: () => q, eq: () => q, upsert: () => q,
          maybeSingle: async () => ({ data: null, error: null }), then: r.then.bind(r) }
        return q
      },
    }
  }
  async function abrir() {
    vi.resetModules()
    const el = document.createElement('div')
    const raiz = createRoot(el)
    await act(async () => { raiz.render(<ProvedorApp><Espreitar /></ProvedorApp>) })
    desmontar = () => act(() => raiz.unmount())
    await esperar()
  }
  beforeEach(() => {
    localStorage.clear()
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('sem rede') }))
  })
  afterEach(() => { desmontar?.(); vi.unstubAllGlobals() })

  // o cliente do Supabase fica guardado no módulo: um só teste percorre os casos por ordem
  it('grava-se com sessão e apaga-se ao sair, com a sessão terminada e sem rede', async () => {
    // sem sessão: uma cópia esquecida é apagada
    localStorage.setItem(CHAVE_ANALISES, JSON.stringify(analises))
    conta(null)
    await abrir()
    expect(localStorage.getItem(CHAVE_ANALISES)).toBeNull()
    expect(ctx.analises).toEqual({})
    desmontar()

    // com sessão: lê da conta e guarda
    localStorage.setItem('radar.sessao', '{}')
    let semRede = false
    conta(sessao, async () => { if (semRede) throw new Error('sem rede'); return { error: null } })
    await abrir()
    expect(ctx.sync.mensagem).toBeUndefined()
    expect(Object.keys(ctx.analises)).toEqual(['EIX.US'])
    expect(localStorage.getItem(CHAVE_ANALISES)).toContain('EIX.US')
    expect(JSON.stringify(ctx.dadosPessoais())).not.toContain('calculado_em') // fora da cópia de segurança

    // só falta rede (a sessão continua guardada): a cópia fica
    await act(async () => { avisar('INITIAL_SESSION', null) }); await esperar()
    expect(localStorage.getItem(CHAVE_ANALISES)).not.toBeNull()
    // sessão terminada noutro sítio
    localStorage.removeItem('radar.sessao')
    await act(async () => { avisar('SIGNED_OUT', null) }); await esperar()
    expect(localStorage.getItem(CHAVE_ANALISES)).toBeNull()
    expect(ctx.analises).toEqual({})

    // entrar outra vez e sair pelo botão, mesmo sem rede
    localStorage.setItem('radar.sessao', '{}')
    await act(async () => { avisar('SIGNED_IN', sessao) }); await esperar()
    expect(localStorage.getItem(CHAVE_ANALISES)).toContain('EIX.US')
    semRede = true
    await act(async () => { await ctx.sair() }); await esperar()
    expect(localStorage.getItem(CHAVE_ANALISES)).toBeNull()
    expect(localStorage.getItem('radar.sessao')).toBeNull()
    expect(ctx.analises).toEqual({})
    expect(ctx.sessao).toBeNull()
  })
})
