"""Integrationstests für den zentralen /api/v1/locate-Endpunkt.

Diese Tests decken den gesamten Ablauf ab: Upload -> Validierung ->
(Fake-)Embedding -> Vektorsuche -> Standortschätzung -> JSON-Antwort.
"""
from tests.conftest import make_test_image_bytes


def test_locate_returns_best_match_for_matching_color(client):
    # Reines Rot entspricht exakt dem "Rotes Testgebäude"-Fixture-Bild
    image_bytes = make_test_image_bytes(color=(255, 0, 0))

    response = client.post(
        "/api/v1/locate",
        files={"file": ("test.jpg", image_bytes, "image/jpeg")},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data["matches"]) > 0
    best_match = data["matches"][0]
    assert best_match["location_name"] == "Rotes Testgebäude"
    assert best_match["similarity"] > 0.9

    estimate = data["location_estimate"]
    assert estimate["confidence_label"] in {"hoch", "mittel", "niedrig"}
    assert len(estimate["reasoning"]) > 0
    assert "processing_time_ms" in data


def test_locate_respects_top_k_parameter(client):
    image_bytes = make_test_image_bytes(color=(0, 255, 0))

    response = client.post(
        "/api/v1/locate",
        files={"file": ("test.jpg", image_bytes, "image/jpeg")},
        params={"top_k": 2},
    )

    assert response.status_code == 200
    assert len(response.json()["matches"]) <= 2


def test_locate_rejects_invalid_file_type(client):
    response = client.post(
        "/api/v1/locate",
        files={"file": ("not_an_image.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 400
    assert "detail" in response.json()


def test_locate_rejects_empty_file(client):
    response = client.post(
        "/api/v1/locate",
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )
    assert response.status_code == 400


def test_locate_rejects_corrupted_image_data(client):
    # Gültiger Content-Type, aber kein tatsächlich dekodierbares Bild
    response = client.post(
        "/api/v1/locate",
        files={"file": ("fake.jpg", b"das-ist-kein-echtes-bild", "image/jpeg")},
    )
    assert response.status_code == 400


def test_locate_rejects_invalid_top_k_out_of_range(client):
    image_bytes = make_test_image_bytes(color=(255, 0, 0))
    response = client.post(
        "/api/v1/locate",
        files={"file": ("test.jpg", image_bytes, "image/jpeg")},
        params={"top_k": 999},
    )
    # top_k ist per Query(..., le=20) begrenzt -> FastAPI-Validierungsfehler
    assert response.status_code == 422
