
# app.py

from __future__ import annotations

import logging
import math
import json
import time
import urllib.parse
import urllib.request
import urllib.error

from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
)

from modules.bolide import BolideConfig
from modules.fuel import calculate_fuel
from modules.tires import simulate_tire_wear
from modules.engine import (
    EngineMode,
    get_engine_description,
    normalize_engine_mode,
)
from modules.race import (
    RaceConfig,
    RaceRepository,
    JolpicaRaceRepository,
    RaceInput,
    RaceService,
    FallbackRecordsProvider,
)
from modules.team import manage_team


# ==================================================
# APPLICATION CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
)

app.config["JSON_SORT_KEYS"] = False

logging.basicConfig(
    level=logging.INFO,
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)

logger = logging.getLogger("f1_simulator")

# ==================================================
# WEATHER CONFIGURATION
# ==================================================

WEATHER_TIMEOUT = 12
WEATHER_CACHE_TTL = 600

WEATHER_CACHE: dict[str, Any] = {
    "key": None,
    "timestamp": 0.0,
    "data": None,
}

# Coordinates of known Formula One circuits.
# Latitude, longitude

F1_CIRCUITS: dict[str, tuple[float, float]] = {
    "sepang": (2.7608, 101.7373),
    "monza": (45.6156, 9.2811),
    "silverstone": (52.0786, -1.0169),
    "suzuka": (34.8431, 136.5410),
    "spa": (50.4372, 5.9714),
    "spa-francorchamps": (50.4372, 5.9714),
    "monaco": (43.7347, 7.4206),
    "monte carlo": (43.7347, 7.4206),
    "barcelona": (41.5700, 2.2611),
    "catalunya": (41.5700, 2.2611),
    "interlagos": (-23.7036, -46.6997),
    "sao paulo": (-23.7036, -46.6997),
    "bahrain": (26.0325, 50.5106),
    "sakhir": (26.0325, 50.5106),
    "jeddah": (21.6319, 39.1044),
    "melbourne": (-37.8497, 144.9680),
    "albert park": (-37.8497, 144.9680),
    "miami": (25.9581, -80.2389),
    "montreal": (45.5017, -73.5228),
    "villeneuve": (45.5017, -73.5228),
    "austin": (30.1328, -97.6411),
    "cota": (30.1328, -97.6411),
    "mexico city": (19.4042, -99.0907),
    "mexico": (19.4042, -99.0907),
    "zandvoort": (52.3888, 4.5409),
    "hungaroring": (47.5789, 19.2486),
    "budapest": (47.5789, 19.2486),
    "baku": (40.3725, 49.8533),
    "singapore": (1.2914, 103.8640),
    "marina bay": (1.2914, 103.8640),
    "qatar": (25.4900, 51.4542),
    "lusail": (25.4900, 51.4542),
    "abu dhabi": (24.4672, 54.6031),
    "yas marina": (24.4672, 54.6031),
    "imola": (44.3439, 11.7167),
    "red bull ring": (47.2197, 14.7647),
    "spielberg": (47.2197, 14.7647),
    "shanghai": (31.3389, 121.2197),
    "las vegas": (36.1147, -115.1730),
}


# ==================================================
# APPLICATION STATE
# ==================================================

state: dict[str, Any] = {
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
}


# ==================================================
# HELPERS
# ==================================================

def api_error(
    message: str,
    status: int = 400,
):
    return jsonify({
        "success": False,
        "message": message,
    }), status


def get_json_data() -> dict[str, Any] | None:
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    return data


def parse_decimal(
    value: Any,
    name: str,
) -> Decimal:

    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} is required.")

    try:
        result = Decimal(str(value))

    except (InvalidOperation, ValueError):
        raise ValueError(
            f"{name} must be numeric."
        ) from None

    if not result.is_finite():
        raise ValueError(
            f"{name} must be finite."
        )

    return result


def parse_integer(
    value: Any,
    name: str,
) -> int:

    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} is required.")

    try:
        result = int(str(value).strip())

    except (TypeError, ValueError):
        raise ValueError(
            f"{name} must be an integer."
        ) from None

    if str(value).strip() != str(result):
        raise ValueError(
            f"{name} must be a whole number."
        )

    return result


def require_initialized() -> bool:
    return state["initialized"] is True


def require_json_string(
    data: dict[str, Any],
    key: str,
) -> str:

    value = data.get(key)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key.capitalize()} is required.")

    return value.strip()


# ==================================================
# MAIN PAGE
# ==================================================

