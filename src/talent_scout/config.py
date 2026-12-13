import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash")
    GEMINI_ATTEMPTS_PER_MODEL = max(1, int(os.getenv("GEMINI_ATTEMPTS_PER_MODEL", "2")))
    GEMINI_RETRY_DELAY_SECONDS = max(0.0, float(os.getenv("GEMINI_RETRY_DELAY_SECONDS", "1")))

    ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "")
    ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "")

    ADZUNA_MAX_RETRIES = max(0, int(os.getenv("ADZUNA_MAX_RETRIES", "2")))
    ADZUNA_RETRY_DELAY_SECONDS = max(0.0, float(os.getenv("ADZUNA_RETRY_DELAY_SECONDS", "1")))

    ANALYSIS_BATCH_SIZE = int(
        os.getenv("ANALYSIS_BATCH_SIZE", "200")
    )

    def validate_adzuna(self):
        missing = []

        if not self.ADZUNA_APP_ID:
            missing.append("ADZUNA_APP_ID")

        if not self.ADZUNA_APP_KEY:
            missing.append("ADZUNA_APP_KEY")

        if missing:
            raise ValueError(
                f"Missing environment variables: {', '.join(missing)}"
            )

    def validate_gemini(self):
        if not self.GEMINI_API_KEY:
            raise ValueError("Missing GEMINI_API_KEY")

    def validate_batch_size(self):
        if self.ANALYSIS_BATCH_SIZE <= 0:
            raise ValueError(
                "ANALYSIS_BATCH_SIZE must be greater than zero."
            )


settings = Settings()
settings.validate_batch_size()