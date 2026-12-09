# tests/weather_reader_test.py

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from modules.weather_reader import (
    WeatherData,
    WeatherReadError,
    WeatherSchemaError,
    read_weather,
)


# --------------------------------------------------
# Pomoćni podaci
# --------------------------------------------------

VALID_DATA = {
    "city": "Beograd",
    "temperature_c": 14.5,
    "condition": "Vedro",
    "humidity_pct": 62.0,
}


# --------------------------------------------------
# WeatherData.from_dict() – uspešni slučajevi
# --------------------------------------------------

def test_from_dict_valid_data():
    weather = WeatherData.from_dict(VALID_DATA)

    assert weather.city == "Beograd"
    assert weather.temperature_c == 14.5
    assert weather.condition == "Vedro"
    assert weather.humidity_pct == 62.0


def test_from_dict_without_optional_humidity():
    data = {
        "city": "Novi Sad",
        "temperature_c": 20,
        "condition": "Sunčano",
    }

    weather = WeatherData.from_dict(data)

    assert weather.city == "Novi Sad"
    assert weather.temperature_c == 20.0
    assert weather.humidity_pct is None


def test_from_dict_with_null_humidity():
    data = VALID_DATA.copy()
    data["humidity_pct"] = None

    weather = WeatherData.from_dict(data)

    assert weather.humidity_pct is None


def test_from_dict_strips_whitespace():
    data = {
        "city": "  Beograd  ",
        "temperature_c": 15,
        "condition": "  Vedro  ",
    }

    weather = WeatherData.from_dict(data)

    assert weather.city == "Beograd"
    assert weather.condition == "Vedro"


def test_from_dict_accepts_integer_numbers():
    data = {
        "city": "Niš",
        "temperature_c": 25,
        "condition": "Oblačno",
        "humidity_pct": 50,
    }

    weather = WeatherData.from_dict(data)

    assert weather.temperature_c == 25.0
    assert weather.humidity_pct == 50.0


# --------------------------------------------------
# Validacija strukture JSON objekta
# --------------------------------------------------

@pytest.mark.parametrize(
    "raw",
    [
        None,
        [],
        (),
        "Beograd",
        123,
        12.5,
        True,
    ],
)
def test_from_dict_rejects_non_dict(raw):
    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(raw)


@pytest.mark.parametrize(
    "missing_field",
    [
        "city",
        "temperature_c",
        "condition",
    ],
)
def test_from_dict_rejects_missing_required_fields(missing_field):
    data = VALID_DATA.copy()
    del data[missing_field]

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


@pytest.mark.parametrize(
    "field",
    [
        "city",
        "condition",
    ],
)
def test_from_dict_rejects_null_string_fields(field):
    data = VALID_DATA.copy()
    data[field] = None

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


def test_from_dict_rejects_empty_city():
    data = VALID_DATA.copy()
    data["city"] = "   "

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


def test_from_dict_rejects_empty_condition():
    data = VALID_DATA.copy()
    data["condition"] = ""

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


# --------------------------------------------------
# Validacija numeričkih vrednosti
# --------------------------------------------------

@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        "20",
        "20.5",
        [],
        {},
    ],
)
def test_from_dict_rejects_invalid_temperature_type(value):
    data = VALID_DATA.copy()
    data["temperature_c"] = value

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


@pytest.mark.parametrize(
    "value",
    [
        True,
        False,
        "50",
        [],
        {},
    ],
)
def test_from_dict_rejects_invalid_humidity_type(value):
    data = VALID_DATA.copy()
    data["humidity_pct"] = value

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


