from collections.abc import Mapping

from oncall.schemas.events import AlertEvent


def normalize_alertmanager_payload(payload: Mapping[str, object]) -> list[AlertEvent]:
    alerts = payload.get("alerts", [])
    if not isinstance(alerts, list):
        raise ValueError("alerts must be a list")
    common_labels = payload.get("commonLabels", {})
    if not isinstance(common_labels, dict):
        raise ValueError("commonLabels must be an object")

    events: list[AlertEvent] = []
    for index, alert in enumerate(alerts):
        if not isinstance(alert, dict):
            raise ValueError(f"alerts[{index}] must be an object")
        labels = {**common_labels, **(alert.get("labels") or {})}
        annotations = alert.get("annotations") or {}
        status = str(alert.get("status", "unknown"))
        events.append(
            AlertEvent(
                alert_id=f"{alert.get('fingerprint', 'unknown')}-{index}",
                fingerprint=str(alert.get("fingerprint", "")),
                severity=str(labels.get("severity", status)),
                labels={str(k): str(v) for k, v in labels.items()},
                annotations={str(k): str(v) for k, v in annotations.items()},
                starts_at=alert.get("startsAt"),
                source="alertmanager",
            )
        )
    return events
