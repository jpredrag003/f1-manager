# modules/weather_reader.py

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any, Literal, overload

_EXPECTED_KEYS = frozenset({"city", "temperature_c", "condition", "humidity_pct"})
_MIN_TEMPERATURE_C = -273.15
_MIN_HUMIDITY_PCT = 0.0
_MAX_HUMIDITY_PCT = 100.0


class WeatherReadError(Exception):
    """Bazni izuzetak za greške pri učitavanju podataka o vremenu."""


class WeatherSchemaError(WeatherReadError):
    """Izuzetak kada JSON struktura ili polja ne odgovaraju očekivanoj shemi."""


def _schema_msg(detail: str, source: Path) -> str:
    """Formatira konzistentnu poruku o grešci sheme uz putanju izvora."""
    return f"{detail} (izvor: {source})"


def _extract_field(
    raw: dict[str, Any],
    field_name: str,
    source: Path,
    *,
    required: bool,
    nullable: bool,
) -> tuple[bool, Any]:
    """Vraća (postoji_validna_vrednost, vrednost) ili baca WeatherSchemaError."""
    if field_name not in raw:
        if required:
            raise WeatherSchemaError(
                _schema_msg(f"Nedostaje obavezno polje '{field_name}'", source)
            )
        return False, None

    value = raw[field_name]
    if value is None:
        if nullable:
            return False, None
        raise WeatherSchemaError(
            _schema_msg(f"Polje '{field_name}' ne sme biti null", source)
        )

    if isinstance(value, bool):
        actual_type = type(value).__name__
        raise WeatherSchemaError(
            _schema_msg(
                f"Polje '{field_name}' ima tip '{actual_type}', boolean nije dozvoljen",
                source,
            )
        )

    return True, value


def _validate_bounds(
    number: float,
    field_name: str,
    source: Path,
    *,
    min_val: float | None,
    max_val: float | None,
) -> None:
    """Proverava donju i gornju granicu numeričke vrednosti."""
    if min_val is not None and number < min_val:
        raise WeatherSchemaError(
            _schema_msg(
                f"Polje '{field_name}' ne sme biti manje od {min_val}", source
            )
        )
    if max_val is not None and number > max_val:
        raise WeatherSchemaError(
            _schema_msg(
                f"Polje '{field_name}' ne sme biti veće od {max_val}", source
            )
        )


def _parse_non_empty_str(raw: dict[str, Any], field_name: str, source: Path) -> str:
    """Validira i normalizuje obavezno neprazno tekstualno polje."""
    _, value = _extract_field(raw, field_name, source, required=True, nullable=False)

    if not isinstance(value, str):
        actual_type = type(value).__name__
        raise WeatherSchemaError(
            _schema_msg(
                f"Polje '{field_name}' ima tip '{actual_type}', očekivano: str",
                source,
            )
        )

    normalized = value.strip()
    if not normalized:
        raise WeatherSchemaError(
            _schema_msg(f"Polje '{field_name}' ne sme biti prazno", source)
        )

    return normalized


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
    """Validira obavezno ili opciono numeričko polje."""
    has_value, value = _extract_field(
        raw, field_name, source, required=required, nullable=nullable
    )
    if not has_value:
        return None

    if not isinstance(value, (int, float)):
        actual_type = type(value).__name__
        raise WeatherSchemaError(
            _schema_msg(
                f"Polje '{field_name}' ima tip '{actual_type}', očekivano: broj",
                source,
            )
        )

    number = float(value)
    if not math.isfinite(number):
        raise WeatherSchemaError(
            _schema_msg(f"Polje '{field_name}' mora biti konačan broj", source)
        )

    _validate_bounds(number, field_name, source, min_val=min_val, max_val=max_val)
    return number


@dataclass(frozen=True, slots=True)
class WeatherData:
    """Validirani podaci o vremenu.

    Primer JSON objekta:
        {
            "city": "Beograd",
            "temperature_c": 14.5,
            "condition": "Vedro",
            "humidity_pct": 62.0
        }

    Ograničenja:
        - `temperature_c` >= -273.15 °C (apsolutna nula).
        - `humidity_pct` (ako je prisutno i nije null) u opsegu [0.0, 100.0].
    """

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
        """Validira i kreira WeatherData instancu iz parsiranog objekta."""
        if not isinstance(raw, dict):
            actual_type = type(raw).__name__
            raise WeatherSchemaError(
                _schema_msg(f"Očekivan objekat, dobijeno: {actual_type}", source)
            )

        if strict_keys:
            unknown_keys = sorted(set(raw.keys()) - _EXPECTED_KEYS)
            if unknown_keys:
                raise WeatherSchemaError(
                    _schema_msg(
                        f"Nepoznata polja: {', '.join(unknown_keys)}", source
                    )
                )

        city = _parse_non_empty_str(raw, "city", source)
        temperature_c = _parse_number(
            raw,
            "temperature_c",
            source,
            required=True,
            nullable=False,
            min_val=_MIN_TEMPERATURE_C,
        )
        condition = _parse_non_empty_str(raw, "condition", source)
        humidity_pct = _parse_number(
            raw,
            "humidity_pct",
            source,
            required=False,
            nullable=True,
            min_val=_MIN_HUMIDITY_PCT,
            max_val=_MAX_HUMIDITY_PCT,
        )

        return cls(
            city=city,
            temperature_c=temperature_c,
            condition=condition,
            humidity_pct=humidity_pct,
        )


def read_weather(
    file_path: str | Path = "weather.json",
    *,
    strict_keys: bool = True,
    encoding: str = "utf-8",
) -> WeatherData:
    """Čita, parsira i validira JSON fajl sa podacima o vremenu.

    Primer:
        data = read_weather("weather.json")
    """
    path = Path(file_path)

    try:
        content = path.read_text(encoding=encoding)
    except UnicodeDecodeError as exc:
        raise WeatherReadError(
            f"Neispravno {encoding} kodiranje u fajlu: {path} ({exc.reason})"
        ) from exc
    except OSError as exc:
        reason = exc.strerror or str(exc)
        raise WeatherReadError(
            f"Nije moguće pročitati fajl: {path} ({reason})"
        ) from exc

    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise WeatherReadError(
            f"Neispravan JSON u fajlu: {path} (linija {exc.lineno}, kolona {exc.colno}: {exc.msg})"
        ) from exc

    return WeatherData.from_dict(data, source=path, strict_keys=strict_keys)