@pytest.mark.parametrize(
    "temperature",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_from_dict_rejects_non_finite_temperature(temperature):
    data = VALID_DATA.copy()
    data["temperature_c"] = temperature

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


@pytest.mark.parametrize(
    "humidity",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_from_dict_rejects_non_finite_humidity(humidity):
    data = VALID_DATA.copy()
    data["humidity_pct"] = humidity

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


def test_from_dict_rejects_temperature_below_absolute_zero():
    data = VALID_DATA.copy()
    data["temperature_c"] = -273.16

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


def test_from_dict_accepts_absolute_zero():
    data = VALID_DATA.copy()
    data["temperature_c"] = -273.15

    weather = WeatherData.from_dict(data)

    assert weather.temperature_c == -273.15


@pytest.mark.parametrize(
    "humidity",
    [
        -0.1,
        100.1,
        -1,
        101,
    ],
)
def test_from_dict_rejects_humidity_out_of_range(humidity):
    data = VALID_DATA.copy()
    data["humidity_pct"] = humidity

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


@pytest.mark.parametrize(
    "humidity",
    [
        0,
        100,
        0.0,
        100.0,
    ],
)
def test_from_dict_accepts_humidity_boundaries(humidity):
    data = VALID_DATA.copy()
    data["humidity_pct"] = humidity

    weather = WeatherData.from_dict(data)

    assert weather.humidity_pct == float(humidity)


# --------------------------------------------------
# Validacija ključeva
# --------------------------------------------------

def test_from_dict_rejects_unknown_keys():
    data = VALID_DATA.copy()
    data["wind_speed"] = 10

    with pytest.raises(WeatherSchemaError):
        WeatherData.from_dict(data)


def test_from_dict_accepts_unknown_keys_when_not_strict():
    data = VALID_DATA.copy()
    data["wind_speed"] = 10

    weather = WeatherData.from_dict(data, strict_keys=False)

    assert weather.city == "Beograd"


# --------------------------------------------------
# Provera poruka o greškama
# --------------------------------------------------

def test_schema_error_contains_source_path():
    source = Path("test_weather.json")

    data = VALID_DATA.copy()
    del data["city"]

    with pytest.raises(WeatherSchemaError) as exc_info:
        WeatherData.from_dict(data, source=source)

    assert str(source) in str(exc_info.value)


# --------------------------------------------------
# read_weather() – uspešni slučajevi
# --------------------------------------------------

def test_read_weather_valid_file(tmp_path):
    file_path = tmp_path / "weather.json"

    file_path.write_text(
        json.dumps(VALID_DATA),
        encoding="utf-8",
    )

    weather = read_weather(file_path)

    assert weather.city == "Beograd"
    assert weather.temperature_c == 14.5
    assert weather.condition == "Vedro"
    assert weather.humidity_pct == 62.0


def test_read_weather_without_humidity(tmp_path):
    file_path = tmp_path / "weather.json"

    data = {
        "city": "Subotica",
        "temperature_c": 10,
        "condition": "Kiša",
    }

    file_path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    weather = read_weather(file_path)

    assert weather.city == "Subotica"
    assert weather.humidity_pct is None


# --------------------------------------------------
# read_weather() – greške pri čitanju
# --------------------------------------------------

def test_read_weather_file_not_found(tmp_path):
    file_path = tmp_path / "missing.json"

    with pytest.raises(WeatherReadError):
        read_weather(file_path)


def test_read_weather_invalid_json(tmp_path):
    file_path = tmp_path / "weather.json"

    file_path.write_text(
        '{"city": "Beograd", invalid}',
        encoding="utf-8",
    )

    with pytest.raises(WeatherReadError) as exc_info:
        read_weather(file_path)

    assert "Neispravan JSON" in str(exc_info.value)


def test_read_weather_invalid_encoding(tmp_path):
    file_path = tmp_path / "weather.json"

    file_path.write_bytes(b"\xff\xfe\xfa")

    with pytest.raises(WeatherReadError) as exc_info:
        read_weather(file_path)

    assert "kodiranje" in str(exc_info.value)


def test_read_weather_invalid_schema(tmp_path):
    file_path = tmp_path / "weather.json"

    data = {
        "city": "Beograd",
        "temperature_c": -300,
        "condition": "Vedro",
    }

    file_path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    with pytest.raises(WeatherSchemaError):
        read_weather(file_path)


def test_read_weather_strict_keys_false(tmp_path):
    file_path = tmp_path / "weather.json"

    data = VALID_DATA.copy()
    data["wind_speed"] = 15

    file_path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    weather = read_weather(file_path, strict_keys=False)

    assert weather.city == "Beograd"


# --------------------------------------------------
# Imutabilnost WeatherData objekta
# --------------------------------------------------

def test_weather_data_is_immutable():
    weather = WeatherData.from_dict(VALID_DATA)

    with pytest.raises(FrozenInstanceError):
        setattr(weather, "city", "Novi Sad")
