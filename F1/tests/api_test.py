# tests/api_test.py

from types import SimpleNamespace
from decimal import Decimal
from typing import Any
from unittest.mock import Mock

import pytest

from app import app
from modules.engine import EngineMode


# ==================================================
# HELPERS
# ==================================================

def get_json(response: Any) -> dict[str, Any]:
    data = response.get_json()

    assert isinstance(data, dict), (
        "Expected JSON response to be a dictionary."
    )

    return data


def get_state(client):
    with client.session_transaction() as session:
        return session.get("app_state", {})


# ==================================================
# FIXTURES
# ==================================================

@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_state(client):
    with client.session_transaction() as session:
        session["app_state"] = {
            "initialized": False,
            "country": "",
            "track": "",
            "bolide": None,
            "engine_mode": EngineMode.RACE.value,
            "drivers": [
                "Driver 1",
                "Driver 2",
                "Test Driver",
            ],
            "last_race": None,
        }


@pytest.fixture
def initialized_state(client):
    with client.session_transaction() as session:
        session["app_state"] = {
            "initialized": True,
            "country": "Italy",
            "track": "Monza",
            "bolide": None,
            "engine_mode": EngineMode.RACE.value,
            "drivers": [
                "Driver 1",
                "Driver 2",
                "Test Driver",
            ],
            "last_race": None,
        }


@pytest.fixture
def valid_drivers():
    return [
        "Max Verstappen",
        "Lewis Hamilton",
        "Charles Leclerc",
    ]


# ==================================================
# 1. HEALTH API
# ==================================================

def test_health_endpoint(client):
    response = client.get("/api/health")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["status"] == "online"
    assert data["version"] == "2.2.0"


def test_health_endpoint_supports_get_only(client):
    response = client.post("/api/health")
    data = get_json(response)

    assert response.status_code == 405
    assert data["success"] is False


def test_health_security_headers(client):
    response = client.get("/api/health")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"

    assert "default-src 'self'" in response.headers[
        "Content-Security-Policy"
    ]


# ==================================================
# 2. STATUS API
# ==================================================

def test_status_endpoint(client):
    response = client.get("/api/status")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["initialized"] is False
    assert data["country"] == ""
    assert data["track"] == ""
    assert data["bolide"] is None
    assert data["last_race"] is None


def test_status_returns_initialized_state(
    client,
    initialized_state,
):
    response = client.get("/api/status")
    data = get_json(response)

    assert response.status_code == 200
    assert data["initialized"] is True
    assert data["country"] == "Italy"
    assert data["track"] == "Monza"


def test_status_returns_bolide_configuration(client):
    client.post(
        "/api/bolide",
        json={
            "engine": "Ferrari",
            "chassis": "Balanced",
            "tires": "medium",
        },
    )

    response = client.get("/api/status")
    data = get_json(response)

    assert response.status_code == 200

    assert data["bolide"] == {
        "engine": "Ferrari",
        "chassis": "Balanced",
        "tires": "medium",
    }


# ==================================================
# 3. SIMULATOR SETUP API
# ==================================================

