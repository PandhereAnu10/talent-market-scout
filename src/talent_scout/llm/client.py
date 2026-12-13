import time
from functools import lru_cache
from typing import Any

from langchain_google_genai import ChatGoogleGenerativeAI

from talent_scout.config import settings


class ResilientRunnable:
    def __init__(self, runnables):
        self.runnables = runnables

    def invoke(self, input: Any, config=None, **kwargs):
        errors = []
        for model_name, runnable in self.runnables:
            for attempt in range(settings.GEMINI_ATTEMPTS_PER_MODEL):
                try:
                    return runnable.invoke(input, config=config, **kwargs)
                except Exception as exc:
                    errors.append(f"{model_name} attempt {attempt + 1}: {exc}")
                    if attempt + 1 < settings.GEMINI_ATTEMPTS_PER_MODEL:
                        time.sleep(settings.GEMINI_RETRY_DELAY_SECONDS * (attempt + 1))
        raise RuntimeError(
            "Gemini requests failed for the configured primary and fallback models. "
            + " | ".join(errors[-4:])
        )


class ResilientGeminiModel:
    def __init__(self, models):
        self.models = models

    def invoke(self, input: Any, config=None, **kwargs):
        return ResilientRunnable(self.models).invoke(input, config, **kwargs)

    def with_structured_output(self, schema, **kwargs):
        return ResilientRunnable([
            (name, model.with_structured_output(schema, **kwargs))
            for name, model in self.models
        ])

    def bind_tools(self, tools, **kwargs):
        return ResilientRunnable([
            (name, model.bind_tools(tools, **kwargs))
            for name, model in self.models
        ])


@lru_cache(maxsize=1)
def get_gemini_model() -> ResilientGeminiModel:
    settings.validate_gemini()
    model_names = [settings.GEMINI_MODEL]
    if settings.GEMINI_FALLBACK_MODEL and settings.GEMINI_FALLBACK_MODEL != settings.GEMINI_MODEL:
        model_names.append(settings.GEMINI_FALLBACK_MODEL)

    models = []
    for model_name in model_names:
        model = ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=settings.GEMINI_API_KEY,
            temperature=0,
            max_retries=0,
        )
        models.append((model_name, model))

    return ResilientGeminiModel(models)
