// Verificação automática de acessibilidade (axe-core, regras WCAG 2.2 A/AA) nas páginas principais,
// no PC e no telemóvel, em modo claro e escuro. Usa a app construída (dist/) e o browser já instalado.
//
//   npm run build && node scripts/acessibilidade.mjs
//
// Sai com erro se houver problemas (para o GitHub Actions apanhar recuos).
import { spawn } from 'node:child_process'
import { existsSync, readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { chromium } from 'playwright-core'

const PORTA = Number(process.env.PORTA_A11Y ?? 4394)
const CONFIG = JSON.parse(readFileSync(new URL('../../config.json', import.meta.url), 'utf-8'))
const BASE = `http://localhost:${PORTA}${new URL(CONFIG.site).pathname}`
const canal = process.env.BROWSER_CANAL ?? (process.platform === 'win32' ? 'msedge' : 'chrome')
const AXE = createRequire(import.meta.url).resolve('axe-core/axe.min.js')
const radar = JSON.parse(readFileSync('dist/data/radar.json', 'utf-8'))
const favs = radar.acoes.filter(a => a.pagamento?.ultimo_ex).slice(0, 4).map(a => a.ticker)
const umaAcao = radar.acoes[0]?.ticker

// Na página da ação há textos que só aparecem com certos dados. Testar só a 1.ª do ranking (que muda
// todas as noites) fazia a verificação falhar numa noite ao acaso: por isso testa-se sempre também
// uma ação de cada caso (a melhor do ranking que o tenha; a mesma ação pode servir para vários).
const hoje = JSON.parse(readFileSync('dist/data/meta.json', 'utf-8')).data_referencia
const detalhe = t => {
  const f = `dist/data/acoes/${t}.json`
  return existsSync(f) ? JSON.parse(readFileSync(f, 'utf-8')) : {}
}
const CASOS = [
  ...[6, 5, 4, 3, 2, 1, 0].map(n => [`nível ${n}`, a => a.nivel?.nivel === n]),
  ...['REIT', 'BDC', 'CEF', 'ETF'].map(c => [c, a => a.categoria === c]),
  ['data ex confirmada', a => (a.pagamento?.proxima_ex_anunciada ?? '') >= hoje],
  ['pagamento extraordinário', a => (detalhe(a.ticker).historico_dividendos ?? []).slice(-24).some(h => h.parte_extraordinaria > 0)],
  ['possível extraordinário', a => a.extraordinarios_suspeitos?.length > 0],
  ['aumento', a => a.tendencia === 'aumento'],
  ['corte', a => a.tendencia === 'corte'],
  ['atrasado', a => a.pagamento?.atrasado],
  ['armadilha', a => a.armadilhas?.length > 0],
  ['aviso', a => a.avisos?.length > 0],
  ['intercalar e final', a => a.dividendo?.padrao?.tipo === 'intercalar_final'],
  ['fora do ranking', a => a.fora_do_ranking],
  ['preço fora do intervalo', a => Object.values(a.posicao ?? {}).some(v => v != null && (v < -0.02 || v > 1.02))],
  ['versão em euros', a => { const v = detalhe(a.ticker).versoes_xtb ?? []; return v.length > 1 && v.some(x => x.moeda === 'EUR') }],
]
const escolhidas = new Map() // ticker → casos que cobre
const semExemplo = []
for (const [caso, tem] of CASOS) {
  const a = radar.acoes.find(x => escolhidas.has(x.ticker) && tem(x)) ?? radar.acoes.find(tem)
  if (!a) semExemplo.push(caso)
  else escolhidas.set(a.ticker, [...(escolhidas.get(a.ticker) ?? []), caso])
}

const PAGINAS = [
  ['radar', '#/', 'main'],
  ['favoritos', '#/favoritos', 'main'],
  ['acao', `#/acao/${encodeURIComponent(umaAcao)}`, '[data-voltar]'],
  ['carteira', '#/carteira', 'main'],
  ['simulador', '#/simular', '[data-simulador-cada]'],
  ['distribuicao', '#/simular?modo=distribuicao', '[data-simulador-distribuicao]'],
  ['meta', '#/simular?ver=meta', '[data-meta-rendimento]'],
  ['projecao', '#/simular?ver=projecao', 'main'],
  ['calendario', '#/calendario', 'main'],
  ['alertas', '#/alertas', 'main'],
  ['definicoes', '#/definicoes', '[data-copia]'],
  ['sobre', '#/sobre', 'main'],
  ...[...escolhidas].map(([t, casos]) => [`acao: ${casos.join(', ')}`, `#/acao/${encodeURIComponent(t)}`, null, t]),
]

const servidor = spawn(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--port', String(PORTA), '--strictPort'],
  { stdio: ['ignore', 'pipe', 'inherit'] })
await new Promise((ok, falha) => {
  const t = setTimeout(() => falha(new Error('o servidor local não arrancou')), 30000)
  servidor.stdout.on('data', d => { if (String(d).includes(String(PORTA))) { clearTimeout(t); ok() } })
})
const browser = await chromium.launch({ channel: canal, headless: true })

const problemas = new Map() // regra → { impacto, ajuda, onde: Set }
const coresContraste = new Map()
const COMBINACOES = [[390, 844], [1280, 900]].flatMap(([l, a]) => ['claro', 'escuro'].map(tema => [l, a, tema]))
// as 4 combinações correm ao mesmo tempo, cada uma no seu contexto do browser
await Promise.all(COMBINACOES.map(async ([largura, altura, tema]) => {
  const ctx = await browser.newContext({ viewport: { width: largura, height: altura }, serviceWorkers: 'block', colorScheme: tema === 'escuro' ? 'dark' : 'light' })
  await ctx.addInitScript(f => localStorage.setItem('radar.favoritos', JSON.stringify(f)), favs)
  const p = await ctx.newPage()
  for (const [nome, rota, espera, ticker] of PAGINAS) {
    await p.goto(`${BASE}${rota}`)
    if (ticker) {
      // de uma ação para outra a página não recarrega: esperar pelo título certo
      const abriu = await p.waitForFunction(t => document.querySelector('h1')?.textContent === t, ticker, { timeout: 60000 }).then(() => true, () => false)
      if (!abriu) {
        if (!problemas.has('pagina')) problemas.set('pagina', { impacto: 'critical', ajuda: 'a página da ação não abriu', onde: new Map() })
        problemas.get('pagina').onde.set(`${nome} (${largura < 500 ? 'telemóvel' : 'PC'}, ${tema})`, ticker)
        continue
      }
    } else await p.waitForSelector(espera, { timeout: 60000 }).catch(() => {})
    await p.waitForTimeout(400)
    await p.addScriptTag({ path: AXE })
    const r = await p.evaluate(async () => {
      // eslint-disable-next-line no-undef
      const res = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } })
      return res.violations.map(v => ({ id: v.id, impacto: v.impact, ajuda: v.help, alvos: v.nodes.slice(0, 3).map(n => n.target.join(' ') + (v.id === 'color-contrast' && n.any[0]?.data ? ` [${n.any[0].data.fgColor} sobre ${n.any[0].data.bgColor} = ${n.any[0].data.contrastRatio}:1, texto ${n.any[0].data.fontSize}]` : '')), cores: v.id === 'color-contrast' ? v.nodes.map(n => n.any[0]?.data ? `${n.any[0].data.fgColor}/${n.any[0].data.bgColor}=${n.any[0].data.contrastRatio}` : '') : [], n: v.nodes.length }))
    })
    for (const v of r) {
      for (const c of v.cores ?? []) coresContraste.set(c, (coresContraste.get(c) ?? 0) + 1)
      const k = v.id
      if (!problemas.has(k)) problemas.set(k, { impacto: v.impacto, ajuda: v.ajuda, onde: new Map() })
      problemas.get(k).onde.set(`${nome} (${largura < 500 ? 'telemóvel' : 'PC'}, ${tema})`, `${v.n}× ex.: ${v.alvos.join(' | ')}`)
    }
  }
  await ctx.close()
}))
await browser.close()
servidor.kill()

console.log(`Página da ação: ${CASOS.length - semExemplo.length} casos testados em ${escolhidas.size} ações, além da 1.ª do ranking${semExemplo.length ? ` (sem exemplo nos dados: ${semExemplo.join(', ')})` : ''}`)
if (!problemas.size) {
  console.log(`✓ Acessibilidade: nenhum problema encontrado (WCAG 2.2 A/AA, ${PAGINAS.length} páginas, PC e telemóvel, claro e escuro)`)
} else {
  console.log(`✗ Acessibilidade: ${problemas.size} tipo(s) de problema`)
  for (const [id, v] of problemas) {
    console.log(`\n  [${v.impacto}] ${id}: ${v.ajuda}`)
    for (const [onde, txt] of [...v.onde].slice(0, 6)) console.log(`     ${onde}: ${txt.slice(0, 220)}`)
    if (v.onde.size > 6) console.log(`     … e mais ${v.onde.size - 6} sítios`)
  }
  if (coresContraste.size) {
    console.log('\n  Pares de cores com contraste fraco (texto/fundo = rácio): vezes')
    for (const [c, n] of [...coresContraste].sort((a, b) => b[1] - a[1])) console.log(`     ${c}: ${n}`)
  }
  process.exitCode = 1
}
