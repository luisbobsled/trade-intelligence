# Trade Intelligence

**Inteligência comercial para trade marketing**: previsão de demanda, segmentação de clientes, avaliação de campanhas e um assistente que responde perguntas sobre vendas em português.

[![CI](https://github.com/luisbobsled/trade-intelligence/actions/workflows/ci.yml/badge.svg)](https://github.com/luisbobsled/trade-intelligence/actions)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-forecasting-green)
![License](https://img.shields.io/badge/licença-MIT-blue)

> **Demo online:** _adicione aqui o link do Streamlit Cloud depois do deploy_

![Visão geral](docs/img/01_visao_geral.png)

---

## O problema

Times de trade marketing e vendas B2B vivem cercados de planilhas, mas sem respostas rápidas para perguntas como:

- **Quanto vamos vender** nas próximas semanas, por categoria e região?
- **Quais clientes estão esfriando** e precisam de uma ligação hoje?
- **A campanha do mês passado funcionou** ou foi só sazonalidade?
- E perguntas novas a cada reunião, que dependem de alguém saber SQL.

Este projeto simula a operação comercial de uma **empresa de ingredientes alimentícios** (fictícia) e entrega uma ferramenta que responde a essas quatro perguntas.

## O que o projeto faz

| Módulo | O que entrega | Técnicas |
|---|---|---|
| **Visão geral** | KPIs com variação vs. período anterior, evolução mensal, ranking por categoria/região/cliente | Pandas, Plotly |
| **Previsão de demanda** | Previsão semanal com intervalo, por total, categoria, região ou canal | Holt-Winters, **LightGBM** (lags + calendário), **ensemble**, backtest com origem móvel |
| **Segmentação** | 4 segmentos com ação recomendada + lista de clientes com risco de churn | **RFM + K-Means**, silhueta, alerta individual por ritmo de compra |
| **Campanhas** | Uplift, receita incremental, ROI sobre margem e veredito por campanha | **Diferença-em-diferenças** + **teste placebo** |
| **Assistente** | Perguntas em português → SQL → tabela, gráfico e resumo | **LLM text-to-SQL** (Claude ou modelo local via Ollama), conexão somente-leitura |

## Resultados

- **Previsão:** o ensemble erra **7,8% (WAPE)** no volume semanal, contra **10,9%** do melhor método simples (mesma semana do ano anterior) — **28,8% menos erro**, medido em 4 janelas de teste de 12 semanas sem olhar o futuro.
- **Campanhas:** das 28 campanhas, **6 tiveram efeito comprovado** estatisticamente. As outras ficaram dentro do ruído normal das vendas — e o sistema diz isso em vez de inventar um resultado.
- **Clientes:** 600 clientes em 4 segmentos, com **75 alertas de churn** priorizados por faturamento.
- **Assistente:** SQL validado em duas camadas (regras + banco somente leitura), com uma tentativa automática de correção quando a consulta falha.

<table>
<tr>
<td><img src="docs/img/02_previsao.png" alt="Previsão"></td>
<td><img src="docs/img/03_segmentacao.png" alt="Segmentação"></td>
</tr>
<tr>
<td><img src="docs/img/04_campanhas.png" alt="Campanhas"></td>
<td><img src="docs/img/05_assistente.png" alt="Assistente"></td>
</tr>
</table>

## Arquitetura

```mermaid
flowchart LR
    G[Gerador de dados<br/>sintéticos] --> DB[(SQLite / PostgreSQL)]
    DB --> S[Camada de serviços<br/>services.py]
    S --> F[Previsão<br/>HW · LightGBM · Ensemble]
    S --> K[Segmentação<br/>RFM + K-Means]
    S --> C[Campanhas<br/>DiD + placebo]
    DB -. somente leitura .-> A[Assistente<br/>LLM text-to-SQL]
    F & K & C & A --> UI[Dashboard<br/>Streamlit]
    F & K & C & A --> API[API REST<br/>FastAPI]
```

```
trade-intelligence/
├── app/                      # Dashboard Streamlit (5 páginas)
├── src/trade_intel/
│   ├── data/generate.py      # gerador de dados sintéticos realistas
│   ├── forecasting.py        # previsão de demanda + backtest
│   ├── segmentation.py       # RFM + K-Means + alertas de churn
│   ├── campaigns.py          # diferença-em-diferenças + teste placebo
│   ├── assistant.py          # text-to-SQL com validação de segurança
│   ├── services.py           # cache e indicadores compartilhados
│   └── api.py                # API REST (FastAPI)
├── notebooks/                # análise exploratória
├── tests/                    # 23 testes (pytest)
├── Dockerfile · docker-compose.yml
└── .github/workflows/ci.yml  # lint + testes a cada push
```

## Como rodar

### Opção 1 — local (mais simples)

```bash
git clone https://github.com/luisbobsled/trade-intelligence.git
cd trade-intelligence
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

python scripts/setup_db.py          # gera os dados (≈ 120 mil vendas) em data/trade.db
streamlit run app/Home.py           # abre o dashboard em http://localhost:8501
```

API (em outro terminal):

```bash
# Windows (PowerShell): $env:PYTHONPATH="src"   |   Linux/Mac: export PYTHONPATH=src
uvicorn trade_intel.api:app --reload  # documentação interativa em http://localhost:8000/docs
```

### Opção 2 — Docker (com PostgreSQL)

```bash
docker compose up --build
# Dashboard: http://localhost:8501   ·   API: http://localhost:8000/docs
```

### Assistente com LLM (opcional)

Sem configuração, o assistente roda em **modo demonstração** com 6 perguntas prontas. Para perguntas livres, copie `.env.example` para `.env` e escolha:

- **Claude:** preencha `ANTHROPIC_API_KEY`;
- **Grátis e local:** instale o [Ollama](https://ollama.com), rode `ollama pull qwen2.5:7b` e use `LLM_PROVIDER=openai`.

### Testes

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Decisões técnicas

**Por que dados sintéticos?** Dados comerciais reais são confidenciais. O gerador (`data/generate.py`) cria uma empresa com padrões reais do setor: sazonalidade por categoria (panetone, Páscoa, sorvetes no verão), clientes que crescem, esfriam ou deixam de comprar, inflação de preço e campanhas com efeitos diferentes — inclusive campanhas que não funcionam. Como o efeito real de cada campanha é conhecido pelo gerador, dá para **checar se a análise acerta**.

**Por que comparar com baselines?** Um modelo de ML só vale a pena se bater métodos simples. A média móvel e o "sazonal ingênuo" são a régua; a página de previsão mostra o ganho sobre eles.

**Por que backtest com origem móvel?** Uma única janela de teste pode dar sorte. Usamos 4 janelas consecutivas de 12 semanas, sempre treinando só com o passado.

**Por que WAPE e não só MAPE?** O MAPE explode quando uma semana vende pouco. O WAPE pondera pelo volume real, que é o que importa para planejar produção e estoque.

**Por que teste placebo nas campanhas?** Vendas B2B oscilam muito: um pedido grande de um cliente industrial muda a semana. O teste calcula o "uplift" em centenas de períodos **sem campanha**; só chamamos de efeito real o que fica acima de 90% desses placebos.

**Por que ROI sobre a margem?** Investimento é pago com lucro, não com faturamento. A margem é ajustável na tela.

**Segurança do assistente:** o SQL gerado pelo LLM passa por validação (só `SELECT`, uma instrução, lista de comandos proibidos, `LIMIT` automático) **e** roda numa conexão que o próprio banco trata como somente leitura. Se o modelo errar uma coluna, o erro volta para ele corrigir uma vez.

## Próximos passos

- [ ] Variáveis de campanha e preço como features do LightGBM
- [ ] Previsão hierárquica (total = soma das categorias)
- [ ] Autenticação na API e deploy da API no Render
- [ ] Monitoramento do erro da previsão semana a semana

## In English

End-to-end commercial analytics platform for trade marketing: weekly demand forecasting (Holt-Winters, LightGBM and an ensemble validated with rolling-origin backtesting — 29% lower error than the best baseline), RFM + K-Means customer segmentation with churn alerts, campaign evaluation using difference-in-differences with a placebo test, and an LLM-powered text-to-SQL assistant with read-only safeguards. Built with Python, scikit-learn, LightGBM, statsmodels, SQLAlchemy, PostgreSQL, FastAPI, Streamlit and Docker, on realistic synthetic data.

---

Feito por **Luis Filipe Seixas de Souza** — estudante de Inteligência Artificial (UNIMAR) e profissional de Marketing e Trade Marketing.
[LinkedIn](https://www.linkedin.com/in/luis-filipe-seixas-de-souza-3942562b6) · [GitHub](https://github.com/luisbobsled)

> Todos os dados são sintéticos. A "Ingrevia Ingredientes" é uma empresa fictícia.
