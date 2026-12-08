# app.py

from __future__ import annotations

import logging
import os

from decimal import Decimal, InvalidOperation
from pathlib import Path
from threading import Lock
from typing import Any

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

from modules.bolide import BolideConfig
from modules.driver_validation import validate_driver_names

from modules.engine import (
    EngineMode,
    get_engine_description,
    normalize_engine_mode,
)

from modules.fuel import calculate_fuel

from modules.live_weather import (
    clear_weather_cache,
    fetch_circuit_weather,
)

from modules.race import (
    FallbackRecordsProvider,
    JolpicaRaceRepository,
    RaceConfig,
    RaceInput,
    RaceRepository,
    RaceService,
)

from modules.team import manage_team
from modules.tires import simulate_tire_wear


# ==================================================
# APPLICATION CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

APP_NAME = "Formula One Team Operations"
APP_VERSION = "2.1.0"

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static",
)

app.config.update(
    JSON_SORT_KEYS=False,
    MAX_CONTENT_LENGTH=1024 * 1024,
    JSONIFY_PRETTYPRINT_REGULAR=True,
)


# ==================================================
# CORS CONFIGURATION
# ==================================================

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5000,http://localhost:5000",
    ).split(",")
    if origin.strip()
]

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": allowed_origins,
            "methods": ["GET", "POST", "OPTIONS"],
            "allow_headers": ["Content-Type"],
        }
    },
)


# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format=(
        "%(asctime)s | %(levelname)s | "
        "%(name)s | %(message)s"
    ),
)

logger = logging.getLogger("f1_simulator")


# ==================================================
# THREAD SAFETY
# ==================================================

state_lock = Lock()
race_lock = Lock()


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
    "last_race": None,
}


# ==================================================
# RACE CONFIGURATION
# ==================================================

RACE_MIN_TIME = Decimal("0.001")
RACE_MAX_TIME = Decimal("10000")

MIN_DRIVERS = 3
MAX_DRIVERS = 5


def get_engine_track_factor() -> float:
    """Return tire degradation factor for active engine mode."""

    with state_lock:
        mode_value = state["engine_mode"]

    factors = {
        EngineMode.QUALY.value: 1.15,
        EngineMode.ECO.value: 0.90,
        EngineMode.RACE.value: 1.0,
    }

    return factors.get(mode_value, 1.0)


# ==================================================
# STATE HELPERS
# ==================================================

def get_state_snapshot() -> dict[str, Any]:

    with state_lock:
        return {
            "initialized": state["initialized"],
            "country": state["country"],
            "track": state["track"],
            "bolide": state["bolide"],
            "engine_mode": state["engine_mode"],
            "drivers": list(state["drivers"]),
            "last_race": state["last_race"],
        }


def require_initialized() -> bool:

    with state_lock:
        return state["initialized"] is True


# ==================================================
# API RESPONSE HELPERS
# ==================================================

def api_error(
    message: str,
    status: int = 400,
):

    return jsonify({
        "success": False,
        "message": message,
        "status_code": status,
    }), status


def api_success(
    message: str,
    **kwargs: Any,
):

    response = {
        "success": True,
        "message": message,
    }

    response.update(kwargs)

    return jsonify(response)


# ==================================================
# ERROR HANDLERS
# ==================================================

def register_error_handlers(app: Flask) -> None:

    @app.errorhandler(400)
    def handle_bad_request(error):

        return api_error("Bad request.", 400)

    @app.errorhandler(404)
    def handle_not_found(error):

        return api_error("Resource not found.", 404)

    @app.errorhandler(405)
    def handle_method_not_allowed(error):

        return api_error("Method not allowed.", 405)

    @app.errorhandler(413)
    def handle_payload_too_large(error):

        return api_error(
            "Request payload is too large.",
            413,
        )

    @app.errorhandler(500)
    def handle_internal_server_error(error):

        original_error = getattr(
            error,
            "original_exception",
            None,
        )

        if original_error:
            logger.error(
                "Unhandled internal server error.",
                exc_info=(
                    type(original_error),
                    original_error,
                    original_error.__traceback__,
                ),
            )
        else:
            logger.error(
                "Internal server error: %s",
                error,
            )

        return api_error(
            "Internal server error.",
            500,
        )


register_error_handlers(app)


# ==================================================
# REQUEST HELPERS
# ==================================================

def get_json_data() -> dict[str, Any] | None:

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    return data


def require_json_string(
    data: dict[str, Any],
    key: str,
) -> str:

    value = data.get(key)

    if not isinstance(value, str):
        raise ValueError(
            f"{key.capitalize()} must be a string."
        )

    value = value.strip()

    if not value:
        raise ValueError(
            f"{key.capitalize()} is required."
        )

    if len(value) > 100:
        raise ValueError(
            f"{key.capitalize()} is too long."
        )

    return value