@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


# ==================================================
# HEALTH CHECK
# ==================================================

@app.route("/api/health", methods=["GET"])
def health():

    return jsonify({
        "success": True,
        "application": "F1 Team Operations",
        "status": "online",
    })



# ==================================================
# STATUS API
# ==================================================

@app.route("/api/status", methods=["GET"])
def get_status():

    return jsonify({
        "success": True,
        "initialized": state["initialized"],
        "country": state["country"],
        "track": state["track"],
        "engine_mode": state["engine_mode"],
        "drivers": state["drivers"],
        "bolide": (
            {
                "engine": state["bolide"].engine,
                "chassis": state["bolide"].chassis,
                "tires": state["bolide"].tires,
            }
            if isinstance(state["bolide"], BolideConfig)
            else None
        ),
    })


# ==================================================
# SIMULATOR INITIALIZATION
# ==================================================

@app.route("/api/setup", methods=["POST"])
def initialize_simulator():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    try:
        country = require_json_string(data, "country")
        track = require_json_string(data, "track")

        state["country"] = country
        state["track"] = track
        state["initialized"] = True

        logger.info(
            "Simulator initialized: %s, %s",
            country,
            track,
        )

        return jsonify({
            "success": True,
            "message": (
                f"Race weekend initialized at {track}, {country}."
            ),
            "country": country,
            "track": track,
        })

    except ValueError as error:
        return api_error(str(error))



# ==================================================
# VEHICLE CONFIGURATION API
# ==================================================

@app.route("/api/bolide", methods=["GET"])
def get_bolide():

    bolide = state.get("bolide")

    if bolide is None:
        return jsonify({
            "success": True,
            "configured": False,
            "message": "Vehicle configuration not initialized."
        })

    return jsonify({
        "success": True,
        "configured": True,
        "engine": bolide.engine,
        "chassis": bolide.chassis,
        "tires": bolide.tires,
    })


@app.route("/api/bolide", methods=["POST"])
def update_bolide():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    try:
        engine = require_json_string(data, "engine")
        chassis = require_json_string(data, "chassis")
        tires = require_json_string(data, "tires")

        allowed_engines = [
            "V6 Hybrid",
            "Mercedes",
            "Ferrari",
            "Renault",
            "Honda",
        ]

        allowed_chassis = [
            "Low Downforce",
            "Balanced",
            "High Downforce",
        ]

        allowed_tires = [
            "soft",
            "medium",
            "hard",
            "intermediate",
            "wet",
        ]

        if engine not in allowed_engines:
            return api_error("Invalid engine selection.")

        if chassis not in allowed_chassis:
            return api_error("Invalid chassis selection.")

        if tires not in allowed_tires:
            return api_error("Invalid tire selection.")

        state["bolide"] = BolideConfig(
            engine=engine,
            chassis=chassis,
            tires=tires,
        )

        logger.info("Bolide configuration updated.")

        return jsonify({
            "success": True,
            "message": "Vehicle configuration saved successfully.",
            "engine": engine,
            "chassis": chassis,
            "tires": tires,
        })

    except (ValueError, TypeError) as error:
        return api_error(str(error))


# ==================================================
# DRIVER MANAGEMENT
# ==================================================

@app.route("/api/drivers", methods=["GET"])
def get_drivers():

    return jsonify({
        "success": True,
        "drivers": state["drivers"],
        "total": len(state["drivers"]),
    })


@app.route("/api/drivers", methods=["POST"])
def update_drivers():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    drivers = data.get("drivers")

    if not isinstance(drivers, list):
        return api_error("Drivers must be a list.")

    if not 3 <= len(drivers) <= 5:
        return api_error(
            "The team must contain between 3 and 5 drivers."
        )

    normalized: list[str] = []

    for driver in drivers:

        if not isinstance(driver, str):
            return api_error("Driver names must be strings.")

        name = driver.strip()

        if not name:
            return api_error("Driver names cannot be empty.")

        normalized.append(name)

    unique_names = {
        name.casefold()
        for name in normalized
    }

    if len(unique_names) != len(normalized):
        return api_error("Driver names must be unique.")

    state["drivers"] = normalized

    logger.info(
        "Driver lineup updated: %s",
        normalized,
    )

    return jsonify({
        "success": True,
        "message": "Driver lineup updated successfully.",
        "drivers": state["drivers"],
        "total": len(state["drivers"]),
    })


# ==================================================
# TEAM MANAGEMENT
# ==================================================

