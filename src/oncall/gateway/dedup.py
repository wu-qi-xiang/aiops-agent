from datetime import datetime, timedelta


class FingerprintDeduplicator:
    def __init__(self, window: timedelta):
        self.window = window
        self._seen_at: dict[str, datetime] = {}

    def seen(self, fingerprint: str, now: datetime) -> bool:
        previous = self._seen_at.get(fingerprint)
        duplicate = previous is not None and now - previous < self.window
        if not duplicate:
            self._seen_at[fingerprint] = now
        return duplicate
