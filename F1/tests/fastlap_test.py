# tests/fastlap_test.py

from collections.abc import Sequence
from typing import cast

import pytest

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

def test_validate_drivers_valid():
    drivers = ["Hamilton", "Verstappen", "Leclerc"]

    assert validate_drivers(drivers) is None


def test_validate_drivers_single_driver():
    assert validate_drivers(["Hamilton"]) is None


def test_validate_drivers_rejects_string():
    with pytest.raises(TypeError):
        validate_drivers(cast(Sequence[str], "Hamilton"))


def test_validate_drivers_rejects_bytes():
    with pytest.raises(TypeError):
        validate_drivers(cast(Sequence[str], b"Hamilton"))


def test_validate_drivers_rejects_non_sequence():
    with pytest.raises(TypeError):
        validate_drivers(cast(Sequence[str], 123))


def test_validate_drivers_rejects_empty_list():
    with pytest.raises(ValueError, match="cannot be empty"):
        validate_drivers([])


@pytest.mark.parametrize(
    "drivers",
    [
        [""],
        ["   "],
        ["Hamilton", ""],
        ["Hamilton", "   "],
        ["Hamilton", 123],
        ["Hamilton", None],
    ],
)
def test_validate_drivers_rejects_invalid_names(drivers):
    with pytest.raises(ValueError):
        validate_drivers(cast(Sequence[str], drivers))


@pytest.mark.parametrize(
    "drivers",
    [
        ["Hamilton", "Hamilton"],
        ["Hamilton", "hamilton"],
        ["Hamilton", " HAMILTON "],
        ["Leclerc", "leclerc"],
    ],
)
def test_validate_drivers_rejects_duplicates(drivers):
    with pytest.raises(ValueError, match="unique"):
        validate_drivers(drivers)


# ==================================================
# VALIDATE RESULTS
# ==================================================

def test_validate_results_valid():
    results = {
        "Hamilton": 82,
        "Verstappen": 79,
        "Leclerc": 85,
    }

    assert validate_results(results) is None


def test_validate_results_accepts_boundary_values():
    results = {
        "Hamilton": MIN_LAP_TIME,
        "Verstappen": MAX_LAP_TIME,
    }

    assert validate_results(results) is None


def test_validate_results_rejects_non_mapping():
    with pytest.raises(TypeError, match="mapping"):
        validate_results(cast(dict[str, int], ["Hamilton", 82]))


def test_validate_results_rejects_empty_mapping():
    with pytest.raises(ValueError, match="empty"):
        validate_results({})


def test_validate_results_rejects_non_string_driver():
    with pytest.raises(TypeError, match="strings"):
        validate_results(cast(dict[str, int], {123: 82}))


def test_validate_results_rejects_empty_driver_name():
    with pytest.raises(ValueError, match="empty"):
        validate_results({"   ": 82})


def test_validate_results_rejects_duplicate_names():
    results = {
        "Hamilton": 82,
        " hamilton ": 83,
    }

    with pytest.raises(ValueError, match="unique"):
        validate_results(results)


@pytest.mark.parametrize(
    "lap_time",
    [
        True,
        False,
        82.5,
        "82",
        None,
    ],
)
def test_validate_results_rejects_non_integer_lap_times(lap_time):
    results = cast(dict[str, int], {"Hamilton": lap_time})

    with pytest.raises(TypeError, match="integers"):
        validate_results(results)


@pytest.mark.parametrize(
    "lap_time",
    [
        MIN_LAP_TIME - 1,
        MAX_LAP_TIME + 1,
    ],
)
def test_validate_results_rejects_out_of_range_lap_times(lap_time):
    with pytest.raises(ValueError, match="between"):
        validate_results({"Hamilton": lap_time})


# ==================================================
# FASTLAP SIMULATION
# ==================================================

def test_fastlap_returns_results():
    drivers = ["Hamilton", "Verstappen"]

    results = fastlap(
        drivers,
        randint=lambda minimum, maximum: 80,
    )

    assert results == {
        "Hamilton": 80,
        "Verstappen": 80,
    }


def test_fastlap_uses_injected_random_generator():
    generated_times = iter([78, 82, 85])

    results = fastlap(
        ["Hamilton", "Verstappen", "Leclerc"],
        randint=lambda minimum, maximum: next(generated_times),
    )

    assert results == {
        "Hamilton": 78,
        "Verstappen": 82,
        "Leclerc": 85,
    }


def test_fastlap_normalizes_driver_names():
    results = fastlap(
        [" Hamilton ", " Verstappen "],
        randint=lambda minimum, maximum: 80,
    )

    assert results == {
        "Hamilton": 80,
        "Verstappen": 80,
    }


def test_fastlap_accepts_minimum_lap_time():
    results = fastlap(
        ["Hamilton"],
        randint=lambda minimum, maximum: minimum,
    )

    assert results["Hamilton"] == MIN_LAP_TIME


def test_fastlap_accepts_maximum_lap_time():
    results = fastlap(
        ["Hamilton"],
        randint=lambda minimum, maximum: maximum,
    )

    assert results["Hamilton"] == MAX_LAP_TIME


def test_fastlap_rejects_non_callable_randint():
    with pytest.raises(TypeError, match="callable"):
        fastlap(
            ["Hamilton"],
            randint=cast("RandomInt", 123),
        )


@pytest.mark.parametrize(
    "invalid_result",
    [
        True,
        False,
        80.5,
        "80",
        None,
    ],
)
def test_fastlap_rejects_non_integer_random_result(invalid_result):
    with pytest.raises(TypeError, match="integer"):
        fastlap(
            ["Hamilton"],
            randint=lambda minimum, maximum: cast(int, invalid_result),
        )


@pytest.mark.parametrize(
    "invalid_result",
    [
        MIN_LAP_TIME - 1,
        MAX_LAP_TIME + 1,
    ],
)
def test_fastlap_rejects_invalid_random_result(invalid_result):
    with pytest.raises(ValueError, match="invalid lap time"):
        fastlap(
            ["Hamilton"],
            randint=lambda minimum, maximum: invalid_result,
        )


# ==================================================
# DISPLAY FASTLAP
# ==================================================

def test_display_fastlap_output(capsys):
    results = {
        "Hamilton": 82,
        "Verstappen": 78,
        "Leclerc": 85,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert "BEST LAP RESULTS" in output
    assert "DRIVER" in output
    assert "LAP TIME" in output

    assert "Hamilton" in output
    assert "Verstappen" in output
    assert "Leclerc" in output


def test_display_fastlap_sorts_by_lap_time(capsys):
    results = {
        "Hamilton": 85,
        "Verstappen": 78,
        "Leclerc": 82,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert (
        output.index("Verstappen")
        < output.index("Leclerc")
        < output.index("Hamilton")
    )


def test_display_fastlap_sorts_equal_times_alphabetically(capsys):
    results = {
        "Verstappen": 80,
        "Hamilton": 80,
        "Leclerc": 80,
    }

    display_fastlap(results)

    output = capsys.readouterr().out

    assert (
        output.index("Hamilton")
        < output.index("Leclerc")
        < output.index("Verstappen")
    )


def test_display_fastlap_rejects_invalid_results(capsys):
    with pytest.raises(ValueError):
        display_fastlap({})

    assert capsys.readouterr().out == ""