@app.route("/api/team/manage", methods=["POST"])
def team_management():

    try:
        updated = manage_team(state["drivers"])

        if updated is None:
            return jsonify({
                "success": False,
                "message": "Team management cancelled.",
                "drivers": state["drivers"],
            })

        state["drivers"] = updated

        return jsonify({
            "success": True,
            "message": "Team successfully updated.",
            "drivers": state["drivers"],
        })

    except (ValueError, TypeError) as error:
        return api_error(str(error))


# ==================================================
# ENGINE MANAGEMENT
# ==================================================

@app.route("/api/engine", methods=["GET"])
def get_engine():

    mode_value = state["engine_mode"]
    description = get_engine_description(mode_value)

    return jsonify({
        "success": True,
        "mode": mode_value,
        "description": description,
        "available_modes": [
            mode.value for mode in EngineMode
        ],
    })


@app.route("/api/engine", methods=["POST"])
def update_engine():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    raw_mode = data.get("mode")

    if not isinstance(raw_mode, str):
        return api_error("Engine mode must be a string.")

    selected_mode = normalize_engine_mode(raw_mode)

    if selected_mode is None:
        return api_error(
            "Invalid engine mode. Choose Race, Qualy or Eco."
        )

    state["engine_mode"] = selected_mode.value

    description = get_engine_description(
        selected_mode.value
    )

    logger.info(
        "Engine mode changed to %s",
        selected_mode.value,
    )

    return jsonify({
        "success": True,
        "mode": selected_mode.value,
        "description": description,
        "message": "Engine mode updated successfully.",
    })


# ==================================================
# FUEL MANAGEMENT
# ==================================================

@app.route("/api/fuel", methods=["GET"])
def fuel_information():

    return jsonify({
        "success": True,
        "available": True,
        "units": "kg",
        "reserve_unit": "%",
    })


@app.route("/api/fuel", methods=["POST"])
def fuel_calculation():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    try:
        laps = parse_integer(
            data.get("laps"),
            "Laps",
        )

        fuel_per_lap = parse_decimal(
            data.get("fuel_per_lap"),
            "Fuel per lap",
        )

        capacity = parse_decimal(
            data.get("capacity"),
            "Tank capacity",
        )

        reserve = parse_decimal(
            data.get("reserve", 0),
            "Reserve",
        )

        result = calculate_fuel(
            laps=laps,
            fuel_per_lap=fuel_per_lap,
            capacity=capacity,
            reserve=reserve,
        )

        return jsonify({
            "success": True,
            "total_fuel": str(result.total_fuel),
            "remaining_fuel": str(result.remaining_fuel),
            "sufficient": result.sufficient,
            "shortage": str(result.shortage),
            "status": (
                "SUFFICIENT"
                if result.sufficient
                else "INSUFFICIENT"
            ),
        })

    except (ValueError, TypeError, OverflowError) as error:
        return api_error(str(error))


# ==================================================
# TIRE MANAGEMENT
# ==================================================

@app.route("/api/tires", methods=["GET"])
def tire_information():

    return jsonify({
        "success": True,
        "compounds": [
            "soft",
            "medium",
            "hard",
            "intermediate",
            "wet",
        ],
        "default_laps": 15,
        "default_wear": 6.5,
    })


@app.route("/api/tires", methods=["POST"])
def tire_calculation():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    try:
        laps = parse_integer(
            data.get("laps", 15),
            "Laps",
        )

        base_wear = float(
            parse_decimal(
                data.get("base_wear_per_lap", 6.5),
                "Base wear per lap",
            )
        )

        track_factor = float(
            parse_decimal(
                data.get("track_factor", 1.0),
                "Track factor",
            )
        )

        max_wear = float(
            parse_decimal(
                data.get("max_wear", 100),
                "Maximum wear",
            )
        )

        compound = data.get("compound", "medium")

        if not isinstance(compound, str):
            return api_error("Compound must be a string.")

        steps = simulate_tire_wear(
            laps=laps,
            base_wear_per_lap=base_wear,
            compound=compound,
            track_factor=track_factor,
            max_wear=max_wear,
        )

        history = [
            {
                "lap": step.lap,
                "wear_percent": step.wear_percent,
                "compound": step.compound,
            }
            for step in steps
        ]

        final_wear = (
            steps[-1].wear_percent if steps else 0.0
        )

        return jsonify({
            "success": True,
            "compound": compound.strip().casefold(),
            "history": history,
            "total_laps": len(history),
            "final_wear": final_wear,
            "remaining_life": max(0.0, 100.0 - final_wear),
        })

    except (ValueError, TypeError, OverflowError) as error:
        return api_error(str(error))