# ==================================================
# NUMBER VALIDATION
# ==================================================

def parse_decimal(
    value: Any,
    name: str,
) -> Decimal:

    if value is None or isinstance(value, bool):
        raise ValueError(
            f"{name} is required."
        )

    try:
        result = Decimal(str(value))

    except (InvalidOperation, ValueError, TypeError):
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
        raise ValueError(
            f"{name} is required."
        )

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
        "application": APP_NAME,
        "version": APP_VERSION,
        "status": "online",
    })


# ==================================================
# STATUS API
# ==================================================

@app.route("/api/status", methods=["GET"])
def get_status():

    snapshot = get_state_snapshot()
    bolide = snapshot["bolide"]

    return jsonify({
        "success": True,
        "application": APP_NAME,
        "version": APP_VERSION,
        "initialized": snapshot["initialized"],
        "country": snapshot["country"],
        "track": snapshot["track"],
        "engine_mode": snapshot["engine_mode"],
        "drivers": snapshot["drivers"],
        "bolide": (
            {
                "engine": bolide.engine,
                "chassis": bolide.chassis,
                "tires": bolide.tires,
            }
            if isinstance(bolide, BolideConfig)
            else None
        ),
        "last_race": snapshot["last_race"],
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

        with state_lock:
            state["country"] = country
            state["track"] = track
            state["initialized"] = True

        clear_weather_cache()

        logger.info(
            "Simulator initialized: %s, %s",
            country,
            track,
        )

        return api_success(
            "Race weekend initialized successfully.",
            country=country,
            track=track,
        )

    except ValueError as error:
        return api_error(str(error))


# ==================================================
# DRIVER MANAGEMENT
# ==================================================

@app.route("/api/drivers", methods=["GET"])
def get_drivers():

    with state_lock:
        drivers = list(state["drivers"])

    return jsonify({
        "success": True,
        "drivers": drivers,
        "total": len(drivers),
    })


@app.route("/api/drivers", methods=["POST"])
def update_drivers():

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    drivers = data.get("drivers")

    if not isinstance(drivers, list):
        return api_error("Drivers must be a list.")

    if not MIN_DRIVERS <= len(drivers) <= MAX_DRIVERS:
        return api_error(
            "The team must contain between 3 and 5 drivers."
        )

    try:
        normalized = validate_driver_names(drivers)

        if len(normalized) != len(drivers):
            return api_error(
                "Invalid driver list."
            )

        if any(
            not isinstance(driver, str)
            or len(driver) > 60
            for driver in normalized
        ):
            return api_error(
                "Driver names cannot exceed 60 characters."
            )

        with state_lock:
            state["drivers"] = list(normalized)
            saved_drivers = list(state["drivers"])

        logger.info(
            "Driver lineup updated: %s",
            saved_drivers,
        )

        return api_success(
            "Driver lineup updated successfully.",
            drivers=saved_drivers,
            total=len(saved_drivers),
        )

    except (ValueError, TypeError) as error:
        return api_error(str(error))


# ==================================================
# TEAM MANAGEMENT
# ==================================================

@app.route("/api/team/manage", methods=["POST"])
def team_management():

    try:
        with state_lock:
            current_drivers = list(state["drivers"])

        updated = manage_team(current_drivers)

        if updated is None:
            return jsonify({
                "success": False,
                "message": "Team management cancelled.",
                "status_code": 200,
                "drivers": current_drivers,
            }), 200

        if not isinstance(updated, list):
            raise ValueError(
                "Invalid team management result."
            )

        if not MIN_DRIVERS <= len(updated) <= MAX_DRIVERS:
            raise ValueError(
                "Team must contain between 3 and 5 drivers."
            )

        normalized = validate_driver_names(updated)

        if len(normalized) != len(updated):
            raise ValueError(
                "Invalid driver list."
            )

        if any(
            not isinstance(driver, str)
            or len(driver) > 60
            for driver in normalized
        ):
            raise ValueError(
                "Driver names cannot exceed 60 characters."
            )

        with state_lock:
            state["drivers"] = list(normalized)
            saved_drivers = list(state["drivers"])

        logger.info(
            "Team successfully updated: %s",
            saved_drivers,
        )

        return api_success(
            "Team successfully updated.",
            drivers=saved_drivers,
            total=len(saved_drivers),
        )

    except (ValueError, TypeError) as error:
        return api_error(str(error))


# ==================================================
# VEHICLE CONFIGURATION
# ==================================================

@app.route("/api/bolide", methods=["GET"])
def get_bolide():

    with state_lock:
        bolide = state["bolide"]

    if bolide is None:
        return jsonify({
            "success": True,
            "configured": False,
            "message": "Vehicle configuration not initialized.",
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

        allowed_engines = {
            "V6 Hybrid",
            "Mercedes",
            "Ferrari",
            "Renault",
            "Honda",
        }

        allowed_chassis = {
            "Low Downforce",
            "Balanced",
            "High Downforce",
        }

        allowed_tires = {
            "soft",
            "medium",
            "hard",
            "intermediate",
            "wet",
        }

        if engine not in allowed_engines:
            raise ValueError("Invalid engine selection.")

        if chassis not in allowed_chassis:
            raise ValueError("Invalid chassis selection.")

        if tires not in allowed_tires:
            raise ValueError("Invalid tire selection.")

        new_bolide = BolideConfig(
            engine=engine,
            chassis=chassis,
            tires=tires,
        )

        with state_lock:
            state["bolide"] = new_bolide

        logger.info("Bolide configuration updated.")

        return api_success(
            "Vehicle configuration saved successfully.",
            engine=engine,
            chassis=chassis,
            tires=tires,
        )

    except (ValueError, TypeError) as error:
        return api_error(str(error))


# ==================================================
# ENGINE MANAGEMENT
# ==================================================

@app.route("/api/engine", methods=["GET"])
def get_engine():

    with state_lock:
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

    with state_lock:
        state["engine_mode"] = selected_mode.value

    description = get_engine_description(selected_mode.value)

    logger.info(
        "Engine mode changed to %s",
        selected_mode.value,
    )

    return api_success(
        "Engine mode updated successfully.",
        mode=selected_mode.value,
        description=description,
    )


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
        laps = parse_integer(data.get("laps"), "Laps")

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

        if not 1 <= laps <= 1000:
            raise ValueError(
                "Laps must be between 1 and 1000."
            )

        if fuel_per_lap <= 0:
            raise ValueError(
                "Fuel per lap must be positive."
            )

        if capacity <= 0:
            raise ValueError(
                "Tank capacity must be positive."
            )

        if not 0 <= reserve <= 100:
            raise ValueError(
                "Reserve must be between 0 and 100."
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

    except (
        ValueError,
        TypeError,
        OverflowError,
    ) as error:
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
            raise ValueError("Compound must be a string.")

        compound = compound.strip().casefold()

        allowed_compounds = {
            "soft",
            "medium",
            "hard",
            "intermediate",
            "wet",
        }

        if compound not in allowed_compounds:
            raise ValueError("Invalid tire compound.")

        if not 1 <= laps <= 1000:
            raise ValueError(
                "Laps must be between 1 and 1000."
            )

        if base_wear < 0:
            raise ValueError(
                "Base wear cannot be negative."
            )

        if track_factor <= 0:
            raise ValueError(
                "Track factor must be positive."
            )

        if max_wear <= 0:
            raise ValueError(
                "Maximum wear must be positive."
            )

        engine_factor = get_engine_track_factor()

        effective_track_factor = (
            track_factor * engine_factor
        )

        steps = simulate_tire_wear(
            laps=laps,
            base_wear_per_lap=base_wear,
            compound=compound,
            track_factor=effective_track_factor,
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
            steps[-1].wear_percent
            if steps
            else 0.0
        )

        return jsonify({
            "success": True,
            "compound": compound,
            "history": history,
            "total_laps": len(history),
            "final_wear": final_wear,
            "remaining_life": max(
                0.0,
                max_wear - final_wear,
            ),
        })

    except (
        ValueError,
        TypeError,
        OverflowError,
    ) as error:
        return api_error(str(error))


# ==================================================
# WEATHER API
# ==================================================

@app.route("/api/weather", methods=["GET"])
def weather_information():

    with state_lock:
        if not state["initialized"]:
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

        return jsonify(weather), 200

    except (RuntimeError, ValueError) as error:
        logger.warning(
            "Weather unavailable for %s: %s",
            track,
            error,
        )

        return jsonify({
            "success": True,
            "available": False,
            "message": (
                "Live weather service is currently unavailable."
            ),
            "circuit": track,
            "country": country,
        }), 200


# ==================================================
# RACE CONFIGURATION
# ==================================================

def create_race_config(
    number_of_drivers: int,
) -> RaceConfig:

    return RaceConfig(
        records_file=BASE_DIR / "records.csv",
        results_file=BASE_DIR / "results.txt",
        number_of_drivers=number_of_drivers,
        min_time=float(RACE_MIN_TIME),
        max_time=float(RACE_MAX_TIME),
        encoding="utf-8",
        api_timeout=20.0,
    )


# ==================================================
# RACE RESULT SERIALIZATION
# ==================================================

def serialize_race_results(
    results: list,
) -> list[dict[str, Any]]:

    sorted_results = sorted(
        results,
        key=lambda result: (
            result.time,
            result.position,
        ),
    )

    return [
        {
            "position": result.position,
            "driver": result.driver,
            "time": str(result.time),
        }
        for result in sorted_results
    ]


# ==================================================
# RACE SERVICE FACTORY
# ==================================================

def create_race_service(
    number_of_drivers: int,
    lap_times: list[float],
    drivers: list[str],
) -> RaceService:

    config = create_race_config(number_of_drivers)

    repository = RaceRepository(
        config=config,
        logger=logger,
    )

    api_repository = JolpicaRaceRepository(
        logger=logger,
        timeout=config.api_timeout,
    )

    records_provider = FallbackRecordsProvider(
        primary=api_repository,
        fallback=repository,
        logger=logger,
    )

    time_values = iter(lap_times)

    race_input = RaceInput(
        config=config,
        input_func=lambda _prompt: str(next(time_values)),
        output_func=lambda _message: None,
        preset_drivers=drivers,
    )

    return RaceService(
        repository=repository,
        race_input=race_input,
        records_provider=records_provider,
        logger=logger,
        api_repository=api_repository,
        output_func=lambda _message: None,
    )


# ==================================================
# RACE TIME VALIDATION
# ==================================================

def parse_race_times(
    raw_times: Any,
    drivers: list[str],
) -> list[float]:

    if not isinstance(raw_times, list):
        raise ValueError(
            "Lap times must be provided as a list."
        )

    if len(raw_times) != len(drivers):
        raise ValueError(
            "Provide a valid lap time for each driver."
        )

    parsed_times: list[float] = []

    for driver, raw_value in zip(drivers, raw_times):

        if isinstance(raw_value, dict):
            raw_time = raw_value.get(
                "time",
                raw_value.get("lap_time"),
            )
        else:
            raw_time = raw_value

        lap_time = parse_decimal(
            raw_time,
            f"Lap time for {driver}",
        )

        if not RACE_MIN_TIME <= lap_time <= RACE_MAX_TIME:
            raise ValueError(
                f"Lap time for {driver} must be between "
                f"{RACE_MIN_TIME} and {RACE_MAX_TIME}."
            )

        parsed_times.append(float(lap_time))

    return parsed_times


# ==================================================
# RACE ENDPOINT
# ==================================================

@app.route("/api/race", methods=["GET", "POST"])
def race_information():

    if request.method == "GET":

        with state_lock:
            if not state["initialized"]:
                return api_error(
                    "Initialize the simulator first.",
                    409,
                )

            track = state["track"]
            country = state["country"]
            drivers = list(state["drivers"])
            last_race = state["last_race"]

        return jsonify({
            "success": True,
            "track": track,
            "country": country,
            "drivers": drivers,
            "ready": len(drivers) >= MIN_DRIVERS,
            "last_race": last_race,
        })

    data = get_json_data()

    if data is None:
        return api_error("Invalid JSON request.")

    try:
        with state_lock:
            if not state["initialized"]:
                return api_error(
                    "Initialize the simulator first.",
                    409,
                )

            track = state["track"]
            country = state["country"]
            drivers = list(state["drivers"])

        if not MIN_DRIVERS <= len(drivers) <= MAX_DRIVERS:
            return api_error(
                "The team must contain between 3 and 5 drivers."
            )

        raw_times = (
            data.get("times")
            or data.get("lap_times")
            or data.get("results")
        )

        lap_times = parse_race_times(
            raw_times,
            drivers,
        )

        service = create_race_service(
            number_of_drivers=len(drivers),
            lap_times=lap_times,
            drivers=drivers,
        )

        with race_lock:
            raw_results = service.run(track)

        serialized = serialize_race_results(
            list(raw_results)
        )

        race_payload = {
            "track": track,
            "country": country,
            "results": serialized,
        }

        with state_lock:
            state["last_race"] = race_payload

        logger.info(
            "Race simulation completed for %s, %s.",
            track,
            country,
        )

        return api_success(
            "Race simulation completed successfully.",
            track=track,
            country=country,
            results=serialized,
            race=race_payload,
        )

    except (
        ValueError,
        TypeError,
        RuntimeError,
        OverflowError,
        StopIteration,
    ) as error:

        logger.warning(
            "Race simulation failed: %s",
            error,
        )

        return api_error(str(error))


# ==================================================
# APPLICATION STARTUP
# ==================================================

if __name__ == "__main__":

    host = os.getenv(
        "FLASK_HOST",
        "127.0.0.1",
    )

    port = int(
        os.getenv(
            "FLASK_PORT",
            "5000",
        )
    )

    debug = os.getenv(
        "FLASK_DEBUG",
        "false",
    ).strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    app.run(
        host=host,
        port=port,
        debug=debug,
    )

