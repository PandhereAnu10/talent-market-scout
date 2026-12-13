from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI

from talent_scout.config import settings


@lru_cache(maxsize=1)
def get_gemini_model() -> ChatGoogleGenerativeAI:
    # Create the configured Gemini chat model once per process
    settings.validate_gemini()
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=0,
        max_retries=1,
    )
