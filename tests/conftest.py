import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(scope="session")
def db_url(tmp_path_factory):
    from trade_intel.data.generate import generate, save

    url = f"sqlite:///{(tmp_path_factory.mktemp('db') / 'test.db').as_posix()}"
    save(generate(seed=7, n_clientes=150), url)
    return url


@pytest.fixture(scope="session")
def vendas(db_url):
    from trade_intel.db import load_sales

    return load_sales(db_url)
