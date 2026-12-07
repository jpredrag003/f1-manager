# tests/fuel_test.py

from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from modules.fuel import (
    FuelResult,
    calculate_fuel,
    _validate_laps,
    _to_decimal,
    _validate_fuel_values,
    _validate_track,
    _format_fuel,
    _display_result,
    _read_integer,
    _read_decimal,
    _read_positive_laps,
    _read_positive_decimal,
    _read_reserve,
    fuel,
)


# ==================================================
# FUEL RESULT TESTS
# ==================================================

def test_fuel_result_valid():
    result = FuelResult(
        Decimal("100"),
        Decimal("20"),
        True,
    )

    assert result.total_fuel == Decimal("100")
    assert result.remaining_fuel == Decimal("20")
    assert result.sufficient is True


def test_fuel_result_insufficient():
    result = FuelResult(
        Decimal("100"),
        Decimal("-20"),
        False,
    )

    assert result.shortage == Decimal("20")
    assert result.sufficient is False


def test_fuel_result_zero_remaining():
    result = FuelResult(
        Decimal("100"),
        Decimal("0"),
        True,
    )

    assert result.shortage == Decimal("0")


@pytest.mark.parametrize(
    "total, remaining, sufficient",
    [
        (100, Decimal("10"), True),
        (Decimal("100"), 10, True),
        (Decimal("100"), Decimal("10"), 1),
        (Decimal("NaN"), Decimal("10"), True),
        (Decimal("100"), Decimal("Infinity"), True),
        (Decimal("-1"), Decimal("10"), True),
        (Decimal("100"), Decimal("-10"), True),
    ],
)
def test_fuel_result_invalid(total, remaining, sufficient):
    with pytest.raises((TypeError, ValueError)):
        FuelResult(total, remaining, sufficient)


# ==================================================
# LAP VALIDATION TESTS
# ==================================================

@pytest.mark.parametrize(
    "laps",
    [1, 10, 100, 100000],
)
def test_validate_laps_valid(laps):
    _validate_laps(laps)


@pytest.mark.parametrize(
    "laps",
    [0, -1, 100001, -100],
)
def test_validate_laps_invalid_value(laps):
    with pytest.raises(ValueError):
        _validate_laps(laps)


@pytest.mark.parametrize(
    "laps",
    [True, False, 1.5, "10", None],
)
def test_validate_laps_invalid_type(laps):
    with pytest.raises(TypeError):
        _validate_laps(laps)


# ==================================================
# DECIMAL CONVERSION TESTS
# ==================================================

@pytest.mark.parametrize(
    "value, expected",
    [
        (10, Decimal("10")),
        (10.5, Decimal("10.5")),
        (10.0, Decimal("10.0")),
        (Decimal("15.25"), Decimal("15.25")),
    ],
)
def test_to_decimal_valid(value, expected):
    assert _to_decimal(value, "Test") == expected


@pytest.mark.parametrize(
    "value",
    [True, False, "10", None, [], {}],
)
def test_to_decimal_invalid_type(value):
    with pytest.raises(TypeError):
        _to_decimal(value, "Test")


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_to_decimal_non_finite(value):
    with pytest.raises(ValueError):
        _to_decimal(value, "Test")


# ==================================================
# FUEL VALUE VALIDATION TESTS
# ==================================================

def test_validate_fuel_values_valid():
    _validate_fuel_values(
        Decimal("2.5"),
        Decimal("100"),
        Decimal("10"),
    )


@pytest.mark.parametrize(
    "fuel_rate, capacity, reserve",
    [
        (Decimal("0"), Decimal("100"), Decimal("10")),
        (Decimal("-1"), Decimal("100"), Decimal("10")),
        (Decimal("1000001"), Decimal("100"), Decimal("10")),
        (Decimal("2"), Decimal("0"), Decimal("10")),
        (Decimal("2"), Decimal("-1"), Decimal("10")),
        (Decimal("2"), Decimal("1000001"), Decimal("10")),
        (Decimal("2"), Decimal("100"), Decimal("-1")),
        (Decimal("2"), Decimal("100"), Decimal("101")),
    ],
)
def test_validate_fuel_values_invalid(
    fuel_rate,
    capacity,
    reserve,
):
    with pytest.raises(ValueError):
        _validate_fuel_values(
            fuel_rate,
            capacity,
            reserve,
        )


# ==================================================
# TRACK VALIDATION TESTS
# ==================================================

