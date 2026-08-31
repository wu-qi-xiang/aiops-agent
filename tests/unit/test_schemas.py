from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from oncall.schemas.events import AlertEvent
from oncall.schemas.reports import InvestigationReport


def test_alert_event_requires_fingerprint_and_normalizes_timestamp():
    event = AlertEvent(
        alert_id="alert-1",
        fingerprint="fp-1",
        severity="critical",
        labels={"alertname": "KubePodCrashLooping"},
        annotations={},
        starts_at="2026-08-31T10:00:00+08:00",
        source="alertmanager",
    )

    assert event.fingerprint == "fp-1"
    assert event.starts_at == datetime(2026, 8, 31, 2, 0, tzinfo=timezone.utc)


def test_alert_event_rejects_missing_fingerprint():
    with pytest.raises(ValidationError):
        AlertEvent(
            alert_id="alert-1",
            severity="warning",
            labels={},
            annotations={},
            starts_at="2026-08-31T10:00:00Z",
            source="alertmanager",
        )


def test_report_rejects_out_of_range_evidence_reference():
    with pytest.raises(ValidationError):
        InvestigationReport(
            summary="pod restarted",
            evidence=[{"claim": "restart count is 3", "source": "kubectl: get pod"}],
            root_cause_hypotheses=[{"cause": "crash", "confidence": "high", "evidence_refs": [1]}],
            recommended_actions=[
                {"action": "inspect logs", "command": "kubectl logs", "risk": "low"}
            ],
            unknowns=[],
        )
