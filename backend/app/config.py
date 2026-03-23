from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = Path(os.environ.get("POKEMON_INDEX_DB", DATA_DIR / "pokemon.db"))
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")
FRONTEND_ORIGINS = os.environ.get("FRONTEND_ORIGINS", "")
LOCAL_DEV_ORIGIN_REGEX = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
SEED_DEMO_DATA = os.environ.get("SEED_DEMO_DATA", "0").strip().lower() not in {"0", "false", "no"}


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_allowed_origins() -> list[str]:
    origins = [origin.strip() for origin in FRONTEND_ORIGINS.split(",") if origin.strip()]
    if FRONTEND_ORIGIN and FRONTEND_ORIGIN not in origins:
        origins.append(FRONTEND_ORIGIN)
    return origins
