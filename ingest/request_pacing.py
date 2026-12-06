import time
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestWindow:
    max_requests: int
    seconds: float


PERSONAL_KEY_LIMITS = (RequestWindow(20, 1), RequestWindow(100, 120))
CRAWLER_SHARE_OF_KEY = 0.6
CRAWLER_LIMITS = tuple(
    RequestWindow(round(window.max_requests * CRAWLER_SHARE_OF_KEY), window.seconds)
    for window in PERSONAL_KEY_LIMITS
)


class RequestPacer:
    def __init__(
        self,
        limits: tuple[RequestWindow, ...] = CRAWLER_LIMITS,
        now=time.monotonic,
        sleep=time.sleep,
    ):
        self.limits = limits
        self.now = now
        self.sleep = sleep
        self.sent_at: deque[float] = deque(
            maxlen=max(window.max_requests for window in limits)
        )

    def wait_for_turn(self) -> None:
        while (wait_seconds := self.seconds_until_allowed()) > 0:
            self.sleep(wait_seconds)
        self.sent_at.append(self.now())

    def seconds_until_allowed(self) -> float:
        now = self.now()
        wait_seconds = 0.0
        for window in self.limits:
            recent = [sent for sent in self.sent_at if now - sent < window.seconds]
            if len(recent) >= window.max_requests:
                oldest_counted = recent[-window.max_requests]
                wait_seconds = max(wait_seconds, oldest_counted + window.seconds - now)
        return wait_seconds


def seconds_needed_for(
    request_count: int, limits: tuple[RequestWindow, ...] = CRAWLER_LIMITS
) -> float:
    slowest_requests_per_second = min(
        window.max_requests / window.seconds for window in limits
    )
    return request_count / slowest_requests_per_second
