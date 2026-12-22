"""One place that builds every LLM client (Gemini, through the OpenAI library), with a timeout and a retry limit."""

import logging
import time
from collections.abc import Callable
from typing import TypeVar

from openai import APIConnectionError, InternalServerError, OpenAI, OpenAIError, RateLimitError
from openai.types.chat import ChatCompletionMessage
from pydantic import BaseModel, ValidationError

from app.config import get_settings

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
R = TypeVar("R")
_resting: dict[str, float] = {}  # model name -> when it may be tried again


class LLMError(Exception):
    """No model gave a usable answer."""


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


def _first_working(call: Callable[[OpenAI, str], R | None], model: str | None, timeout: float | None) -> tuple[R, str]:
    """Run `call` on the first model that works. Returns its result and the model name.

    If a model is busy, slow or over its limit, the next backup is tried. Other errors, such as a wrong key or
    a blocked message, would fail on every model, so they stop at once.
    """
    s = get_settings()
    client = build_client(timeout=timeout, max_retries=0)  # moving to a backup is faster than retrying
    if client is None:
        raise LLMError("no API key")
    first = model or s.model_primary
    reason, started = "", time.monotonic()
    names = [first, *(m for m in s.model_backups if m != first)]
    awake = [n for n in names if _resting.get(n, 0) <= time.monotonic()]
    # Most "busy" errors last about a second, so go round again. Resting models get a turn only in the later rounds.
    rounds = [*(awake or names), None, *names, None, *names]
    for name in rounds:
        if reason and time.monotonic() - started > s.llm_total_seconds:
            break
        if name is None:
            time.sleep(s.llm_pause_seconds)
            continue
        try:
            result = call(client, name)
            if result is not None:
                return result, name
            reason = "empty or refused answer"
        except (RateLimitError, InternalServerError, APIConnectionError, ValidationError) as e:
            reason = type(e).__name__  # timeouts are a kind of APIConnectionError
            if isinstance(e, (RateLimitError, APIConnectionError)):  # a "busy" error passes quickly, these don't
                _resting[name] = time.monotonic() + s.llm_rest_seconds
        except OpenAIError as e:
            raise LLMError(type(e).__name__) from e
        log.warning("%s failed (%s)", name, reason)  # never log the message itself
    raise LLMError(reason)


def ask(shape: type[T], system: str, user: str, model: str | None = None, timeout: float | None = None) -> tuple[T, str]:
    """Get an answer in the given shape, and the name of the model that wrote it."""

    def call(client: OpenAI, name: str) -> T | None:
        reply = client.chat.completions.parse(
            model=name,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format=shape,
        )
        return reply.choices[0].message.parsed if reply.choices else None

    return _first_working(call, model, timeout)


def ask_with_tools(messages: list, tools: list[dict], model: str | None = None) -> tuple[ChatCompletionMessage, str]:
    """One turn of a tool-using chat: the reply is either text or requests to run tools."""

    def call(client: OpenAI, name: str) -> ChatCompletionMessage | None:
        extra = {"tools": tools} if tools else {}
        reply = client.chat.completions.create(model=name, messages=messages, **extra)
        message = reply.choices[0].message if reply.choices else None
        return message if message and (message.content or message.tool_calls) else None

    return _first_working(call, model, None)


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
