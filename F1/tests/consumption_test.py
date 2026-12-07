# tests/consumption_test.py

import math
import pytest

from typing import cast

from modules.consumption import (
    RandomGenerator,
    MIN_CONSUMPTION,
    MAX_CONSUMPTION,
    DECIMAL_PLACES,
    VALIDATION_ERROR,
    RNG_ERROR,
    simulate_consumption,
    display_consumption,
    consumption,
)


# ==================================================
# MOCK RANDOM GENERATOR
# ==================================================

class MockRandomGenerator:
    """Deterministic random generator for testing."""

    def __init__(self, values):
        self.values = iter(values)
        self.calls = []

    def uniform(self, a, b):
        self.calls.append((a, b))
        return next(self.values)


# ==================================================
# DRIVER VALIDATION TESTS
# ==================================================

@pytest.mark.parametrize(
    "drivers",
    [
        [],
        (),
    ],
)
def test_empty_drivers(drivers):
    with pytest.raises(ValueError, match="Drivers"):
        simulate_consumption(drivers)


@pytest.mark.parametrize(
    "drivers",
    [
        "Marko",
        b"Marko",
        123,
        None,
        {"Marko", "Petar"},
    ],
)
def test_invalid_driver_sequence(drivers):
    with pytest.raises(TypeError, match="Drivers"):
        simulate_consumption(drivers)


@pytest.mark.parametrize(
    "drivers",
    [
        [""],
        ["   "],
        ["Marko", ""],
        ["Marko", None],
        ["Marko", 123],
        ["Marko", "   "],
    ],
)
def test_invalid_driver_names(drivers):
    with pytest.raises(ValueError, match="Drivers"):
        simulate_consumption(drivers)


@pytest.mark.parametrize(
    "drivers",
    [
        ["Marko", "Marko"],
        ["Marko", "marko"],
        ["Marko", " MARKO "],
        ["Petar", "PETAR"],
        ["Marko", "MaRkO"],
    ],
)
def test_duplicate_driver_names(drivers):
    with pytest.raises(ValueError, match="Drivers"):
        simulate_consumption(drivers)


def test_driver_names_are_stripped():
    rng = MockRandomGenerator([5.25, 6.50])

    result = simulate_consumption(
        [" Marko ", " Petar "],
        rng,
    )

    assert result == {
        "Marko": 5.25,
        "Petar": 6.50,
    }


def test_driver_names_preserve_original_case():
    rng = MockRandomGenerator([5.0, 6.0])

    result = simulate_consumption(
        ["mArKo", "PeTaR"],
        rng,
    )

    assert list(result.keys()) == [
        "mArKo",
        "PeTaR",
    ]


def test_invalid_drivers_do_not_call_rng():
    rng = MockRandomGenerator([5.0])

    with pytest.raises(ValueError):
        simulate_consumption([], rng)

    assert rng.calls == []


# ==================================================
# CONSUMPTION SIMULATION TESTS
# ==================================================

def test_simulate_consumption_success():
    rng = MockRandomGenerator([3.45, 7.89, 5.12])

    result = simulate_consumption(
        ["Marko", "Petar", "Jovan"],
        rng,
    )

    assert result == {
        "Marko": 3.45,
        "Petar": 7.89,
        "Jovan": 5.12,
    }


def test_simulation_returns_dictionary():
    rng = MockRandomGenerator([4.5])

    result = simulate_consumption(["Marko"], rng)

    assert isinstance(result, dict)


def test_simulation_uses_requested_range():
    rng = MockRandomGenerator([5.0])

    simulate_consumption(["Marko"], rng)

    assert rng.calls == [
        (MIN_CONSUMPTION, MAX_CONSUMPTION)
    ]


def test_simulation_calls_rng_once_per_driver():
    drivers = ["Marko", "Petar", "Jovan"]
    rng = MockRandomGenerator([2.0, 3.0, 4.0])

    simulate_consumption(drivers, rng)

    assert len(rng.calls) == len(drivers)


def test_simulation_rounds_to_two_decimal_places():
    rng = MockRandomGenerator([5.6789])

    result = simulate_consumption(["Marko"], rng)

    assert result["Marko"] == 5.68


def test_simulation_accepts_minimum_value():
    rng = MockRandomGenerator([MIN_CONSUMPTION])

    result = simulate_consumption(["Marko"], rng)

    assert result["Marko"] == MIN_CONSUMPTION


