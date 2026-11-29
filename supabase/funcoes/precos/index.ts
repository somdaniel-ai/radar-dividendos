// Edge Function "precos" — preços atuais (Yahoo) das ações da carteira e dos favoritos.
//
// Como instalar: painel do Supabase → Edge Functions → Deploy a new function → Via Editor →
// nome "precos" → colar este ficheiro inteiro → Deploy. Nos Details da função, desligar
// "Verify JWT with legacy secret" (a verificação é feita aqui, em baixo).
// Segredo necessário (Edge Functions → Secrets): DONO_ID = o teu "User UID" (Authentication → Users).
//
// O que faz: recebe {"simbolos": ["KO", "VOD.L", "EURUSD=X", ...]} (no máximo 80), pede ao Yahoo
// a cotação de cada um e devolve {"precos": {"KO": {preco, moeda, anterior, hora}, ...}, "em": ...}.
// Não lê nem grava nada na base de dados e não usa nenhum segredo além do DONO_ID.
// Só responde ao dono da app (sessão iniciada) e só a pedidos vindos do endereço da app.

const ORIGEM = 'https://somdaniel-ai.github.io'
const SUPABASE_URL = 'https://mimdxffecbctnzhskjwh.supabase.co'
const CHAVE_PUBLICA = 'sb_publishable_UiTkJf1X_KLJgVceus7S5A_9d-RK3sy' // pública (é a mesma da app)
const MAXIMO = 80
const SIMBOLO = /^[A-Za-z0-9.\-^=]{1,24}$/

const cabecalhos = {
  'Access-Control-Allow-Origin': ORIGEM,
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Vary': 'Origin',
}
const resposta = (corpo: unknown, estado = 200) =>
  new Response(JSON.stringify(corpo), { status: estado, headers: { ...cabecalhos, 'Content-Type': 'application/json' } })

/** Confirma que o pedido vem do dono da app (sessão do Supabase válida + id igual ao DONO_ID). */
async function eDono(req: Request): Promise<boolean> {
  const dono = Deno.env.get('DONO_ID')
  const auth = req.headers.get('Authorization') ?? ''
  if (!dono || !auth.startsWith('Bearer ')) return false
  const r = await fetch(`${SUPABASE_URL}/auth/v1/user`, { headers: { Authorization: auth, apikey: CHAVE_PUBLICA } })
  if (!r.ok) return false
  const u = await r.json()
  return u?.id === dono
}

// O Yahoo às vezes devolve em regularMarketPrice uma cotação parada há anos (ex.: linhas da
// Bolsa de Londres com cotação de 2022). Por isso pedem-se os últimos dias e confirma-se com o
// último fecho, como faz o motor de dados (pipeline/radar/qualidade.py).
const LIMITE_DIFERENCA = 0.15

async function cotacao(simbolo: string) {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(simbolo)}?range=5d&interval=1d`
  const r = await fetch(url, { headers: { 'User-Agent': 'Mozilla/5.0', Accept: 'application/json' } })
  if (!r.ok) throw new Error(`Yahoo ${r.status}`)
  const res = (await r.json())?.chart?.result?.[0]
  const m = res?.meta
  if (!m) throw new Error('sem preço')
  // últimos fechos com data
  const t: number[] = res.timestamp ?? []
  const c: (number | null)[] = res.indicators?.quote?.[0]?.close ?? []
  const fechos = t.map((x, i) => [x, c[i]] as const).filter(([, v]) => typeof v === 'number' && v > 0) as [number, number][]
  const ult = fechos[fechos.length - 1]
  const ant = fechos[fechos.length - 2]
  const dia = (s: number) => new Date(s * 1000).toISOString().slice(0, 10)
  const cot = typeof m.regularMarketPrice === 'number' ? m.regularMarketPrice as number : null
  const horaCot = typeof m.regularMarketTime === 'number' ? m.regularMarketTime as number : null
  const moeda = (m.currency ?? null) as string | null
  if (!ult) {
    if (cot == null) throw new Error('sem preço')
    return { preco: cot, moeda, anterior: (m.chartPreviousClose ?? m.previousClose ?? null) as number | null,
      hora: horaCot ? new Date(horaCot * 1000).toISOString() : null, estado: 'ok' }
  }
  // sem cotação, ou cotação mais antiga do que o último fecho: usa-se o fecho
  if (cot == null || (horaCot != null && dia(horaCot) < dia(ult[0]))) {
    return { preco: ult[1], moeda, anterior: ant?.[1] ?? null, hora: new Date(ult[0] * 1000).toISOString(),
      estado: cot == null ? 'sem_cotacao' : 'cotacao_antiga' }
  }
  // fecho da sessão anterior à da cotação (com range=5d, o chartPreviousClose é de antes dos 5 dias)
  const anterior = (dia(horaCot ?? ult[0]) > dia(ult[0]) ? ult[1] : ant?.[1] ?? null) as number | null
  const hora = horaCot ? new Date(horaCot * 1000).toISOString() : null
  // recente mas muito longe do último fecho: sem certeza, conta o mais alto (yield mais baixo)
  if (Math.abs(cot / ult[1] - 1) > LIMITE_DIFERENCA) {
    return { preco: Math.max(cot, ult[1]), moeda, anterior, hora, estado: 'duvidoso' }
  }
  return { preco: cot, moeda, anterior, hora, estado: 'ok' }
}

Deno.serve(async req => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: cabecalhos })
  if (req.method !== 'POST') return resposta({ erro: 'Método não permitido' }, 405)
  const origem = req.headers.get('Origin')
  if (origem && origem !== ORIGEM) return resposta({ erro: 'Origem não permitida' }, 403)
  if (!(await eDono(req))) return resposta({ erro: 'Só o dono da app pode atualizar os preços.' }, 401)

  let simbolos: string[] = []
  try {
    const corpo = await req.json()
    simbolos = Array.isArray(corpo?.simbolos) ? corpo.simbolos : []
  } catch { /* corpo inválido → lista vazia */ }
  simbolos = [...new Set(simbolos.filter(s => typeof s === 'string' && SIMBOLO.test(s)))]
  if (!simbolos.length) return resposta({ erro: 'Sem símbolos válidos' }, 400)
  if (simbolos.length > MAXIMO) return resposta({ erro: `No máximo ${MAXIMO} símbolos de cada vez` }, 400)

  const precos: Record<string, unknown> = {}
  const falhados: string[] = []
  // de 8 em 8, para não carregar demasiado no Yahoo
  for (let i = 0; i < simbolos.length; i += 8) {
    const lote = simbolos.slice(i, i + 8)
    const r = await Promise.allSettled(lote.map(cotacao))
    r.forEach((x, j) => {
      if (x.status === 'fulfilled') precos[lote[j]] = x.value
      else falhados.push(lote[j])
    })
  }
  if (!Object.keys(precos).length) return resposta({ erro: 'O Yahoo não respondeu. Tenta mais tarde.', falhados }, 502)
  return resposta({ precos, falhados, em: new Date().toISOString() })
})
