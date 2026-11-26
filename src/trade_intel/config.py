import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"


def _load_dotenv():
    env_file = ROOT_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'trade.db').as_posix()}")

LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "anthropic").lower()
LLM_MODEL: str = os.getenv("LLM_MODEL", "claude-haiku-5-5")
ANTHROPIC_API_KEY: str | None = os.getenv("ANTHROPIC_API_KEY") or None
OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY") or None
OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1")

MAX_ROWS: int = int(os.getenv("MAX_ROWS", "200"))

SEED: int = int(os.getenv("SEED", "42"))