def test_simulation_accepts_maximum_value():
    rng = MockRandomGenerator([MAX_CONSUMPTION])

    result = simulate_consumption(["Marko"], rng)

    assert result["Marko"] == MAX_CONSUMPTION


def test_simulation_accepts_integer_values():
    rng = MockRandomGenerator([5, 7])

    result = simulate_consumption(
        ["Marko", "Petar"],
        rng,
    )

    assert result == {
        "Marko": 5.0,
        "Petar": 7.0,
    }


def test_simulation_preserves_driver_order():
    drivers = ["Marko", "Petar", "Jovan"]
    rng = MockRandomGenerator([2.0, 4.0, 6.0])

    result = simulate_consumption(drivers, rng)

    assert list(result.keys()) == drivers


def test_simulation_returns_float_values():
    rng = MockRandomGenerator([5, 6])

    result = simulate_consumption(
        ["Marko", "Petar"],
        rng,
    )

    assert all(
        isinstance(value, float)
        for value in result.values()
    )


def test_simulation_does_not_modify_input():
    drivers = [" Marko ", " Petar "]
    original = drivers.copy()

    rng = MockRandomGenerator([5.0, 6.0])

    simulate_consumption(drivers, rng)

    assert drivers == original


# ==================================================
# RANDOM GENERATOR VALIDATION TESTS
# ==================================================

@pytest.mark.parametrize(
    "value",
    [
        0,
        -1,
        10.01,
        100,
        -100,
        float("inf"),
        float("-inf"),
        float("nan"),
        True,
        False,
        None,
        "5.5",
        complex(5, 2),
    ],
)
def test_invalid_random_values(value):
    rng = MockRandomGenerator([value])

    with pytest.raises(ValueError, match="Random generator"):
        simulate_consumption(["Marko"], rng)


@pytest.mark.parametrize(
    "value",
    [
        MIN_CONSUMPTION,
        MAX_CONSUMPTION,
        5,
        5.5,
        1.01,
        9.99,
    ],
)
def test_valid_random_values(value):
    rng = MockRandomGenerator([value])

    result = simulate_consumption(["Marko"], rng)

    assert MIN_CONSUMPTION <= result["Marko"] <= MAX_CONSUMPTION


def test_rng_exception_is_propagated():
    class FailingRandomGenerator:
        def uniform(self, a, b):
            raise RuntimeError("RNG failure")

    with pytest.raises(RuntimeError, match="RNG failure"):
        simulate_consumption(
            ["Marko"],
            FailingRandomGenerator(),
        )


def test_rng_without_required_uniform_method():
    class InvalidRandomGenerator:
        pass

    invalid_rng = cast(
        RandomGenerator,
        InvalidRandomGenerator(),
    )

    with pytest.raises(AttributeError):
        simulate_consumption(
            ["Marko"],
            invalid_rng,
        )


def test_rng_exhausted_values():
    rng = MockRandomGenerator([5.0])

    with pytest.raises(StopIteration):
        simulate_consumption(
            ["Marko", "Petar"],
            rng,
        )


def test_rng_is_not_called_after_invalid_value():
    rng = MockRandomGenerator([
        5.0,
        100.0,
        6.0,
    ])

    with pytest.raises(ValueError, match="Random generator"):
        simulate_consumption(
            ["Marko", "Petar", "Jovan"],
            rng,
        )

    assert len(rng.calls) == 2


def test_rng_receives_correct_arguments_every_time():
    rng = MockRandomGenerator([2.0, 4.0, 6.0])

    simulate_consumption(
        ["Marko", "Petar", "Jovan"],
        rng,
    )

    assert all(
        call == (MIN_CONSUMPTION, MAX_CONSUMPTION)
        for call in rng.calls
    )


# ==================================================
# DISPLAY TESTS
# ==================================================

def test_display_consumption(capsys):
    results = {
        "Marko": 5.25,
        "Petar": 7.50,
    }

    display_consumption(results)

    captured = capsys.readouterr()

    assert "FUEL CONSUMPTION ANALYTICS" in captured.out
    assert "Marko" in captured.out
    assert "Petar" in captured.out
    assert "5.25 L/100km" in captured.out
    assert "7.50 L/100km" in captured.out


def test_display_consumption_empty_dictionary(capsys):
    display_consumption({})

    captured = capsys.readouterr()

    assert "FUEL CONSUMPTION ANALYTICS" in captured.out
    assert "-" * 40 in captured.out


