import plotly.express as px
import streamlit as st
from _ui import COR_SEGMENTO, compacto, configurar_pagina, rodape

from trade_intel import services
from trade_intel.segmentation import SEGMENTOS, resumo_segmentos

configurar_pagina("Segmentação de clientes")
st.title("Segmentação de clientes")
st.markdown(
    "Clientes agrupados por **Recência, Frequência, Valor** (RFM) e **tendência dos últimos 90 dias**, "
    "com K-Means. Cada segmento vem com uma ação de trade marketing recomendada."
)

rfm, info = services.segmentos()
resumo = resumo_segmentos(rfm)

cols = st.columns(len(resumo))
for col, r in zip(cols, resumo.itertuples(), strict=True):
    with col.container(border=True):
        st.markdown(f"**{r.segmento}**")
        st.metric("Clientes", r.clientes, label_visibility="visible")
        st.caption(f"{compacto(r.faturamento_12m)} em 12 meses · {r.participacao_pct:.0f}% do faturamento")
        st.caption(SEGMENTOS[r.segmento][0])

st.subheader("Ação recomendada por segmento")
for r in resumo.itertuples():
    st.markdown(f"- **{r.segmento}** → {r.acao_recomendada}")

g1, g2 = st.columns(2)
fig = px.bar(
    resumo,
    x="segmento",
    y="faturamento_12m",
    color="segmento",
    color_discrete_map=COR_SEGMENTO,
    title="Faturamento dos últimos 12 meses por segmento",
    labels={"segmento": "", "faturamento_12m": "R$"},
)
fig.update_layout(showlegend=False, hovermode="closest")
fig.update_traces(hovertemplate="%{x}<br>R$ %{y:,.0f}<extra></extra>")
g1.plotly_chart(fig, width="stretch", theme=None)

mix = rfm.groupby(["canal", "segmento"], observed=True).size().reset_index(name="clientes")
fig = px.bar(
    mix,
    x="clientes",
    y="canal",
    color="segmento",
    orientation="h",
    color_discrete_map=COR_SEGMENTO,
    title="Clientes por canal e segmento",
    labels={"canal": "", "clientes": "Clientes"},
    category_orders={"segmento": list(SEGMENTOS)},
)
fig.update_layout(hovermode="closest", barmode="stack")
fig.update_traces(marker_line_color="white", marker_line_width=2)
g2.plotly_chart(fig, width="stretch", theme=None)

st.subheader("Alertas de churn")
st.markdown(
    '<p class="nota">Clientes que estão sem comprar há mais de 1,5× o maior intervalo normal entre os '
    "pedidos deles. São os primeiros da lista para a equipe comercial ligar.</p>",
    unsafe_allow_html=True,
)
alertas = rfm[rfm["alerta_churn"]].sort_values("valor", ascending=False)[
    ["cliente", "canal", "regiao", "cidade", "segmento", "recencia_dias", "intervalo_p90_dias", "valor"]
]
st.dataframe(
    alertas,
    hide_index=True,
    width="stretch",
    column_config={
        "recencia_dias": st.column_config.NumberColumn("Dias sem comprar"),
        "intervalo_p90_dias": st.column_config.NumberColumn("Intervalo normal (dias)", format="%.0f"),
        "valor": st.column_config.NumberColumn("Faturamento 12m", format="R$ %.0f"),
    },
)
st.download_button(
    "Baixar lista de alertas (CSV)", alertas.to_csv(index=False).encode("utf-8"), "alertas_churn.csv", "text/csv"
)

with st.expander("Base completa de clientes segmentados"):
    filtro = st.multiselect("Segmentos", list(SEGMENTOS), default=list(SEGMENTOS))
    base = rfm[rfm["segmento"].isin(filtro)].drop(columns=["cliente_id"])
    st.dataframe(base, hide_index=True, width="stretch")

with st.expander("Detalhes técnicos do agrupamento"):
    st.markdown(
        f"- **k = {info['k']}** clusters · **silhueta = {info['silhueta']:.2f}** "
        "(de -1 a 1; acima de 0,25 indica grupos razoavelmente separados)\n"
        "- Variáveis padronizadas: log(recência), log(frequência), log(valor) e tendência 90d\n"
        "- Os nomes dos segmentos são atribuídos pelas medianas de cada cluster (não pela ordem do K-Means)"
    )
    cot = {"k": list(info["inercia_por_k"]), "inércia": list(info["inercia_por_k"].values())}
    fig = px.line(cot, x="k", y="inércia", markers=True, title="Método do cotovelo")
    fig.update_traces(line_width=2, marker_size=8)
    st.plotly_chart(fig, width="stretch", theme=None)
rodape()