# ==================================================
# WEATHER HELPERS
# ==================================================

def normalize_track_name(track: str) -> str:
    """Normalize a circuit name for lookup."""

    return " ".join(track.casefold().strip().split())


def get_circuit_coordinates(
    track: str,
    country: str,
) -> tuple[float, float]:

    normalized_track = normalize_track_name(track)

    coordinates = F1_CIRCUITS.get(normalized_track)

    if coordinates is not None:
        return coordinates

    # Try Open-Meteo geocoding for unknown circuits.

    query = urllib.parse.urlencode({
        "name": f"{track} {country}",
        "count": 5,
        "language": "en",
        "format": "json",
    })

    url = (
        "https://geocoding-api.open-meteo.com/v1/search?"
        + query
    )

    data = weather_request(url)

    results = data.get("results", [])

    if not results:
        raise ValueError(
            f"Location not found for {track}, {country}."
        )

    country_normalized = country.casefold().strip()

    matching = next(
        (
            item for item in results
            if str(item.get("country", "")).casefold()
            == country_normalized
        ),
        results[0],
    )

    latitude = matching.get("latitude")
    longitude = matching.get("longitude")

    if not isinstance(latitude, (int, float)):
        raise ValueError("Invalid circuit latitude.")

    if not isinstance(longitude, (int, float)):
        raise ValueError("Invalid circuit longitude.")

    return float(latitude), float(longitude)


def weather_request(url: str) -> dict[str, Any]:
    """Perform a validated JSON request to Open-Meteo."""

    request_object = urllib.request.Request(
        url,
        headers={
            "User-Agent": "F1TeamOperations/1.0",
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(
            request_object,
            timeout=WEATHER_TIMEOUT,
        ) as response:

            raw_data = response.read(1_000_001)

            if len(raw_data) > 1_000_000:
                raise ValueError("Weather response too large.")

            data = json.loads(
                raw_data.decode("utf-8")
            )

    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
    ) as error:

        raise RuntimeError(
            "Weather service is temporarily unavailable."
        ) from error

    except (json.JSONDecodeError, UnicodeDecodeError) as error:

        raise RuntimeError(
            "Invalid weather service response."
        ) from error

    if not isinstance(data, dict):
        raise RuntimeError(
            "Invalid weather response structure."
        )

    if data.get("error"):
        raise RuntimeError(
            str(data.get("reason", "Weather API error."))
        )

    return data


def get_weather_description(code: int) -> str:
    """Convert WMO weather codes into readable descriptions."""

    descriptions = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snowfall",
        73: "Moderate snowfall",
        75: "Heavy snowfall",
        80: "Rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        95: "Thunderstorm",
        96: "Thunderstorm with hail",
        99: "Severe thunderstorm",
    }

    return descriptions.get(code, "Unknown conditions")


def fetch_circuit_weather(
    track: str,
    country: str,
) -> dict[str, Any]:
    """Retrieve current weather and precipitation forecast."""

    cache_key = (
        f"{normalize_track_name(track)}:"
        f"{country.casefold().strip()}"
    )

    now = time.monotonic()

    if (
        WEATHER_CACHE["key"] == cache_key
        and WEATHER_CACHE["data"] is not None
        and now - WEATHER_CACHE["timestamp"] < WEATHER_CACHE_TTL
    ):
        return WEATHER_CACHE["data"]

    latitude, longitude = get_circuit_coordinates(
        track,
        country,
    )

    query = urllib.parse.urlencode({
        "latitude": latitude,
        "longitude": longitude,
        "current": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "apparent_temperature,"
            "precipitation,"
            "weather_code,"
            "wind_speed_10m,"
            "wind_direction_10m"
        ),
        "hourly": "precipitation_probability",
        "forecast_days": 1,
        "timezone": "auto",
    })

    url = (
        "https://api.open-meteo.com/v1/forecast?"
        + query
    )

    data = weather_request(url)

    current = data.get("current")
    hourly = data.get("hourly")

    if not isinstance(current, dict):
        raise RuntimeError("Current weather data unavailable.")

    if not isinstance(hourly, dict):
        raise RuntimeError("Hourly weather data unavailable.")

    current_time = current.get("time")
    hourly_times = hourly.get("time", [])
    rain_values = hourly.get("precipitation_probability", [])

    rain_probability = None

    if (
        isinstance(current_time, str)
        and isinstance(hourly_times, list)
        and isinstance(rain_values, list)
    ):
        try:
            index = hourly_times.index(current_time)

            if index < len(rain_values):
                rain_probability = rain_values[index]

        except ValueError:
            pass

    temperature = current.get("temperature_2m")
    humidity = current.get("relative_humidity_2m")
    wind_speed = current.get("wind_speed_10m")
    wind_direction = current.get("wind_direction_10m")
    apparent_temperature = current.get("apparent_temperature")
    precipitation = current.get("precipitation")
    weather_code = current.get("weather_code")

    if not isinstance(weather_code, int):
        raise RuntimeError("Invalid weather condition code.")

    result = {
        "success": True,
        "available": True,
        "circuit": track,
        "country": country,
        "latitude": latitude,
        "longitude": longitude,
        "updated_at": current_time,
        "timezone": data.get("timezone"),
        "conditions": {
            "temperature": temperature,
            "apparent_temperature": apparent_temperature,
            "humidity": humidity,
            "wind_speed": wind_speed,
            "wind_direction": wind_direction,
            "rain_probability": rain_probability,
            "precipitation": precipitation,
            "weather_code": weather_code,
            "description": get_weather_description(weather_code),
        },
    }

    # Keep compatibility with the existing JavaScript.

    result.update(result["conditions"])

    WEATHER_CACHE.update({
        "key": cache_key,
        "timestamp": now,
        "data": result,
    })

    return result



