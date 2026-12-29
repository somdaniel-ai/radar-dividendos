# Radar de Dividendos

Aplicação pessoal para analisar ações e ETFs de dividendos disponíveis na XTB, gerir a carteira, simular investimentos e receber alertas. Funciona no PC e no iPhone (instalável como app, sem App Store) e é gratuita de alojar.

> **Ferramenta de apoio pessoal. Não constitui aconselhamento financeiro nem fiscal.**

## Estado do projeto

| Fase | Descrição | Estado |
|---|---|---|
| 0 | Preparação (ferramentas, pastas, repositório) | ✅ concluída |
| 1 | Motor de dados (pipeline) com a lista inicial | ✅ concluída |
| 2 | App: Radar, página da ação e Definições | ✅ concluída |
| 3 | Universo completo da XTB | ✅ concluída |
| 4 | Supabase: login e carteira | ✅ concluída |
| 5 | Simulador, Meta de rendimento e Projeção | ✅ concluída |
| 6 | Calendário, Alertas (Telegram) e "Atualizar agora" | ✅ concluída |
| 7 | Afinações (qualidade dos dados, rapidez, acessibilidade, cópia de segurança, documentação, revisão de segurança) | ✅ concluída |

**Para depois** (nada disto impede o uso da app): mais uma camada de proteção no browser, e corrigir o erro que dois instrumentos do universo dão todas as noites.

Ideias avaliadas para o futuro (outras corretoras, notificações no iPhone, outras fontes de dados): [docs/avaliacao-corretoras-e-ideias.md](docs/avaliacao-corretoras-e-ideias.md).

## Manual de utilização

Endereço: https://somdaniel-ai.github.io/radar-dividendos/ — funciona no browser e pode ser [instalada no iPhone](#instalar-no-iphone) ou [no PC](#instalar-no-pc-chrome-ou-edge). Na primeira abertura descarrega os dados de todas as ações (uma barra mostra o progresso); depois fica tudo guardado e abre mais depressa, mesmo sem internet.

### 1. Encontrar ações interessantes (Radar)

1. O **Radar** mostra as ações que pagaram dividendos nos últimos 24 meses, das melhores para as piores **pontuações** (0–100).
2. Cada ação tem um **nível de cor** (6 = dourado escuro, o mais consistente; 1 = pagamentos irregulares) e o **yield líquido** (o que rende por ano, já sem impostos, ao preço de hoje).
3. Use a **pesquisa** (nome ou símbolo), os separadores (Empresas, REIT, BDC, Fundos fechados, ETF) e os **filtros**: por exemplo "só abaixo do preço justo" e "esconder armadilhas".
4. ⚠️ **Armadilha** quer dizer: yield alto demais, payout acima de 100%, preço a cair muito ou dividendo atrasado. Não quer dizer que a ação seja má, mas pede mais cuidado.
5. Toque na ☆ para juntar uma ação aos **Favoritos**.

### 2. Estudar uma ação

