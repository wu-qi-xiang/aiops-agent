from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str = Field(min_length=1)
    source: str = Field(min_length=1)


class RootCauseHypothesis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cause: str = Field(min_length=1)
    confidence: Literal["high", "medium", "low"]
    evidence_refs: list[int] = Field(default_factory=list)


class RecommendedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1)
    command: str = Field(min_length=1)
    risk: Literal["low", "medium", "high"]
    needs_human: bool = True


class InvestigationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1)
    evidence: list[Evidence] = Field(default_factory=list)
    root_cause_hypotheses: list[RootCauseHypothesis] = Field(default_factory=list)
    recommended_actions: list[RecommendedAction] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_evidence_refs(self) -> "InvestigationReport":
        max_index = len(self.evidence) - 1
        for hypothesis in self.root_cause_hypotheses:
            if any(index < 0 or index > max_index for index in hypothesis.evidence_refs):
                raise ValueError("evidence_refs must reference an existing evidence item")
        return self