def test_setup_endpoint(client, monkeypatch):
    clear_cache = Mock()

    monkeypatch.setattr(
        "app.clear_weather_cache",
        clear_cache,
    )

    response = client.post(
        "/api/setup",
        json={
            "country": "Italy",
            "track": "Monza",
        },
    )

    data = get_json(response)
    current_state = get_state(client)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["country"] == "Italy"
    assert data["track"] == "Monza"

    assert current_state["initialized"] is True
    assert current_state["country"] == "Italy"
    assert current_state["track"] == "Monza"

    clear_cache.assert_called_once()


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"country": "Italy"},
        {"track": "Monza"},
        {"country": "", "track": "Monza"},
        {"country": "Italy", "track": ""},
        {"country": 123, "track": "Monza"},
        {"country": "Italy", "track": 123},
        {"country": "A" * 101, "track": "Monza"},
    ],
)
def test_setup_rejects_invalid_data(client, payload):
    response = client.post(
        "/api/setup",
        json=payload,
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False
    assert get_state(client)["initialized"] is False


def test_setup_normalizes_whitespace(client, monkeypatch):
    monkeypatch.setattr(
        "app.clear_weather_cache",
        Mock(),
    )

    response = client.post(
        "/api/setup",
        json={
            "country": " Italy ",
            "track": " Monza ",
        },
    )

    current_state = get_state(client)

    assert response.status_code == 200
    assert current_state["country"] == "Italy"
    assert current_state["track"] == "Monza"


def test_setup_invalid_json(client):
    response = client.post(
        "/api/setup",
        data="invalid json",
        content_type="application/json",
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False

# ==================================================
# 4. DRIVER API
# ==================================================

def test_get_drivers(client):
    response = client.get("/api/drivers")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["total"] == 3
    assert isinstance(data["drivers"], list)


def test_update_drivers(client, valid_drivers):
    response = client.post(
        "/api/drivers",
        json={"drivers": valid_drivers},
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["total"] == 3
    assert get_state(client)["drivers"] == valid_drivers


def test_update_drivers_normalizes_names(client):
    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                " Max Verstappen ",
                " Lewis Hamilton ",
                " Charles Leclerc ",
            ],
        },
    )

    data = get_json(response)

    assert response.status_code == 200

    assert data["drivers"] == [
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
        [None, "Lewis", "Charles"],
    ],
)
def test_update_drivers_rejects_invalid_data(client, drivers):
    response = client.post(
        "/api/drivers",
        json={"drivers": drivers},
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False


def test_update_drivers_rejects_long_names(client):
    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                "A" * 61,
                "Lewis",
                "Charles",
            ],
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


def test_failed_driver_update_preserves_state(client):
    original = list(get_state(client)["drivers"])

    response = client.post(
        "/api/drivers",
        json={
            "drivers": [
                "Max",
                "max",
                "Charles",
            ],
        },
    )

    assert response.status_code == 400
    assert get_state(client)["drivers"] == original


# ==================================================
# 5. TEAM MANAGEMENT API
# ==================================================

