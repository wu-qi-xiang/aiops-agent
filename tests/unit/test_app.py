from fastapi.testclient import TestClient

from oncall.gateway.app import create_app


def test_webhook_accepts_valid_payload_and_enqueues_events():
    queued = []
    client = TestClient(create_app(enqueue=queued.extend))
    payload = {
        "alerts": [
            {
                "fingerprint": "fp-1",
                "labels": {"severity": "warning"},
                "annotations": {},
                "startsAt": "2026-08-31T02:00:00Z",
            }
        ]
    }

    response = client.post("/webhook/alertmanager", json=payload)

    assert response.status_code == 200
    assert response.json() == {"accepted": 1, "deduplicated": 0}
    assert queued[0].fingerprint == "fp-1"


def test_webhook_rejects_payload_without_alerts_list():
    client = TestClient(create_app())

    response = client.post("/webhook/alertmanager", json={"alerts": {}})

    assert response.status_code == 400
