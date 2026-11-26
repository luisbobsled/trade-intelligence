import plotly.express as px
import streamlit as st
from _ui import brl, configurar_pagina, rodape

from trade_intel import campaigns, services

configurar_pagina("Campanhas")
st.title("Campanhas de trade marketing")
st.markdown(
    "Quanto cada campanha **realmente** vendeu a mais? Comparamos a região da campanha com as outras regiões, "
    "antes e durante a ação (**diferença-em-diferenças**), e testamos se o resultado é maior que o ruído normal "
    "das vendas (**teste placebo**)."
)

margem = (
    st.slider(
        "Margem bruta considerada no ROI (%)",
        10,
        60,
        int(campaigns.MARGEM_BRUTA * 100),
        5,
        help="O investimento só se paga com lucro, não com faturamento.",
    )
    / 100
)
av = campaigns.avaliar_campanhas(services.vendas(), services.tabela_campanhas(), margem=margem)
resumo = campaigns.resumo_por_tipo(av, margem=margem)

c1, c2, c3 = st.columns(3)
c1.metric("Campanhas avaliadas", len(av))
c2.metric("Com efeito comprovado", int(av["significativo"].sum()))
c3.metric("Investimento total", brl(av["investimento"].sum()))

fig = px.bar(
    resumo.sort_values("roi_pct"),
    x="roi_pct",
    y="tipo",
    orientation="h",
    title="ROI por tipo de campanha (sobre a margem)",
    labels={"roi_pct": "ROI (%)", "tipo": ""},
    text=resumo.sort_values("roi_pct")["roi_pct"].map(lambda v: f"{v:+.0f}%"),
)
fig.update_traces(
    marker_color=["#ec4647" if v < 0 else "#257de0" for v in resumo.sort_values("roi_pct")["roi_pct"]],
    textposition="outside",
    hovertemplate="%{y}<br>ROI %{x:.0f}%<extra></extra>",
)
fig.add_vline(x=0, line_color="#666", line_width=1)
fig.update_traces(cliponaxis=False)
fig.update_layout(
    hovermode="closest", xaxis_range=[min(-10, resumo["roi_pct"].min() * 1.3), max(10, resumo["roi_pct"].max() * 1.3)]
)
st.plotly_chart(fig, width="stretch", theme=None)
st.caption(
    "ROI estimado somando todas as campanhas do tipo, inclusive as inconclusivas. Com poucas campanhas "
    "por tipo, trate como indicativo — o veredito individual (abaixo) é mais confiável."
)

st.subheader("Resultado por campanha")
st.dataframe(
    av[["nome", "veredito", "uplift_%", "p_valor", "investimento", "receita_incremental", "roi_%"]],
    hide_index=True,
    width="stretch",
    column_config={
        "uplift_%": st.column_config.NumberColumn("Uplift (%)", format="%+.1f"),
        "p_valor": st.column_config.NumberColumn(
            "p-valor", format="%.2f", help="Fração dos placebos com uplift ≥ ao da campanha."
        ),
        "investimento": st.column_config.NumberColumn("Investimento", format="R$ %.0f"),
        "receita_incremental": st.column_config.NumberColumn("Receita incremental", format="R$ %.0f"),
        "roi_%": st.column_config.NumberColumn("ROI (%)", format="%+.0f"),
    },
)

with st.expander("Como ler esta análise"):
    st.markdown(f"""
- **Uplift**: quanto a categoria vendeu a mais na região da campanha, descontando o que aconteceu nas outras regiões
  no mesmo período (sazonalidade, preço, economia).
- **Teste placebo**: repetimos o cálculo em centenas de períodos **sem campanha**. O *p-valor* é a fração desses
  placebos que deu um uplift igual ou maior. Abaixo de {campaigns.NIVEL_SIGNIFICANCIA:.2f}, consideramos o efeito real.
- **Inconclusivo** não quer dizer que a campanha falhou: quer dizer que, com essa variação de vendas, não dá para
  afirmar. Vendas B2B oscilam muito — um pedido grande de um cliente industrial muda a semana inteira.
- **ROI** = (receita incremental × margem − investimento) ÷ investimento.
""")
rodape()
