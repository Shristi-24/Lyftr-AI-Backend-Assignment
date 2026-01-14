import os
from pathlib import Path
from pydantic import BaseModel, Field, ValidationError
from dotenv import load_dotenv

# 👇 Explicitly load .env from project root
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

class Settings(BaseModel):
    DATABASE_URL: str = Field(..., description="e.g. sqlite:///C:/.../data/app.db")
    WEBHOOK_SECRET: str = Field(..., min_length=1)
    LOG_LEVEL: str = Field(default="INFO")

def load_settings() -> Settings:
    data = {
        "DATABASE_URL": os.getenv("DATABASE_URL", ""),
        "WEBHOOK_SECRET": os.getenv("WEBHOOK_SECRET", ""),
        "LOG_LEVEL": os.getenv("LOG_LEVEL", "INFO"),
    }

    try:
        return Settings(**data)
    except ValidationError as e:
        raise RuntimeError(f"Invalid configuration: {e}") from e
