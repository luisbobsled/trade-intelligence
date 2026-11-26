import pandas as pd
import plotly.express as px
import streamlit as st
from _ui import brl, compacto, configurar_pagina, delta, num, rodape

from trade_intel import services

configurar_pagina("Visão geral")

st.title("Trade Intelligence")
st.markdown(
    "Inteligência comercial para **trade marketing**: acompanhe vendas, preveja demanda, "
    "encontre clientes em risco e descubra quais campanhas realmente funcionaram."
)

vendas = services.vendas()

f1, f2, f3 = st.columns([1, 2, 2])
periodo = f1.selectbox("Período", [90, 180, 365, 730], index=2, format_func=lambda d: f"Últimos {d} dias")
regioes = f2.multiselect("Região", sorted(vendas["regiao"].unique()), placeholder="Todas")
canais = f3.multiselect("Canal", sorted(vendas["canal"].unique()), placeholder="Todos")

df = vendas
if regioes:
    df = df[df["regiao"].isin(regioes)]
if canais:
    df = df[df["canal"].isin(canais)]

k = services.kpis(df, periodo)
a, v = k["atual"], k["variacao_pct"]
st.caption(
    f"Período: {k['periodo']['inicio']} a {k['periodo']['fim']} · variação vs. período anterior de mesmo tamanho"
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Faturamento", compacto(a["faturamento"]), delta(v["faturamento"]))
c2.metric("Volume", compacto(a["volume_kg"], "") + " kg", delta(v["volume_kg"]))
c3.metric("Clientes ativos", num(a["clientes_ativos"]), delta(v["clientes_ativos"]))
c4.metric("Ticket médio por pedido", brl(a["ticket_medio"]), delta(v["ticket_medio"]))

inicio = df["data"].max() - pd.Timedelta(days=periodo)
atual = df[df["data"] > inicio]

mensal = (
    df.assign(mes=df["data"].dt.to_period("M").dt.to_timestamp()).groupby("mes", as_index=False)["valor_total"].sum()
)
fig = px.line(
    mensal, x="mes", y="valor_total", title="Faturamento mensal", labels={"mes": "", "valor_total": "Faturamento (R$)"}
)
fig.update_traces(line_width=2, hovertemplate="%{x|%b/%Y}<br>R$ %{y:,.0f}<extra></extra>")
fig.add_vrect(
    x0=inicio,
    x1=df["data"].max(),
    fillcolor="#257de0",
    opacity=0.06,
    line_width=0,
    annotation_text="período selecionado",
    annotation_position="top left",
)
st.plotly_chart(fig, width="stretch", theme=None)

g1, g2 = st.columns(2)
por_cat = atual.groupby("categoria", as_index=False)["valor_total"].sum().sort_values("valor_total")
fig = px.bar(
    por_cat,
    x="valor_total",
    y="categoria",
    orientation="h",
    title="Faturamento por categoria",
    labels={"valor_total": "R$", "categoria": ""},
)
fig.update_traces(marker_color="#257de0", hovertemplate="%{y}<br>R$ %{x:,.0f}<extra></extra>")
fig.update_layout(hovermode="closest")
g1.plotly_chart(fig, width="stretch", theme=None)

por_reg = atual.groupby("regiao", as_index=False)["valor_total"].sum().sort_values("valor_total")
fig = px.bar(
    por_reg,
    x="valor_total",
    y="regiao",
    orientation="h",
    title="Faturamento por região",
    labels={"valor_total": "R$", "regiao": ""},
)
fig.update_traces(marker_color="#257de0", hovertemplate="%{y}<br>R$ %{x:,.0f}<extra></extra>")
fig.update_layout(hovermode="closest")
g2.plotly_chart(fig, width="stretch", theme=None)

st.subheader("Top 10 clientes do período")
top = (
    atual.groupby(["cliente", "canal", "regiao"], as_index=False)
    .agg(faturamento=("valor_total", "sum"), pedidos=("data", "nunique"), kg=("quantidade_kg", "sum"))
    .sort_values("faturamento", ascending=False)
    .head(10)
)
st.dataframe(
    top,
    hide_index=True,
    width="stretch",
    column_config={
        "faturamento": st.column_config.NumberColumn("Faturamento", format="R$ %.0f"),
        "kg": st.column_config.NumberColumn("Volume (kg)", format="%.0f"),
    },
)

st.info(
    "Use o menu lateral para ver **Previsão de demanda**, **Segmentação de clientes**, "
    "**Campanhas** e o **Assistente** em linguagem natural."
)
rodape()
