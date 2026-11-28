// Mede a rapidez da app como num telemóvel médio: processador 4× mais lento e rede "4G lenta"
// (150 ms de latência, 1,6 Mbit/s). Usa a app construída (dist/) e o browser já instalado.
//
//   npm run build && node scripts/medir-rapidez.mjs
//
// Para comparar antes/depois de uma mudança, correr as duas vezes com os mesmos dados.
import { spawn } from 'node:child_process'
import http from 'node:http'
import { readFileSync } from 'node:fs'
import { chromium } from 'playwright-core'

const PORTA = Number(process.env.PORTA_MEDIR ?? 4392)
const CONFIG = JSON.parse(readFileSync(new URL('../../config.json', import.meta.url), 'utf-8'))
const BASE = `http://localhost:${PORTA}${new URL(CONFIG.site).pathname}`
const canal = process.env.BROWSER_CANAL ?? (process.platform === 'win32' ? 'msedge' : 'chrome')
const VEZES = Number(process.env.MEDIR_VEZES ?? 3)
const PASTA = process.env.MEDIR_PASTA ?? 'dist'  // outra pasta = outra versão construída (para comparar)
const radar = JSON.parse(readFileSync(`${PASTA}/data/radar.json`, 'utf-8'))
const favs = radar.acoes.slice(0, 5).map(a => a.ticker)

const servidor = spawn(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--outDir', PASTA, '--port', String(PORTA), '--strictPort'],
  { stdio: ['ignore', 'pipe', 'inherit'] })
await new Promise((ok, falha) => {
  const t = setTimeout(() => falha(new Error('o servidor local não arrancou')), 30000)
  servidor.stdout.on('data', d => { if (String(d).includes(String(PORTA))) { clearTimeout(t); ok() } })
})
const browser = await chromium.launch({ channel: canal, headless: true })

// Com a app instalada, os pedidos passam pelo service worker, que a simulação de rede do browser
// não abrange: por isso há um intermediário lento (150 ms + 1,6 Mbit/s) entre o browser e a app.
const PORTA_LENTA = PORTA + 1
const BASE_LENTA = BASE.replace(`:${PORTA}`, `:${PORTA_LENTA}`)
const lento = http.createServer((pedido, resposta) => {
  setTimeout(() => {
    const p = http.request({ host: 'localhost', port: PORTA, path: pedido.url, method: pedido.method, headers: { ...pedido.headers, host: `localhost:${PORTA}` } }, r => {
      resposta.writeHead(r.statusCode ?? 500, r.headers)
      const porSegundo = 1.6e6 / 8
      r.on('data', bloco => {
        r.pause()
        resposta.write(bloco)
        setTimeout(() => r.resume(), (bloco.length / porSegundo) * 1000)
      })
      r.on('end', () => resposta.end())
    })
    p.on('error', () => { resposta.writeHead(502); resposta.end() })
    pedido.pipe(p)
  }, 150)
})
await new Promise(ok => lento.listen(PORTA_LENTA, ok))

async function telemovel(sw = 'block') {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, serviceWorkers: sw })
  await ctx.addInitScript(f => localStorage.setItem('radar.favoritos', JSON.stringify(f)), favs)
  const p = await ctx.newPage()
  const cdp = await ctx.newCDPSession(p)
  await cdp.send('Network.enable')
  // com service worker, a lentidão da rede vem do intermediário (ver acima)
  if (sw === 'block') await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 1.6e6 / 8, uploadThroughput: 750e3 / 8 })
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
  let bytes = 0
  const porTipo = {}
  cdp.on('Network.loadingFinished', e => { bytes += e.encodedDataLength })
  cdp.on('Network.responseReceived', e => { const u = e.response.url; const k = u.includes('/data/') ? 'dados' : u.endsWith('.js') ? 'js' : 'outros'; porTipo[e.requestId] = k })
  const porCat = { dados: 0, js: 0, outros: 0 }
  cdp.on('Network.loadingFinished', e => { porCat[porTipo[e.requestId] ?? 'outros'] += e.encodedDataLength })
  return { ctx, p, kb: () => Math.round(bytes / 1024), porCat }
}

