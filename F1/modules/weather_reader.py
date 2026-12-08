# modules/weather_reader.py

from __future__ import annotations

import json
import math

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, overload


# ==================================================
# WEATHER CONFIGURATION
# ==================================================

EXPECTED_KEYS = frozenset({
    "city",
    "temperature_c",
    "condition",
    "humidity_pct",
})

MIN_TEMPERATURE_C = -273.15

MIN_HUMIDITY_PCT = 0.0

MAX_HUMIDITY_PCT = 100.0


# ==================================================
# EXCEPTIONS
# ==================================================

class WeatherReadError(Exception):
    """Base exception for weather data reading errors."""


class WeatherSchemaError(WeatherReadError):
    """Raised when weather data does not match the expected schema."""


# ==================================================
# ERROR MESSAGE HELPERS
# ==================================================

def _schema_msg(
    detail: str,
    source: Path,
) -> str:
    """Formats a schema validation error with its source path."""

    return f"{detail} (source: {source})"


# ==================================================
# FIELD EXTRACTION
# ==================================================

def _extract_field(
    raw: dict[str, Any],
    field_name: str,
    source: Path,
    *,
    required: bool,
    nullable: bool,
) -> tuple[bool, Any]:
    """Extracts a field and validates its presence and nullability."""

    if field_name not in raw:

        if required:
            raise WeatherSchemaError(
                _schema_msg(
                    f"Required field '{field_name}' is missing",
                    source,
                )
            )

        return False, None

    value = raw[field_name]

    if value is None:

        if nullable:
            return False, None

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' cannot be null",
                source,
            )
        )

    if isinstance(value, bool):

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' cannot be boolean",
                source,
            )
        )

    return True, value


# ==================================================
# NUMERIC BOUNDS VALIDATION
# ==================================================

def _validate_bounds(
    number: float,
    field_name: str,
    source: Path,
    *,
    min_val: float | None,
    max_val: float | None,
) -> None:
    """Validates the minimum and maximum allowed numeric values."""

    if min_val is not None and number < min_val:

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' cannot be less than {min_val}",
                source,
            )
        )

    if max_val is not None and number > max_val:

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' cannot exceed {max_val}",
                source,
            )
        )


# ==================================================
# STRING VALIDATION
# ==================================================

def _parse_non_empty_str(
    raw: dict[str, Any],
    field_name: str,
    source: Path,
) -> str:
    """Validates and normalizes a required non-empty string."""

    _, value = _extract_field(
        raw,
        field_name,
        source,
        required=True,
        nullable=False,
    )

    if not isinstance(value, str):

        actual_type = type(value).__name__

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' must be a string, "
                f"got '{actual_type}'",
                source,
            )
        )

    normalized = value.strip()

    if not normalized:

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' cannot be empty",
                source,
            )
        )

    return normalized


# ==================================================
# NUMBER PARSING
# ==================================================

@overload
def _parse_number(
    raw: dict[str, Any],
    field_name: str,
    source: Path,
    *,
    required: Literal[True] = ...,
    nullable: bool = False,
    min_val: float | None = None,
    max_val: float | None = None,
) -> float: ...


@overload
def _parse_number(
    raw: dict[str, Any],
    field_name: str,
    source: Path,
    *,
    required: Literal[False],
    nullable: bool = True,
    min_val: float | None = None,
    max_val: float | None = None,
) -> float | None: ...


def _parse_number(
    raw: dict[str, Any],
    field_name: str,
    source: Path,
    *,
    required: bool = True,
    nullable: bool = False,
    min_val: float | None = None,
    max_val: float | None = None,
) -> float | None:
    """Validates and parses a required or optional numeric field."""

    has_value, value = _extract_field(
        raw,
        field_name,
        source,
        required=required,
        nullable=nullable,
    )

    if not has_value:
        return None

    if not isinstance(value, (int, float)):

        actual_type = type(value).__name__

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' must be numeric, "
                f"got '{actual_type}'",
                source,
            )
        )

    try:
        number = float(value)

    except (ValueError, OverflowError):

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' is outside the supported numeric range",
                source,
            )
        ) from None

    if not math.isfinite(number):

        raise WeatherSchemaError(
            _schema_msg(
                f"Field '{field_name}' must be a finite number",
                source,
            )
        )

    _validate_bounds(
        number,
        field_name,
        source,
        min_val=min_val,
        max_val=max_val,
    )

    return number


# ==================================================
# WEATHER DATA MODEL
# ==================================================

@dataclass(frozen=True, slots=True)
class WeatherData:
    """Validated weather information."""

    city: str

    temperature_c: float

    condition: str

    humidity_pct: float | None = None

    @classmethod
    def from_dict(
        cls,
        raw: Any,
        source: Path = Path("<dict>"),
        *,
        strict_keys: bool = True,
    ) -> WeatherData:
        """Creates a validated WeatherData instance from a dictionary."""

        if not isinstance(raw, dict):

            actual_type = type(raw).__name__

            raise WeatherSchemaError(
                _schema_msg(
                    f"Expected a JSON object, got '{actual_type}'",
                    source,
                )
            )

        if strict_keys:

            unknown_keys = sorted(
                str(key)
                for key in raw
                if key not in EXPECTED_KEYS
            )

            if unknown_keys:

                raise WeatherSchemaError(
                    _schema_msg(
                        f"Unknown fields: {', '.join(unknown_keys)}",
                        source,
                    )
                )

        city = _parse_non_empty_str(
            raw,
            "city",
            source,
        )

        temperature_c = _parse_number(
            raw,
            "temperature_c",
            source,
            required=True,
            nullable=False,
            min_val=MIN_TEMPERATURE_C,
        )

        condition = _parse_non_empty_str(
            raw,
            "condition",
            source,
        )

        humidity_pct = _parse_number(
            raw,
            "humidity_pct",
            source,
            required=False,
            nullable=True,
            min_val=MIN_HUMIDITY_PCT,
            max_val=MAX_HUMIDITY_PCT,
        )

        return cls(
            city=city,
            temperature_c=temperature_c,
            condition=condition,
            humidity_pct=humidity_pct,
        )


# ==================================================
# WEATHER FILE READER
# ==================================================

def read_weather(
    file_path: str | Path = "weather.json",
    *,
    strict_keys: bool = True,
    encoding: str = "utf-8",
) -> WeatherData:
    """Reads, parses and validates weather data from a JSON file."""

    path = Path(file_path)

    try:

        content = path.read_text(
            encoding=encoding,
        )

    except UnicodeDecodeError as exc:
        raise WeatherReadError(
            f"Neispravno {encoding} kodiranje u fajlu: "
            f"{path} ({exc.reason})"
        ) from exc

    except (OSError, LookupError) as exc:

        reason = getattr(exc, "strerror", None) or str(exc)

        raise WeatherReadError(
            f"Unable to read file '{path}': {reason}"
        ) from exc

    try:

        data = json.loads(content)


    except json.JSONDecodeError as exc:
        raise WeatherReadError(
            f"Neispravan JSON u fajlu: {path} "
            f"(linija {exc.lineno}, kolona {exc.colno}: {exc.msg})"
        ) from exc


    return WeatherData.from_dict(
        data,
        source=path,
        strict_keys=strict_keys,
    )

