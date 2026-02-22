from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, model_validator


class Status(StrEnum):
    DRAFT = "draft"
    RUNNING = "running"
    COMPLETED = "completed"
    KILLED = "killed"
    SHIPPED = "shipped"


class Decision(StrEnum):
    SHIP = "ship"
    ITERATE = "iterate"
    KILL = "kill"
    INCONCLUSIVE = "inconclusive"


Confidence = Annotated[int, Field(ge=0, le=100)]


class DecisionLogEntry(BaseModel):
    at: datetime
    who: str | None = None
    note: str


class NoteCreate(BaseModel):
    who: str | None = None
    note: str = Field(..., min_length=1)


class ExperimentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    hypothesis: str = Field(..., min_length=1)
    primary_metric: str = Field(..., min_length=1)
    baseline: float
    target: float
    status: Status = Status.DRAFT
    confidence: Confidence = 0
    decision: Decision | None = None
    learning: str | None = None

    @model_validator(mode="after")
    def _validate_business_rules(self) -> ExperimentCreate:
        if self.target <= self.baseline:
            raise ValueError("target must be greater than baseline")
        if self.status == Status.COMPLETED and self.decision is None:
            raise ValueError("decision is required when status is completed")
        return self


class ExperimentUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    hypothesis: str | None = Field(None, min_length=1)
    primary_metric: str | None = Field(None, min_length=1)
    baseline: float | None = None
    target: float | None = None
    status: Status | None = None
    confidence: Confidence | None = None
    decision: Decision | None = None
    learning: str | None = None


class Experiment(BaseModel):
    id: uuid.UUID
    title: str
    hypothesis: str
    primary_metric: str
    baseline: float
    target: float
    status: Status
    confidence: Confidence
    decision: Decision | None
    learning: str | None
    decision_log: list[DecisionLogEntry] = []
