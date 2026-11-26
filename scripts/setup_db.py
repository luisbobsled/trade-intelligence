import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trade_intel import config, db
from trade_intel.data.generate import generate, save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="apaga e recria os dados")
    args = parser.parse_args()

    for _ in range(10):
        try:
            with db.get_engine().connect():
                break
        except Exception:
            time.sleep(2)

    if db.database_ready() and not args.force:
        print(f"Banco já pronto em {config.DATABASE_URL}")
        return
    ds = generate(seed=config.SEED)
    save(ds)
    print(f"Banco criado: {len(ds.vendas):,} vendas, {len(ds.clientes)} clientes → {config.DATABASE_URL}")


if __name__ == "__main__":
    main()