@pytest.mark.parametrize(
    "track, expected",
    [
        ("Monza", "Monza"),
        (" Silverstone ", "Silverstone"),
        ("Spa-Francorchamps", "Spa-Francorchamps"),
    ],
)
def test_validate_track_valid(track, expected):
    assert _validate_track(track) == expected


@pytest.mark.parametrize(
    "track",
    ["", "   ", "\n\t"],
)
def test_validate_track_empty(track):
    with pytest.raises(ValueError):
        _validate_track(track)


@pytest.mark.parametrize(
    "track",
    [None, 123, 10.5, True],
)
def test_validate_track_invalid_type(track):
    with pytest.raises(TypeError):
        _validate_track(track)


# ==================================================
# FUEL CALCULATION TESTS
# ==================================================

def test_calculate_fuel_normal():
    result = calculate_fuel(
        laps=50,
        fuel_per_lap=2,
        capacity=120,
        reserve=10,
    )

    assert result.total_fuel == Decimal("110.0")
    assert result.remaining_fuel == Decimal("10.0")
    assert result.sufficient is True


def test_calculate_fuel_insufficient():
    result = calculate_fuel(
        laps=50,
        fuel_per_lap=3,
        capacity=100,
        reserve=10,
    )

    assert result.total_fuel == Decimal("165.0")
    assert result.remaining_fuel == Decimal("-65.0")
    assert result.shortage == Decimal("65.0")
    assert result.sufficient is False


def test_calculate_fuel_zero_reserve():
    result = calculate_fuel(
        laps=10,
        fuel_per_lap=2,
        capacity=25,
        reserve=0,
    )

    assert result.total_fuel == Decimal("20")
    assert result.remaining_fuel == Decimal("5")
    assert result.sufficient is True


def test_calculate_fuel_maximum_reserve():
    result = calculate_fuel(
        laps=10,
        fuel_per_lap=2,
        capacity=50,
        reserve=100,
    )

    assert result.total_fuel == Decimal("40")
    assert result.remaining_fuel == Decimal("10")


def test_calculate_fuel_exact_capacity():
    result = calculate_fuel(
        laps=10,
        fuel_per_lap=2,
        capacity=22,
        reserve=10,
    )

    assert result.remaining_fuel == Decimal("0.0")
    assert result.sufficient is True


def test_calculate_fuel_float_inputs():
    result = calculate_fuel(
        laps=10,
        fuel_per_lap=2.5,
        capacity=30.0,
        reserve=10.0,
    )

    assert result.total_fuel == Decimal("27.50")
    assert result.remaining_fuel == Decimal("2.50")


@pytest.mark.parametrize(
    "laps, rate, capacity, reserve, exception",
    [
        (0, 2, 100, 10, ValueError),
        (10, 0, 100, 10, ValueError),
        (10, 2, 0, 10, ValueError),
        (10, 2, 100, 101, ValueError),
        (True, 2, 100, 10, TypeError),
        (10, True, 100, 10, TypeError),
        (10, 2, True, 10, TypeError),
        (10, 2, 100, True, TypeError),
        (10, float("inf"), 100, 10, ValueError),
        (10, float("nan"), 100, 10, ValueError),
    ],
)
def test_calculate_fuel_invalid_inputs(
    laps,
    rate,
    capacity,
    reserve,
    exception,
):
    with pytest.raises(exception):
        calculate_fuel(
            laps,
            rate,
            capacity,
            reserve,
        )


def test_calculate_fuel_maximum_values():
    result = calculate_fuel(
        laps=100000,
        fuel_per_lap=1000000,
        capacity=1000000,
        reserve=100,
    )

    assert result.total_fuel == Decimal("200000000000")
    assert result.remaining_fuel == Decimal("-199999000000")
    assert result.shortage == Decimal("199999000000")
    assert result.sufficient is False


# ==================================================
# DISPLAY FORMATTING TESTS
# ==================================================

@pytest.mark.parametrize(
    "value, expected",
    [
        (Decimal("10"), "10.00"),
        (Decimal("10.1"), "10.10"),
        (Decimal("10.125"), "10.13"),
        (Decimal("10.124"), "10.12"),
        (Decimal("0"), "0.00"),
        (Decimal("-10.555"), "-10.56"),
    ],
)
def test_format_fuel(value, expected):
    assert _format_fuel(value) == expected


