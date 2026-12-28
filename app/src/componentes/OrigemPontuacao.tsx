import { Link } from 'react-router-dom'
import { useApp } from '../lib/contexto'
import { dataHora } from '../lib/formato'
import type { AcaoCalculada } from '../lib/calculos'

/** Marca ao lado do ticker: 👤 a sua versão; ⏳ a sua decisão ainda não entrou. */
export function MarcaOrigem({ a }: { a: AcaoCalculada }) {
  if (a.origem_pontuacao === 'minha') return <span role="img" title="A sua pontuação (conta com as suas decisões)" aria-label="A sua pontuação" data-origem="minha">👤</span>
  if (a.origem_pontuacao === 'espera') return <span role="img" title="Pontuação pública: a sua decisão ainda não entrou" aria-label="Pontuação pública, a sua decisão ainda não entrou" data-origem="espera">⏳</span>
  return null
}

const comoEntra = (sessao: boolean) => (sessao ? 'Entra na próxima atualização.' : 'Só entra com sessão iniciada.')

/** Uma linha, no topo das listas: que pontuação se está a ver. */
export function LinhaOrigem() {
  const { acoes, sessao, personalizado } = useApp()
  const minhas = acoes.filter(a => a.origem_pontuacao === 'minha').length
  const espera = acoes.filter(a => a.origem_pontuacao === 'espera').length
  const n = (x: number) => `${x} ${x === 1 ? 'ação' : 'ações'}`
  return (
    <p className="text-xs text-slate-500" data-linha-origem={minhas ? 'minha' : 'publica'}>
      {minhas > 0
        ? <>👤 <b>A sua pontuação</b>: conta com as suas decisões em {n(minhas)}, com a marca 👤. Nas outras é a pública.</>
        : <>🌐 <b>Pontuação pública</b>, sem decisões suas.</>}
      {espera > 0 && <> ⏳ Em {n(espera)} a sua decisão ainda não entrou. {comoEntra(!!sessao)}</>}
      {personalizado && <> Usa os parâmetros das suas <Link to="/definicoes" className="underline">Definições</Link>.</>}
    </p>
  )
}

/** Na página da ação, por baixo dos pontos. */
export function OrigemAcao({ a, publica }: { a: AcaoCalculada; publica: number | null }) {
  const { sessao } = useApp()
  if (a.origem_pontuacao === 'minha') {
    const antiga = !!a.calculada_em && !!a.atualizado_em && new Date(a.atualizado_em).getTime() - new Date(a.calculada_em).getTime() > 3600_000
    return (
      <div className="mt-1 text-xs text-slate-600 dark:text-slate-300" data-origem-acao="minha">
        👤 <b>A sua pontuação</b>{publica != null && <> · pública: {publica.toFixed(0)}</>}
        {antiga && <div className="text-amber-700 dark:text-amber-400">dividendos calculados em {dataHora(a.calculada_em)}</div>}
      </div>
    )
  }
  return (
    <div className="mt-1 text-xs text-slate-600 dark:text-slate-300" data-origem-acao={a.origem_pontuacao ?? 'publica'}>
      🌐 Pontuação pública
      {a.origem_pontuacao === 'espera' && <div className="text-amber-700 dark:text-amber-400">⏳ A sua decisão ainda não entrou. {comoEntra(!!sessao)}</div>}
    </div>
  )
}
