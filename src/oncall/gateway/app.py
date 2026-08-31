from collections.abc import Callable, Mapping
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import FastAPI, HTTPException

from oncall.gateway.dedup import FingerprintDeduplicator
from oncall.gateway.webhook import normalize_alertmanager_payload
from oncall.schemas.events import AlertEvent


def create_app(
    enqueue: Callable[[list[AlertEvent]], Any] | None = None,
    deduplicator: FingerprintDeduplicator | None = None,
) -> FastAPI:
    app = FastAPI(title="On-Call Copilot", version="0.1.0")
    queue = enqueue or (lambda events: None)
    dedup = deduplicator or FingerprintDeduplicator(timedelta(minutes=10))

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/webhook/alertmanager")
    def alertmanager_webhook(payload: Mapping[str, object]) -> dict[str, int]:
        try:
            events = normalize_alertmanager_payload(payload)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        now = datetime.now(timezone.utc)
        accepted = [event for event in events if not dedup.seen(event.fingerprint, now)]
        if accepted:
            queue(accepted)
        return {"accepted": len(accepted), "deduplicated": len(events) - len(accepted)}

    return app


app = create_app()
