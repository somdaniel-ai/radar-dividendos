import { Cartao, AVISO_LEGAL } from '../componentes/Comuns'
import { Legenda } from '../componentes/Nivel'
import { useApp } from '../lib/contexto'
import { dataHora } from '../lib/formato'
import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { NOITES_PARA_AVISAR, saudeAtualizacao } from '../lib/saude'

export function Sobre() {
  const { meta } = useApp()
  const saude = saudeAtualizacao(meta)
  const { hash } = useLocation()
  useEffect(() => {
    if (hash) setTimeout(() => document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth' }), 50)
  }, [hash])
  return (
    <div className="space-y-3">
      <h1 className="text-xl font-bold">Sobre</h1>
      <Cartao>
        <p className="rounded-xl bg-amber-50 p-3 font-semibold text-amber-950 ring-1 ring-amber-200 dark:bg-amber-950/40 dark:text-amber-100 dark:ring-amber-900">{AVISO_LEGAL}</p>
        <p className="mt-3 text-sm">
          O Radar de Dividendos analisa ações e fundos disponíveis na XTB que pagam dividendos e ordena-os por uma
          pontuação de 0 a 100 que junta <b>rendimento</b>, <b>consistência</b> dos pagamentos e <b>preço atrativo</b>.
        </p>
        <p className="mt-2 text-sm">
          Os dados de mercado vêm do Yahoo Finance (que não é uma fonte oficial e pode ter erros) e são atualizados
          automaticamente. Confirme sempre a informação importante antes de investir.
        </p>
      </Cartao>

      <Cartao titulo="Como é calculado">
        <ul className="list-disc space-y-1 pl-5 text-sm">
          <li><b>Yield bruto</b> = dividendo anual ÷ preço. <b>Yield líquido</b> = bruto × (1 − imposto).</li>
          <li><b>Dividendo anual</b> = último dividendo normal × pagamentos por ano (ou soma dos últimos 12 meses).</li>
          <li><b>Extraordinários</b> (dividendos especiais) ficam fora do rendimento normal e da consistência.</li>
          <li><b>Preço justo</b> = dividendo anual ÷ yield alvo (6% por defeito).</li>
          <li><b>Posição no intervalo</b>: 0% = no mínimo, 100% = no máximo (52 semanas, 5 anos, desde sempre).</li>
          <li><b>Possivelmente suspenso</b>: o pagamento esperado passou há mais do que a tolerância e não há nova data anunciada.</li>
          <li><b>Consistência</b>: contada por anos civis completos; o ano corrente não conta.</li>
          <li><b>Pontuação</b>: 50% rendimento + 35% consistência + 15% preço, menos pontos por cada sinal de armadilha.</li>
        </ul>
        <p className="mt-2 text-xs text-slate-500">Todos os valores podem ser alterados nas Definições.</p>
      </Cartao>

      <Cartao titulo="Cores de consistência"><Legenda /></Cartao>

      <Cartao titulo={<span id="atualizacao">Dados</span>}>
        <p className="text-sm">Última atualização: <b>{dataHora(meta?.gerado_em)}</b> ({meta?.tipo_atualizacao === 'parcial' ? 'parcial' : 'completa'}).</p>
        {meta?.ultima_noite_ok && <p className="text-sm">Última atualização noturna bem-sucedida: <b>{dataHora(meta.ultima_noite_ok)}</b>.</p>}
        <div className={`mt-2 rounded-xl p-3 text-sm ${saude.avisar ? 'bg-red-50 text-red-950 ring-1 ring-red-200 dark:bg-red-950/40 dark:text-red-100 dark:ring-red-900' : 'bg-slate-50 dark:bg-slate-800/60'}`}>
          {saude.avisar
            ? <p><b>⚠️ A atualização noturna falhou nas últimas {saude.noitesFalhadas} noites.</b></p>
            : <p>A atualização noturna está a funcionar{saude.noitesFalhadas > 0 ? ` (${saude.noitesFalhadas} noite(s) com problemas; o aviso aparece ao fim de ${NOITES_PARA_AVISAR})` : ''}.</p>}
          <p className="mt-1 text-xs">Se aparecer o aviso: no GitHub, abra o separador <b>Actions</b> → <b>Publicar app</b> e veja a execução com ❌ (o passo a vermelho diz o que falhou). Se a tarefa estiver desligada, carregue em <b>Enable workflow</b>. Para tentar já, use <b>Run workflow</b>.</p>
        </div>
        {meta && <p className="text-sm">{meta.total_radar.toLocaleString('pt-PT')} ações no radar de {meta.total_universo.toLocaleString('pt-PT')} no universo
          {meta.triagem && meta.triagem.por_processar > 0 && <> ({meta.triagem.por_processar.toLocaleString('pt-PT')} ficaram para a próxima noite)</>}.</p>}
        {meta?.controlos && <ControloPrecos c={meta.controlos} />}
        {meta && meta.erros.length > 0 && (
          <details className="mt-2 text-sm"><summary className="cursor-pointer">Ações com erro na última atualização ({meta.erros.length})</summary>
            <ul className="mt-1 list-disc pl-5">{meta.erros.map(e => <li key={e.ticker}>{e.ticker}: {e.erro}</li>)}</ul>
          </details>
        )}
        {meta && meta.sem_dividendos_recentes.length > 0 && (
          <p className="mt-2 text-xs text-slate-500">Da sua lista, sem dividendos recentes (fora do radar): {meta.sem_dividendos_recentes.join(', ')}</p>
        )}
      </Cartao>
    </div>
  )
}

// controlo da qualidade dos preços em cada atualização (o Yahoo às vezes dá cotações paradas há anos)
const CONTROLOS: [string, string][] = [
  ['cotacao_antiga', 'cotação do Yahoo mais antiga do que o último fecho (usado o fecho)'],
  ['sem_cotacao', 'sem cotação do momento (usado o último fecho)'],
  ['corrigido_moeda', 'cotação noutra unidade, ×100 (corrigida)'],
  ['duvidoso', 'preço duvidoso (conta o mais alto)'],
  ['preco_desatualizado', 'preço desatualizado (fora do ranking)'],
  ['nao_negociada', 'parecem já não ser negociadas (fora do ranking)'],
  ['fora_do_intervalo', 'preço fora do intervalo de 52 semanas'],
]

function ControloPrecos({ c }: { c: Record<string, number> }) {
  const com = CONTROLOS.filter(([k]) => (c[k] ?? 0) > 0)
  return (
    <details className="mt-2 text-sm" data-controlo-precos>
      <summary className="cursor-pointer">Controlo dos preços: {com.length ? `${com.reduce((s, [k]) => s + c[k], 0)} casos` : 'tudo bem'}</summary>
      {com.length > 0 && <ul className="mt-1 list-disc pl-5">{com.map(([k, t]) => <li key={k}>{c[k]} {t}</li>)}</ul>}
      <p className="mt-1 text-xs text-slate-500">Cada ação afetada mostra o aviso na sua página. As que estão fora do ranking continuam a abrir pela pesquisa, pelos Favoritos e pela Carteira.</p>
    </details>
  )
}
