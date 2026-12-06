
from __future__ import annotations

import logging
from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any

from flask import Flask, jsonify, request
from flask_cors import CORS

from interface import (
    AppConfig,
    Simulator,
    WeatherRepository,
    configure_logging,
)

from modules.engine import EngineMode
from modules.concurention import analytics as analyze_competition


# =====================================================
# FLASK CONFIGURATION
# =====================================================

app = Flask(__name__)
CORS(app)

config = AppConfig()
logger = configure_logging(config)


# =====================================================
# WEATHER REPOSITORY
# =====================================================

weather_repository = WeatherRepository(
    config.weather_file,
    logger
)


# =====================================================
# SIMULATOR INITIALIZATION
# =====================================================

simulator = Simulator(
    track="Monza",
    country="Italy",
    config=config,
    logger=logger,
    weather_repository=weather_repository
)


# =====================================================
# SERIALIZATION
# =====================================================

def serialize_object(obj: Any) -> Any:

    if obj is None:
        return None

    if isinstance(obj, Enum):
        return obj.value

    if is_dataclass(obj) and not isinstance(obj, type):
        return {
            key: serialize_object(value)
            for key, value in asdict(obj).items()
        }

    if isinstance(obj, dict):
        return {
            str(key): serialize_object(value)
            for key, value in obj.items()
        }

    if isinstance(obj, (list, tuple, set)):
        return [
            serialize_object(item)
            for item in obj
        ]

    if isinstance(obj, (str, int, float, bool)):
        return obj

    if hasattr(obj, "__dict__"):
        return {
            key: serialize_object(value)
            for key, value in vars(obj).items()
            if not key.startswith("_")
        }

    return str(obj)


# =====================================================
# RESPONSE HELPERS
# =====================================================

def success_response(data=None, message=None):

    response = {
        "success": True
    }

    if data is not None:
        response["data"] = serialize_object(data)

    if message is not None:
        response["message"] = message

    return jsonify(response)


def error_response(message, status=400):

    return jsonify({
        "success": False,
        "error": str(message)
    }), status


def get_simulation_state():

    return {
        "track": simulator.track,
        "country": simulator.country,

        "drivers": list(
            simulator.driver_manager.drivers
        ),

        "engine_mode": serialize_object(
            simulator.state.engine_mode
        ),

        "bolide_config": serialize_object(
            simulator.state.bolide_config
        ),

        "tire_history": serialize_object(
            simulator.state.tire_history
        ),

        "fuel_result": serialize_object(
            simulator.state.fuel_result
        )
    }


# =====================================================
# HOME
# =====================================================

@app.route("/", methods=["GET"])
def home():

    return jsonify({
        "application": config.app_name,
        "status": "running",
        "version": "1.0"
    })


# =====================================================
# HEALTH CHECK
# =====================================================

@app.route("/api/health", methods=["GET"])
def health():

    return jsonify({
        "success": True,
        "status": "online"
    })


# =====================================================
# SIMULATION STATE
# =====================================================

@app.route("/api/state", methods=["GET"])
def get_state():

    return jsonify(
        get_simulation_state()
    )


# =====================================================
# TRACK AND COUNTRY
# =====================================================

@app.route("/api/location", methods=["POST"])
def update_location():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Invalid JSON data.")

    try:

        track = data.get("track", "")
        country = data.get("country", "")

        Simulator._validate_location(
            track,
            country
        )

        simulator.track = track.strip()
        simulator.country = country.strip()

        logger.info(
            "Location updated: %s, %s",
            simulator.track,
            simulator.country
        )

        return success_response(
            data={
                "track": simulator.track,
                "country": simulator.country
            },
            message="Location updated."
        )

    except (ValueError, TypeError, AttributeError) as error:

        return error_response(str(error))


# =====================================================
# DRIVERS
# =====================================================

