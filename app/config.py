from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str
    embedding_base_url: str
    embedding_model: str
    search_threshold: float
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout: int = 120  # gpt-oss:20b on Ollama takes 5-17 s per answer; 10 s would time out
    api_key: str
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parent.parent / ".env")

settings = Settings()

CORPUS_DIR = Path(__file__).resolve().parent.parent / "corpus" / "fastapi"
DOCS_EN_DIR = CORPUS_DIR / "docs" / "en"
DOCS_DIR = DOCS_EN_DIR / "docs"

EXCLUDED_DOCS = [
    "release-notes.md",
    "_llm-test.md",
    "newsletter.md",
    "agent-banner.md",
    "translation-banner.md",
    "external-links.md",
    "fastapi-people.md",
    "management.md",
    "help-fastapi.md",
    "translations.md",
    "learn/index.md",
    "about/index.md",
    "resources/index.md",
]