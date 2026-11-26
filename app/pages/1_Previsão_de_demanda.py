import plotly.graph_objects as go
import streamlit as st
from _ui import PALETA, configurar_pagina, num, rodape

from trade_intel import forecasting, services

configurar_pagina("Previsão de demanda")
st.title("Previsão de demanda")
st.markdown(
    "Previsão semanal com **4 modelos + ensemble**, avaliados com validação temporal "
    "(4 janelas de teste, sem olhar o futuro). O modelo com menor erro é escolhido automaticamente."
)

vendas = services.vendas()
c1, c2, c3, c4 = st.columns([1.2, 1, 1.6, 1])
metrica = c1.selectbox("Métrica", list(forecasting.METRICAS), format_func=forecasting.METRICAS.get)
nivel = c2.selectbox(
    "Recorte",
    ["Total", "categoria", "regiao", "canal"],
    format_func=lambda x: {"regiao": "Região", "categoria": "Categoria", "canal": "Canal"}.get(x, x),
)
valor = None
if nivel != "Total":
    valor = c3.selectbox("Valor", sorted(vendas[nivel].unique()))
else:
    c3.selectbox("Valor", ["Empresa toda"], disabled=True)
horizonte = c4.slider("Semanas à frente", 4, 26, 12)

with st.spinner("Treinando e comparando modelos..."):
    serie, bt, fc = services.previsao(metrica, None if nivel == "Total" else nivel, valor, horizonte)

ganho = forecasting.ganho_sobre_baseline(bt)
unidade = "kg" if metrica == "quantidade_kg" else "R$"
m1, m2, m3 = st.columns(3)
m1.metric("Modelo escolhido", bt.melhor_modelo)
m2.metric("Erro médio (WAPE)", f"{bt.metricas.iloc[0]['WAPE (%)']:.1f}%".replace(".", ","))
m3.metric(
    "Redução de erro vs. baseline",
    f"{ganho:.1f}%".replace(".", ","),
    help="Quanto o melhor modelo erra a menos que o melhor método simples (média móvel ou mesma semana do ano anterior).",
)

hist = serie.iloc[-78:]
fig = go.Figure()
fig.add_trace(go.Scatter(x=hist.index, y=hist.values, name="Histórico", line=dict(color=PALETA[0], width=2)))
fig.add_trace(
    go.Scatter(
        x=list(fc.index) + list(fc.index[::-1]),
        y=list(fc["superior"]) + list(fc["inferior"][::-1]),
        fill="toself",
        fillcolor="rgba(244,114,48,0.15)",
        line=dict(width=0),
        name="Intervalo (~80%)",
        hoverinfo="skip",
    )
)
fig.add_trace(
    go.Scatter(
        x=fc.index,
        y=fc["previsao"],
        name=f"Previsão ({bt.melhor_modelo})",
        line=dict(color=PALETA[1], width=2, dash="dash"),
    )
)
fig.update_layout(
    title=f"{forecasting.METRICAS[metrica]} semanal · {valor or 'Empresa toda'}", yaxis_title=unidade, height=430
)
st.plotly_chart(fig, width="stretch", theme=None)

st.subheader("Comparação dos modelos (backtest)")
st.markdown(
    '<p class="nota">WAPE = soma dos erros ÷ soma das vendas reais. Quanto menor, melhor. '
    "Os baselines são o mínimo que um modelo precisa bater para valer a pena.</p>",
    unsafe_allow_html=True,
)
met = bt.metricas.copy()
met["tipo"] = met["modelo"].map(lambda m: "Baseline" if m in forecasting.BASELINES else "Modelo")
st.dataframe(
    met[["modelo", "tipo", "WAPE (%)", "MAPE (%)", "MAE"]],
    hide_index=True,
    width="stretch",
    column_config={
        "WAPE (%)": st.column_config.NumberColumn(format="%.1f"),
        "MAPE (%)": st.column_config.NumberColumn(format="%.1f"),
        "MAE": st.column_config.NumberColumn(f"MAE ({unidade})", format="%.0f"),
    },
)

with st.expander("Ver real × previsto na janela de teste mais recente"):
    p = bt.previsoes
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=p.index, y=p["real"], name="Real", line=dict(color="#191919", width=2)))
    for i, m in enumerate(c for c in p.columns if c != "real"):
        fig.add_trace(go.Scatter(x=p.index, y=p[m], name=m, line=dict(color=PALETA[i], width=2)))
    fig.update_layout(height=380)
    st.plotly_chart(fig, width="stretch", theme=None)

st.subheader("Tabela da previsão")
tab = fc.reset_index()
tab["semana"] = tab["semana"].dt.strftime("%d/%m/%Y")
st.dataframe(
    tab,
    hide_index=True,
    width="stretch",
    column_config={c: st.column_config.NumberColumn(format="%.0f") for c in ["previsao", "inferior", "superior"]},
)
st.download_button("Baixar previsão (CSV)", fc.to_csv().encode("utf-8"), "previsao.csv", "text/csv")
st.caption(f"Total previsto para as próximas {horizonte} semanas: **{num(fc['previsao'].sum())} {unidade}**")
rodape()
