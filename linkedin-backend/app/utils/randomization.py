import random
import time


def human_delay_seconds(min_seconds: int = 40, max_seconds: int = 120) -> int:
    """Return randomized delay duration used to avoid deterministic timing."""
    if min_seconds > max_seconds:
        min_seconds, max_seconds = max_seconds, min_seconds
    return random.randint(max(1, min_seconds), max(1, max_seconds))


def sleep_human(min_seconds: int = 40, max_seconds: int = 120) -> int:
    """Sleep with randomized delay and return the chosen duration."""
    delay = human_delay_seconds(min_seconds=min_seconds, max_seconds=max_seconds)
    time.sleep(delay)
    return delay
