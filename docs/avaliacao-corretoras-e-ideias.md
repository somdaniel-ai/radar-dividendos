# Avaliação: outras corretoras e ideias para o futuro

> Escrito em novembro de 2026, na Fase 7. **É só uma avaliação: nada disto está programado.**
> Os pormenores dos ficheiros de cada corretora foram vistos em documentação pública e em fóruns. Antes de programar, é preciso confirmá-los com um ficheiro verdadeiro.

## 1. Suportar outras corretoras

### O que hoje depende da XTB

| Parte da app | Ligação à XTB | Numa corretora nova |
|---|---|---|
| **Universo**: que ações o motor acompanha | Lista pública de instrumentos da XTB (PDF), mais a lista manual | Nenhuma das outras grandes tem uma lista pública equivalente. A lista manual (`universo_xtb.csv`) e o campo "colar símbolos" das Definições → Universo já servem para qualquer corretora. |
| **Símbolos** | Formato da XTB (`KO.US`, `NOS.PT`) | As outras identificam as ações pelo **ISIN** ou por símbolos próprios. O motor já conhece o ISIN de cada instrumento (vem da lista da XTB), mas ainda não o envia para a app. Seria preciso juntá-lo. |
| **Importar o extrato** | Lê o Excel do xStation (folhas de operações e de posições abertas) | É preciso um "tradutor" para cada formato (ver a tabela abaixo). |
| **Confirmar que bate certo** | Compara com a folha `Open Positions` | Só funciona onde a corretora exporte também as posições. |
| **Pormenores** | "Versão em EUR" para evitar a comissão de câmbio da XTB e textos que dizem "XTB" | Pequenos ajustes de texto. |

**A boa notícia:** o importador já converte o extrato para um **formato neutro**, com compra, venda, dividendo, retenção e depósito, cada um com data, valor em €, quantidade e preço. Tudo o que vem depois (carteira, dividendos recebidos, retenções a mais, calendário, alertas) usa só esse formato. Juntar uma corretora é escrever **um tradutor novo**: o resto da app não muda.

### Corretoras avaliadas

| Corretora | Como se exporta o histórico | Dificuldade | Notas |
|---|---|---|---|
| **XTB** | Excel do xStation | ✅ feito | |
| **Trading 212** | Um ficheiro CSV (Histórico → Exportar), com compras, vendas e dividendos, ISIN e símbolo | **Baixa a média** | A retenção vem numa coluna separada, com o valor e sem a taxa. Há relatos de exportações com a retenção a zero em dividendos que foram tributados, por isso a app deve avisar quando isso acontecer. |
| **DEGIRO** | Dois ficheiros: `Transactions.csv` (compras e vendas, **sem dividendos**) e `Account.csv` (movimentos de dinheiro, incluindo dividendos e o imposto sobre dividendos, em linhas separadas) | **Média** | É preciso importar os dois ficheiros e juntar cada dividendo à sua retenção. As descrições vêm na língua da conta. |
| **Interactive Brokers** | "Flex Query" configurável, em CSV ou XML. As secções que interessam são *Trades* e *Cash Transactions*. | **Média a alta** | Muito completa, mas cada pessoa configura o relatório à sua maneira. As retenções sobre dividendos dos EUA são por vezes corrigidas em fevereiro do ano seguinte. |
| Revolut, Freedom24, Lightyear, eToro… | Variável (CSV, Excel ou PDF) | Não avaliadas a fundo | Só se houver necessidade real. |

### Recomendação

- **Fazer só quando houver uma conta real noutra corretora** e um ficheiro verdadeiro, com os dados pessoais apagados, para construir os testes. Sem um ficheiro real, os pormenores acima são suposições.
- **Ordem sugerida:** Trading 212 (muito usada em Portugal, um só ficheiro simples), depois DEGIRO, depois Interactive Brokers.
- **Como fazer:**
  1. Ao importar, escolhe-se a corretora (ou a app reconhece-a pelo ficheiro).
  2. O tradutor dessa corretora converte o ficheiro para o formato neutro.
  3. As ações ligam-se ao radar pelo ISIN.
  4. As que não estiverem no universo entram na lista manual.
- **Esforço:** cerca de um bloco de trabalho por corretora, com testes.
- **O que não muda:** a lista da XTB continua a ser a base do universo, porque é a única lista pública e completa encontrada.

## 2. Notificações no iPhone (em vez de, ou além de, o Telegram)

- **É possível e gratuito.** Desde o iOS 16.4, uma app web **instalada no ecrã principal** pode receber notificações, como uma app normal. Em 2024 a Apple chegou a anunciar que retirava esta possibilidade na União Europeia, mas voltou atrás, e funciona em Portugal.
- **Condições:**
  - a app tem de estar instalada pelo Safari ("Adicionar ao ecrã principal");
  - a autorização tem de ser pedida depois de um toque num botão, por exemplo "Ativar notificações";
  - se a app for apagada do ecrã principal, a autorização perde-se.
- **Como seria feito:**
  1. A app regista o aparelho, e o "endereço" de notificação fica numa tabela nova do Supabase, protegida como as outras.
  2. A tarefa "Enviar alertas" do GitHub, que já corre de hora a hora, passa a enviar também a notificação, assinada com um par de chaves próprio. A chave privada fica nos segredos do GitHub.
  3. Não é preciso nenhum serviço pago nem conta nova.
- **Comparação com o Telegram:**
  - a notificação aparece como as das outras apps e, ao tocar, abre logo a ação certa;
  - o Telegram guarda o histórico das mensagens e funciona em qualquer aparelho sem instalar nada.
  - O melhor é manter os dois e escolher nas Definições.
- **Esforço:** um bloco de trabalho. Precisa de testes no iPhone verdadeiro, porque o browser automático não simula as notificações do iOS.

