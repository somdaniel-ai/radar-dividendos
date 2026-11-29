// Lógica da Edge Function "precos" (supabase/funcoes/precos/index.ts): a escolha do preço a partir
// da resposta do Yahoo. O ficheiro corre no Deno do Supabase; aqui finge-se o Deno para o importar.
import { beforeAll, describe, expect, it } from 'vitest'

type Mod = {
  escolher: (res: unknown, hoje: string) => { preco: number; anterior: number | null; hora: string | null; estado: string }
  diasUteisAte: (de: string, hoje: string) => number
}
let m: Mod
beforeAll(async () => {
  ;(globalThis as any).Deno = { serve: () => {}, env: { get: () => undefined } }
  // (endereço numa variável: o tsc não verifica o ficheiro, que é para o Deno)
  const caminho = new URL('../../../supabase/funcoes/precos/index.ts', import.meta.url).href
  m = await import(/* @vite-ignore */ caminho) as unknown as Mod
})

const s = (iso: string) => Math.floor(new Date(iso).getTime() / 1000)
/** resposta do "chart": cotação (preço e hora) e velas diárias [data, fecho] */
const yahoo = (preco: number | null, hora: string | null, velas: [string, number][]) => ({
  meta: { regularMarketPrice: preco, regularMarketTime: hora ? s(hora) : undefined, currency: 'USD' },
  timestamp: velas.map(([d]) => s(`${d}T08:00:00Z`)),
  indicators: { quote: [{ close: velas.map(([, v]) => v) }] },
})
const SEMANA: [string, number][] = [['2026-11-23', 31.5], ['2026-11-24', 31.6], ['2026-11-25', 31.55], ['2026-11-26', 32.05], ['2026-11-27', 32.2]]

describe('Edge Function "precos": escolha do preço', () => {
  it('cotação de 2022 sem fechos no último mês → desatualizado', () => {
    const r = m.escolher(yahoo(8.9, '2022-07-21T15:35:00Z', []), '2026-11-29')
    expect(r.estado).toBe('desatualizado')
  })
  it('cotação de 2022 com fechos recentes → último fecho', () => {
    const r = m.escolher(yahoo(8.9, '2022-07-21T15:35:00Z', SEMANA), '2026-11-29')
    expect(r).toMatchObject({ preco: 32.2, estado: 'cotacao_antiga', anterior: 32.05 })
  })
  it('fechos e cotação antigos (a ação deixou de negociar) → desatualizado', () => {
    const r = m.escolher(yahoo(2.32, '2026-11-18T21:00:00Z', [['2026-11-17', 2.3], ['2026-11-18', 2.32]]), '2026-11-29')
    expect(r.estado).toBe('desatualizado')
  })
  it('cotação sem hora → último fecho', () => {
    expect(m.escolher(yahoo(271, null, SEMANA), '2026-11-29')).toMatchObject({ preco: 32.2, estado: 'sem_cotacao' })
  })
  it('fim de semana: a cotação de sexta conta como atual', () => {
    expect(m.escolher(yahoo(32.2, '2026-11-27T16:30:00Z', SEMANA), '2026-11-29')).toMatchObject({ preco: 32.2, estado: 'ok', anterior: 32.05 })
    expect(m.diasUteisAte('2026-11-27', '2026-11-30')).toBe(1)
  })
  it('bolsa aberta: compara com o fecho da sessão anterior, não com a vela do próprio dia', () => {
    // a última vela é a de hoje e tem o mesmo valor da cotação
    const hoje: [string, number][] = [...SEMANA, ['2026-11-30', 24.0]]
    const r = m.escolher(yahoo(24.0, '2026-11-30T14:00:00Z', hoje), '2026-11-30')
    expect(r.estado).toBe('duvidoso') // −25% face ao fecho de sexta (32,20)
    expect(r.preco).toBe(32.2) // conta o mais alto (prudente) só nesse dia
    expect(r.anterior).toBe(32.2)
    // no dia seguinte, o novo fecho passa a ser a referência: a queda verdadeira deixa de ser duvidosa
    const dia2: [string, number][] = [...hoje, ['2026-12-01', 23.8]]
    expect(m.escolher(yahoo(23.8, '2026-12-01T14:00:00Z', dia2), '2026-12-01').estado).toBe('ok')
  })
  it('subida normal com a bolsa aberta fica', () => {
    const r = m.escolher(yahoo(33.0, '2026-11-30T14:00:00Z', [...SEMANA, ['2026-11-30', 33.0]]), '2026-11-30')
    expect(r).toMatchObject({ preco: 33.0, estado: 'ok', anterior: 32.2 })
  })
  it('desdobramento: os fechos do Yahoo já vêm ajustados, por isso não é duvidoso', () => {
    // desdobramento 1:2 hoje; os fechos anteriores já aparecem divididos por 2
    const ajustado: [string, number][] = SEMANA.map(([d, v]) => [d, v / 2])
    const r = m.escolher(yahoo(16.2, '2026-11-30T14:00:00Z', [...ajustado, ['2026-11-30', 16.2]]), '2026-11-30')
    expect(r.estado).toBe('ok')
  })
  it('feriado de 3 dias não marca como desatualizado', () => {
    expect(m.escolher(yahoo(32.2, '2026-11-27T16:30:00Z', SEMANA), '2026-12-03').estado).toBe('ok')
  })
})