# ==================================================
# WEATHER CENTER
# ==================================================


# ==================================================
# WEATHER CENTER
# ==================================================

@app.route("/api/weather", methods=["GET"])
def weather_information():

    if not require_initialized():
        return api_error(
            "Initialize the simulator before accessing weather.",
            409,
        )

    track = state["track"]
    country = state["country"]

    try:
        weather = fetch_circuit_weather(
            track=track,
            country=country,
        )

        logger.info(
            "Weather successfully retrieved for %s, %s.",
            track,
            country,
        )

        return jsonify(weather)

    except (RuntimeError, ValueError) as error:

        logger.warning(
            "Weather unavailable for %s: %s",
            track,
            error,
        )

        return jsonify({
            "success": False,
            "available": False,
            "message": str(error),
            "circuit": track,
            "country": country,
            "conditions": None,
            "temperature": None,
            "humidity": None,
            "wind_speed": None,
            "wind_direction": None,
            "rain_probability": None,
            "precipitation": None,
            "description": None,
        })




# ==================================================
# RACE CONFIGURATION
# ==================================================

def create_race_config(number_of_drivers: int) -> RaceConfig:

    return RaceConfig(
        records_file=BASE_DIR / "records.csv",
        results_file=BASE_DIR / "results.txt",
        number_of_drivers=number_of_drivers,
        min_time=0.001,
        max_time=10000.0,
        encoding="utf-8",
        api_timeout=20.0,
    )


# ==================================================
# RACE INFORMATION
# ==================================================

@app.route("/api/race", methods=["GET"])
def race_information():

    if not require_initialized():
        return api_error(
            "Initialize the simulator first.",
            409,
        )

    return jsonify({
        "success": True,
        "track": state["track"],
        "country": state["country"],
        "drivers": state["drivers"],
        "ready": len(state["drivers"]) >= 1,
    })


# ==================================================
# RACE SIMULATION
# ==================================================

@app.route("/api/race", methods=["POST"])
def run_race():

    if not require_initialized():
        return api_error(
            "Initialize the simulator before starting a race.",
            409,
        )

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    raw_times = data.get("lap_times")

    if not isinstance(raw_times, list):
        return api_error(
            "lap_times must be a list of lap times."
        )

    drivers = state["drivers"]

    if len(raw_times) != len(drivers):
        return api_error(
            "Provide exactly one lap time for every driver."
        )

    try:
        lap_times: list[str] = []

        for index, raw_time in enumerate(raw_times):

            value = parse_decimal(
                raw_time,
                f"Lap time for driver {index + 1}",
            )

            if not Decimal("0.001") <= value <= Decimal("10000"):
                raise ValueError(
                    f"Invalid lap time for driver {index + 1}."
                )

            lap_times.append(str(value))

        config = create_race_config(len(drivers))

        repository = RaceRepository(
            config=config,
            logger=logger,
        )

        time_iterator = iter(lap_times)

        race_input = RaceInput(
            config=config,
            input_func=lambda prompt: next(time_iterator),
            output_func=lambda message: None,
            preset_drivers=drivers,
        )

        output_messages: list[str] = []

        service = RaceService(
            repository=repository,
            race_input=race_input,
            records_provider=repository,
            logger=logger,
            api_repository=None,
            output_func=output_messages.append,
        )

        results = service.run(state["track"])

        formatted_results = repository.format_results(
            results
        )

        return jsonify({
            "success": True,
            "message": "Race simulation completed.",
            "track": state["track"],
            "country": state["country"],
            "results": [
                {
                    "position": result.position,
                    "driver": result.driver,
                    "time": result.time,
                }
                for result in results
            ],
            "formatted_results": formatted_results,
            "saved_to": str(config.results_file),
        })

    except (ValueError, TypeError, OSError, StopIteration) as error:
        logger.exception("Race simulation failed.")
        return api_error(str(error))


