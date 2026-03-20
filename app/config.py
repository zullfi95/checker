from pydantic_settings import BaseSettings
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent


class Settings(BaseSettings):
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_mini_model: str = "gpt-4o-mini"

    auth_password: str = "checker2024"
    auth_secret_key: str = "change-me-in-production-use-random-string"

    reglaments_dir: Path = BASE_DIR / "Reglaments"
    knowledge_base_dir: Path = BASE_DIR / "knowledge_base"
    raw_texts_dir: Path = BASE_DIR / "knowledge_base" / "raw_texts"
    data_dir: Path = BASE_DIR / "data"

    database_url: str = f"sqlite:///{BASE_DIR}/data/checker.db"

    max_dialogue_tokens: int = 6000
    max_regulations_tokens: int = 12000

    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    class Config:
        env_file = str(BASE_DIR / ".env")
        env_file_encoding = "utf-8"


settings = Settings()
