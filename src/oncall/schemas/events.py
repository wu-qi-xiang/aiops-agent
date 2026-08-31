from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AlertEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert_id: str = Field(min_length=1)
    fingerprint: str = Field(min_length=1)
    severity: str = Field(min_length=1)
    labels: dict[str, str] = Field(default_factory=dict)
    annotations: dict[str, str] = Field(default_factory=dict)
    starts_at: datetime
    source: str = Field(min_length=1)

    @field_validator("starts_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