# ==================================================
# OFFICIAL FORMULA ONE RESULTS
# ==================================================

@app.route("/api/race/actual", methods=["POST"])
def official_race_results():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    try:
        season = parse_integer(
            data.get("season"),
            "Season",
        )

        round_number = parse_integer(
            data.get("round"),
            "Round",
        )

        api_repository = JolpicaRaceRepository(
            logger=logger,
            timeout=20.0,
        )

        results = api_repository.load_race_results(
            season,
            round_number,
        )

        if not results:
            return jsonify({
                "success": True,
                "message": "No official F1 results found.",
                "results": [],
            })

        formatted = api_repository.format_actual_results(
            results
        )

        return jsonify({
            "success": True,
            "season": season,
            "round": round_number,
            "results": results,
            "formatted_results": formatted,
        })

    except (ValueError, TypeError, RuntimeError) as error:
        logger.exception("Unable to retrieve official results.")
        return api_error(str(error))

    except Exception:
        logger.exception("Official results API failed.")
        return api_error(
            "Unable to retrieve official F1 results.",
            502,
        )


# ==================================================
# HISTORICAL TRACK RECORDS
# ==================================================

@app.route("/api/records", methods=["GET"])
def historical_records():

    if not require_initialized():
        return api_error(
            "Initialize the simulator first.",
            409,
        )

    repository = RaceRepository(
        config=create_race_config(len(state["drivers"])),
        logger=logger,
    )

    try:
        records = repository.load_records(
            state["track"]
        )

        return jsonify({
            "success": True,
            "track": state["track"],
            "total": len(records),
            "records": [
                {
                    "track": record.track,
                    "grand_prix": record.grand_prix,
                    "time": record.time,
                    "driver": record.driver,
                    "team": record.team,
                    "year": record.year,
                }
                for record in records
            ],
        })

    except (OSError, ValueError) as error:
        logger.exception("Unable to load historical records.")
        return api_error(str(error))



# ==================================================
# API ERROR HANDLERS
# ==================================================

@app.errorhandler(404)
def not_found(error):

    if request.path.startswith("/api/"):
        return api_error(
            "Endpoint not found.",
            404,
        )

    return (
        render_template("index.html"),
        404,
    )


@app.errorhandler(405)
def method_not_allowed(error):

    if request.path.startswith("/api/"):
        return api_error(
            "Method not allowed.",
            405,
        )

    return (
        "Method not allowed.",
        405,
    )


@app.errorhandler(500)
def internal_server_error(error):

    logger.exception(
        "Internal server error: %s",
        error,
    )

    if request.path.startswith("/api/"):
        return api_error(
            "Internal server error.",
            500,
        )

    return (
        "Internal server error.",
        500,
    )


# ==================================================
# APPLICATION INFORMATION
# ==================================================

@app.route("/api", methods=["GET"])
def api_information():

    return jsonify({
        "application": "F1 Team Operations",
        "version": "1.0.0",
        "status": "online",
        "endpoints": {
            "health": "/api/health",
            "status": "/api/status",
            "setup": "/api/setup",
            "drivers": "/api/drivers",
            "team": "/api/team/manage",
            "engine": "/api/engine",
            "fuel": "/api/fuel",
            "tires": "/api/tires",
            "weather": "/api/weather",
            "race": "/api/race",
            "official_results": "/api/race/actual",
            "records": "/api/records",
        },
    })


# ==================================================
# APPLICATION START
# ==================================================

if __name__ == "__main__":

    logger.info("=" * 50)
    logger.info("F1 TEAM OPERATIONS")
    logger.info("Starting application...")
    logger.info("=" * 50)

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
    )