Toque no nome de uma ação para abrir a sua página:
- **"Hoje rende X%, quando costuma render Y%"**: se X for maior do que Y, a ação está mais barata do que o costume.
- **Dois preços justos:** o do seu yield alvo (por defeito 6%) e o histórico (o yield habitual da própria ação nos últimos 5 anos).
- **Gráfico dos dividendos:** azul = normais, laranja = extraordinários, verde = aumentos, vermelho = cortes. Toque num ponto para ver a data e o valor.
- **❓ Possíveis extraordinários:** pagamentos que parecem especiais. Pode confirmar ou rejeitar nas Definições.
- **Avisos sobre o preço ou os dividendos:** ❔ preço duvidoso, 🕰️ preço antigo, ⛔ fora do ranking, ⏳ pagamento por confirmar. O texto do aviso diz o que se passa; as regras estão em [Qualidade dos dados](#qualidade-dos-dados).
- **As minhas notas:** um espaço para escrever o que quiser sobre a ação.
- O link **"← Voltar a…"** leva de volta à página de onde veio, no mesmo sítio.

### 3. Acompanhar a carteira

1. Na XTB (xStation): **Histórico da conta** → exportar para Excel, com o período todo.
2. Na app: **Carteira** → **Importar extrato da XTB** → escolher o ficheiro → ver a pré-visualização → confirmar. O ficheiro é lido só no seu aparelho ([mais pormenores](#importar-o-extrato-da-xtb)).
3. A Carteira mostra as posições, o ganho ou perda, os **dividendos recebidos** comparados com o previsto e a **diversificação** (setor, país, moeda).
4. Se aparecer um aviso de **retenção a mais** (por exemplo 30% nos EUA em vez de 15%), confirme se entregou o formulário W-8BEN.
5. Também pode juntar compras à mão. Para atualizar, importe outra vez um extrato mais recente: nada fica a dobrar.

### 4. Planear (Simular)

- **Simulador → Cada ação:** com X €, quantas ações compraria e quanto receberia por mês.
- **Simulador → Distribuição:** reparta um valor por várias ações (em %) e veja o rendimento e o peso por setor e país. Guarde como **cenário**.
- **Meta de rendimento:** "quero X € por mês". A app propõe uma carteira dentro dos limites que escolher (máximo por empresa, setor e país).
- **Projeção:** como a carteira pode crescer ao longo dos anos, com entradas mensais e reinvestimento dos dividendos.

### 5. Datas e alertas

- **Calendário:** datas ex-dividendo e de pagamento das ações da carteira e dos favoritos. Para receber um dividendo, é preciso ter a ação **antes** da data ex-dividendo.
- **Alertas** (só com conta): uma mensagem por dia no Telegram com novas datas, aumentos ou cortes, atrasos, preços atrativos e preços duvidosos ou desatualizados. Escolhe-se tudo em Definições → Alertas.
  - **❔ Preço duvidoso:** o preço do momento está a mais de 15% do último fecho. Pode ser verdade (uma grande queda) ou um erro do Yahoo: confirme na XTB. No máximo um aviso por semana e por ação.
  - **🕰️ Preço desatualizado:** a ação está há 5 dias úteis ou mais sem preço novo, ou parece já não ser negociada. Um aviso por cada paragem.
  - Quando estes dois alertas começam, as ações que já estão assim vêm todas num só aviso. Depois, só avisam quando acontece a outra ação.
- **⟳** (só com conta): atualiza os preços na hora ou lança uma atualização completa ([mais pormenores](#atualizar-agora-)).

### 6. Ajustar à sua maneira (Definições)

- **Impostos:** taxa simples (30%) ou modo avançado por país. **Confirme as taxas por si.**
- **Pesos da pontuação, yield alvo, limites das armadilhas, colunas do Radar e tema claro ou escuro.** As alterações recalculam tudo na hora. O botão "Repor valores por defeito" desfaz tudo.
- **Cópia de segurança:** o botão **Exportar cópia** descarrega um ficheiro com os favoritos, as notas, a carteira, as definições, as decisões e os cenários. **Importar cópia…** mostra o que o ficheiro tem e, se confirmar, põe tudo como estava nele (o que não estiver no ficheiro é apagado). Faça uma cópia de vez em quando se usar a app sem conta: limpar os dados do browser apaga tudo.

### 7. Com conta ou sem conta

- **Sem conta** pode usar tudo, exceto os alertas e o ⟳. Os seus dados ficam **só nesse aparelho**: ninguém, nem o dono do site, os vê.
- **A conta** (botão **Entrar**, com o GitHub) serve para ter tudo igual no PC e no iPhone. Neste site, só o dono pode entrar. Quem quiser conta e alertas pode ter [uma cópia própria](#ter-uma-cópia-própria), gratuita.

### Perguntas frequentes

- **Os dados são de quando?** Atualizam-se todas as noites. A hora está na página **Sobre**. Se aparecer "desatualizado" numa ação, o Yahoo não a atualizou nessa noite.
- **Apareceu um aviso vermelho no topo.** A atualização noturna falhou 3 noites seguidas. A página **Sobre** explica o que fazer.
- **Um dividendo parece errado.** Pode ser um extraordinário que o Yahoo juntou ao normal. Veja a lista de possíveis extraordinários nas Definições.
- **Isto é aconselhamento?** Não. **Ferramenta de apoio pessoal. Não constitui aconselhamento financeiro nem fiscal.**

## Ter uma cópia própria

Para quem quer a **sua** versão da app: com a sua conta, os seus alertas no Telegram e o botão ⟳. **Tudo é gratuito** e não é preciso saber programar, mas conte com cerca de 1 hora e alguma paciência com os menus em inglês.

O que vai ter:
- um site seu (`https://<utilizador>.github.io/<repositório>/`) com o radar atualizado todas as noites;
- os seus dados pessoais **só no seu aparelho** ou na **sua** conta. O site publica apenas dados públicos das ações.

> **Regra de ouro:** o repositório é público. Chaves secretas, tokens e palavras-passe vão **só** para os "Secrets" do GitHub ou do Supabase, nunca para ficheiros. A única chave que vai para o `config.json` é a **chave publicável** (`sb_publishable_…`), feita para ser pública.

### Passo 1 — A app (obrigatório, ~15 minutos)

1. Crie uma conta gratuita em https://github.com.
2. Abra https://github.com/somdaniel-ai/radar-dividendos e carregue em **Fork** → **Create fork**.
3. No **seu** repositório: **Settings** → **Pages** → em "Build and deployment", **Source** = **GitHub Actions**.
4. **Antes de ligar as tarefas automáticas**, abra o ficheiro `config.json` e carregue no lápis (✏️ "Edit this file"). Mude:
   - `site` → `https://<o seu utilizador>.github.io/<nome do repositório>/` (com a barra no fim);
   - `repositorio` → `<o seu utilizador>/<nome do repositório>`;
   - `supabase_url` e `supabase_chave_publica` → `""` (vazio), por agora. Assim a sua cópia nunca fica ligada à conta do dono original.

   Carregue em **Commit changes**.
5. Só agora: separador **Actions** → carregue em **"I understand my workflows, go ahead and enable them"**. Depois **Publicar app** → **Run workflow** → **Run workflow**. É a primeira publicação (demora cerca de 30 minutos).
6. Abra o seu site. Na primeira noite aparecem as primeiras ações. O universo completo (milhares de instrumentos) vai sendo verificado ao longo de **algumas noites**. Para acelerar: **Actions** → **Publicar app** → **Run workflow** (até 180 minutos de dados de cada vez).

Sem conta, a app funciona toda (Radar, Simulador, Carteira, favoritos, notas). Os dados ficam no aparelho: use a **cópia de segurança** das Definições.

A lista manual de ações (`pipeline/universo/universo_xtb.csv`) é a do dono original. Pode editá-la à vontade: ver [Lista de ações e símbolos](#lista-de-ações-e-símbolos).

### Passo 2 — A conta (opcional, ~30 minutos)

Serve para ter tudo igual no PC e no telemóvel, e é precisa para os alertas e o ⟳.

1. Crie uma conta gratuita em https://supabase.com → **New project**. Região **Europe (Ireland)**. Guarde a palavra-passe da base de dados num gestor de palavras-passe: a app não a usa.
2. No projeto: **SQL Editor** → **New query**. Cole o conteúdo de cada ficheiro de `supabase/migracoes/`, **por ordem** (de `0001` a `0006`), e carregue em **Run** em cada um.
3. Login com o GitHub. No GitHub: foto → **Settings** → **Developer settings** → **OAuth Apps** → **New OAuth App**:
   - Homepage URL = o seu site;
   - Authorization callback URL = `https://<id do projeto>.supabase.co/auth/v1/callback`.

   Depois **Generate a new client secret**.
4. No Supabase: **Authentication** → **Sign In / Providers** → **GitHub** → ligar. Cole o *Client ID* e o *Client secret* **diretamente aí** (não os guarde em mais lado nenhum).
5. **Authentication** → **URL Configuration**: *Site URL* = o seu site; em *Redirect URLs* junte também o seu site.
6. **Project Settings** → **API Keys**: copie o *Project URL* e a **Publishable key** (`sb_publishable_…`) para `supabase_url` e `supabase_chave_publica` no `config.json` → **Commit changes**. **Nunca** a *Secret key*.
7. Quando a publicação terminar: na app, **Definições** → **Entrar com GitHub**. O primeiro login cria a sua conta.
8. Feche a porta a outras pessoas: **Authentication** → **Sign In / Providers** → desligue **"Allow new users to sign up"**. A partir daí, só a sua conta existe.

### Passo 3 — Alertas no Telegram (opcional, precisa do passo 2)

1. Supabase → **SQL Editor**: `select privado.nova_chave_motor();` → **Run**. Copie o resultado e, no GitHub, crie um segredo:
   - vá a **Settings** → **Secrets and variables** → **Actions** → **New repository secret**;
   - nome `SUPABASE_CHAVE_MOTOR`, valor = o que copiou.

   Esta chave também faz o motor ler as suas decisões sobre extraordinários.
2. No Telegram, fale com **@BotFather** → `/newbot` → escolha um nome. Ele dá um **token**: guarde-o no segredo `TELEGRAM_TOKEN`.
3. Envie uma mensagem qualquer ao seu bot. Depois abra `https://api.telegram.org/bot<TOKEN>/getUpdates` e copie o número em `"chat":{"id": …}` para o segredo `TELEGRAM_CHAT_ID`. Depois apague essa página do histórico do browser, porque o endereço tem o token.
4. **Actions** → **Enviar alertas** → **Run workflow** → modo **teste**. Deve chegar uma mensagem ao Telegram.
5. Na app, em **Definições** → **Alertas**, escolha o que quer receber e a hora.

### Passo 4 — Botão ⟳ "Atualizar agora" (opcional, precisa do passo 2)

1. Em `supabase/funcoes/precos/index.ts` e `supabase/funcoes/atualizar/index.ts`, mude as linhas do topo:
   - `ORIGEM` → `https://<o seu utilizador>.github.io`;
   - `SUPABASE_URL` → o seu *Project URL*;
   - `REPO` → `<utilizador>/<repositório>` (só em `atualizar`).
2. Instale as duas funções pelo painel do Supabase, como explicado em [Atualizar agora (⟳)](#atualizar-agora-).
3. Nos segredos das Edge Functions (**Edge Functions** → **Secrets**), crie:
   - `DONO_ID` = o seu *User UID* (**Authentication** → **Users**);
   - `GITHUB_TOKEN_ATUALIZAR` = um token criado como em [Renovar o token do GitHub](#renovar-o-token-do-github-uma-vez-por-ano), mas para o seu repositório.

### Receber as melhorias do original

No seu repositório, o botão **Sync fork** → **Update branch** traz as novidades. Se o GitHub avisar de um conflito no `config.json`, mantenha a **sua** versão.

### Custos e limites

- **GitHub Actions e Pages:** gratuitos em repositórios públicos.
- **Supabase (plano gratuito):** pausa projetos parados uma semana, mas a atualização noturna "acorda-o" todas as noites.
- **Telegram:** gratuito.
- **Sem cartão de crédito em lado nenhum.**

## Estrutura das pastas

| Pasta | Para que serve |
|---|---|
| `pipeline/` | O "motor de dados" em Python: descarrega preços e dividendos (Yahoo Finance), faz os cálculos e gera os ficheiros de dados que a app lê. |
| `pipeline/universo/` | Lista de ações a analisar (`universo_xtb.csv`) e tabela de conversão de símbolos XTB → Yahoo (`sufixos.csv`). Pode ser editada à mão. |
| `supabase/migracoes/` | Os comandos SQL que criam as tabelas da conta no Supabase (só a estrutura; nunca dados). |
| `app/` | A aplicação web (o que se vê no browser/iPhone), feita em React. |
| `.github/workflows/` | Tarefas automáticas do GitHub (ex.: atualizar os dados todas as noites). |
| `privado/` | Os seus ficheiros pessoais (Excel, extratos da XTB). **Nunca é enviada para o GitHub** — está bloqueada no `.gitignore`. |

## Programas necessários (no Windows)

- Git
- Node.js (versão LTS)
- Python 3.12
- GitHub CLI (`gh`)

## A app

**Endereço:** https://somdaniel-ai.github.io/radar-dividendos/

| Página | O que tem |
|---|---|
| **Radar** | Todas as ações com dividendos, ordenadas pela pontuação. No PC aparece uma tabela que ocupa a largura do ecrã (clique no título de uma coluna para ordenar). Ao descer a página, os títulos das colunas ficam presos debaixo da barra do topo. O botão **Colunas** escolhe as colunas visíveis (por defeito ficam escondidas Yield bruto, Frequência e Pos. 52s). Só numa janela muito estreita aparece scroll para o lado, com o nome da ação sempre fixo. No telemóvel aparecem cartões, com "Ordenar por". Mostra 100 de cada vez (botões "Mostrar mais" e "Mostrar todas"). Tem pesquisa, separadores por categoria (Empresas, REIT, BDC, Fundos fechados) e filtros: setor, país, moeda, frequência, nível de cor, yield, payout, só abaixo do preço justo, esconder armadilhas e esconder fora dos limites de yield. |
| **Página da ação** | Todas as métricas e os dois preços justos, com a frase "hoje rende X%, quando costuma render Y%". Gráfico dos dividendos **por ano** ou **por pagamento** (5 anos / 10 anos / tudo): normais a azul, extraordinários a laranja, aumentos a verde e cortes a vermelho; ao tocar num ponto vê a data, o valor e a variação. Também tem o gráfico do preço, a explicação do nível de cor e da pontuação, as próximas datas, os possíveis extraordinários, a descrição da empresa (tradução automática, com "ver original") e as suas notas. Se a mesma empresa existir na XTB em várias bolsas ou moedas (mesmo ISIN), mostra todas as versões, com a versão **em EUR** assinalada (evita a comissão de conversão de moeda). |
| **Favoritos** | As ações marcadas com ☆. |
| **Carteira** 💼 | As suas posições, importadas do extrato da XTB (ou compras escritas à mão): quantidade, preço médio e lotes de cada ação, dividendos **reais** recebidos (por mês, por ano e por ação) comparados com o previsto, aviso quando a retenção na fonte é maior do que devia (ex.: 30% nos EUA sem o W-8BEN, em vez de 15%) e a diversificação por setor, país, moeda e categoria. No Radar, as ações que já tem aparecem com 💼. As **posições** aparecem numa tabela no PC (títulos presos ao descer, ordenar ao clicar no título, botão **Colunas**): ação com o nível de cor, quantidade, preço médio e atual (na moeda da bolsa), valor atual, ganho/perda (€ e %, já com o efeito do câmbio), peso, previsto por mês, yield atual e yield sobre o custo (líquidos), frequência (mensal, trimestral…), próxima data ex-dividendo e próximo pagamento (✓ confirmada / ≈ estimada, com os dias que faltam) e dividendos recebidos; no fundo, a linha de **totais** (com o investido e o yield sobre o custo da carteira). Clicar numa posição abre os lotes de compra. No telemóvel ficam cartões, com "Ordenar por". |
| **Calendário** 📅 | Datas ex-dividendo e de pagamento das ações da carteira e dos favoritos, em **lista** (próximos 12 meses, com o total previsto de cada mês) ou **mês a mês** (grelha, com os dividendos já recebidos). **✓ confirmada** = anunciada pela empresa; **≈ estimada** = última data + frequência habitual (o pagamento estimado usa o atraso habitual entre a data ex e o pagamento). Na carteira mostra quanto vai receber (líquido); nos favoritos, o dividendo por ação. Lembrete: para receber, é preciso ter a ação **antes** da data ex-dividendo. No telemóvel, o "Sobre" passou para o rodapé. |
| **Alertas** 🔔 | Novidades das ações da carteira e dos favoritos, procuradas todas as noites: 📅 nova data ex-dividendo (com a data limite para comprar), ⏳ véspera da data ex (último dia útil para comprar), 📈📉 aumento ou corte do dividendo, ⏰ pagamento atrasado, 💚 preço abaixo do preço justo e 🔥 yield líquido acima do limite (⚠️ se tiver sinais de armadilha), e ⚠️ falha da atualização noturna. Chegam numa só mensagem do **Telegram** por dia, à hora escolhida (por defeito 08:30 de Lisboa), e ficam na página 🔔 (com sessão iniciada), onde se marcam como lidos. Tudo se escolhe nas Definições → Alertas: cada tipo para a carteira e/ou favoritos, hora, limite do yield, valores em € (com a moeda original entre parênteses). O mesmo alerta nunca chega duas vezes. |
| **Simular** 🧮 | **Simulador** — *Cada ação*: com X € (por defeito o valor das Definições), quantas ações compraria em cada ação do Radar (frações permitidas) e quanto receberia por mês e por ano, bruto e líquido; separadores por categoria, ⭐ Favoritos e 💼 Carteira. *Distribuição*: várias ações com percentagens (têm de somar 100%), com o nível, yield, pontos, setor, país/moeda, ⚠️ armadilhas, ✓ abaixo do preço justo e 💼 quanto já tem investido em cada uma; resumo em % por setor, categoria, país, moeda e nível; botões "Partes iguais" e "Adicionar todos os favoritos"; **cenários** guardados com nome (no aparelho e na conta). **Meta de rendimento** — "quero X € por mês líquidos": escolhe as melhores pontuações respeitando os **limites**, que se mudam com barras deslizantes na própria página (máximo por empresa, por setor e por país, nível mínimo) e interruptores (excluir armadilhas, só favoritos); a proposta e o capital necessário mudam logo, e ao largar a barra o valor fica gravado nas Definições (os dois sítios mostram sempre o mesmo e sincronizam com a conta). Mostra a distribuição por setor e por país, que pode abrir no Simulador. **Projeção** — a partir da carteira, de um cenário guardado ou de valores à mão: entrada mensal, anos, reinvestir os dividendos (sim/não), crescimento do dividendo (histórico dos últimos 5 anos das suas ações, pesado pelo valor e limitado a ±15%, ou manual) e do preço (manual); gráficos do valor e do rendimento mensal ano a ano e a tabela com os mesmos números. Se o yield de partida passar de 10%, aparece um aviso (yields altos vêm muitas vezes com descidas do preço e cortes) e o botão **Ver cenário prudente** (preço e dividendo a descer 3% por ano), com "Voltar aos valores anteriores". Em todo o Simulador, o símbolo e o nome de cada ação abrem a página dela; ao voltar para trás fica tudo como estava (separador, filtros, pesquisa, ordenação, distribuição e a posição na página). Não é aconselhamento financeiro. |
| **Definições** | Cartão **Conta** (entrar com o GitHub e estado da sincronização; para os visitantes, explica que a conta é só do dono). Cartão **Cópia de segurança** (exportar e importar um ficheiro com os dados pessoais). Todos os parâmetros ⚙️. As alterações recalculam o radar na hora. Botão "Repor valores por defeito". **Colunas do Radar** (as mesmas do botão Colunas). Cartão **Universo**: quantos instrumentos o motor acompanha e um espaço para colar ou importar uma lista de símbolos (ex.: da XTB) — mostra o estado de cada um, junta-os aos favoritos e copia os que faltam. |
| **Sobre** | Aviso legal, explicação dos cálculos, legenda das cores e estado da última atualização. |

### Atualizar agora (⟳)

Com sessão iniciada, o botão **⟳** no topo abre um painel com a hora dos dados e dois botões:
- **Atualizar preços:** em segundos, pede ao Yahoo os preços do momento das ações da **carteira e dos favoritos** (no máximo 60) e os câmbios. A app recalcula o yield, o preço justo, a pontuação e o valor da carteira. Os preços novos ficam **só nesse aparelho** e são substituídos pela atualização seguinte dos dados. Só acontece quando se carrega no botão.
- **Lançar atualização completa:** pede ao GitHub uma atualização como a da noite, com todas as ações. Demora 10 a 20 minutos se os dados do dia já tiverem sido descarregados, ou cerca de hora e meia se não; o painel mostra o estado e, no fim, o botão "Recarregar a app". Não deixa lançar outra enquanto houver uma a correr.

Funciona com duas **Edge Functions** do Supabase (código em `supabase/funcoes/`), instaladas pelo painel do Supabase (Edge Functions → Deploy a new function → Via Editor → colar o ficheiro → Deploy, com "Verify JWT with legacy secret" desligado, porque a verificação é feita no código):
- `precos` só fala com o Yahoo. Não lê nem grava nada na base de dados.
- `atualizar` usa um token do GitHub guardado nos segredos do Supabase.

As duas só respondem ao dono da app (sessão válida e número de utilizador igual ao segredo `DONO_ID`) e só a pedidos vindos do endereço da app.

#### Renovar o token do GitHub (uma vez por ano)

O painel ⟳ avisa 30 dias antes de o token expirar. Para criar um novo:
1. GitHub → foto (canto superior direito) → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. Nome `radar-atualizar`, validade 1 ano, **Only select repositories** → `radar-dividendos`, permissões → **Actions: Read and write** (nada mais) → **Generate token**.
3. Copiar o token (sem o colar em mais lado nenhum) e, no Supabase → **Edge Functions** → **Secrets**, substituir o valor de `GITHUB_TOKEN_ATUALIZAR`.
4. Apagar o token antigo no GitHub.

### Conta e sincronização (Supabase)

Sem sessão iniciada, tudo fica **só no aparelho**. Com o botão **Entrar** (login com o GitHub), a carteira, os favoritos, as notas, as definições, as colunas do Radar e as decisões sobre extraordinários ficam guardados na sua conta e aparecem iguais no PC e no iPhone.

- **Primeiro login num aparelho:** junta o que está no aparelho com o que está na conta, sem perder nada (se a mesma coisa existir nos dois lados, ganha a conta).
- **Depois disso**, cada alteração vai logo para a conta. Ao voltar à app, lê-se a versão da conta.
- **Sem rede:** as alterações ficam guardadas no aparelho e são enviadas quando a ligação voltar (o ícone mostra ⚠️ enquanto houver alterações por enviar).
- **Sair** apaga a cópia deste aparelho; os dados continuam na conta.
- Os dados estão no Supabase (UE, Irlanda). Cada tabela tem **RLS** (cada conta só vê as suas linhas) e a criação de contas novas está **desligada**: só a sua conta existe.

### Importar o extrato da XTB

1. Na XTB (xStation): **Histórico da conta** → exportar para Excel (`.xlsx`), com o período todo.
2. Na app: **Carteira** → **Importar extrato da XTB** → escolher o ficheiro.
3. A app mostra uma pré-visualização: quantas operações reconheceu e se as posições calculadas **batem certo** com a folha `Open Positions` do extrato. Só grava se confirmar.
4. Pode importar outra vez mais tarde: operações repetidas não são duplicadas (cada uma tem o ID da XTB).
5. Se escreveu uma compra à mão e ela aparecer depois no extrato (mesma ação, mesmo dia e mesma quantidade), a compra à mão é **substituída** pela do extrato, para não contar duas vezes. A pré-visualização mostra quais.

O ficheiro é lido **só no browser**: não é enviado para lado nenhum, e o número de conta nunca é lido. Só as operações (compras, vendas, dividendos, retenções…) vão para a sua conta.

### Instalar no iPhone

> Se já tinha a app instalada e quer usar a conta: abra a app → **Definições** → **Entrar com GitHub** (ver "Entrar no iPhone" abaixo).

1. Abra o **Safari**. Tem de ser o Safari, não o Chrome.
2. Vá a https://somdaniel-ai.github.io/radar-dividendos/
3. Toque no botão **Partilhar**: o quadrado com uma seta para cima, na barra de baixo.
4. Deslize a lista para baixo e toque em **"Adicionar ao ecrã principal"**.
5. Confirme o nome ("Dividendos") e toque em **Adicionar**.
6. A app aparece no ecrã principal com o ícone do radar e abre em ecrã inteiro, como uma app normal.

#### Entrar no iPhone

1. Abra a app a partir do ícone no ecrã principal.
2. Toque em **Definições** (barra de baixo) → cartão **Conta** → **Entrar com GitHub**.
3. Abre-se a página do GitHub: entre com o seu utilizador e palavra-passe (e o código de verificação, se tiver). Se pedir, toque em **Authorize**.
4. Volta sozinho à app, com "Sessão iniciada como …" e "☁️ Sincronizado". A carteira, os favoritos e as definições do PC aparecem.
5. Se não voltar à app com a sessão iniciada (por exemplo, se a página acabar no **Safari**), feche essa página, abra a app pelo ícone e repita o passo 2: o GitHub já se lembra de si, por isso costuma bastar um toque.

### Instalar no PC (Chrome ou Edge)

1. Abra https://somdaniel-ai.github.io/radar-dividendos/
2. Na barra de endereço, à direita, clique no ícone de **instalar**: um ecrã com uma seta. Em alternativa, abra o menu **⋮** e escolha **"Instalar Radar de Dividendos"** (no Edge: **Aplicações → Instalar este site como uma aplicação**).
3. A app fica no menu Iniciar e pode ser afixada na barra de tarefas.

A app funciona **sem internet** com os dados da última vez que foi aberta. Quando há uma versão nova, atualiza-se sozinha.

### Experimentar a app no PC antes de publicar

Primeiro corra o pipeline (ver abaixo). Depois, num terminal:

```
cd app
npm install
npm run dev
```

Abra o endereço que aparece (normalmente http://localhost:5173/radar-dividendos/).

| Comando (dentro de `app`) | O que faz |
|---|---|
| `npm test` | Testes da app, incluindo o teste de paridade: confirma que as fórmulas da app dão os mesmos resultados que o pipeline, para 33 ações reais e 5 conjuntos de Definições |
| `npm run build` | Constrói a versão final da app na pasta `app/dist` |
| `npm run verificar` | Depois do `build`: abre a app num **browser a sério** (o Edge do PC, ou o Chrome no GitHub) e confirma que todas as páginas abrem sem erros, que a tabela do Radar cabe em ecrãs de 1366 e 1920 px sem scroll para o lado, que os títulos ficam presos e que a primeira abertura mostra a barra de progresso. Guarda capturas de ecrã em `app/verificacao/` (não vai para o Git). Para correr só algumas verificações: `VERIFICAR_SO=nome1,nome2`. |
| `npm run acessibilidade` | Depois do `build`: verifica as regras de acessibilidade WCAG 2.2 A/AA (contraste, nomes dos campos, teclado, leitores de ecrã) nas páginas principais e numa ação de cada caso (cada nível, data confirmada, extraordinário…), no PC e no telemóvel, em modo claro e escuro. Também corre no GitHub antes de publicar. |
| `npm run rapidez` | Depois do `build`: mede os tempos da app num "telemóvel lento" simulado (processador 4× mais lento, rede 4G lenta). Serve para comparar antes e depois de uma mudança. |
| `npm run icones` | Volta a gerar os ícones a partir de `public/icone.svg` |

### Publicação automática

A tarefa **"Publicar app"** do GitHub (`.github/workflows/publicar.yml`) faz tudo sozinha:
1. descarrega os dados;
2. corre os testes;
3. constrói a app;
4. publica-a.

Quando corre:
- **todas as noites** às 02:15 UTC (02:15 em Lisboa no inverno, 03:15 no verão), com até 3 horas para os dados;
- quando há alterações ao código (não conta como atualização noturna; demora poucos minutos se os dados do dia já estiverem na cache);
- à mão: no GitHub, separador **Actions** → **Publicar app** → **Run workflow** (pode indicar quantos minutos).

Antes de publicar, a tarefa corre os testes e a verificação num browser (`npm run verificar`). Se alguma página não abrir, **não publica**, e a versão anterior continua no ar.

Se uma página da app falhar no seu aparelho, aparece uma mensagem em português ("Ups, esta página teve um problema"), com os botões "Tentar outra vez" e "Recarregar a app", em vez de um ecrã em branco. O menu continua a funcionar.

#### Onde fica a cópia local dos dados

A cópia local dos dados tem os preços, a triagem, as traduções e a lista da XTB: são `pipeline/cache/` e `data/`, com ~200–300 MB quando o universo estiver completo.
- **Nunca vai para o Git:** as duas pastas estão no `.gitignore`. Assim, o repositório não cresce todas as noites.
- **Fica na cache do GitHub Actions**, que não tem histórico. Cada execução guarda uma cópia nova; no fim, o passo "Arrumar a cache" apaga as antigas e ficam só as 3 mais recentes.
- **É guardada mesmo que algum passo falhe**, para a noite seguinte continuar onde parou.
- **Não tem dados pessoais:** um pull request pode ler a cache, por isso `pipeline/ferramentas/limpar_cache.py` limpa-a antes de ser guardada (e põe a mesma hora em todos os ficheiros). Se a limpeza falhar, a cópia não é guardada.
- **Limites do GitHub (grátis):** até 10 GB de cache por repositório. Uma cache que não seja usada durante 7 dias é apagada automaticamente.

**Se a cache for apagada** (ex.: as atualizações pararam mais de 7 dias):
1. Na noite seguinte, a tarefa vai buscar ao **site publicado** o radar, as páginas das ações, as traduções e o estado de cada instrumento (`data/universo.json`). O script é `pipeline/ferramentas/recuperar_publicado.py`.
2. A triagem é reconstruída a partir daí. Quem estava sem dividendos não volta a ser verificado antes dos 60 dias.
3. O radar continua visível, com as ações marcadas como desatualizadas até serem atualizadas.
4. Só os **preços históricos** voltam a ser descarregados: as ~3 000 ações do radar levam 1 a 2 noites.
5. O modelo de tradução volta a ser preparado sozinho (~10 minutos).

Não se perde nada que não se recupere sozinho. Os seus favoritos, notas e definições estão no aparelho e não dependem disto.

#### A atualização noturna nunca se desliga sozinha

Num repositório público sem alterações durante **60 dias**, o GitHub desliga as tarefas agendadas. Como os dados não vão para o Git, isto podia acontecer. Por isso, a cada execução, o primeiro passo ("Manter a atualização noturna ativa") volta a ativar a tarefa pela API do GitHub (`PUT …/actions/workflows/publicar.yml/enable`). Isso conta como atividade e reinicia o contador. **Não há commits automáticos** e o histórico do repositório não cresce.

Se mesmo assim a tarefa for desligada (o GitHub envia um email a avisar), basta ir ao separador **Actions** → **Publicar app** → **Enable workflow**.

#### O Supabase nunca adormece

O plano gratuito do Supabase pausa projetos sem atividade durante uma semana. Todas as noites, a atualização chama a função `ping()` do Supabase (só devolve "ok", não lê dados de ninguém), o que conta como atividade. Se o Supabase estiver em baixo, o resto da atualização continua.

#### Aviso de falhas

Se a atualização noturna falhar **3 noites seguidas**, aparece um aviso vermelho no topo de todas as páginas da app. A página **Sobre** explica o que fazer. Há dois casos:
- **A noite falhou de todo e não publicou nada:** a app vê que a "última atualização noturna bem-sucedida" (`ultima_noite_ok` em `data/meta.json`) tem mais de 3 dias.
- **A noite publicou, mas com problemas** (o Yahoo bloqueou ou nada foi processado): o pipeline conta essas noites em `noites_com_problemas`.

As atualizações curtas, feitas depois de uma alteração ao código, não contam. Se a atualização noturna (ou a pedido) falhar, também chega um alerta pelo Telegram na mensagem diária seguinte (pode desligar-se nas Definições → Alertas).

## Motor de dados (pipeline)

O pipeline vai buscar ao Yahoo Finance os preços, os dividendos e o perfil de cada ação da lista, faz todos os cálculos e grava ficheiros na pasta `data/`:

| Ficheiro | Conteúdo |
|---|---|
| `data/radar.json` | Resumo de todas as ações que pagaram dividendos nos últimos 24 meses, ordenadas pela pontuação |
| `data/acoes/<TICKER>.json` | Detalhe de cada ação: histórico de dividendos, valores por ano, preços para gráficos |
| `data/cambios.json` | Câmbios para EUR |
| `data/meta.json` | Data/hora da atualização, universo, triagem, traduções e erros |
| `data/universo.json` | Estado de cada instrumento do universo (no radar, sem dividendos, por verificar…) |
| `data/definicoes_padrao.json` | Valores por defeito de todos os parâmetros ⚙️ |

### Primeira instalação (só uma vez)

Abra um terminal no VS Code (**Terminal → Novo Terminal**) e escreva:

```
cd pipeline
python -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements.txt
```

### Atualizar a yfinance (se o Yahoo mudar)

A **yfinance** é a biblioteca que vai buscar os dados ao Yahoo. Por segurança, o motor usa sempre as mesmas versões das bibliotecas, que não mudam sozinhas. Se o Yahoo mudar alguma coisa, a yfinance costuma ter uma versão nova poucos dias depois, e é preciso instalá-la à mão.

**Quando fazer isto:** os alertas dizem que a atualização noturna falhou, ou a app mostra o aviso vermelho, e em **Actions** → **Publicar app** → a última execução → **Descarregar dados e calcular** há erros em quase todas as ações. Se for só uma ou outra ação, ou uma só noite, não é disto: espere pela noite seguinte.

**O mais fácil:** abra o projeto no Claude Code e peça "Atualiza a yfinance e diz-me o resultado antes de publicar".

**À mão, passo a passo** (uns 5 minutos):

1. Abra a pasta do projeto no VS Code (ou no Antigravity) e depois **Terminal → Novo Terminal**.
2. Escreva estas linhas, uma de cada vez, com Enter no fim de cada uma:

   ```
   git pull
   cd pipeline
   .venv\Scripts\python ferramentas\atualizar_bibliotecas.py yfinance
   ```

3. Espere pelo fim. O programa procura a versão nova, instala-a neste PC, corre os testes e pede dados verdadeiros ao Yahoo. No fim aparece uma destas mensagens:
   - **"Correu tudo bem"**: siga para o passo 4.
   - **"Já tem as versões mais recentes"**: ainda não há correção. Tente outra vez daqui a um ou dois dias. O site continua a mostrar os últimos dados bons.
   - **"Ficou tudo como estava"**: a versão nova não passou nos testes e nada mudou. Tente mais tarde ou peça ajuda, copiando o texto do terminal.
4. Só na primeira vez neste PC, diga ao Git com que nome publica. Use o email anónimo do GitHub, porque o histórico é público: está em GitHub → **Settings** → **Emails** e acaba em `@users.noreply.github.com`.

   ```
   git config user.name "o seu nome no GitHub"
   git config user.email "o email anónimo do GitHub"
   ```

5. Publique, também uma linha de cada vez:

   ```
   git add requirements.txt
   git commit -m "Atualizar a yfinance"
   git push
   ```

6. No GitHub, veja em **Actions** se a tarefa **Publicar app** acaba com ✓ (pode levar até 3 horas, se houver muitos dados por descarregar).

**Para desfazer** depois de publicar: na pasta `pipeline`, escreva `git revert --no-edit HEAD`, depois `git push`, e por fim `.venv\Scripts\python -m pip install --require-hashes -r requirements.txt`. Faça-o logo a seguir, antes de publicar outras alterações, porque o primeiro comando anula a última.

### Utilização

Dentro da pasta `pipeline`:

| O que quer fazer | Comando |
|---|---|
| Atualizar os dados (só a lista manual) | `.venv\Scripts\python -m radar.gerar` |
| Atualizar com a lista completa da XTB, durante no máximo 30 minutos (PowerShell) | `$env:RADAR_LISTA_XTB="sim"; $env:RADAR_MINUTOS_DADOS="30"; .venv\Scripts\python -m radar.gerar` |
| Atualizar só algumas ações (as restantes ficam no radar como estavam) | `.venv\Scripts\python -m radar.gerar --tickers KO.US,NOS.PT` |
| Correr os testes automáticos dos cálculos | `.venv\Scripts\python -m pytest` |
| Recriar a lista de ações a partir do Excel antigo e do extrato da XTB | `.venv\Scripts\python ferramentas\importar_excel.py` |
| Comparar os resultados com o Excel (grava em `privado/comparacao_excel.md`) | `.venv\Scripts\python ferramentas\comparar_excel.py` |
| Gerar a amostra para o teste de paridade da app (depois de mudar fórmulas) | `.venv\Scripts\python ferramentas\gerar_amostra_app.py` |

### Universo: lista da XTB + lista manual

O universo junta duas listas:
1. **A lista oficial da XTB**: o PDF público "Tabela de especificações – Instrumentos do mercado organizado (OMI)", com ações e ETF reais (não CFD). O `robots.txt` do site não proíbe este ficheiro. Para não sobrecarregar o site, é descarregado **no máximo uma vez por semana**; se falhar, usa-se a última cópia. Código: `pipeline/radar/xtb.py`.
   - **Termos da XTB** (lidos em novembro de 2026): o "Disclaimer do Website" só diz que a informação do site não é uma recomendação de investimento. O Regulamento de clientes (ponto 5.22) proíbe redistribuir ou descarregar **dados de mercado da Plataforma de Negociação** (preços e dados fundamentais, que são de terceiros). O PDF público da lista de instrumentos não é a plataforma e não tem preços. A app também não publica o PDF: só a lista de símbolos e nomes. Os preços vêm do Yahoo, não da XTB.
2. **A lista manual** (`pipeline/universo/universo_xtb.csv`). É esta que manda: os símbolos forçados mantêm-se, e uma linha com `ativo=nao` tira um instrumento do radar mesmo que esteja na lista da XTB.

Regras (código em `pipeline/radar/universo.py`):
- entram **ações** (incluindo REIT, BDC e fundos fechados) e **ETF de distribuição**, e também os ETF sem indicação;
- ficam de fora os **ETF de acumulação** e os **ETC/ETN**, que não pagam dividendos;
- a mesma empresa ou fundo (mesmo ISIN) entra **uma só vez**: na bolsa "de casa" no caso das ações, na linha em euros no caso dos ETF;
- as outras linhas da XTB com o mesmo ISIN (outras bolsas/moedas, ou o símbolo antigo da empresa) ficam guardadas como **versões** e aparecem na página da ação, com a versão em EUR em primeiro;
- **ações canadianas em Nova Iorque**: dividendos de Toronto (`.TO`) e cotação da linha da XTB. Se não existir em Toronto, usa-se a de Nova Iorque.

### Triagem e atualização noturna

São milhares de instrumentos, por isso o motor faz uma **triagem** e guarda o resultado de cada um em `pipeline/cache/triagem.json`:
- **Instrumentos novos:** verificação leve, só com os últimos ~2 anos. Se não pagaram dividendos nos últimos 24 meses, ficam fora do radar, sem guardar dados, e voltam a ser verificados **de 2 em 2 meses**.
- **Ordem de cada noite:**
  1. as ações do radar, primeiro as atualizadas há mais tempo;
  2. as novas, primeiro as da lista manual;
  3. as que já chegou a altura de rever.
- **Sem prioridades pessoais:** a carteira, os favoritos e as decisões nunca mudam esta ordem (ver [Segurança](#segurança)).
- **Limite de tempo** (`RADAR_MINUTOS_DADOS`, 180 minutos à noite): o que não couber fica para a noite seguinte. As ações do radar que não foram atualizadas continuam lá, marcadas como desatualizadas se tiverem mais de 2 dias.
- **Proteção contra bloqueios do Yahoo:** se o Yahoo recusar pedidos ("Too Many Requests"), o motor faz uma pausa de 2 minutos. Ao 3.º bloqueio para por hoje, sem marcar nada como erro.
- **Espaço:** os preços guardam-se comprimidos, com todos os dias dos últimos 12 anos. Dos anos anteriores ficam só os dias com os máximos e mínimos de cada mês, para os valores "de sempre" continuarem exatos. Os dividendos guardam-se todos.
- **Estado:** `data/meta.json`, em "universo" e "triagem"; na app, em **Definições → Universo** e em **Sobre**.

### Lista de ações e símbolos

- `pipeline/universo/universo_xtb.csv`: a lista manual (ver acima). Colunas: `ticker_xtb` (ex.: `KO.US`), `nome`, `tipo` (`ACAO`, `ETF` ou `FUNDO`), `ativo` (`sim`/`nao`) e, opcionalmente, `ticker_yahoo`, para forçar um símbolo do Yahoo.
- `pipeline/universo/sufixos.csv`: a conversão dos sufixos da XTB para os do Yahoo (ex.: `.UK` → `.L`, `.PT` → `.LS`).
- `pipeline/universo/descobertos.csv`: símbolos que o pipeline encontrou sozinho pela pesquisa no Yahoo, guardados para não repetir a pesquisa.
- `pipeline/universo/extraordinarios.csv`: dividendos extraordinários pagos **no mesmo dia** que o normal. O Yahoo junta os dois num só valor, por isso nenhuma regra automática os consegue separar. Exemplo: a NOS pagou em 2023 0,278 € normal + 0,152 € extra = 0,43 €. Colunas: `ticker_xtb`, `data` (data ex-dividendo), `valor_extraordinario`, `nota`.

> **Ações canadianas** (BCE, Enbridge, TD…): na XTB estão na bolsa de Nova Iorque (ex.: `BCE.US`). O **rendimento** é calculado com os dados de Toronto (`BCE.TO`), porque é lá que o dividendo é declarado em CAD; assim o preço e o dividendo ficam na mesma moeda. A **carteira** é avaliada pela cotação da linha que tem na XTB (ex.: BCE.US em USD), que vem no campo `cotacao_xtb` de cada ação.

### Possíveis extraordinários (a confirmar)

O pipeline assinala automaticamente pagamentos que parecem extraordinários. Os critérios são:
- um pagamento isolado, mais de 1,5× acima dos outros pagamentos desse ano e dos pagamentos vizinhos;
- um salto de mais de 25% seguido de uma descida de mais de 15%, comparando com o **mesmo** pagamento do ano anterior e do ano seguinte. Assim, o ritmo "intercalar pequeno + final grande" de muitas empresas europeias não conta como extraordinário.

Funciona assim:
1. Os pagamentos assinalados aparecem com ❓ e numa lista nas **Definições**, onde pode confirmar cada um (indicando a parte extra) ou rejeitá-lo.
2. Enquanto não decidir, contam como normais.
3. Com sessão iniciada, as decisões ficam na conta e o pipeline **lê-as sozinho todas as noites**. A mudança aparece na atualização seguinte, **só para si** (ver abaixo).
4. Sem sessão, ficam só no aparelho. O botão **Copiar decisões** gera as linhas para `extraordinarios.csv` (confirmados) e `extraordinarios_rejeitados.csv` (rejeitados), que também continuam a ser lidos. Se a mesma data estiver nos dois lados, ganha a decisão da conta.

**Como o pipeline lê as decisões com o mínimo de acesso:** não usa a chave secreta do Supabase (que daria acesso a tudo, incluindo a carteira). Usa a chave publicável (pública) e uma **chave do motor**, guardada nos Secrets do GitHub como `SUPABASE_CHAVE_MOTOR`. Essa chave só serve para chamar a função `decisoes_motor`, que devolve apenas ticker, data, decisão e parte extra (ver `supabase/migracoes/0002_motor_decisoes.sql`). No Supabase fica só a "impressão digital" (SHA-256) da chave. Para trocar a chave: no SQL Editor, `select privado.nova_chave_motor();` e copiar o resultado para o segredo do GitHub (a antiga deixa de funcionar). Sem o segredo, o pipeline usa só os ficheiros CSV.

**A sua pontuação e a pública:** o site público só usa os ficheiros CSV, nunca as decisões da conta. Para as ações em que confirmou um extraordinário, o motor calcula à parte a sua versão e guarda-a no Supabase (migração 0006), onde só a sua conta a lê.
- **👤 A sua pontuação:** com sessão iniciada, a app usa a sua versão nessas ações. A página da ação mostra também a pontuação pública.
- **⏳ À espera:** a decisão é mais recente do que a última atualização; até lá vê a pública. Se desfizer a decisão, volta logo à pública.
- **🌐 Pontuação pública:** é o que aparece sem sessão iniciada.
- Os alertas do Telegram usam a sua versão.
- No aparelho fica uma cópia para consultar sem rede. É apagada quando termina a sessão e não vai na cópia de segurança (é o motor que a volta a calcular).

A lista completa fica em `data/extraordinarios_suspeitos.json`.

### Traduções

- **Setores, indústrias, países e tipos de instrumento** são traduzidos com uma tabela fixa, em `pipeline/radar/traducoes.py`. Termos novos que não estejam na tabela ficam em inglês e aparecem em `data/meta.json` ("termos_sem_traducao").
- A tabela de impostos por país usa os nomes em português (ex.: "Estados Unidos", "Canadá").
- **Descrições das empresas:** são traduzidas uma vez por empresa e guardadas em cache (`pipeline/cache/traducoes.json`). Só voltam a ser traduzidas se o texto original mudar. Se a tradução falhar, a app mostra o original com a nota "tradução indisponível" e a tradução é tentada de novo na atualização seguinte.
  - **Serviço (ligado):** modelo de código aberto **OPUS-MT** (`Helsinki-NLP/opus-mt-tc-big-en-pt`, da Universidade de Helsínquia, licença CC-BY-4.0). Corre no próprio GitHub Actions: **sem contas, chaves, cartões nem limites**. Usa a variante europeia do modelo (marca `>>por<<`; a do Brasil seria `>>pob<<`).
  - **Português de Portugal:** depois da tradução aplica-se uma tabela de correções (`pipeline/radar/ptpt.py`), por exemplo: registro → registo, usuário → utilizador, treinamento → formação, controle → controlo, "com suas filiais" → "com as suas filiais", "está fornecendo" → "está a fornecer". Para acrescentar uma correção basta juntar uma linha à tabela.
  - **O modelo:** é convertido uma vez para um formato rápido (CTranslate2, `int8`, ~230 MB) por `pipeline/ferramentas/preparar_modelo.py` e fica guardado na cache do GitHub. A versão do modelo é sempre a mesma (`VERSAO_HF`). Nunca vai para o repositório (`pipeline/modelos/` está no `.gitignore`).
  - **Tempo:** cerca de 12 segundos por descrição. Por isso traduz no máximo 25 minutos por noite (`RADAR_TRADUCAO_MINUTOS`), primeiro as ações com melhor pontuação. O resto fica para as noites seguintes; depois disso só há descrições novas ou alteradas.
  - **Alternativa desligada:** o Microsoft Azure Translator continua no código (`RADAR_TRADUTOR=azure`, com os segredos `AZURE_TRANSLATOR_KEY` e `AZURE_TRANSLATOR_REGION`), com limites de segurança de 1,5 milhões de caracteres por mês e 300 mil por execução. Para o ligar, ver os comentários em `publicar.yml`.
  - **Na app:** o texto traduzido está marcado como português (`lang="pt-PT"`) e o original como inglês (`lang="en"`). Assim, o Safari e o Edge podem oferecer a sua própria tradução do original como alternativa.
  - **Estado:** `data/meta.json` → "traducoes" mostra quantas descrições foram traduzidas, quanto tempo demorou e quantas faltam.
  - **Cópia pública:** as traduções ficam também em `data/traducoes.json`, publicada com a app. Assim, se a cache do GitHub se perder, recuperam-se sem traduzir outra vez.

### Qualidade dos dados

O Yahoo às vezes falha: preços parados há meses, pagamentos em falta, dividendos especiais misturados com os normais. O motor confirma os dados antes de fazer contas. Quando há dúvidas, escolhe o valor mais prudente e mostra um aviso na página da ação. A página **Sobre** diz quantos casos houve em cada atualização.

**Preço** (`pipeline/radar/qualidade.py`): o preço do momento é comparado com os últimos fechos.

| Situação | O que o motor faz |
|---|---|
| Preço do momento mais antigo do que o último fecho, ou em falta | Usa o último fecho |
| Preço noutra unidade (×100, por exemplo pence em vez de libras) | Corrige-o |
| Diferença de mais de 15% | **Preço duvidoso**: conta o mais alto, para a ação não subir no ranking por engano |
| 5 dias úteis ou mais sem fecho novo, quando as outras ações da mesma bolsa têm | **Preço desatualizado**: sai do ranking |
| 15 dias úteis ou mais | **Parece já não ser negociada**: sai do ranking |

As ações fora do ranking continuam a abrir pela pesquisa, pelos Favoritos e pela Carteira.

**Pagamentos que não se repetem** (`recorrencia.py`): um dividendo pago uma só vez não é multiplicado como se fosse voltar a acontecer.
- **Repete-se** se houver pelo menos 3 pagamentos em 24 meses, ou se o anterior tiver sido até 18 meses antes.
- **Falhou um ano**, mas antes pagava com regularidade: mantém o yield, com um aviso.
- **Histórico curto** (menos de 24 meses de dados): com vários pagamentos parecidos, mantém o yield mas com menos pontos; com um só, não conta para o yield.
- **Não se repete:** o yield fica a 0 e a página mostra o valor que foi pago.

**Dividendo intercalar e final** (`calculos/padrao.py`): muitas empresas europeias pagam um valor pequeno e outro grande, sempre pela mesma ordem.
- Cada pagamento é comparado com o **mesmo pagamento do ano anterior**, e não com o último. Assim, o pequeno não parece um corte.
- O dividendo anual é a soma dos pagamentos de um ano.
- Um pagamento que já devia ter aparecido fica ⏳ **por confirmar**. Se passarem mais de 30 dias, deixa de contar até aparecer.

**Confirmações à mão** (`pipeline/universo/confirmacoes.csv`): para o que o Yahoo não mostra e se confirmou numa fonte pública. O ficheiro é público: não escreva nele nada pessoal, nem que tem a ação. Cada linha tem estas colunas:

| Coluna | O que se escreve |
|---|---|
| `ticker_xtb` | O símbolo da XTB (ex.: `KO.US`) |
| `tipo` | `pago` (pagamento que falta no Yahoo), `nao_pago` (a empresa não pagou dessa vez), `suspenso` (deixou de pagar), `a_ser_comprada` (está a ser comprada por outra) ou `calendario` (mudou o número de pagamentos por ano) |
| `data` | A data do acontecimento (`AAAA-MM-DD`). Em `pago`, é a data ex-dividendo |
| `valor` | Em `pago`, o valor por ação, na moeda da linha da XTB. Em `calendario`, quantos pagamentos por ano. Nos outros, vazio |
| `estado` | Só em `a_ser_comprada`: `em_curso`, `concluida` ou `cancelada` |
| `verificado_em` | O dia em que confirmou (`AAAA-MM-DD`) |
| `fonte` | O endereço da página onde confirmou. É obrigatório |
| `nota` | Uma explicação curta |

- Se o Yahoo passar a mostrar um pagamento que está no ficheiro, conta o do Yahoo, nunca os dois.
- Uma linha com erros é ignorada, com um aviso no registo.
- Suspensões, pagamentos que não aconteceram e compras ganham o aviso 📝 "por rever" ao fim de 180 dias: confirme outra vez e mude a data em `verificado_em`.

### Atualização parcial e falhas

- `--tickers` só atualiza as ações pedidas; as outras ficam no radar tal como estavam.
- Se o Yahoo falhar numa ação, fica a versão anterior, marcada como `desatualizado`. A ação não desaparece do radar.
- `data/meta.json` indica se a última execução foi completa ou parcial (por ter acabado o tempo, ou por bloqueio), quais as ações atualizadas, a data da última atualização completa e os erros. Os erros ficam registados até serem resolvidos numa execução seguinte.

### Categorias

Cada ação recebe uma `categoria`, detetada pela descrição do Yahoo:

| Categoria | O que é |
|---|---|
| `EMPRESA` | Empresa normal |
| `REIT` | Imobiliário |
| `BDC` | Empresa de crédito a outras empresas |
| `CEF` | Fundo fechado |
| `ETF` | Fundo cotado |

- Para forçar uma categoria, escreva `REIT`, `BDC`, `CEF` ou `ETF` na coluna `tipo` de `universo_xtb.csv`.
- Os **ETF** mostram na sua página a **composição**: as 10 maiores posições com a percentagem de cada uma, a divisão por setor e o **custo anual (TER)**. Vêm do Yahoo (`funds_data`) e são renovados de 30 em 30 dias, com no máximo 200 pedidos novos por noite. Muitos ETF europeus (UCITS) não têm composição no Yahoo: aparece "composição indisponível", mas o TER existe para quase todos.
- Os **fundos fechados (CEF)** mostram um aviso: a distribuição pode incluir **devolução de capital**, ou seja, parte do que recebe pode ser o seu próprio dinheiro devolvido, e não rendimento.

### Como os cálculos funcionam (resumo)

Os valores entre parênteses são os valores por defeito. Todos podem ser alterados em `pipeline/radar/parametros.py` e, a maior parte, nas Definições da app.

- **Frequência:** usa a mediana dos últimos 6 intervalos entre pagamentos.
- **Preços e pagamentos com dúvidas:** ver [Qualidade dos dados](#qualidade-dos-dados).
- **Extraordinários** (ficam fora do rendimento "normal" e da consistência):
  - um dividendo maior do que 2× os vizinhos;
  - num ano com mais pagamentos do que o normal, o pagamento a mais que chega fora do ritmo;
  - os que estão registados em `extraordinarios.csv`.
- **Dividendo anual:** último dividendo normal × pagamentos por ano, como no Excel. Também é mostrado o total dos últimos 12 meses (TTM). Nas empresas com dividendo intercalar e final, é a soma dos pagamentos de um ano.
- **Yield:** bruto = dividendo anual ÷ preço; líquido = bruto × (1 − imposto) (imposto 30%).
- **Impostos, modo avançado:** retenção no país de origem + imposto em Portugal, com desconto da retenção até ao limite da convenção. Exemplo para os EUA: com W-8BEN, 15% + 13% = 28%; sem W-8BEN, 30% + 13% = 43%. **Estas taxas devem ser confirmadas por si.**
- **Preço justo (alvo):** dividendo anual ÷ yield alvo (6%).
- **Preço justo histórico:** dividendo anual ÷ yield habitual da própria ação nos últimos 5 anos.
  - Em cada mês, o yield = dividendo normal anual dessa altura (sem extraordinários e com a frequência que a ação tinha nessa altura) ÷ preço desse mês.
  - "Habitual" = a **mediana** dos meses, para um pagamento ou um mês de pânico na bolsa não distorcerem o valor.
  - Se a ação tiver menos de 5 anos de histórico, usa os que houver; com menos de 2 anos fica vazio.
  - Por defeito é este que conta para o "preço atrativo" da pontuação. Isso, e o número de anos, mudam-se nas Definições.
- **Atraso:** se o pagamento esperado passou há mais de 30 dias e não há nova data anunciada, a ação é marcada **"Possivelmente suspenso"**.
- **Consistência:** contada por anos civis completos (o ano corrente não conta). Um ano conta como **corte** se o dividendo anual descer mais de 10%. Um pagamento que só passou de dezembro para janeiro não conta como corte.
- **Níveis de cor:**

  | Nível | Cor | Regra |
  |---|---|---|
  | 6 | Dourado escuro | ≥ 10 anos sem cortes e aumento em ≥ 8 dos últimos 10 anos (ou ≥ 5 anos seguidos de aumento) |
  | 5 | Dourado claro | ≥ 10 anos sem cortes |
  | 4 | Verde escuro | 5–9 anos sem cortes |
  | 3 | Verde médio | 3–4 anos sem cortes e nenhum corte nos últimos 5 anos |
  | 2 | Verde claro | menos de 3 anos sem cortes, ou 1 corte nos últimos 5 anos |
  | 1 | Verde muito claro | pagamentos irregulares, 2 ou mais cortes em 5 anos, ou menos de 4 pagamentos |
  | — | Alerta | possivelmente suspenso ou dados em falta |
- **Pontuação (0–100):**
  - 50% rendimento (yield líquido entre 3% e 20%);
  - 35% consistência;
  - 15% preço atrativo (abaixo do preço justo e perto do mínimo de 52 semanas);
  - −15 pontos por cada sinal de "armadilha": yield líquido acima de 20%, payout acima de 100%, queda do preço de mais de 30% em 12 meses, ou dividendo atrasado.
  - O sinal de payout **não conta** para REIT, BDC, fundos fechados e ETF. Nestes casos o lucro contabilístico não mostra o dinheiro que têm para distribuir. Esta regra pode ser alterada nas Definições.

## Segurança

O repositório é **público**. Dados pessoais, chaves e tokens nunca são guardados no código: ficam na pasta `privado/` (ignorada pelo Git) ou nos "segredos" do GitHub/Supabase.

- No código só está a **chave publicável** do Supabase (`sb_publishable_…`), que foi feita para ser pública: sozinha não dá acesso a nenhuma tabela (o papel "anon" não tem permissões e todas as tabelas têm RLS).
- A chave secreta do Supabase, a palavra-passe da base de dados e o "client secret" do GitHub **não** são usados pela app nem pelo pipeline.
- O único segredo do pipeline ligado ao Supabase é `SUPABASE_CHAVE_MOTOR`. Só serve para chamar funções com acesso mínimo: ler as decisões sobre extraordinários (migração 0002), ler e guardar a sua versão das ações com decisões (migração 0006) e, para os alertas (migração 0004), ler os tickers e quantidades da carteira, os favoritos e as escolhas de alertas, guardar alertas e marcá-los como enviados. Nunca dá acesso a preços de compra, valores investidos, notas ou operações.
- **Telegram:** o token do bot e o número da conversa estão só nos segredos do GitHub (`TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`). O bot só envia mensagens (não lê nem responde). Os registos do GitHub Actions são públicos: o motor e o envio só escrevem lá **contagens**, nunca tickers, valores, o token ou o chat id. As mensagens têm valores em € (escolha do utilizador; desliga-se nas Definições).
- **Envio dos alertas:** tarefa "Enviar alertas" (`.github/workflows/alertas.yml`), de hora a hora; só envia à hora escolhida e uma vez por dia. No separador Actions → "Enviar alertas" → **Run workflow** há os modos **teste** (mensagem de teste) e **agora** (envia já o que estiver por enviar).
- **Atualizar agora:** o token do GitHub (`GITHUB_TOKEN_ATUALIZAR`) e o número de utilizador do dono (`DONO_ID`) estão só nos segredos das Edge Functions do Supabase. O token só tem acesso ao repositório `radar-dividendos` e só à permissão **Actions** (lançar, ver ou cancelar atualizações). Não lê segredos nem muda código. As funções recusam pedidos sem a sessão do dono ou vindos de outro endereço.
- **Registo público:** o motor trata todas as ações pela mesma ordem, sem dar prioridade às da carteira, dos favoritos ou das decisões. Assim, nem o registo do GitHub Actions nem as horas dos dados mostram quais são. (Escondê-las com `•••` não chegava: comparando vários registos, descobriam-se por exclusão.) Os dados públicos também não usam as decisões da conta.
- **Programas de terceiros:** as bibliotecas do motor e da app, as ferramentas das tarefas do GitHub e o modelo de tradução têm versões exatas, que não mudam sozinhas. As bibliotecas do motor só são instaladas se a impressão digital de cada ficheiro bater certo ([como atualizar](#atualizar-a-yfinance-se-o-yahoo-mudar)).
- O extrato da XTB nunca é enviado para o GitHub nem para o servidor: é lido no browser.
