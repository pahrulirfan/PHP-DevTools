"""What a long job is doing right now: its step, and how far its download is.

A job reports here without knowing who listens. The window listens in the thread that runs the job (ui/tasks.py);
without a listener (the terminal, the tests) these calls do nothing.
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import Callable, Iterator

EVERY = 0.3         # seconds between two reports of the same download
SPEED_AFTER = 2.0   # seconds of downloading before the time left is worth guessing


@dataclass(frozen=True)
class Progress:
    title: str = ""
    step: int = 0
    steps: int = 0                    # 0: the job did not say how many steps it has
    detail: str = ""                  # what happens when nothing is being downloaded, e.g. "Unpacking"
    done: int = 0                     # bytes downloaded
    size: int = 0                     # bytes to download; 0: unknown
    seconds_left: float | None = None


class _Reporter:
    def __init__(self, listener: Callable[[Progress], None], clock: Callable[[], float]):
        self.listener, self.clock = listener, clock
        self.now = Progress()
        self.start: tuple[float, int] | None = None   # time and bytes at the first report of this download
        self.sent = 0.0

    def send(self, now: Progress) -> None:
        self.now = now
        self.listener(now)

    def download(self, done: int, size: int) -> None:
        t = self.clock()
        new = self.start is None or size != self.now.size or done < self.now.done
        if new:
            self.start = (t, done)
        elif t - self.sent < EVERY and done < size:
            return
        self.sent = t
        since, first = self.start
        left = None
        if size and done > first and t - since >= SPEED_AFTER:
            left = (size - done) * (t - since) / (done - first)
        self.send(replace(self.now, detail="", done=done, size=size, seconds_left=left))


_local = threading.local()


@contextmanager
def listen(listener: Callable[[Progress], None], clock: Callable[[], float] = time.monotonic) -> Iterator[None]:
    """Report everything this thread does inside the block to `listener`."""
    before = getattr(_local, "reporter", None)
    _local.reporter = _Reporter(listener, clock)
    try:
        yield
    finally:
        _local.reporter = before


def _reporter() -> _Reporter | None:
    return getattr(_local, "reporter", None)


def plan(steps: int) -> None:
    """The job has this many steps; each step() from now on is counted."""
    if r := _reporter():
        r.now = Progress(steps=steps)


def step(title: str) -> None:
    if r := _reporter():
        n = min(r.now.step + 1, r.now.steps)
        r.start = None
        r.send(Progress(title, n, r.now.steps))


def working(detail: str) -> None:
    """The download is over and something without a measure follows."""
    if r := _reporter():
        r.start = None
        r.send(replace(r.now, detail=detail, done=0, size=0, seconds_left=None))


def download(done: int, size: int) -> None:
    if r := _reporter():
        r.download(done, size)
