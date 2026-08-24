import json
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
CONFIG_PATH = BASE_DIR / "config" / "settings.json"
USER_DATA_PATH = BASE_DIR / "user_data.json"


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def load_user_data() -> dict:
    with open(USER_DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_data_dir() -> Path:
    data_dir = BASE_DIR / "data"
    data_dir.mkdir(exist_ok=True)
    return data_dir


def get_resumes_dir() -> Path:
    d = get_data_dir() / "resumes"
    d.mkdir(exist_ok=True)
    return d


def get_cover_letters_dir() -> Path:
    d = get_data_dir() / "cover_letters"
    d.mkdir(exist_ok=True)
    return d