@app.route("/api/drivers", methods=["GET"])
def get_drivers():

    return jsonify({
        "success": True,
        "drivers": list(
            simulator.driver_manager.drivers
        )
    })


@app.route("/api/drivers", methods=["POST"])
def update_drivers():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Invalid JSON data.")

    drivers = data.get("drivers", [])

    if not simulator.driver_manager.update(drivers):

        return error_response(
            "Invalid driver names."
        )

    simulator.state.drivers = (
        simulator.driver_manager.drivers
    )

    logger.info(
        "Drivers updated: %s",
        simulator.state.drivers
    )

    return jsonify({
        "success": True,
        "drivers": list(
            simulator.state.drivers
        )
    })


# =====================================================
# ENGINE MODE
# =====================================================

@app.route("/api/engine", methods=["GET"])
def get_engine():

    return jsonify({
        "success": True,
        "engine_mode": serialize_object(
            simulator.state.engine_mode
        )
    })


@app.route("/api/engine", methods=["POST"])
def update_engine():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Invalid JSON data.")

    selected = data.get("mode")

    try:

        engine_mode = EngineMode(selected)

        simulator.state.engine_mode = engine_mode

        logger.info(
            "Engine mode changed: %s",
            engine_mode.value
        )

        return jsonify({
            "success": True,
            "engine_mode": engine_mode.value
        })

    except (ValueError, TypeError):

        return error_response(
            "Invalid engine mode."
        )


# =====================================================
# BOLIDE CONFIGURATION
# =====================================================

@app.route("/api/bolide", methods=["GET"])
def get_bolide():

    return jsonify({
        "success": True,
        "bolide": serialize_object(
            simulator.state.bolide_config
        )
    })


@app.route("/api/bolide", methods=["POST"])
def update_bolide():

    try:

        simulator.bolide_inspection()

        return jsonify({
            "success": True,
            "bolide": serialize_object(
                simulator.state.bolide_config
            )
        })

    except Exception:

        logger.exception(
            "Bolide configuration failed."
        )

        return error_response(
            "Bolide configuration failed.",
            500
        )


# =====================================================
# FUEL MANAGEMENT
# =====================================================

@app.route("/api/fuel", methods=["GET"])
def get_fuel():

    return jsonify({
        "success": True,
        "fuel_result": serialize_object(
            simulator.state.fuel_result
        )
    })


@app.route("/api/fuel", methods=["POST"])
def fuel_management():

    try:

        simulator.fuel_management()

        return jsonify({
            "success": True,
            "fuel_result": serialize_object(
                simulator.state.fuel_result
            )
        })

    except Exception:

        logger.exception(
            "Fuel management failed."
        )

        return error_response(
            "Fuel management failed.",
            500
        )


# =====================================================
# TIRE SIMULATION
# =====================================================

@app.route("/api/tires", methods=["GET"])
def get_tires():

    return jsonify({
        "success": True,
        "tire_history": serialize_object(
            simulator.state.tire_history
        )
    })


@app.route("/api/tires", methods=["POST"])
def tire_simulation():

    try:

        simulator.tire_simulation_action()

        return jsonify({
            "success": True,
            "tire_history": serialize_object(
                simulator.state.tire_history
            )
        })

    except Exception:

        logger.exception(
            "Tire simulation failed."
        )

        return error_response(
            "Tire simulation failed.",
            500
        )


# =====================================================
# WEATHER
# =====================================================

@app.route("/api/weather", methods=["GET"])
def get_weather():

    try:

        weather = weather_repository.load()

        normalized = weather_repository.load_normalized()

        return jsonify({
            "success": True,
            "weather": serialize_object(weather),
            "normalized_weather": serialize_object(
                normalized
            )
        })

    except Exception:

        logger.exception(
            "Weather loading failed."
        )

        return error_response(
            "Weather loading failed.",
            500
        )


# =====================================================
# COMPETITION ANALYTICS
# =====================================================

