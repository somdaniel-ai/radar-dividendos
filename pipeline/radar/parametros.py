"""Parâmetros editáveis (⚙️) com os valores por defeito.

Este é o único sítio onde estão os valores por defeito. O pipeline exporta-os para
`data/definicoes_padrao.json`, para a app os mostrar nas Definições e poder
recalcular tudo com os valores escolhidos pelo utilizador.
"""
from __future__ import annotations

import copy

# Versão das regras de cálculo: aumenta sempre que uma mudança nas regras muda os números de muitas
# ações (2 = intercalar e final + extraordinários que se repetem todos os anos). Fica em cada
# resumo; na noite em que muda, os alertas que dependem só desses números não são enviados.
VERSAO_REGRAS = 3  # 3 = ano em aberto, pagamento extraordinário que preenche uma falta, confirmações à mão

PARAMETROS_PADRAO: dict = {
    # 4. Universo
    "universo": {
        "meses_sem_dividendo_para_excluir": 24,  # só entra quem pagou nos últimos N meses
    },
    # 6.1 Frequência
    "frequencia": {
        "num_intervalos_mediana": 6,  # usa a mediana dos últimos N intervalos
        "limites_dias": {  # intervalo (dias) -> pagamentos por ano
            "mensal": [25, 35],
            "trimestral": [80, 100],
            "semestral": [160, 200],
            "anual": [330, 400],
        },
        "fator_extraordinario": 2.0,  # dividendo > 2x a mediana recente = extraordinário
        "janela_extraordinario": 8,  # nº de pagamentos vizinhos usados na mediana
        # …exceto se se repetir todos os anos à mesma altura com valor parecido (÷/× 1,5) em 2 dos anos
        # vizinhos: é o dividendo final de quem paga intercalar e final (0 = desligado)
        "repeticao_extraordinario": 1.5,
        "excluir_extraordinarios": True,  # excluir do rendimento normal e da consistência
        # num ano com mais pagamentos do que a frequência normal, os pagamentos a mais
        # (os que chegam "fora do ritmo", antes do tempo) contam como extraordinários
        "extra_por_contagem": True,
        "fracao_intervalo_fora_ritmo": 0.6,  # intervalo < 60% do normal = fora do ritmo
        # possíveis extraordinários (só avisos "a confirmar", não mudam os cálculos)
        "suspeitos_ativos": True,
        "suspeito_fator_no_ano": 1.5,  # pagamento > 1,5× a mediana dos outros desse ano
        "suspeito_salto": 0.25,  # subida > 25% face ao anterior…
        "suspeito_descida": 0.15,  # …seguida de descida > 15% no seguinte
        "suspeito_anos": 10,  # só procurar nos últimos N anos
    },
    # 6.2 Rendimento e impostos
    "rendimento": {
        "metodo_dividendo_anual": "ultimo",  # "ultimo" (como o Excel) ou "ttm" (últimos 12 meses)
    },
    "impostos": {
        "modo": "simples",  # "simples" ou "avancado"
        "taxa_simples": 0.30,
        "taxa_portugal": 0.28,
        "w8ben_ativo": True,
        # retencao = taxa retida na fonte; credito_max = máximo que Portugal desconta
        # (taxa da convenção). Valores de EXEMPLO — confirmar com um contabilista.
        "por_pais": {
            "Estados Unidos": {"retencao": 0.30, "retencao_w8ben": 0.15, "credito_max": 0.15},
            "Canadá": {"retencao": 0.25, "credito_max": 0.15},
        },
    },
    # 6.3 Preço justo e posição no intervalo
    "preco": {
        "yield_alvo": 0.06,
        "limite_perto_minimo": 0.20,
        "limite_perto_maximo": 0.80,
        "usar_precos_ajustados": False,  # posição no intervalo com máx/mín ajustados
        # preço justo histórico = dividendo anual ÷ yield médio da própria ação nos últimos N anos
        "anos_media_yield": 5,  # mínimo 2; se houver menos anos, usa os que houver (≥ 2)
        "preco_justo_pontuacao": "historico",  # "historico" ou "alvo": qual conta para o "preço atrativo"
    },
    # 6.4 Pagamentos e alterações
    "pagamentos": {
        "modo_atraso": "dias",  # "dias" (fixo) ou "percentagem" (do intervalo normal)
        "dias_atraso": 30,
        "percentagem_atraso": 0.50,
        "tolerancia_igual": 0.01,  # variação até ±1% conta como "igual"
    },
    # 6.5 Consistência
    "consistencia": {
        "limite_corte": 0.10,  # descida anual > 10% = corte
        "limite_aumento": 0.01,  # subida anual > 1% = aumento
        "min_pagamentos_historico": 4,  # menos do que isto = "pouco histórico"
        "nivel6_anos_sem_corte": 10,
        "nivel6_aumentos_em_10_anos": 8,
        "nivel6_anos_seguidos_aumento": 5,
        "nivel5_anos_sem_corte": 10,
        "nivel4_anos_sem_corte": 5,
        "nivel3_anos_sem_corte": 3,
        "nivel1_cortes_em_5_anos": 2,  # 2 ou mais cortes em 5 anos = nível 1
    },
    # 6.6 Pontuação
    "pontuacao": {
        "peso_rendimento": 0.50,
        "peso_consistencia": 0.35,
        "peso_preco": 0.15,
        "batentes_ativos": True,
        "yield_minimo": 0.03,  # yield líquido
        "yield_maximo": 0.20,
        "desconto_para_nota_maxima": 0.30,  # 30% abaixo do preço justo = nota máxima
        "armadilhas_ativas": True,
        "armadilha_yield_acima_maximo": True,
        "armadilha_payout": True,
        "armadilha_payout_limite": 1.0,
        # nos REIT, BDC, fundos fechados e ETF o payout sobre o lucro contabilístico
        # passa muitas vezes de 100% sem ser um problema: ignorar nestas categorias
        "armadilha_payout_ignorar_categorias": ["REIT", "BDC", "CEF", "ETF"],
        "armadilha_queda_preco": True,
        "armadilha_queda_limite": 0.30,
        "armadilha_atraso": True,
        "penalizacao_por_armadilha": 15,  # pontos retirados por cada sinal (0–100)
    },
    # 7.4 Simulador
    "simulador": {
        "investimento_padrao": 100.0,
    },
    # 7.5 Meta de rendimento (procura automática de uma distribuição)
    "meta": {
        "rendimento_mensal_padrao": 100.0,  # € líquidos por mês
        "max_empresa": 0.10,  # máximo por empresa
        "max_setor": 0.25,  # máximo por setor
        "max_pais": 1.0,  # máximo por país (100% = sem limite)
        "nivel_minimo": 3,  # nível de consistência mínimo (3 = verde médio)
        "excluir_armadilhas": True,
        "so_favoritos": False,  # a proposta usa só as ações dos favoritos
    },
    # Fase 6 — Alertas (Telegram + app), para as ações da carteira e dos favoritos.
    # Cada tipo pode valer para a carteira e/ou para os favoritos (os dois desligados = desligado).
    "alertas": {
        "telegram": True,  # enviar pelo Telegram (na app aparecem sempre)
        "hora_envio": "08:30",  # hora de Lisboa da mensagem diária
        "valores_em_euros": True,  # valores em € (com a moeda original entre parênteses)
        "yield_limite": 0.10,  # alerta "yield acima de X%" (líquido)
        "abaixo_justo": {"carteira": True, "favoritos": True},
        "dividendo": {"carteira": True, "favoritos": True},  # aumento ou corte
        "atrasado": {"carteira": True, "favoritos": True},
        "yield_alto": {"carteira": True, "favoritos": True},
        "nova_ex": {"carteira": True, "favoritos": True},
        "vespera_ex": {"carteira": True, "favoritos": True},  # último dia para comprar
        "preco_duvidoso": {"carteira": True, "favoritos": True},  # muito longe do último fecho
        "preco_desatualizado": {"carteira": True, "favoritos": True},  # sem fechos novos ou já não negociada
        "falha_atualizacao": True,
    },
    # Fase 7 — Pagamentos que não se repetem (dividendos especiais, empresas que (re)começam a pagar).
    # A repetição mede-se até ao último pagamento (o atraso é tratado à parte, pelo "atrasado").
    "recorrencia": {
        "ativa": True,
        "min_pagamentos_24m": 3,  # ≥ 3 pagamentos nos 24 meses até ao último → recorrente
        "meses_intervalo_recorrente": 18,  # ou o pagamento anterior até 18 meses antes
        "meses_intervalo_com_falhas": 26,  # falhou um ano (até 26 meses) mas pagava antes…
        "anos_com_pagamento_antes": 3,  # …em pelo menos 3 anos dos 5 anteriores → "com falhas"
        "meses_historico_minimo": 24,  # dados do Yahoo mais curtos → "histórico insuficiente"
        # histórico insuficiente com ≥ 2 pagamentos de ritmo e valores coerentes: mantém o yield,
        # mas os pontos de rendimento ficam limitados a este máximo (0–100)
        "limite_rendimento_historico_curto": 50,
        "coerencia_ritmo": 1.6,  # maior intervalo ÷ menor intervalo
        "coerencia_valores": 0.5,  # desvio máximo de cada valor face à mediana
    },
    # Fase 7 — Qualidade do preço (o Yahoo às vezes dá uma cotação parada há anos).
    "qualidade": {
        # cotação recente mas mais longe do que isto do último fecho → "preço duvidoso"
        # (conta o preço menos favorável, para a ação não subir à custa de um erro)
        "limite_diferenca_preco": 0.15,
        # tolerância para reconhecer GBp/GBP (fator 100) e outros fatores exatos
        "tolerancia_fator": 0.03,
        # dias úteis sem fecho, em relação às outras ações da mesma bolsa
        "dias_uteis_desatualizado": 5,  # sai do ranking ("preço desatualizado")
        "dias_uteis_nao_negociada": 15,  # "parece já não ser negociada"
        "min_acoes_mesma_bolsa": 5,  # abaixo disto não se compara (atualização parcial)
        # cotação mais antiga do que o último fecho há mais de N dias → aviso visível
        "dias_aviso_cotacao_antiga": 3,
    },
    # dividendo intercalar e final (valores diferentes, sempre pela mesma ordem): ver calculos/padrao.py
    "padrao": {
        "ativa": True,
        "frequencia_maxima": 4,  # só com 2 a 4 pagamentos por ano
        "diferenca_minima": 0.15,  # os pagamentos de um ano diferem mais do que isto (maior ÷ menor)
        "tolerancia_repeticao": 0.15,  # peso de cada pagamento no ano igual ao do homólogo (±15%)
        "variacao_sobe_desce": 0.05,  # em cada ano o valor desce e volta a subir pelo menos isto
        "limite_corte": 0.10,  # ≥ 10% abaixo do homólogo → corte (conta já no dividendo anual)
        "limite_subida": 0.05,  # crescimento máximo na previsão do Calendário (não entra no yield)
        # pagamento que devia ter aparecido (homólogo + 1 ano) e não tem data ex anunciada:
        # medido em 4308 pagamentos destas ações desde 2016: metade chega até 1 dia antes do previsto,
        # 2,5% chegam mais de 14 dias depois, 0,9% mais de 30 dias e nenhum mais de 62 dias
        "dias_por_confirmar": 0,  # a partir do dia seguinte ao previsto → "por confirmar"
        "dias_excluir": 30,  # depois disto deixa de contar no dividendo anual até aparecer
        "dias_ex_anunciada": 60,  # data ex anunciada a ≤ N dias da prevista → conta como anunciado
        # data ex anunciada que já passou sem o pagamento aparecer: só conta como anunciado mais N dias
        # (o Yahoo costuma mostrar o pagamento no próprio dia); depois volta a "por confirmar"/"excluído"
        "dias_depois_ex": 7,
        # pagamento que "escorregou" para o ano ao lado (só na contagem por ano civil dos níveis)
        "escorregado_dias_passagem_ano": 45,
        "escorregado_dias_lugar": 60,
        "dias_aviso_mudanca": 60,  # aviso na página da ação depois de mudar de regra
        # pagamento marcado como extraordinário que cai perto de um pagamento em falta: preenche-o
        # (até `preencher_fator` × o homólogo conta todo como normal; acima disso, a parte normal é o
        # valor do homólogo e o resto é extraordinário). Cada pagamento preenche só uma falta.
        "preencher_dias": 60,
        "preencher_fator": 2.0,
        # ano civil fechado com um pagamento em falta: fica "em aberto" (não conta como corte nem como
        # ano sem cortes) até N dias depois da data prevista. Medido no histórico (586 faltas de mais
        # de 30 dias desde 2008): 31% sem nenhum pagamento no ano seguinte, 30% faltou só esse,
        # 8% faltou dois anos seguidos, 31% chegou atrasado (63% destes até 90 dias).
        "prazo_ano_aberto": 90,
    },
    # confirmações à mão (universo/confirmacoes.csv)
    "confirmacoes": {
        "dias_mesmo_pagamento": 10,  # um pagamento do Yahoo a ≤ N dias é o mesmo (nunca em duplicado)
        "dias_rever": 180,  # "suspenso", "não pago" e "a ser comprada" sem revisão há mais de N dias → aviso
    },
}


def parametros(alteracoes: dict | None = None) -> dict:
    """Devolve uma cópia dos parâmetros por defeito, com eventuais alterações por cima."""
    p = copy.deepcopy(PARAMETROS_PADRAO)
    if alteracoes:
        _fundir(p, alteracoes)
    return p


def _fundir(base: dict, extra: dict) -> None:
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _fundir(base[k], v)
        else:
            base[k] = v