@pytest.mark.parametrize(
    "value",
    [10, 10.5, "10"],
)
def test_format_fuel_invalid_type(value):
    with pytest.raises(TypeError):
        _format_fuel(value)


@pytest.mark.parametrize(
    "value",
    [Decimal("NaN"), Decimal("Infinity")],
)
def test_format_fuel_non_finite(value):
    with pytest.raises(ValueError):
        _format_fuel(value)


# ==================================================
# DISPLAY RESULT TESTS
# ==================================================

def test_display_result_sufficient(capsys):
    result = FuelResult(
        Decimal("100"),
        Decimal("20"),
        True,
    )

    _display_result(result)

    output = capsys.readouterr().out

    assert "FUEL REPORT" in output
    assert "Total fuel required: 100.00 kg" in output
    assert "Remaining fuel: 20.00 kg" in output
    assert "Fuel status: SUFFICIENT" in output


def test_display_result_insufficient(capsys):
    result = FuelResult(
        Decimal("100"),
        Decimal("-20"),
        False,
    )

    _display_result(result)

    output = capsys.readouterr().out

    assert "INSUFFICIENT" in output
    assert "20.00 kg needed" in output


def test_display_result_invalid_type():
    with pytest.raises(TypeError):
        _display_result("invalid")  # type: ignore[arg-type]


# ==================================================
# INPUT FUNCTION TESTS
# ==================================================

def test_read_integer_valid(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "25",
    )

    assert _read_integer("Enter: ") == 25


def test_read_integer_retries(monkeypatch, capsys):
    inputs = iter(["abc", "", "25"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    assert _read_integer("Enter: ") == 25

    output = capsys.readouterr().out

    assert output.count(
        "Please enter a valid integer."
    ) == 2


def test_read_decimal_valid(monkeypatch):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "12.50",
    )

    assert _read_decimal("Enter: ") == Decimal("12.50")


def test_read_decimal_retries(monkeypatch, capsys):
    inputs = iter([
        "abc",
        "NaN",
        "Infinity",
        "12.5",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    assert _read_decimal("Enter: ") == Decimal("12.5")

    output = capsys.readouterr().out

    assert output.count(
        "Please enter a valid finite number."
    ) == 3


# ==================================================
# POSITIVE INPUT TESTS
# ==================================================

def test_read_positive_laps(monkeypatch):
    inputs = iter(["0", "-5", "20"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    assert _read_positive_laps("Monza") == 20


def test_read_positive_decimal(monkeypatch):
    inputs = iter(["0", "-2", "5.5"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    assert _read_positive_decimal(
        "Fuel: ",
        "Fuel consumption",
    ) == Decimal("5.5")


def test_read_reserve(monkeypatch):
    inputs = iter(["-1", "101", "15"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    assert _read_reserve() == Decimal("15")


# ==================================================
# MAIN FUEL FUNCTION TESTS
# ==================================================

def test_fuel_complete_execution(monkeypatch, capsys):
    inputs = iter([
        "50",
        "2",
        "120",
        "10",
    ])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = fuel("Monza")

    assert isinstance(result, FuelResult)
    assert result.total_fuel == Decimal("110.0")
    assert result.remaining_fuel == Decimal("10.0")
    assert result.sufficient is True

    output = capsys.readouterr().out

    assert "FUEL MANAGEMENT" in output
    assert "FUEL REPORT" in output
    assert "SUFFICIENT" in output


def test_fuel_invalid_track():
    with pytest.raises(ValueError):
        fuel("   ")


def test_fuel_track_type_error():
    with pytest.raises(TypeError):
        fuel(123)  # type: ignore[arg-type]


# ==================================================
# IMMUTABILITY TESTS
# ==================================================

def test_fuel_result_is_immutable():
    result = FuelResult(
        Decimal("100"),
        Decimal("20"),
        True,
    )

    with pytest.raises(FrozenInstanceError):
        setattr(
            result,
            "total_fuel",
            Decimal("200"),
        )


# ==================================================
# FINAL TEST
# ==================================================

def test_calculate_fuel_returns_fuel_result():
    result = calculate_fuel(
        laps=20,
        fuel_per_lap=Decimal("2.5"),
        capacity=Decimal("60"),
        reserve=Decimal("10"),
    )

    assert isinstance(result, FuelResult)
    assert result.total_fuel == Decimal("55.00")
    assert result.remaining_fuel == Decimal("5.00")
    assert result.sufficient is True
