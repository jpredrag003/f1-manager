# tests/fastlap_test.py


import pytest

from unittest.mock import Mock

from modules.fastlap import (
    MIN_LAP_TIME,
    MAX_LAP_TIME,
    validate_drivers,
    validate_results,
    fastlap,
    display_fastlap,
)


# ==================================================
# VALIDATE DRIVERS
# ==================================================

def test_validate_drivers_accepts_valid_names():
    drivers = ["Hamilton", "Verstappen", "Leclerc"]

    assert validate_drivers(drivers) is None


@pytest.mark.parametrize(
    "drivers",
    [
        [],
        ["Hamilton", "hamilton"],
        ["Hamilton", " Hamilton "],
        ["   "],
    ],
)
def test_validate_drivers_rejects_invalid_names(drivers):
    with pytest.raises(ValueError):
        validate_drivers(drivers)


@pytest.mark.parametrize(
    "drivers",
    [
        None,
        "Hamilton",
        123,
    ],
)
def test_validate_drivers_rejects_invalid_types(drivers):
    with pytest.raises((TypeError, ValueError)):
        validate_drivers(drivers)


# ==================================================
# VALIDATE RESULTS
# ==================================================

def test_validate_results_accepts_valid_results():
    results = {
        "Hamilton": 85.5,
        "Verstappen": 82.3,
        "Leclerc": 87.1,
    }

    assert validate_results(results) is None


def test_validate_results_accepts_integer_lap_times():
    results = {
        "Hamilton": 85,
        "Verstappen": 82,
    }

    assert validate_results(results) is None


def test_validate_results_rejects_empty_results():
    with pytest.raises(ValueError):
        validate_results({})


def test_validate_results_rejects_non_mapping():
    with pytest.raises(TypeError):
        validate_results(["Hamilton", 85.5])  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "results",
    [
        {123: 85.5},
        {"": 85.5},
        {"   ": 85.5},
        {"Hamilton": True},
        {"Hamilton": "85.5"},
        {"Hamilton": None},
    ],
)
def test_validate_results_rejects_invalid_values(results):
    with pytest.raises((TypeError, ValueError)):
        validate_results(results)


@pytest.mark.parametrize(
    "lap_time",
    [
        MIN_LAP_TIME - 0.001,
        MAX_LAP_TIME + 0.001,
    ],
)
def test_validate_results_rejects_out_of_range_lap_times(
    lap_time,
):
    with pytest.raises(ValueError):
        validate_results({"Hamilton": lap_time})


def test_validate_results_rejects_duplicate_driver_names():
    results = {
        "Hamilton": 85.5,
        " hamilton ": 86.0,
    }

    with pytest.raises(ValueError):
        validate_results(results)


# ==================================================
# FASTLAP SIMULATION
# ==================================================

def test_fastlap_returns_results_for_all_drivers():
    drivers = ["Hamilton", "Verstappen", "Leclerc"]

    uniform = Mock(
        side_effect=[85.5, 82.3, 87.1]
    )

    results = fastlap(
        drivers,
        uniform=uniform,
    )

    assert results == {
        "Hamilton": 85.5,
        "Verstappen": 82.3,
        "Leclerc": 87.1,
    }

    assert uniform.call_count == 3


def test_fastlap_calls_uniform_with_correct_limits():
    uniform = Mock(return_value=85.5)

    fastlap(
        ["Hamilton"],
        uniform=uniform,
    )

    uniform.assert_called_once_with(
        MIN_LAP_TIME,
        MAX_LAP_TIME,
    )


def test_fastlap_returns_float_values():
    uniform = Mock(return_value=85)

    results = fastlap(
        ["Hamilton"],
        uniform=uniform,
    )

    assert results["Hamilton"] == 85.0
    assert isinstance(results["Hamilton"], float)


def test_fastlap_accepts_boundary_values():
    uniform = Mock(
        side_effect=[
            MIN_LAP_TIME,
            MAX_LAP_TIME,
        ]
    )

    results = fastlap(
        ["Hamilton", "Verstappen"],
        uniform=uniform,
    )

    assert results["Hamilton"] == MIN_LAP_TIME
    assert results["Verstappen"] == MAX_LAP_TIME


def test_fastlap_rejects_non_callable_uniform():
    with pytest.raises(TypeError):
        fastlap(
            ["Hamilton"],
            uniform=123,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    "generated_value",
    [
        True,
        False,
        "85.5",
        None,
    ],
)
def test_fastlap_rejects_non_numeric_generated_values(
    generated_value,
):
    uniform = Mock(return_value=generated_value)

    with pytest.raises(TypeError):
        fastlap(
            ["Hamilton"],
            uniform=uniform,
        )


@pytest.mark.parametrize(
    "generated_value",
    [
        MIN_LAP_TIME - 0.001,
        MAX_LAP_TIME + 0.001,
    ],
)
def test_fastlap_rejects_out_of_range_generated_values(
    generated_value,
):
    uniform = Mock(return_value=generated_value)

    with pytest.raises(ValueError):
        fastlap(
            ["Hamilton"],
            uniform=uniform,
        )


def test_fastlap_accepts_empty_driver_validation_behavior():
    with pytest.raises(ValueError):
        fastlap([], uniform=Mock())


# ==================================================
# DISPLAY FASTLAP
# ==================================================

def test_display_fastlap_prints_results(capsys):
    results = {
        "Hamilton": 85.5,
        "Verstappen": 82.3,
        "Leclerc": 87.1,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert "BEST LAP RESULTS" in output
    assert "DRIVER" in output
    assert "LAP TIME" in output
    assert "Hamilton" in output
    assert "Verstappen" in output
    assert "Leclerc" in output


def test_display_fastlap_sorts_results_by_lap_time(capsys):
    results = {
        "Hamilton": 85.5,
        "Verstappen": 82.3,
        "Leclerc": 87.1,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    verstappen_position = output.index("Verstappen")
    hamilton_position = output.index("Hamilton")
    leclerc_position = output.index("Leclerc")

    assert verstappen_position < hamilton_position
    assert hamilton_position < leclerc_position


def test_display_fastlap_sorts_equal_times_alphabetically(
    capsys,
):
    results = {
        "Verstappen": 85.5,
        "Hamilton": 85.5,
        "Leclerc": 85.5,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert (
        output.index("Hamilton")
        < output.index("Leclerc")
        < output.index("Verstappen")
    )


def test_display_fastlap_formats_lap_times_to_three_decimals(
    capsys,
):
    results = {
        "Hamilton": 85.12345,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert "85.123 s" in output


def test_display_fastlap_rejects_invalid_results():
    with pytest.raises(ValueError):
        display_fastlap({})


def test_display_fastlap_rejects_invalid_lap_time():
    with pytest.raises(ValueError):
        display_fastlap({
            "Hamilton": MAX_LAP_TIME + 1,
        })
