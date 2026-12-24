"""One place that builds every LLM client (Gemini, through the OpenAI library), with a timeout and a retry limit."""

import logging
import queue
import re
import time
from collections import deque
from collections.abc import Callable
from functools import lru_cache
from threading import Thread
from typing import Any, TypeVar

from openai import APIConnectionError, InternalServerError, OpenAI, OpenAIError, RateLimitError
from openai.types.chat import ChatCompletionMessage
from pydantic import BaseModel, ValidationError

from app import trace
from app.config import get_settings

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
R = TypeVar("R")
_resting: dict[str, float] = {}  # model name -> when it may be tried again


recording: Any = None  # the quality gate sets this to replay saved replies: see eval/replay.py


class LLMError(Exception):
    """No model gave a usable answer."""


def build_client(timeout: float | None = None, max_retries: int | None = None) -> OpenAI | None:
    s = get_settings()
    if s.gemini_api_key is None:
        return None  # offline mode: the app still runs
    retries = s.llm_max_retries if max_retries is None else max_retries
    return _client(s.gemini_api_key.get_secret_value(), s.llm_base_url, timeout or s.llm_timeout_seconds, retries)


@lru_cache(maxsize=8)
def _client(key: str, base_url: str, timeout: float, retries: int) -> OpenAI:
    """Shared, so its open connections are used again. A new client for every call would open a new connection each time."""
    return OpenAI(api_key=key, base_url=base_url, timeout=timeout, max_retries=retries)


REFUSED = "empty or refused answer"
_used_up: dict[str, float] = {}  # models over their daily limit, and when to try them again


def _daily_limit(error: Exception) -> float:
    """Seconds until a daily limit ends, or 0 if this is another kind of limit. An hour at most, in case the wait is wrong."""
    text = str(getattr(error, "body", None) or error)
    if "PerDay" not in text:
        return 0
    wait = re.search(r"retryDelay\W+(\d+)", text)
    return min(float(wait[1]), 3600) if wait else 3600


def _first_working(call: Callable[[OpenAI, str], tuple[R | None, Any]], model: str | None, timeout: float | None) -> tuple[R, str]:
    """Run `call` on the first model that works. Returns its result and the model name. `call` returns a result and its token count.

    A model that fails is replaced at once. A model that is only slow keeps running while the next one starts too,
    and the first good answer wins. Other errors, such as a wrong key or a blocked message, would fail on every
    model, so they stop at once.
    """
    s = get_settings()
    client = build_client(timeout=timeout, max_retries=0)  # moving to a backup is faster than retrying
    if client is None:
        raise LLMError("no API key")
    first = model or s.model_primary
    names = [n for n in dict.fromkeys([first, *s.model_backups]) if _used_up.get(n, 0) <= time.monotonic()]
    if not names:
        raise LLMError("daily limit reached")  # at once, so she gets the ready-made plan without waiting
    awake = [n for n in names if _resting.get(n, 0) <= time.monotonic()]
    # Most "busy" errors last about a second, so go round again. None means: pause before the next round.
    # Resting models get a turn only in the later rounds, and a model over its limit gets no second turn.
    waiting = deque([*(awake or names), None, *names, None, *names])
    answers: queue.Queue = queue.Queue()
    running: set[str] = set()
    over_limit: set[str] = set()  # and models that refused: neither gets a second turn
    overloaded: set[str] = set()
    again = s.llm_pause_seconds  # doubles each time
    reason, refused, started = "", False, time.monotonic()

    def work(name: str) -> None:
        began = time.monotonic()
        try:
            result, usage = call(client, name)
            answers.put((name, result, usage, None, time.monotonic() - began))
        except Exception as e:
            answers.put((name, None, None, e, time.monotonic() - began))

    while True:
        while waiting and (not reason or time.monotonic() - started < s.llm_total_seconds):
            if waiting[0] is None and running:
                break  # give this round a moment to finish first
            name = waiting.popleft()
            if name is None:
                time.sleep(s.llm_pause_seconds)
            elif name not in running and name not in over_limit:
                running.add(name)
                Thread(target=work, args=(name,), daemon=True).start()
                break
        if not running:
            raise LLMError(REFUSED if refused else reason)
        # Between rounds, a model that hangs must not hold up another try of one that only had a short problem.
        between = bool(waiting) and waiting[0] is None and bool(reason)
        # All turns are used and we are only waiting for a slow model: use that time to retry an overloaded one.
        spare = not waiting and bool(overloaded - running)
        try:
            name, result, usage, error, seconds = answers.get(timeout=again if spare else s.llm_pause_seconds if between else s.llm_slow_seconds)
        except queue.Empty:
            if spare:
                waiting.extend(n for n in names if n in overloaded and n not in running)
                again *= 2
            elif waiting and waiting[0] is None:
                waiting.popleft()  # the others are slow, so start the next round without them
            continue
        running.discard(name)
        failed = type(error).__name__ if error else None if result is not None else "EmptyAnswer"
        trace.call(name, seconds, usage, failed, backup=name != first)
        if result is not None:
            for slow in running:  # beaten by a model that started later, so don't begin with it for a while
                _resting[slow] = time.monotonic() + s.llm_rest_seconds
            trace.unfinished(len(running))
            return result, name
        if error is None:
            reason, refused = REFUSED, True
            over_limit.add(name)  # it would refuse again, but another model may read it. A child's report of abuse was blocked this way
            _resting[name] = time.monotonic() + s.llm_busy_rest_seconds
        elif isinstance(error, (RateLimitError, InternalServerError, APIConnectionError, ValidationError)):
            reason = type(error).__name__  # timeouts are a kind of APIConnectionError
            if isinstance(error, RateLimitError):
                over_limit.add(name)
                if wait := _daily_limit(error):
                    _used_up[name] = time.monotonic() + wait
            if isinstance(error, InternalServerError):
                overloaded.add(name)
            # The next step of the answer then starts with a model that works.
            rest = s.llm_rest_seconds if isinstance(error, (RateLimitError, APIConnectionError)) else s.llm_busy_rest_seconds
            _resting[name] = time.monotonic() + rest
        elif isinstance(error, OpenAIError):
            raise LLMError(type(error).__name__) from error
        else:
            raise error
        log.warning("%s failed (%s)", name, reason)  # never log the message itself


def ask(shape: type[T], system: str, user: str, model: str | None = None, timeout: float | None = None) -> tuple[T, str]:
    """Get an answer in the given shape, and the name of the model that wrote it."""

    def call(client: OpenAI, name: str) -> tuple[T | None, Any]:
        try:
            reply = client.chat.completions.parse(
                model=name,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                response_format=shape,
            )
        except (AttributeError, TypeError):  # Google's filter blocked it: the reply has no message, and the library can't read that
            return None, None
        return reply.choices[0].message.parsed if reply.choices else None, getattr(reply, "usage", None)

    if recording is not None:
        return recording.ask(shape, system, user, lambda: _first_working(call, model, timeout))
    return _first_working(call, model, timeout)


def ask_with_tools(messages: list, tools: list[dict], model: str | None = None) -> tuple[ChatCompletionMessage, str]:
    """One turn of a tool-using chat: the reply is either text or requests to run tools."""

    def call(client: OpenAI, name: str) -> tuple[ChatCompletionMessage | None, Any]:
        extra = {"tools": tools} if tools else {}
        reply = client.chat.completions.create(model=name, messages=messages, **extra)
        message = reply.choices[0].message if reply.choices else None
        return message if message and (message.content or message.tool_calls) else None, getattr(reply, "usage", None)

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
