from ingest.request_pacing import (
    CRAWLER_LIMITS,
    RequestPacer,
    RequestWindow,
    seconds_needed_for,
)


class FakeClock:
    def __init__(self):
        self.seconds = 0.0
        self.slept: list[float] = []

    def now(self) -> float:
        return self.seconds

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.seconds += seconds


def send_requests(count: int) -> tuple[FakeClock, list[float]]:
    clock = FakeClock()
    pacer = RequestPacer(now=clock.now, sleep=clock.sleep)
    sent_at = []
    for _ in range(count):
        pacer.wait_for_turn()
        sent_at.append(clock.now())
    return clock, sent_at


def most_requests_in_any(window_seconds: float, sent_at: list[float]) -> int:
    return max(
        sum(1 for other in sent_at if start <= other < start + window_seconds)
        for start in sent_at
    )


def test_crawler_uses_sixty_percent_of_the_personal_key_limits():
    assert set(CRAWLER_LIMITS) == {RequestWindow(12, 1), RequestWindow(60, 120)}


def test_first_twelve_requests_go_out_without_waiting():
    clock, _ = send_requests(12)
    assert clock.slept == []


def test_thirteenth_request_waits_until_a_second_after_the_first():
    _, sent_at = send_requests(13)
    assert sent_at[12] == 1.0


def test_sixty_first_request_waits_until_two_minutes_after_the_first():
    _, sent_at = send_requests(61)
    assert sent_at[60] == 120.0


def test_a_long_run_never_goes_over_either_limit():
    _, sent_at = send_requests(200)
    assert most_requests_in_any(1, sent_at) <= 12
    assert most_requests_in_any(120, sent_at) <= 60


def test_time_needed_follows_the_two_minute_limit():
    assert seconds_needed_for(3000) == 6000
