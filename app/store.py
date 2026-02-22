from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.schemas import (
    DecisionLogEntry,
    Experiment,
    ExperimentCreate,
    ExperimentUpdate,
    NoteCreate,
    Status,
)


class ExperimentStore:
    """Thread-safe-enough in-memory store (single-worker assumption)."""

    def __init__(self) -> None:
        self._data: dict[uuid.UUID, Experiment] = {}

    def create(self, payload: ExperimentCreate) -> Experiment:
        experiment = Experiment(id=uuid.uuid4(), **payload.model_dump())
        self._data[experiment.id] = experiment
        return experiment

    def list_all(self) -> list[Experiment]:
        return list(self._data.values())

    def get(self, experiment_id: uuid.UUID) -> Experiment | None:
        return self._data.get(experiment_id)

    def update(self, experiment_id: uuid.UUID, patch: ExperimentUpdate) -> Experiment | None:
        existing = self._data.get(experiment_id)
        if existing is None:
            return None

        merged = existing.model_dump()
        updates = patch.model_dump(exclude_unset=True)
        merged.update(updates)

        baseline = merged["baseline"]
        target = merged["target"]
        if target <= baseline:
            raise ValueError("target must be greater than baseline")

        if merged["status"] == Status.COMPLETED and merged["decision"] is None:
            raise ValueError("decision is required when status is completed")

        updated = Experiment.model_validate(merged)
        self._data[experiment_id] = updated
        return updated

    def append_note(
        self, experiment_id: uuid.UUID, payload: NoteCreate
    ) -> Experiment | None:
        existing = self._data.get(experiment_id)
        if existing is None:
            return None

        entry = DecisionLogEntry(
            at=datetime.now(timezone.utc),
            who=payload.who,
            note=payload.note,
        )
        updated = existing.model_copy(
            update={"decision_log": [*existing.decision_log, entry]}
        )
        self._data[experiment_id] = updated
        return updated

    def reset(self) -> None:
        self._data.clear()


store = ExperimentStore()
