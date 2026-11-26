from trade_intel.data.generate import END, START, generate


def test_geracao_reprodutivel():
    a, b = generate(seed=1, n_clientes=50), generate(seed=1, n_clientes=50)
    assert a.vendas.equals(b.vendas)


def test_integridade_referencial():
    ds = generate(seed=3, n_clientes=80)
    assert ds.vendas["cliente_id"].isin(ds.clientes["cliente_id"]).all()
    assert ds.vendas["produto_id"].isin(ds.produtos["produto_id"]).all()
    camp = ds.vendas["campanha_id"].dropna()
    assert camp.isin(ds.campanhas["campanha_id"]).all()


def test_valores_validos():
    ds = generate(seed=5, n_clientes=80)
    v = ds.vendas
    assert (v["quantidade_kg"] >= 1).all()
    assert (v["valor_total"] > 0).all()
    assert v["data"].between(START, END).all()
    assert v["venda_id"].is_unique
    assert "uplift_real" not in ds.campanhas.columns


def test_banco_tem_todas_as_tabelas(vendas):
    assert {"cliente", "canal", "regiao", "produto", "categoria"} <= set(vendas.columns)
    assert len(vendas) > 1000
