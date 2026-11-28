// Verificação automática de acessibilidade (axe-core, regras WCAG 2.2 A/AA) nas páginas principais,
// no PC e no telemóvel, em modo claro e escuro. Usa a app construída (dist/) e o browser já instalado.
//
//   npm run build && node scripts/acessibilidade.mjs
//
// Sai com erro se houver problemas (para o GitHub Actions apanhar recuos).
import { spawn } from 'node:child_process'
import { readFileSync } from 'node:fs'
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
for (const [largura, altura] of [[390, 844], [1280, 900]]) {
  for (const tema of ['claro', 'escuro']) {
    const ctx = await browser.newContext({ viewport: { width: largura, height: altura }, serviceWorkers: 'block', colorScheme: tema === 'escuro' ? 'dark' : 'light' })
    await ctx.addInitScript(f => localStorage.setItem('radar.favoritos', JSON.stringify(f)), favs)
    const p = await ctx.newPage()
    for (const [nome, rota, espera] of PAGINAS) {
      await p.goto(`${BASE}${rota}`)
      await p.waitForSelector(espera, { timeout: 60000 }).catch(() => {})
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
  }
}
await browser.close()
servidor.kill()

if (!problemas.size) {
  console.log('✓ Acessibilidade: nenhum problema encontrado (WCAG 2.2 A/AA, 12 páginas, PC e telemóvel, claro e escuro)')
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
