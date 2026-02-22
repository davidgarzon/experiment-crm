import csv
import io
import uuid

VALID_EXPERIMENT = {
    "title": "Homepage CTA Color",
    "hypothesis": "Changing CTA to green increases signups by 15%",
    "primary_metric": "signup_rate",
    "baseline": 3.2,
    "target": 3.7,
}


class TestHealth:
    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestCreateExperiment:
    def test_create_returns_201(self, client):
        resp = client.post("/experiments", json=VALID_EXPERIMENT)
        assert resp.status_code == 201
        body = resp.json()
        assert body["title"] == VALID_EXPERIMENT["title"]
        assert body["status"] == "draft"
        assert body["confidence"] == 0
        assert body["decision"] is None
        assert body["decision_log"] == []
        uuid.UUID(body["id"])

    def test_target_must_exceed_baseline(self, client):
        payload = {**VALID_EXPERIMENT, "target": 2.0}
        resp = client.post("/experiments", json=payload)
        assert resp.status_code == 422

    def test_decision_required_when_completed(self, client):
        payload = {**VALID_EXPERIMENT, "status": "completed"}
        resp = client.post("/experiments", json=payload)
        assert resp.status_code == 422

    def test_completed_with_decision_succeeds(self, client):
        payload = {**VALID_EXPERIMENT, "status": "completed", "decision": "ship", "confidence": 95}
        resp = client.post("/experiments", json=payload)
        assert resp.status_code == 201


class TestListExperiments:
    def test_empty_list(self, client):
        resp = client.get("/experiments")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_returns_created_experiments(self, client):
        client.post("/experiments", json=VALID_EXPERIMENT)
        client.post("/experiments", json={**VALID_EXPERIMENT, "title": "Second"})
        resp = client.get("/experiments")
        assert len(resp.json()) == 2

    def test_filter_by_status(self, client):
        client.post("/experiments", json=VALID_EXPERIMENT)
        client.post("/experiments", json={**VALID_EXPERIMENT, "status": "running"})
        resp = client.get("/experiments", params={"status": "draft"})
        assert len(resp.json()) == 1
        assert resp.json()[0]["status"] == "draft"


class TestGetExperiment:
    def test_get_existing(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        resp = client.get(f"/experiments/{created['id']}")
        assert resp.status_code == 200
        assert resp.json()["id"] == created["id"]

    def test_get_not_found(self, client):
        fake_id = uuid.uuid4()
        resp = client.get(f"/experiments/{fake_id}")
        assert resp.status_code == 404


class TestUpdateExperiment:
    def test_patch_fields(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        resp = client.patch(
            f"/experiments/{created['id']}",
            json={"status": "running", "confidence": 60},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "running"
        assert body["confidence"] == 60
        assert body["title"] == VALID_EXPERIMENT["title"]

    def test_patch_not_found(self, client):
        resp = client.patch(f"/experiments/{uuid.uuid4()}", json={"title": "nope"})
        assert resp.status_code == 404

    def test_patch_invalid_target(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        resp = client.patch(
            f"/experiments/{created['id']}",
            json={"target": 1.0},
        )
        assert resp.status_code == 422

    def test_patch_to_completed_without_decision(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        resp = client.patch(
            f"/experiments/{created['id']}",
            json={"status": "completed"},
        )
        assert resp.status_code == 422

    def test_patch_to_completed_with_decision(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        resp = client.patch(
            f"/experiments/{created['id']}",
            json={"status": "completed", "decision": "ship", "confidence": 95},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"
        assert resp.json()["decision"] == "ship"


class TestDecisionLog:
    def test_append_note(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        exp_id = created["id"]

        resp = client.post(
            f"/experiments/{exp_id}/notes",
            json={"who": "alice", "note": "Launched to 10% of users"},
        )
        assert resp.status_code == 201
        body = resp.json()
        assert len(body["decision_log"]) == 1
        assert body["decision_log"][0]["who"] == "alice"
        assert body["decision_log"][0]["note"] == "Launched to 10% of users"
        assert "at" in body["decision_log"][0]

    def test_notes_are_append_only(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        exp_id = created["id"]

        client.post(f"/experiments/{exp_id}/notes", json={"note": "First"})
        resp = client.post(f"/experiments/{exp_id}/notes", json={"note": "Second"})
        body = resp.json()
        assert len(body["decision_log"]) == 2
        assert body["decision_log"][0]["note"] == "First"
        assert body["decision_log"][1]["note"] == "Second"

    def test_note_without_who(self, client):
        created = client.post("/experiments", json=VALID_EXPERIMENT).json()
        resp = client.post(
            f"/experiments/{created['id']}/notes",
            json={"note": "Anonymous observation"},
        )
        assert resp.status_code == 201
        assert resp.json()["decision_log"][0]["who"] is None

    def test_note_on_missing_experiment(self, client):
        resp = client.post(
            f"/experiments/{uuid.uuid4()}/notes",
            json={"note": "Ghost"},
        )
        assert resp.status_code == 404


class TestExportCsv:
    def test_export_empty(self, client):
        resp = client.get("/experiments/export.csv")
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        reader = csv.reader(io.StringIO(resp.text))
        rows = list(reader)
        assert len(rows) == 1  # header only
        assert "id" in rows[0]

    def test_export_with_data(self, client):
        client.post("/experiments", json=VALID_EXPERIMENT)
        client.post("/experiments", json={**VALID_EXPERIMENT, "title": "Second"})
        resp = client.get("/experiments/export.csv")
        reader = csv.reader(io.StringIO(resp.text))
        rows = list(reader)
        assert len(rows) == 3  # header + 2 data rows
        header = rows[0]
        assert "decision_log" in header
        assert rows[1][header.index("title")] == "Homepage CTA Color"
