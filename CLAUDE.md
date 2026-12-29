# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Radar de Dividendos: app pessoal (PWA) para analisar ações de dividendos da XTB. O README tem o manual, a explicação das fórmulas e a operação (Supabase, Telegram, cache).

Tudo é em **português de Portugal**: código (nomes de variáveis e funções), comentários, textos da app, README e mensagens de commit.

## Comandos

Motor de dados (PowerShell, dentro de `pipeline`; Python 3.12):

```powershell
python -m venv .venv; .venv\Scripts\python -m pip install --require-hashes -r requirements.txt   # só uma vez
.venv\Scripts\python -m pytest                                    # todos os testes (sem rede)
.venv\Scripts\python -m pytest tests/test_padrao.py -k intercalar # um ficheiro / um teste
.venv\Scripts\python -m radar.gerar --tickers KO.US,NOS.PT        # só estas; o resto do radar mantém-se
.venv\Scripts\python -m radar.gerar --limite 10                   # as 10 primeiras
.venv\Scripts\python ferramentas\gerar_amostra_app.py             # renovar a amostra de paridade
```

App (dentro de `app`; o CI usa Node 24):

```powershell
npm install
npm run dev                                        # http://localhost:5173/radar-dividendos/
npm test                                           # vitest
npx vitest run src/__tests__/meta.test.ts -t "nome" # um ficheiro / um teste
npm run build                                      # inclui a verificação de tipos (tsc -b); não há linter
npm run verificar                                  # depois do build: abre as páginas num browser a sério
npm run acessibilidade                             # depois do build: axe-core, WCAG 2.2 A/AA
$env:VERIFICAR_SO="meta-pc"; npm run verificar     # só algumas verificações
```

`dev` e `build` copiam `data/` para `app/public/data/` e falham se `data/radar.json` não existir: num clone novo, é preciso correr primeiro o motor.

## Arquitetura

Não há servidor próprio. O motor em Python gera JSON estático, publicado com a app React no GitHub Pages. O Supabase guarda só dados pessoais e é opcional.

```
Yahoo + PDF da XTB → pipeline/radar/gerar.py → data/*.json → app/public/data → app (recalcula no browser)
                              ↕ chave do motor                                  ↕ RLS
                              Supabase (carteira, favoritos, decisões, alertas, versões pessoais) ← ─ ┘
```

- **`gerar.py`** orquestra a execução: universo (`universo.py`, `xtb.py`) → agenda com limite de tempo (`agenda.py`) → Yahoo com cache incremental (`fornecedores/`, `cache.py`) → `analisar.py` → traduções, alertas e ficheiros JSON. Uma execução pode ficar a meio: o que não foi processado mantém a versão anterior.
- **`analisar.py`** junta os cálculos de um instrumento, sem rede: `calculos/`, `qualidade.py` (preço confirmado com o último fecho) e `recorrencia.py` (pagamentos que não se repetem). Devolve um **resumo** (vai para `radar.json`, que a app descarrega inteiro: manter pequeno) e um **detalhe** (`acoes/<TICKER>.json`).
- **`pessoais.py`** e `app/src/lib/pessoais.ts`: os dados públicos nunca usam as decisões da conta. Para as ações com confirmações, o motor calcula uma segunda versão, guarda-a na tabela `analises_pessoais` (migração 0006) e usa-a nos alertas; a app só a aplica se as decisões com que foi calculada forem as atuais.
- Alguns passos comparam ações entre si e por isso são feitos em `gerar.py`, depois da análise: preços desatualizados, pagamentos repetidos, posição no ranking. Se mudarem o resumo, têm de reescrever também o detalhe e ser aplicados às versões pessoais (`pessoais.completar`).
- **`app/src/lib/contexto.tsx`** é o estado global: carrega o radar, aplica as Definições com `recalcular()` e gere os dados pessoais. Sem sessão ficam em `localStorage`; com sessão, `sincronizar.ts` envia-os para o Supabase através de uma fila que aguenta falta de rede.
- As rotas usam `HashRouter` (GitHub Pages). Filtros e pesquisas ficam no endereço para o "voltar" os repor (`lib/posicao.ts`).
- **Edge Functions** (`supabase/funcoes/`, Deno): `precos` e `atualizar`, para o botão ⟳. Os testes de `precos` estão em `app/src/__tests__/edge-precos.test.ts`.
- **Workflows:** `publicar.yml` (todas as noites e em cada push a `main` que toque em `app/`, `pipeline/` ou `config.json`: dados, testes, build, verificações e **publicação**), `alertas.yml` (Telegram, de hora a hora), `testes.yml` (pytest).

## Coisas que têm de mudar em conjunto

- **Fórmulas:** `app/src/lib/calculos.ts` é uma cópia fiel de `pipeline/radar/calculos/*.py`. Mudar uma obriga a mudar a outra e a renovar `amostra.json` com `gerar_amostra_app.py` (precisa dos dados do motor). O teste de paridade é `calculos.test.ts`.
- **Regras que mudam os números de muitas ações:** aumentar `VERSAO_REGRAS` em `parametros.py`. Na noite em que muda, não se enviam os alertas que dependam só disso.
- **Parâmetros ⚙️:** os valores por defeito vivem só em `parametros.py` (exportados para `definicoes_padrao.json`). Um parâmetro novo leva também o tipo em `app/src/tipos.ts` e, se for editável, o campo em `Definicoes.tsx`.
- **Versões fixas:** `pipeline/requirements*.txt` são gerados a partir dos `.in` com `ferramentas/atualizar_bibliotecas.py` (nunca à mão). Nos workflows, cada ação fica presa ao SHA do commit, com a versão em comentário (`test_versoes.py`).
- **Regra do preço:** existe em `qualidade.py` e na Edge Function `precos`.
- **Tipos de alerta:** `alertas.py`, `app/src/lib/alertas.ts` e a restrição `alertas_tipo_check` no SQL.
- **Supabase:** migrações e Edge Functions são instaladas **à mão** pelo dono, no painel. Um push não as publica: avisar sempre que mudem. As migrações são numeradas e podem ser corridas mais do que uma vez.

## Privacidade (repositório, registos do Actions e site são públicos)

- Nunca escrever em registos nem em `data/` os tickers da carteira, dos favoritos ou das decisões: só contagens. O motor trata todas as ações pela mesma ordem: nunca dar prioridade às pessoais nem escondê-las uma a uma, porque se descobrem comparando execuções (`test_privacidade.py`).
- O motor usa a chave publicável e a `SUPABASE_CHAVE_MOTOR`, que só chama funções SQL de acesso mínimo. Nunca usar a chave secreta (`service_role`).
- `config.json` só tem valores públicos e é a única configuração do site, do repositório e do Supabase. Exceção: as constantes no topo das Edge Functions.
- `privado/` (extratos, Excel) está fora do Git. `extrato-real.test.ts` só corre se existir e não pode imprimir valores.

## Dados mantidos à mão (`pipeline/universo/`)

- `universo_xtb.csv` prevalece sobre a lista da XTB (`ativo=nao` retira do radar; `ticker_yahoo` força o símbolo).
- `extraordinarios.csv` e `extraordinarios_rejeitados.csv`: decisões por ficheiro; na mesma data ganha a decisão da conta.
- `confirmacoes.csv`: pagamentos em falta no Yahoo, suspensões, mudanças de calendário e aquisições. Cada linha exige fonte pública e data de verificação.
- Ações canadianas: dividendos e yield por Toronto (`.TO`); a carteira usa a cotação da linha da XTB (`cotacao_xtb`).
