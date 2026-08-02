"""Tests für den /health-Endpunkt."""


def test_health_endpoint_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert data["vector_index_size"] == 3  # aus der populated_vector_index-Fixture
    assert "embedding_model" in data


def test_root_endpoint_returns_basic_info(client):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "name" in data
    assert data["docs"] == "/docs"
