from datetime import datetime, timedelta, timezone

from oncall.gateway.dedup import FingerprintDeduplicator


def test_fingerprint_is_duplicate_within_window():
    now = datetime.now(timezone.utc)
    dedup = FingerprintDeduplicator(window=timedelta(minutes=10))

    assert dedup.seen("fp-1", now) is False
    assert dedup.seen("fp-1", now + timedelta(minutes=5)) is True
    assert dedup.seen("fp-1", now + timedelta(minutes=11)) is False
