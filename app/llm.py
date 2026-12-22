"""One place that builds every LLM client (Gemini, through the OpenAI library), with a timeout and a retry limit."""

from openai import OpenAI

from app.config import get_settings


def build_client(timeout: float | None = None, max_retries: int | None = None) -> OpenAI | None:
    s = get_settings()
    if s.gemini_api_key is None:
        return None  # offline mode: the app still runs
    return OpenAI(
        api_key=s.gemini_api_key.get_secret_value(),
        base_url=s.llm_base_url,
        timeout=timeout or s.llm_timeout_seconds,
        max_retries=s.llm_max_retries if max_retries is None else max_retries,
    )


if __name__ == "__main__":
    print(get_settings())
    client = build_client()
    if client is None:
        print("Offline mode: no API key")
    else:
        reply = client.chat.completions.create(
            model=get_settings().model_fast,
            messages=[{"role": "user", "content": "Say hello in 3 words"}],
        )
        print(reply.choices[0].message.content)