def test_display_consumption_formatting(capsys):
    display_consumption({"Marko": 5.2})

    captured = capsys.readouterr()

    assert "5.20 L/100km" in captured.out


def test_display_consumption_integer_formatting(capsys):
    display_consumption({"Marko": 5})

    captured = capsys.readouterr()

    assert "5.00 L/100km" in captured.out


def test_display_consumption_preserves_order(capsys):
    display_consumption({
        "Marko": 5.0,
        "Petar": 6.0,
        "Jovan": 7.0,
    })

    output = capsys.readouterr().out

    assert (
        output.index("Marko")
        < output.index("Petar")
        < output.index("Jovan")
    )


def test_display_consumption_prints_newline(capsys):
    display_consumption({"Marko": 5.0})

    output = capsys.readouterr().out

    assert output.startswith("\n")
    assert output.endswith("\n")


# ==================================================
# PUBLIC API TESTS
# ==================================================

def test_consumption_returns_results(capsys):
    rng = MockRandomGenerator([4.25, 6.75])

    result = consumption(
        ["Marko", "Petar"],
        rng,
    )

    assert result == {
        "Marko": 4.25,
        "Petar": 6.75,
    }


def test_consumption_displays_results(capsys):
    rng = MockRandomGenerator([5.5])

    consumption(["Marko"], rng)

    captured = capsys.readouterr()

    assert "FUEL CONSUMPTION ANALYTICS" in captured.out
    assert "Marko" in captured.out
    assert "5.50 L/100km" in captured.out


def test_consumption_invalid_input_does_not_display(capsys):
    with pytest.raises(ValueError):
        consumption([])

    captured = capsys.readouterr()

    assert captured.out == ""


def test_consumption_propagates_rng_exception(capsys):
    class FailingRandomGenerator:
        def uniform(self, a, b):
            raise RuntimeError("RNG failure")

    with pytest.raises(RuntimeError):
        consumption(
            ["Marko"],
            FailingRandomGenerator(),
        )

    assert capsys.readouterr().out == ""


# ==================================================
# DETERMINISTIC AND EDGE CASE TESTS
# ==================================================

def test_multiple_drivers_preserve_order():
    drivers = ["Marko", "Petar", "Jovan"]
    rng = MockRandomGenerator([2.0, 4.0, 6.0])

    result = simulate_consumption(drivers, rng)

    assert list(result.keys()) == drivers


def test_default_rng():
    result = simulate_consumption(["Marko"])

    assert len(result) == 1
    assert MIN_CONSUMPTION <= result["Marko"] <= MAX_CONSUMPTION


def test_default_rng_multiple_drivers():
    drivers = ["Marko", "Petar", "Jovan"]

    result = simulate_consumption(drivers)

    assert list(result.keys()) == drivers

    assert all(
        MIN_CONSUMPTION <= value <= MAX_CONSUMPTION
        for value in result.values()
    )


def test_decimal_places_configuration():
    assert DECIMAL_PLACES == 2


def test_validation_error_message():
    with pytest.raises(ValueError) as exc_info:
        simulate_consumption([])

    assert str(exc_info.value) == VALIDATION_ERROR


def test_rng_error_message():
    rng = MockRandomGenerator([100])

    with pytest.raises(ValueError) as exc_info:
        simulate_consumption(["Marko"], rng)

    assert str(exc_info.value) == RNG_ERROR


# ==================================================
# CONFIGURATION AND CONTRACT TESTS
# ==================================================

def test_consumption_configuration():
    assert MIN_CONSUMPTION == 1.0
    assert MAX_CONSUMPTION == 10.0
    assert DECIMAL_PLACES == 2


def test_minimum_is_less_than_maximum():
    assert MIN_CONSUMPTION < MAX_CONSUMPTION


def test_random_generator_protocol():
    rng = MockRandomGenerator([5.0])

    assert callable(rng.uniform)


def test_public_functions_are_callable():
    assert callable(simulate_consumption)
    assert callable(display_consumption)
    assert callable(consumption)


def test_rounding_configuration_is_respected():
    rng = MockRandomGenerator([5.6789])

    result = simulate_consumption(["Marko"], rng)

    expected = round(5.6789, DECIMAL_PLACES)

    assert result["Marko"] == expected


def test_all_results_are_finite():
    rng = MockRandomGenerator([
        1.0,
        5.5,
        10.0,
    ])

    result = simulate_consumption(
        ["Marko", "Petar", "Jovan"],
        rng,
    )

    assert all(
        math.isfinite(value)
        for value in result.values()
    )

