"""Save real AI replies once, then replay them for free and with the same result every time.

A reply is found by a hash of everything the AI was sent: instructions, answer format and message, including the laws found
by search. So if any of these change, the saved reply no longer counts and the tests must be run on real AI again.
"""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from threading import Lock

import numpy as np
from pydantic import BaseModel

from app import llm
from app.embeddings import EmbeddingError, embed
from app.llm import LLMError

SAVED = Path(__file__).parent / "saved"


def key(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:20]


class Replay:
    """Use as a context manager around the code under test. With `record`, missing replies are asked for and saved."""

    def __init__(self, record: bool = False, folder: Path = SAVED, also: Path | None = None):
        """`also` is a second folder to read replies from. Nothing is written there."""
        self.record, self.folder, self.lock = record, folder, Lock()
        self.replies, self.vectors = self._load(folder)
        self.more_replies, self.more_vectors = self._load(also) if also else ({}, {})
        self.used: set[str] = set()
        self.missing: list[str] = []  # what kind of request had no reply; never empty means the result can't be trusted
        self.refused: set[str] = set()  # messages that Google wouldn't read
        self.asked = 0

    @staticmethod
    def _load(folder: Path) -> tuple[dict, dict[str, np.ndarray]]:
        replies, vectors = folder / "replies.json", folder / "vectors.npz"
        rows = json.loads(replies.read_text(encoding="utf-8")) if replies.exists() else {}
        if not vectors.exists():
            return rows, {}
        with np.load(vectors) as saved:
            return rows, dict(zip(saved["keys"].tolist(), saved["vectors"]))

    def __enter__(self) -> "Replay":
        llm.recording = self
        return self

    def __exit__(self, *_: object) -> None:
        llm.recording = None
        if self.record:
            self.save()

    def ask(self, shape: type[BaseModel], system: str, user: str, real: Callable) -> tuple[BaseModel, str]:
        k = key(json.dumps(shape.model_json_schema(), sort_keys=True), system, user)
        with self.lock:
            self.used.add(k)
            row = self.replies.get(k) or self.more_replies.get(k)
        if row and ("broke" in row or "refused" in row) and self.record:
            row = None  # try a refused message again
        if row is None:
            if not self.record:
                self.missing.append(shape.__name__)
                raise LLMError("no saved reply")
            try:
                reply, model = real()
            except LLMError as e:
                if str(e) == llm.REFUSED:  # not busy: Google won't read this message. Save that too, so a replay does the same
                    with self.lock:
                        self.replies[k] = {"for": shape.__name__, "refused": True}
                        self.refused.add(user)
                else:
                    self.missing.append(shape.__name__)
                raise
            row = {"for": shape.__name__, "model": model, "reply": reply.model_dump(mode="json")}
            with self.lock:
                self.replies[k] = row
                self.asked += 1
                if self.asked % 10 == 0:
                    self.save()
        if "refused" in row:
            self.refused.add(user)
            raise LLMError(llm.REFUSED)
        return shape.model_validate(row["reply"]), row["model"]

    def embed(self, texts: list[str]) -> np.ndarray:
        keys = [key("embedding", t) for t in texts]
        with self.lock:
            self.used.update(keys)
            new = [t for t, k in zip(texts, keys) if k not in self.vectors and k not in self.more_vectors]
        if new:
            if not self.record:
                self.missing.append("embedding")
                raise LLMError("no saved vector")
            try:
                found = self._embed_real(new)
            except EmbeddingError as e:
                self.missing.append(f"embedding {e}")
                raise
            with self.lock:
                self.vectors |= {key("embedding", t): v for t, v in zip(new, found)}
        return np.stack([self.vectors[k] if k in self.vectors else self.more_vectors[k] for k in keys]).astype(np.float32)

    @staticmethod
    def _embed_real(texts: list[str]) -> np.ndarray:
        for wait in (2, 5, None):
            try:
                return embed(texts).astype(np.float16)  # half size, and the same numbers now and in a replay
            except EmbeddingError:
                if wait is None:
                    raise
                time.sleep(wait)
        raise AssertionError

    def save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(dict(sorted(self.replies.items())), ensure_ascii=False, indent=0)
        (self.folder / "replies.json").write_text(text, encoding="utf-8")
        if self.vectors:
            names = sorted(self.vectors)
            np.savez_compressed(self.folder / "vectors.npz", keys=np.array(names), vectors=np.stack([self.vectors[n] for n in names]))

    def drop_unused(self) -> None:
        self.replies = {k: v for k, v in self.replies.items() if k in self.used}
        self.vectors = {k: v for k, v in self.vectors.items() if k in self.used}
