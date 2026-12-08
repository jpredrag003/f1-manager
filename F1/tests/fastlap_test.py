# tests/fastlap_test.py


import pytest
from typing import cast
from collections.abc import Mapping
from modules.fastlap import (
    MIN_LAP_TIME,
    MAX_LAP_TIME,
    RandomInt,
    validate_drivers,
    validate_results,
    fastlap,
    display_fastlap,
)

# ==================================================
# VALIDATE DRIVERS
# ==================================================

def test_validate_drivers_accepts_valid_names():
    drivers = [
        "Max Verstappen",
        "Lewis Hamilton",
        "Charles Leclerc",
    ]

    assert validate_drivers(drivers) is None


@pytest.mark.parametrize(
    "drivers",
    [
        [],
        ["Max", "max", "Charles"],
        ["Max", "", "Charles"],
        ["Max", 123, "Charles"],
    ],
)
def test_validate_drivers_rejects_invalid_names(drivers):
    with pytest.raises((TypeError, ValueError)):
        validate_drivers(drivers)


# ==================================================
# VALIDATE RESULTS
# ==================================================

def test_validate_results_accepts_valid_results():
    results = {
        "Max Verstappen": 85,
        "Lewis Hamilton": 88,
        "Charles Leclerc": 82,
    }

    assert validate_results(results) is None


def test_validate_results_rejects_non_mapping():
    invalid_results = cast(
        Mapping[str, int],
        ["Max", 85],
    )

    with pytest.raises(TypeError):
        validate_results(invalid_results)


def test_validate_results_rejects_empty_mapping():
    with pytest.raises(ValueError):
        validate_results({})


@pytest.mark.parametrize(
    "results",
    [
        {123: 85},
        {"": 85},
        {"   ": 85},
        {"Max": 85, " max ": 88},
    ],
)
def test_validate_results_rejects_invalid_driver_names(results):
    with pytest.raises((TypeError, ValueError)):
        validate_results(results)


@pytest.mark.parametrize(
    "lap_time",
    [
        True,
        False,
        85.5,
        "85",
        None,
    ],
)
def test_validate_results_rejects_non_integer_lap_times(lap_time):
    with pytest.raises(TypeError):
        validate_results({"Max Verstappen": lap_time})


@pytest.mark.parametrize(
    "lap_time",
    [
        MIN_LAP_TIME - 1,
        MAX_LAP_TIME + 1,
    ],
)
def test_validate_results_rejects_out_of_range_lap_times(lap_time):
    with pytest.raises(ValueError):
        validate_results({"Max Verstappen": lap_time})


# ==================================================
# FASTLAP SIMULATION
# ==================================================

def test_fastlap_returns_results_for_all_drivers():
    drivers = [
        "Max Verstappen",
        "Lewis Hamilton",
        "Charles Leclerc",
    ]

    results = fastlap(
        drivers,
        randint=lambda minimum, maximum: 85,
    )

    assert results == {
        "Max Verstappen": 85,
        "Lewis Hamilton": 85,
        "Charles Leclerc": 85,
    }


def test_fastlap_uses_injected_random_generator():
    generated_times = iter([80, 90, 95])

    results = fastlap(
        ["Max", "Lewis", "Charles"],
        randint=lambda minimum, maximum: next(generated_times),
    )

    assert list(results.values()) == [80, 90, 95]


def test_fastlap_rejects_non_callable_generator():
    invalid_generator = cast(
        RandomInt,
        123,
    )

    with pytest.raises(TypeError):
        fastlap(
            ["Max", "Lewis", "Charles"],
            randint=invalid_generator,
        )


@pytest.mark.parametrize(
    "generated_time",
    [
        True,
        False,
        85.5,
        "85",
        None,
    ],
)
def test_fastlap_rejects_non_integer_generated_times(generated_time):
    with pytest.raises(TypeError):
        fastlap(
            ["Max", "Lewis", "Charles"],
            randint=lambda minimum, maximum: generated_time,
        )


@pytest.mark.parametrize(
    "generated_time",
    [
        MIN_LAP_TIME - 1,
        MAX_LAP_TIME + 1,
    ],
)
def test_fastlap_rejects_out_of_range_generated_times(generated_time):
    with pytest.raises(ValueError):
        fastlap(
            ["Max", "Lewis", "Charles"],
            randint=lambda minimum, maximum: generated_time,
        )


# ==================================================
# DISPLAY FASTLAP
# ==================================================

def test_display_fastlap_outputs_results(capsys):
    results = {
        "Lewis Hamilton": 88,
        "Max Verstappen": 82,
        "Charles Leclerc": 85,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert "BEST LAP RESULTS" in output
    assert "Max Verstappen" in output
    assert "Lewis Hamilton" in output
    assert "Charles Leclerc" in output
    assert "82 s" in output
    assert "85 s" in output
    assert "88 s" in output


def test_display_fastlap_sorts_by_lap_time(capsys):
    results = {
        "Lewis Hamilton": 90,
        "Charles Leclerc": 85,
        "Max Verstappen": 80,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert (
        output.index("Max Verstappen")
        < output.index("Charles Leclerc")
        < output.index("Lewis Hamilton")
    )


def test_display_fastlap_rejects_invalid_results():
    with pytest.raises(ValueError):
        display_fastlap({})