@app.route("/api/competition", methods=["GET"])
def competition_analytics():

    try:

        ours = {
            "soft",
            "medium",
            "hard"
        }

        bolide = simulator.state.bolide_config

        if bolide is not None:

            bolide_data = serialize_object(bolide)

            if isinstance(bolide_data, dict):

                tires_value = bolide_data.get("tires")

                if tires_value:
                    ours.add(
                        str(tires_value).casefold()
                    )

        result = analyze_competition(
            ours,
            {"soft", "wet"}
        )

        return jsonify({
            "success": True,
            "common": serialize_object(
                result["common"]
            ),
            "exclusive": serialize_object(
                result["exclusive"]
            ),
            "competition_only": serialize_object(
                result["competition_only"]
            )
        })

    except Exception:

        logger.exception(
            "Competition analytics failed."
        )

        return error_response(
            "Competition analytics failed.",
            500
        )


# =====================================================
# QUALIFYING ANALYTICS
# =====================================================

@app.route("/api/qualifying", methods=["GET"])
def qualifying_analytics():

    try:

        from modules.qualifying import analytics

        result = analytics(
            simulator.track
        )

        return jsonify({
            "success": True,
            "result": serialize_object(result)
        })

    except Exception:

        logger.exception(
            "Qualifying analytics failed."
        )

        return error_response(
            "Qualifying analytics failed.",
            500
        )


# =====================================================
# DRIVER ANALYTICS
# =====================================================

@app.route("/api/driver-analytics", methods=["GET"])
def driver_analytics():

    try:

        from modules.fastlap import fastlap

        simulator.state.drivers = (
            simulator.driver_manager.drivers
        )

        result = fastlap(
            simulator.state.drivers
        )

        return jsonify({
            "success": True,
            "result": serialize_object(result)
        })

    except Exception:

        logger.exception(
            "Driver analytics failed."
        )

        return error_response(
            "Driver analytics failed.",
            500
        )


# =====================================================
# FUEL CONSUMPTION
# =====================================================

@app.route("/api/consumption", methods=["GET"])
def fuel_consumption():

    try:

        from modules.consumption import consumption

        result = consumption(
            simulator.driver_manager.drivers
        )

        return jsonify({
            "success": True,
            "result": serialize_object(result)
        })

    except Exception:

        logger.exception(
            "Fuel consumption failed."
        )

        return error_response(
            "Fuel consumption failed.",
            500
        )


# =====================================================
# BOLIDE PROBLEMS
# =====================================================

@app.route("/api/problems", methods=["POST"])
def bolide_problems():

    try:

        from modules.box import problem

        result = problem()

        return jsonify({
            "success": True,
            "result": serialize_object(result)
        })

    except Exception:

        logger.exception(
            "Bolide problem operation failed."
        )

        return error_response(
            "Bolide problem operation failed.",
            500
        )


# =====================================================
# RACE SIMULATION
# =====================================================

@app.route("/api/race", methods=["POST"])
def race_simulation():

    try:

        simulator.race_simulation()

        return jsonify({
            "success": True,
            "message": "Race simulation completed.",
            "state": get_simulation_state()
        })

    except Exception:

        logger.exception(
            "Race simulation failed."
        )

        return error_response(
            "Race simulation failed.",
            500
        )


# =====================================================
# APPLICATION STATUS
# =====================================================

@app.errorhandler(404)
def not_found(error):

    return error_response(
        "API endpoint not found.",
        404
    )


@app.errorhandler(500)
def internal_error(error):

    logger.exception(
        "Internal server error."
    )

    return error_response(
        "Internal server error.",
        500
    )


# =====================================================
# START SERVER
# =====================================================

if __name__ == "__main__":

    logger.info(
        "F1 Management Simulator API starting..."
    )

    try:

        app.run(
            host="127.0.0.1",
            port=5000,
            debug=True
        )

    finally:

        logger.info(
            "F1 Management Simulator API stopped."
        )