## 3. Outras fontes de dados (além do Yahoo)

Hoje tudo vem do **Yahoo Finance**, por uma via que não é oficial. Funciona bem e é gratuita, mas o Yahoo pode mudar ou bloquear sem aviso. O motor já está preparado para isso:
- pausas quando há bloqueio;
- dados antigos mantidos e marcados como desatualizados;
- aviso ao fim de 3 noites com problemas.

| Fonte | Gratuito | Serve para o radar? |
|---|---|---|
| **Yahoo Finance** (atual) | Sim, sem limites conhecidos | Sim: preços, dividendos, perfil e demonstrações financeiras de quase todas as bolsas |
| **EODHD** | 20 pedidos por dia (dados fundamentais gastam 10 de cada vez); planos pagos desde cerca de 20 USD/mês (preços e dividendos) ou 60 USD/mês (dados fundamentais) | Plano gratuito não chega. Seria a **melhor alternativa paga**: cobre bolsas europeias e dividendos. |
| **Financial Modeling Prep** | 250 pedidos por dia, **só bolsas dos EUA** | Não, porque o radar tem muitas ações europeias |
| **Alpha Vantage, Twelve Data e semelhantes** | Limites diários muito baixos | Não, para milhares de ações |
| **Stooq** | Ficheiros de preços gratuitos | Só preços, sem dividendos fiáveis. Poderia servir de recurso para os preços. |

**Recomendação:**
- **Manter o Yahoo.**
- Se um dia deixar de funcionar, o plano de recurso é o EODHD pago (cerca de 20 a 60 USD por mês).
- A troca fica limitada a um módulo, porque o motor já pede os dados por um "fornecedor" separado (`fornecedor: "yahoo"` no `meta.json`).
- **Não vale a pena pagar agora.**

## 4. Outras ideias anotadas

- **Sinais de saúde da empresa e escala de risco de corte** (aprovados para depois da Fase 7):
  - retorno total;
  - crescimento do dividendo e regra de Chowder;
  - teste com cortes reais;
  - FCF payout;
  - dívida;
  - lucros a cair;
  - escala de 1 a 5 de risco de corte, calibrada com os cortes reais.
  - **Separador "Contas" na página de cada empresa** (a juntar a estes sinais), parecido com o da
    XTB, com os últimos 4 anos e uma leitura simples:
    - Resultados: receita e resultado líquido.
    - Balanço: total do ativo, total do passivo e dívida.
    - Fluxo de caixa: operacional, investimento, financiamento, livre e dividendos pagos.

    Teste pequeno já feito com o yfinance (`income_stmt`, `balance_sheet`, `cashflow`) em 36
    empresas (30 sorteadas do radar):
    - 36/36 têm pelo menos 3 anos de receita, lucro, ativo, passivo, dívida, fluxo de financiamento
      e fluxo livre;
    - 35/36 têm fluxo operacional, de investimento e dividendos pagos;
    - demora cerca de 2,5 s por empresa, em 3 pedidos.

    Falta confirmar com uma amostra maior, separada por setor e tipo.

    A ter em conta:
    1. **Sinais principais:** dividendos pagos ÷ fluxo de caixa livre, dívida face ao fluxo
       operacional, e tendência do lucro, da receita e do fluxo livre. O fluxo de investimento é
       só informativo.
    2. **Regras por tipo:**
       - bancos e seguradoras não usam fluxo livre nem passivo total;
       - REIT, BDC e CEF precisam de regras próprias;
       - nos ETF não se mostra;
       - sem um sinal válido, mostrar "não se aplica" e nunca penalizar.
    3. **Moeda:** a moeda das contas pode ser diferente da moeda do dividendo ou da cotação.
       Comparar sempre na mesma moeda, com atenção a GBp/GBP e aos ADR.
    4. **Atualização:**
       - por partes, uma parcela por noite, e mais cedo depois de novos resultados;
       - mostrar a data das contas e o ano fiscal;
       - não atrasar a atualização noturna nem aumentar o radar.json (os dados ficam no ficheiro de
         cada ação).
    5. **Teste com cortes reais:** usar só as contas que já estavam publicadas antes de cada corte.
       Como só há cerca de 4 anos, dizer claramente quantos casos foram testados.
    6. **Primeiro só informativo, com interruptor.** Só entra na pontuação ou no risco 1–5 se o
       teste mostrar que ajuda, e sem penalizar duas vezes o mesmo problema (por exemplo, payout e
       lucro a cair).
  - **No teste dos sinais de saúde têm de entrar as ações que deixaram de pagar.** O teste da
    previsão do intercalar e final (novembro de 2026) deixou-as de fora, por isso o erro real da
    previsão é maior do que o medido.
- **Primeira abertura mais rápida:** o radar completo tem cerca de 2 MB comprimidos. Uma versão "leve", só com as colunas da primeira página, ajudaria pouco. As medições mostraram que hoje o que mais pesa é o processador do telemóvel, não a rede.
- **Recuperar pagamentos por outra cotação da mesma ação** (depois da Fase 7): quando o Yahoo não
  mostra um pagamento numa cotação (muitas vezes num ADR de Nova Iorque, mas também na cotação
  principal), procurá-lo em **qualquer** outra cotação da mesma classe de ação (mesmo ISIN ou o ADR
  correspondente), não só na principal.
  - A moeda converte-se pelo câmbio da data ex.
  - O rácio do ADR **nunca** se adivinha com um só pagamento: exige vários pagamentos coerentes
    entre as duas cotações (por exemplo, os últimos 4 com a mesma relação, ±5 %).
  - Enquanto isto não existir, os pagamentos em falta entram à mão em `pipeline/universo/confirmacoes.csv`,
    com fonte pública.
