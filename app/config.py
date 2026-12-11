import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal

class Settings(BaseSettings):
    database_url: str
    embedding_base_url: str
    embedding_model: str
    search_threshold: float
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout: int = 120  # gpt-oss:20b on Ollama takes 5-17 s per answer; 10 s would time out
    # vector won on the Week 11 eval (eval/results.md); the others stay for comparison.
    retrieval_mode: Literal["vector", "keyword", "hybrid", "hybrid_rerank"] = "vector"
    ask_impl: Literal["native", "langchain"] = "native"
    docs_dir: Path = Path(__file__).resolve().parent.parent / "corpus" / "fastapi" / "docs" / "en" / "docs"
    # An empty key would let an empty X-API-Key header through compare_digest("", "").
    api_key: str = Field(min_length=16)
    # Tracing (Week 18). Optional: unset (CI, tests) = tracing off.
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str | None = None
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parent.parent / ".env")

settings = Settings()

# The Langfuse SDK reads only the process environment, and .env values reach
# Settings, not os.environ. Export just these three (load_dotenv would copy
# every secret into the environment). Declared above rather than
# extra="ignore": undeclared keys in .env still fail fast — they crashed
# startup when the Langfuse keys were first added.
for _name in ("langfuse_public_key", "langfuse_secret_key", "langfuse_base_url"):
    if getattr(settings, _name):
        os.environ.setdefault(_name.upper(), getattr(settings, _name))

CORPUS_DIR = Path(__file__).resolve().parent.parent / "corpus" / "fastapi"
DOCS_EN_DIR = CORPUS_DIR / "docs" / "en"
DOCS_DIR = settings.docs_dir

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