def test_team_management_success(client, valid_drivers):
    response = client.post(
        "/api/team/manage",
        json={"drivers": valid_drivers},
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["drivers"] == valid_drivers
    assert data["total"] == 3

    assert get_state(client)["drivers"] == valid_drivers


def test_team_management_rejects_missing_drivers(client):
    response = client.post(
        "/api/team/manage",
        json={},
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False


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
def test_team_management_rejects_invalid_result(
    client,
    drivers,
):
    original = list(get_state(client)["drivers"])

    response = client.post(
        "/api/team/manage",
        json={"drivers": drivers},
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False
    assert get_state(client)["drivers"] == original


# ==================================================
# 6. BOLIDE API
# ==================================================

def test_get_bolide_not_configured(client):
    response = client.get("/api/bolide")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["configured"] is False


def test_update_bolide(client):
    response = client.post(
        "/api/bolide",
        json={
            "engine": "Ferrari",
            "chassis": "Balanced",
            "tires": "medium",
        },
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["engine"] == "Ferrari"
    assert get_state(client)["bolide"] is not None


def test_get_bolide_after_configuration(client):
    client.post(
        "/api/bolide",
        json={
            "engine": "Mercedes",
            "chassis": "High Downforce",
            "tires": "soft",
        },
    )

    response = client.get("/api/bolide")
    data = get_json(response)

    assert response.status_code == 200
    assert data["configured"] is True
    assert data["engine"] == "Mercedes"
    assert data["chassis"] == "High Downforce"
    assert data["tires"] == "soft"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"engine": "Invalid", "chassis": "Balanced", "tires": "soft"},
        {"engine": "Ferrari", "chassis": "Invalid", "tires": "soft"},
        {"engine": "Ferrari", "chassis": "Balanced", "tires": "invalid"},
        {"engine": "", "chassis": "Balanced", "tires": "soft"},
        {"engine": 123, "chassis": "Balanced", "tires": "soft"},
    ],
)
def test_bolide_rejects_invalid_data(client, payload):
    response = client.post(
        "/api/bolide",
        json=payload,
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False
    assert get_state(client)["bolide"] is None


def test_bolide_rejects_invalid_json(client):
    response = client.post(
        "/api/bolide",
        data="invalid",
        content_type="application/json",
    )

    assert response.status_code == 400


# ==================================================
# 7. ENGINE API
# ==================================================

def test_get_engine(client):
    response = client.get("/api/engine")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["mode"] == EngineMode.RACE.value
    assert isinstance(data["description"], str)
    assert len(data["available_modes"]) == 3


@pytest.mark.parametrize(
    "mode",
    [
        EngineMode.RACE.value,
        EngineMode.QUALY.value,
        EngineMode.ECO.value,
    ],
)
def test_update_engine(client, mode):
    response = client.post(
        "/api/engine",
        json={"mode": mode},
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["mode"] == mode
    assert get_state(client)["engine_mode"] == mode


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        {"mode": None},
        {"mode": 123},
        {"mode": ""},
        {"mode": "invalid"},
    ],
)
def test_engine_rejects_invalid_data(client, payload):
    original = get_state(client)["engine_mode"]

    response = client.post(
        "/api/engine",
        json=payload,
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False
    assert get_state(client)["engine_mode"] == original

# ==================================================
# 8. FUEL API
# ==================================================

def test_get_fuel_information(client):
    response = client.get("/api/fuel")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["available"] is True
    assert data["units"] == "kg"
    assert data["reserve_unit"] == "%"


def test_calculate_fuel(client, monkeypatch):
    expected = SimpleNamespace(
        total_fuel=Decimal("100"),
        remaining_fuel=Decimal("20"),
        sufficient=True,
        shortage=Decimal("0"),
    )

    calculate_mock = Mock(return_value=expected)

    monkeypatch.setattr(
        "app.calculate_fuel",
        calculate_mock,
    )

    response = client.post(
        "/api/fuel",
        json={
            "laps": 20,
            "fuel_per_lap": 5,
            "capacity": 120,
            "reserve": 10,
        },
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["total_fuel"] == "100"
    assert data["remaining_fuel"] == "20"
    assert data["sufficient"] is True
    assert data["status"] == "SUFFICIENT"

    calculate_mock.assert_called_once()


def test_fuel_insufficient(client, monkeypatch):
    expected = SimpleNamespace(
        total_fuel=Decimal("150"),
        remaining_fuel=Decimal("-50"),
        sufficient=False,
        shortage=Decimal("50"),
    )

    monkeypatch.setattr(
        "app.calculate_fuel",
        Mock(return_value=expected),
    )

    response = client.post(
        "/api/fuel",
        json={
            "laps": 30,
            "fuel_per_lap": 5,
            "capacity": 100,
        },
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["sufficient"] is False
    assert data["status"] == "INSUFFICIENT"
    assert data["shortage"] == "50"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"laps": 0, "fuel_per_lap": 5, "capacity": 100},
        {"laps": 1001, "fuel_per_lap": 5, "capacity": 100},
        {"laps": 10, "fuel_per_lap": 0, "capacity": 100},
        {"laps": 10, "fuel_per_lap": 5, "capacity": 0},
        {"laps": 10, "fuel_per_lap": 5, "capacity": 100, "reserve": 101},
        {"laps": 10, "fuel_per_lap": 5, "capacity": 100, "reserve": -1},
        {"laps": True, "fuel_per_lap": 5, "capacity": 100},
        {"laps": 10, "fuel_per_lap": "invalid", "capacity": 100},
    ],
)
def test_fuel_rejects_invalid_data(client, payload):
    response = client.post(
        "/api/fuel",
        json=payload,
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False


def test_fuel_rejects_invalid_json(client):
    response = client.post(
        "/api/fuel",
        data="invalid json",
        content_type="application/json",
    )

    assert response.status_code == 400


# ==================================================
# 9. TIRE API
# ==================================================

def test_get_tire_information(client):
    response = client.get("/api/tires")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["default_laps"] == 15
    assert data["default_wear"] == 6.5
    assert len(data["compounds"]) == 5


def test_calculate_tire_wear(client, monkeypatch):
    simulated_steps = [
        SimpleNamespace(
            lap=1,
            wear_percent=6.5,
            compound="medium",
        ),
        SimpleNamespace(
            lap=2,
            wear_percent=13.0,
            compound="medium",
        ),
        SimpleNamespace(
            lap=3,
            wear_percent=19.5,
            compound="medium",
        ),
    ]

    simulate_mock = Mock(return_value=simulated_steps)

    monkeypatch.setattr(
        "app.simulate_tire_wear",
        simulate_mock,
    )

    response = client.post(
        "/api/tires",
        json={
            "laps": 3,
            "base_wear_per_lap": 6.5,
            "compound": "medium",
            "track_factor": 1.0,
            "max_wear": 100,
        },
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["total_laps"] == 3
    assert data["final_wear"] == 19.5
    assert data["remaining_life"] == 80.5

    simulate_mock.assert_called_once()


def test_tire_wear_uses_client_track_factor(
    client,
    monkeypatch,
):
    simulate_mock = Mock(return_value=[])

    monkeypatch.setattr(
        "app.simulate_tire_wear",
        simulate_mock,
    )

    with client.session_transaction() as session:
        session["app_state"]["engine_mode"] = EngineMode.ECO.value

    response = client.post(
        "/api/tires",
        json={
            "laps": 5,
            "track_factor": 2,
        },
    )

    assert response.status_code == 200

    kwargs = simulate_mock.call_args.kwargs

    assert kwargs["track_factor"] == pytest.approx(2.0)


@pytest.mark.parametrize(
    "payload",
    [
        {"laps": 0},
        {"laps": 1001},
        {"laps": True},
        {"base_wear_per_lap": -1},
        {"track_factor": 0},
        {"max_wear": 0},
        {"compound": "invalid"},
        {"compound": 123},
        {"base_wear_per_lap": "invalid"},
    ],
)
def test_tires_reject_invalid_data(client, payload):
    response = client.post(
        "/api/tires",
        json=payload,
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False


def test_tires_reject_invalid_json(client):
    response = client.post(
        "/api/tires",
        data="invalid json",
        content_type="application/json",
    )

    assert response.status_code == 400


# ==================================================
# 10. WEATHER API
# ==================================================

def test_weather_requires_initialization(client):
    response = client.get("/api/weather")
    data = get_json(response)

    assert response.status_code == 409
    assert data["success"] is False


def test_weather_success(
    client,
    initialized_state,
    monkeypatch,
):
    expected_weather = {
        "success": True,
        "available": True,
        "temperature": 25,
        "humidity": 60,
    }

    weather_mock = Mock(return_value=expected_weather)

    monkeypatch.setattr(
        "app.fetch_circuit_weather",
        weather_mock,
    )

    response = client.get("/api/weather")
    data = get_json(response)

    assert response.status_code == 200
    assert data == expected_weather

    weather_mock.assert_called_once_with(
        track="Monza",
        country="Italy",
    )


@pytest.mark.parametrize(
    "exception",
    [
        RuntimeError("Weather service unavailable"),
        ValueError("Invalid circuit"),
    ],
)
def test_weather_handles_external_service_errors(
    client,
    initialized_state,
    monkeypatch,
    exception,
):
    weather_mock = Mock(side_effect=exception)

    monkeypatch.setattr(
        "app.fetch_circuit_weather",
        weather_mock,
    )

    response = client.get("/api/weather")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["available"] is False
    assert data["circuit"] == "Monza"
    assert data["country"] == "Italy"

# ==================================================
# 11. RACE API
# ==================================================

def test_race_requires_initialization(client):
    response = client.get("/api/race")
    data = get_json(response)

    assert response.status_code == 409
    assert data["success"] is False


def test_get_race_information(
    client,
    initialized_state,
):
    response = client.get("/api/race")
    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True
    assert data["track"] == "Monza"
    assert data["country"] == "Italy"
    assert data["ready"] is True
    assert len(data["drivers"]) == 3
    assert data["last_race"] is None


def test_race_simulation_success(
    client,
    initialized_state,
    monkeypatch,
):
    fake_results = [
        SimpleNamespace(
            position=2,
            driver="Lewis Hamilton",
            time=Decimal("82.500"),
        ),
        SimpleNamespace(
            position=1,
            driver="Max Verstappen",
            time=Decimal("81.200"),
        ),
        SimpleNamespace(
            position=3,
            driver="Charles Leclerc",
            time=Decimal("83.100"),
        ),
    ]

    fake_service = Mock()
    fake_service.run.return_value = fake_results

    factory_mock = Mock(return_value=fake_service)

    monkeypatch.setattr(
        "app.create_race_service",
        factory_mock,
    )

    response = client.post(
        "/api/race",
        json={
            "times": [81.2, 82.5, 83.1],
        },
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True

    results = data["results"]

    assert len(results) == 3
    assert results[0]["driver"] == "Driver 1"

    # The configured fixture drivers are used.
    assert results[0]["time"] == "81.200"

    race = data["race"]

    assert race["track"] == "Monza"
    assert race["country"] == "Italy"

    current_state = get_state(client)

    assert current_state["last_race"] is not None
    assert current_state["last_race"]["track"] == "Monza"

    factory_mock.assert_called_once()
    fake_service.run.assert_called_once_with("Monza")


@pytest.mark.parametrize(
    "key",
    ["lap_times", "results"],
)
def test_race_simulation_accepts_alternative_time_keys(
    client,
    initialized_state,
    monkeypatch,
    key,
):
    fake_service = Mock()
    fake_service.run.return_value = []

    monkeypatch.setattr(
        "app.create_race_service",
        Mock(return_value=fake_service),
    )

    response = client.post(
        "/api/race",
        json={
            key: [81.2, 82.5, 83.1],
        },
    )

    data = get_json(response)

    assert response.status_code == 200
    assert data["success"] is True


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"times": []},
        {"times": [81.2, 82.5]},
        {"times": [81.2, 82.5, 83.1, 84.0]},
        {"times": ["invalid", 82.5, 83.1]},
        {"times": [0, 82.5, 83.1]},
        {"times": [10001, 82.5, 83.1]},
        {"times": [None, 82.5, 83.1]},
        {"times": [True, 82.5, 83.1]},
        {"times": [{"time": "invalid"}, 82.5, 83.1]},
    ],
)
def test_race_rejects_invalid_times(
    client,
    initialized_state,
    payload,
):
    response = client.post(
        "/api/race",
        json=payload,
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False
    assert get_state(client)["last_race"] is None


def test_race_requires_initialization_for_post(client):
    response = client.post(
        "/api/race",
        json={
            "times": [81.2, 82.5, 83.1],
        },
    )

    data = get_json(response)

    assert response.status_code == 409
    assert data["success"] is False


def test_race_handles_service_exception(
    client,
    initialized_state,
    monkeypatch,
):
    fake_service = Mock()

    fake_service.run.side_effect = RuntimeError(
        "Race simulation failed"
    )

    monkeypatch.setattr(
        "app.create_race_service",
        Mock(return_value=fake_service),
    )

    response = client.post(
        "/api/race",
        json={
            "times": [81.2, 82.5, 83.1],
        },
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False
    assert get_state(client)["last_race"] is None


def test_race_does_not_call_external_api(
    client,
    initialized_state,
    monkeypatch,
):
    factory_mock = Mock(
        side_effect=RuntimeError("Mocked race failure")
    )

    monkeypatch.setattr(
        "app.create_race_service",
        factory_mock,
    )

    response = client.post(
        "/api/race",
        json={
            "times": [81.2, 82.5, 83.1],
        },
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False

    factory_mock.assert_called_once()


# ==================================================
# 12. GLOBAL API ERROR HANDLING
# ==================================================

def test_unknown_api_route_returns_404(client):
    response = client.get("/api/nonexistent")
    data = get_json(response)

    assert response.status_code == 404
    assert data["success"] is False
    assert data["status_code"] == 404


def test_method_not_allowed_returns_json(client):
    response = client.delete("/api/health")
    data = get_json(response)

    assert response.status_code == 405
    assert data["success"] is False
    assert data["status_code"] == 405


def test_invalid_json_returns_consistent_error(client):
    response = client.post(
        "/api/setup",
        data="{invalid json}",
        content_type="application/json",
    )

    data = get_json(response)

    assert response.status_code == 400
    assert data["success"] is False
    assert data["status_code"] == 400


def test_payload_too_large_returns_413(client):
    response = client.post(
        "/api/setup",
        data="x" * (1024 * 1024 + 1),
        content_type="application/json",
    )

    data = get_json(response)

    assert response.status_code == 413
    assert data["success"] is False
    assert data["status_code"] == 413
