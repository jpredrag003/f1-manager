# tests/api_test.py

import pytest

from app import app, state, state_lock
from modules.engine import EngineMode

@pytest.fixture
def client():

    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


@pytest.fixture(autouse=True)
def reset_state():

    with state_lock:
        state["initialized"] = False
        state["country"] = ""
        state["track"] = ""
        state["bolide"] = None
        state["engine_mode"] = EngineMode.RACE.value
        state["drivers"] = [
            "Driver 1",
            "Driver 2",
            "Test Driver",
        ]
        state["last_race"] = None


def test_health_endpoint(client):

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["status"] == "online"


def test_get_drivers(client):

    response = client.get("/api/drivers")

    assert response.status_code == 200
    assert response.json["total"] == 3


def test_update_drivers(client):

    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                "Max Verstappen",
                "Lewis Hamilton",
                "Charles Leclerc",
            ]
        },
    )

    assert response.status_code == 200
    assert response.json["success"] is True
    assert response.json["total"] == 3


def test_update_drivers_normalizes_names(client):

    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                " Max Verstappen ",
                " Lewis Hamilton ",
                " Charles Leclerc ",
            ]
        },
    )

    assert response.status_code == 200

    assert response.json["drivers"] == [
        "Max Verstappen",
        "Lewis Hamilton",
        "Charles Leclerc",
    ]


@pytest.mark.parametrize(
    "drivers",
    [
        [],
        ["Max", "Lewis"],
        ["Max", "Lewis", "Charles", "Lando", "Oscar", "George"],
        ["Max", "max", "Charles"],
        ["Max", "", "Charles"],
        ["Max", 123, "Charles"],
    ],
)
def test_update_drivers_rejects_invalid_data(
    client,
    drivers,
):

    response = client.post(
        "/api/drivers",
        json={"drivers": drivers},
    )

    assert response.status_code == 400
    assert response.json["success"] is False


def test_update_drivers_rejects_long_names(client):

    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                "A" * 61,
                "Lewis",
                "Charles",
            ]
        },
    )

    assert response.status_code == 400


def test_update_drivers_rejects_invalid_json(client):

    response = client.post(
        "/api/drivers",
        data="invalid json",
        content_type="application/json",
    )

    assert response.status_code == 400


def test_failed_update_does_not_change_state(client):

    original = list(state["drivers"])

    client.post(
        "/api/drivers",
        json={
            "drivers": [
                "Max",
                "max",
                "Charles",
            ]
        },
    )

    assert state["drivers"] == original

# --------------------------------------------------
# API ERROR HANDLING
# --------------------------------------------------

def test_health_endpoint_supports_get_only(client):
    response = client.post("/api/health")

    assert response.status_code == 405


def test_drivers_endpoint_supports_get(client):
    response = client.get("/api/drivers")

    assert response.status_code == 200
    assert isinstance(response.json["drivers"], list)


def test_drivers_post_without_json(client):
    response = client.post(
        "/api/drivers",
        data="",
        content_type="application/json",
    )

    assert response.status_code == 400


def test_drivers_post_with_invalid_json(client):
    response = client.post(
        "/api/drivers",
        data="{invalid json}",
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.json["success"] is False


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        [],
        "invalid",
        123,
        {"drivers": None},
        {"drivers": "Max Verstappen"},
        {"drivers": [None, "Lewis Hamilton", "Charles Leclerc"]},
    ],
)
def test_drivers_rejects_invalid_payload(client, payload):
    response = client.post(
        "/api/drivers",
        json=payload,
    )

    assert response.status_code == 400
    assert response.json["success"] is False


def test_drivers_rejects_duplicate_names_case_insensitive(client):
    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                "Max Verstappen",
                "max verstappen",
                "Charles Leclerc",
            ]
        },
    )

    assert response.status_code == 400


def test_failed_update_preserves_all_driver_data(client):
    original = list(state["drivers"])

    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                "Max",
                "max",
                "Charles",
            ]
        },
    )

    assert response.status_code == 400
    assert state["drivers"] == original


def test_unknown_api_route_returns_404(client):
    response = client.get("/api/nonexistent")

    assert response.status_code == 404
