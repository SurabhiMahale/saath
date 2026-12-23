"""A daily limit on AI spending. When it is used up, everyone gets the ready-made offline plans until the next day (UTC).

Each running copy of the API counts separately and starts again from zero when it restarts, so this slows spending down
but can't guarantee a total. The hard limit is the Gemini account: a key without billing can't be charged.
"""

from datetime import date, datetime, timezone
from threading import Lock

from app.config import get_settings

UNKNOWN = 0.005  # dollars, for a call whose tokens or price we never learn. More than a usual call costs


class Budget:
    def __init__(self) -> None:
        self._day: date | None = None
        self._spent = 0.0
        self._lock = Lock()

    def _today(self, today: date | None) -> None:
        today = today or datetime.now(timezone.utc).date()
        if today != self._day:
            self._day, self._spent = today, 0.0

    def add(self, dollars: float | None, unknown_calls: int = 0, today: date | None = None) -> None:
        with self._lock:
            self._today(today)
            self._spent += (UNKNOWN if dollars is None else dollars) + UNKNOWN * unknown_calls

    def left(self, today: date | None = None) -> bool:
        with self._lock:
            self._today(today)
            return self._spent < get_settings().daily_ai_dollars


budget = Budget()
