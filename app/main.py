from __future__ import annotations

import csv
import io
import json
import uuid
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.schemas import Experiment, ExperimentCreate, ExperimentUpdate, NoteCreate, Status
from app.store import store

app = FastAPI(
    title="Experiment CRM",
    version="0.1.0",
    description="Lightweight CRM for managing product experiments end-to-end.",
)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/experiments",
    response_model=Experiment,
    status_code=status.HTTP_201_CREATED,
    tags=["experiments"],
)
def create_experiment(payload: ExperimentCreate) -> Experiment:
    return store.create(payload)


CSV_COLUMNS = [
    "id",
    "title",
    "hypothesis",
    "primary_metric",
    "baseline",
    "target",
    "status",
    "confidence",
    "decision",
    "learning",
    "decision_log",
]


@app.get("/experiments/export.csv", tags=["experiments"])
def export_csv():
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for exp in store.list_all():
        row = exp.model_dump()
        row["id"] = str(row["id"])
        row["decision_log"] = json.dumps(
            [e.model_dump(mode="json") for e in exp.decision_log]
        )
        writer.writerow(row)

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=experiments.csv"},
    )


@app.get("/experiments", response_model=list[Experiment], tags=["experiments"])
def list_experiments(
    status_filter: Annotated[Status | None, Query(alias="status")] = None,
) -> list[Experiment]:
    experiments = store.list_all()
    if status_filter is not None:
        experiments = [e for e in experiments if e.status == status_filter]
    return experiments


@app.get("/experiments/{experiment_id}", response_model=Experiment, tags=["experiments"])
def get_experiment(experiment_id: uuid.UUID) -> Experiment:
    experiment = store.get(experiment_id)
    if experiment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    return experiment


@app.patch("/experiments/{experiment_id}", response_model=Experiment, tags=["experiments"])
def update_experiment(experiment_id: uuid.UUID, patch: ExperimentUpdate) -> Experiment:
    try:
        updated = store.update(experiment_id, patch)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    return updated


@app.post(
    "/experiments/{experiment_id}/notes",
    response_model=Experiment,
    status_code=status.HTTP_201_CREATED,
    tags=["experiments"],
)
def add_note(experiment_id: uuid.UUID, payload: NoteCreate) -> Experiment:
    updated = store.append_note(experiment_id, payload)
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Experiment not found")
    return updated