const ms = t0 => Date.now() - t0
const res = {}
const juntar = (k, v) => { (res[k] ??= []).push(v) }

for (let i = 0; i < VEZES; i++) {
  // 1) abrir a app no Radar, sem nada em cache
  {
    const { ctx, p, kb, porCat } = await telemovel()
    const t0 = Date.now()
    await p.goto(`${BASE}#/`)
    await p.waitForSelector('li:has(a[href*="/acao/"])', { timeout: 120000 })
    juntar('Radar: abrir sem cache (ms)', ms(t0))
    await p.waitForLoadState('networkidle')
    juntar('Radar: descarregado (KB)', kb())
    juntar('  … dos quais dados (KB)', Math.round(porCat.dados / 1024))
    juntar('  … dos quais programa JS (KB)', Math.round(porCat.js / 1024))
    // 2) pesquisa: escrever e ver a lista mudar
    const campo = p.getByPlaceholder(/Pesquisar/).first()
    const t1 = Date.now()
    await campo.fill('realty')
    await p.waitForFunction(() => /realty/i.test(document.querySelector('li:has(a[href*="/acao/"])')?.textContent ?? ''), null, { timeout: 60000 }).catch(() => {})
    juntar('Radar: pesquisa (ms)', ms(t1))
    // 3) abrir uma ação
    const t2 = Date.now()
    await p.goto(`${BASE}#/acao/${encodeURIComponent(radar.acoes[0].ticker)}`)
    await p.waitForSelector('[data-voltar]', { timeout: 60000 })
    juntar('Ação: abrir (ms)', ms(t2))
    // 4) Simulador: Distribuição → Cada ação
    await p.goto(`${BASE}#/simular?modo=distribuicao`)
    await p.waitForSelector('[data-simulador-distribuicao]', { timeout: 60000 })
    const t3 = Date.now()
    await p.getByRole('tab', { name: 'Cada ação' }).click()
    await p.waitForSelector('[data-simulador-cada]', { timeout: 60000 })
    juntar('Simulador: trocar para "Cada ação" (ms)', ms(t3))
    // 5) Meta: proposta
    await p.goto(`${BASE}#/simular?ver=meta`)
    await p.waitForSelector('[data-meta-rendimento]', { timeout: 60000 })
    const t4 = Date.now()
    await p.getByLabel('Rendimento mensal líquido pretendido').fill('250')
    await p.waitForSelector('[data-numero="capital"]', { timeout: 60000 })
    juntar('Meta: proposta (ms)', ms(t4))
    await ctx.close()
  }
  // 6) 2.ª abertura (app instalada: a app e os dados ficam guardados no telemóvel)
  {
    const { ctx, p } = await telemovel('allow')
    await p.goto(`${BASE_LENTA}#/`)
    await p.waitForSelector('li:has(a[href*="/acao/"])', { timeout: 120000 })
    await p.evaluate(async () => { await navigator.serviceWorker.ready })
    await p.reload()  // a 1.ª visita só instala; os dados ficam guardados na 2.ª
    await p.waitForSelector('li:has(a[href*="/acao/"])', { timeout: 120000 })
    await p.waitForTimeout(1000)
    const t0 = Date.now()
    await p.goto(`${BASE_LENTA}#/favoritos`)
    await p.reload()
    await p.waitForSelector('li:has(a[href*="/acao/"])', { timeout: 120000 })
    juntar('Radar: abrir outra vez, com dados guardados (ms)', ms(t0))
    await ctx.close()
  }
}

const mediana = v => [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)]
console.log(`\nRapidez num telemóvel simulado (CPU 4× mais lento, 4G lenta), mediana de ${VEZES} vezes, ${radar.acoes.length} ações:`)
for (const [k, v] of Object.entries(res)) console.log(`  ${k.padEnd(42)} ${String(mediana(v)).padStart(7)}   (${v.join(', ')})`)
await browser.close()
lento.close()
servidor.kill()
