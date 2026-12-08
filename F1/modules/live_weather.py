# modules/live_weather.py

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from threading import Lock
from typing import Any

WEATHER_TIMEOUT = 12
WEATHER_CACHE_TTL = 600
MAX_RESPONSE_BYTES = 1_000_000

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
    "red bull ring": (47.2197, 14.7646),
    "spielberg": (47.2197, 14.7646),
    "shanghai": (31.3389, 121.2197),
    "las vegas": (36.1147, -115.1730),
}

WEATHER_DESCRIPTIONS: dict[int, str] = {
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


def normalize_track_name(track: str) -> str:
    return " ".join(track.casefold().strip().split())


def get_weather_description(code: int) -> str:
    return WEATHER_DESCRIPTIONS.get(code, "Unknown conditions")


class OpenMeteoClient:
    """HTTP klijent za Open-Meteo geocoding i forecast API."""

    def __init__(
        self,
        timeout: float = WEATHER_TIMEOUT,
        max_bytes: int = MAX_RESPONSE_BYTES,
        user_agent: str = "F1TeamOperations/2.0",
    ) -> None:
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.user_agent = user_agent

    def _get_json(self, url: str) -> dict[str, Any]:
        request_object = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "application/json",
            },
        )

        try:
            with urllib.request.urlopen(
                request_object,
                timeout=self.timeout,
            ) as response:
                raw_data = response.read(self.max_bytes + 1)

                if len(raw_data) > self.max_bytes:
                    raise RuntimeError("Weather response too large.")

                data = json.loads(raw_data.decode("utf-8"))
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
        ) as error:
            raise RuntimeError(
                "Weather service is temporarily unavailable."
            ) from error
        except (
            json.JSONDecodeError,
            UnicodeDecodeError,
        ) as error:
            raise RuntimeError(
                "Invalid weather service response."
            ) from error

        if not isinstance(data, dict):
            raise RuntimeError("Invalid weather response structure.")

        if data.get("error"):
            raise RuntimeError(
                str(data.get("reason", "Weather API error."))
            )

        return data

    def get_coordinates(
        self,
        track: str,
        country: str,
    ) -> tuple[float, float]:
        normalized_track = normalize_track_name(track)
        coordinates = F1_CIRCUITS.get(normalized_track)
        if coordinates is not None:
            return coordinates

        query = urllib.parse.urlencode(
            {
                "name": f"{track} {country}",
                "count": 5,
                "language": "en",
                "format": "json",
            }
        )
        url = f"https://geocoding-api.open-meteo.com/v1/search?{query}"
        data = self._get_json(url)
        results = data.get("results", [])

        if not results:
            raise ValueError(
                f"Location not found for {track}, {country}."
            )

        country_normalized = country.casefold().strip()
        matching = next(
            (
                item
                for item in results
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

    def fetch_current_weather(
        self,
        track: str,
        country: str,
    ) -> dict[str, Any]:
        latitude, longitude = self.get_coordinates(track, country)

        query = urllib.parse.urlencode(
            {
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
            }
        )
        url = f"https://api.open-meteo.com/v1/forecast?{query}"
        data = self._get_json(url)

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

        weather_code = current.get("weather_code")
        if (
            isinstance(weather_code, bool)
            or not isinstance(weather_code, int)
        ):
            raise RuntimeError("Invalid weather condition code.")

        conditions = {
            "temperature": current.get("temperature_2m"),
            "apparent_temperature": current.get("apparent_temperature"),
            "humidity": current.get("relative_humidity_2m"),
            "wind_speed": current.get("wind_speed_10m"),
            "wind_direction": current.get("wind_direction_10m"),
            "rain_probability": rain_probability,
            "precipitation": current.get("precipitation"),
            "weather_code": weather_code,
            "description": get_weather_description(weather_code),
        }

        return {
            "success": True,
            "available": True,
            "circuit": track,
            "country": country,
            "latitude": latitude,
            "longitude": longitude,
            "updated_at": current_time,
            "timezone": data.get("timezone"),
            "conditions": conditions,
            **conditions,
        }


class LiveWeatherService:
    """Servis sa višestrukim kešom mapiranim po ključu staze."""

    def __init__(
        self,
        client: OpenMeteoClient | None = None,
        ttl: float = WEATHER_CACHE_TTL,
    ) -> None:
        self._client = client or OpenMeteoClient()
        self._ttl = ttl
        self._lock = Lock()
        # key -> (timestamp, cached_payload)
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    @staticmethod
    def build_cache_key(track: str, country: str) -> str:
        return (
            f"{normalize_track_name(track)}:"
            f"{country.casefold().strip()}"
        )

    def invalidate(
        self,
        track: str | None = None,
        country: str | None = None,
    ) -> None:
        with self._lock:
            if track is None and country is None:
                self._cache.clear()
                return

            if track is not None and country is not None:
                self._cache.pop(self.build_cache_key(track, country), None)
                return

            track_prefix = (
                f"{normalize_track_name(track)}:"
                if track is not None
                else None
            )
            country_suffix = (
                f":{country.casefold().strip()}"
                if country is not None
                else None
            )

            keys_to_remove = [
                key
                for key in self._cache
                if (track_prefix is None or key.startswith(track_prefix))
                and (country_suffix is None or key.endswith(country_suffix))
            ]
            for key in keys_to_remove:
                self._cache.pop(key, None)

    def get_weather(
        self,
        track: str,
        country: str,
    ) -> dict[str, Any]:
        cache_key = self.build_cache_key(track, country)
        now = time.monotonic()

        with self._lock:
            cached = self._cache.get(cache_key)
            if cached is not None:
                timestamp, payload = cached
                if now - timestamp < self._ttl:
                    return dict(payload)
                self._cache.pop(cache_key, None)

        fresh_data = self._client.fetch_current_weather(track, country)

        with self._lock:
            self._cache[cache_key] = (now, dict(fresh_data))

        return fresh_data


_default_weather_service = LiveWeatherService()


def fetch_circuit_weather(
    track: str,
    country: str,
) -> dict[str, Any]:
    return _default_weather_service.get_weather(track, country)


def clear_weather_cache(
    track: str | None = None,
    country: str | None = None,
) -> None:
    _default_weather_service.invalidate(track=track, country=country)