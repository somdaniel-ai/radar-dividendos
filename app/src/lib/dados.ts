// Leitura dos ficheiros JSON gerados pelo pipeline (publicados junto com a app).
import { useEffect, useState, useSyncExternalStore } from 'react'
import type { Acao, AcaoDetalhe, Meta, Parametros, SuspeitoLista } from '../tipos'

const BASE = `${import.meta.env.BASE_URL}data/`

async function obter<T>(ficheiro: string): Promise<T> {
  const r = await fetch(BASE + ficheiro, { cache: 'no-cache' })
  if (!r.ok) throw new Error(`Não foi possível ler ${ficheiro} (${r.status})`)
  return (await r.json()) as T
}

// Progresso da descarga do radar.json (o ficheiro maior), para o ecrã "A carregar…" da primeira
// abertura. O servidor envia-o comprimido, por isso o tamanho real vem do meta.json (tamanho_radar).
export interface Progresso { lidos: number; total: number | null; fim: boolean }
let progresso: Progresso | null = null
const ouvintes = new Set<() => void>()
let ultimoAviso = 0
function avisar(p: Progresso | null, forcar = false) {
  progresso = p
  const agora = Date.now()
  if (!forcar && agora - ultimoAviso < 150) return
  ultimoAviso = agora
  ouvintes.forEach(f => f())
}
export const useProgressoRadar = () => useSyncExternalStore(
  f => { ouvintes.add(f); return () => { ouvintes.delete(f) } },
  () => progresso,
)
/** O meta.json chegou: passa a saber-se o tamanho total do radar.json. */
export function totalRadar(bytes: number | undefined) {
  if (progresso && !progresso.total && bytes) avisar({ ...progresso, total: bytes }, true)
}

async function obterComProgresso<T>(ficheiro: string): Promise<T> {
  const r = await fetch(BASE + ficheiro, { cache: 'no-cache' })
  if (!r.ok) throw new Error(`Não foi possível ler ${ficheiro} (${r.status})`)
  const comprimido = !!r.headers.get('content-encoding')
  const tamanho = Number(r.headers.get('content-length')) || 0
  if (!r.body) return (await r.json()) as T
  const leitor = r.body.getReader()
  const blocos: Uint8Array[] = []
  let lidos = 0
  avisar({ lidos: 0, total: progresso?.total ?? (!comprimido && tamanho ? tamanho : null), fim: false }, true)
  for (;;) {
    const { done, value } = await leitor.read()
    if (done) break
    blocos.push(value)
    lidos += value.length
    avisar({ lidos, total: progresso?.total ?? null, fim: false })
  }
  avisar({ lidos, total: lidos, fim: true }, true)
  // dar ao browser uma oportunidade de mostrar "A preparar…" antes do trabalho pesado
  await new Promise(ok => setTimeout(ok, 0))
  const tudo = new Uint8Array(lidos)
  let i = 0
  for (const b of blocos) { tudo.set(b, i); i += b.length }
  try {
    return JSON.parse(new TextDecoder().decode(tudo)) as T
  } catch (e) {
    avisar(null, true)
    throw e
  }
}
/** Os dados já estão no ecrã: o "A preparar…" deixa de fazer sentido. */
export const radarMostrado = () => { if (progresso) avisar(null, true) }

export const lerRadar = () => obterComProgresso<{ gerado_em: string; acoes: Acao[] }>('radar.json')
export const lerMeta = () => obter<Meta>('meta.json')
export const lerPadrao = () => obter<Parametros>('definicoes_padrao.json')
export const lerSuspeitos = () => obter<{ gerado_em: string; suspeitos: SuspeitoLista[] }>('extraordinarios_suspeitos.json')
export const lerAcao =(ticker: string) => obter<AcaoDetalhe>(`acoes/${encodeURIComponent(ticker)}.json`)

export interface Estado<T> {
  dados: T | null
  erro: string | null
  aCarregar: boolean
}

export function usePedido<T>(fn: () => Promise<T>, deps: unknown[]): Estado<T> {
  const [estado, setEstado] = useState<Estado<T>>({ dados: null, erro: null, aCarregar: true })
  useEffect(() => {
    let ativo = true
    setEstado(e => ({ ...e, aCarregar: true, erro: null }))
    fn()
      .then(d => ativo && setEstado({ dados: d, erro: null, aCarregar: false }))
      .catch(e => ativo && setEstado({ dados: null, erro: String(e.message ?? e), aCarregar: false }))
    return () => { ativo = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return estado
}
