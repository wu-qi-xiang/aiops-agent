from oncall.gateway.webhook import normalize_alertmanager_payload


def test_normalize_alertmanager_payload_creates_events():
    payload = {
        "alerts": [
            {
                "fingerprint": "fp-oom",
                "status": "firing",
                "labels": {"alertname": "KubePodOOMKilled", "severity": "critical"},
                "annotations": {"summary": "pod was killed"},
                "startsAt": "2026-08-31T02:00:00Z",
            }
        ],
        "commonLabels": {"cluster": "demo"},
    }

    events = normalize_alertmanager_payload(payload)

    assert len(events) == 1
    assert events[0].fingerprint == "fp-oom"
    assert events[0].labels["cluster"] == "demo"
    assert events[0].source == "alertmanager"
