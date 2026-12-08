# testd/driver_validation_test.py

import pytest

from modules.driver_validation import (
    validate_driver_names,
)


def test_valid_driver_names():
    result = validate_driver_names([
        " Max Verstappen ",
        "Lewis Hamilton",
        "Charles Leclerc",
    ])

    assert result == (
        "Max Verstappen",
        "Lewis Hamilton",
        "Charles Leclerc",
    )


@pytest.mark.parametrize(
    "drivers",
    [
        [],
        (),
    ],
)
def test_empty_drivers(drivers):
    with pytest.raises(ValueError):
        validate_driver_names(drivers)


@pytest.mark.parametrize(
    "drivers",
    [
        "Max Verstappen",
        b"Max Verstappen",
        bytearray(b"Max"),
        None,
        123,
    ],
)
def test_invalid_collection_type(drivers):
    with pytest.raises(TypeError):
        validate_driver_names(drivers)


@pytest.mark.parametrize(
    "drivers",
    [
        ["Max", ""],
        ["Max", "   "],
        ["Max", None],
        ["Max", 123],
    ],
)
def test_invalid_driver_names(drivers):
    with pytest.raises(ValueError):
        validate_driver_names(drivers)


@pytest.mark.parametrize(
    "drivers",
    [
        ["Max", "max"],
        ["Max", " Max "],
        ["Lewis Hamilton", "LEWIS HAMILTON"],
    ],
)
def test_duplicate_driver_names(drivers):
    with pytest.raises(ValueError):
        validate_driver_names(drivers)


def test_preserves_order_and_casing():
    result = validate_driver_names([
        "  Max Verstappen ",
        "LEWIS HAMILTON",
        "Charles Leclerc",
    ])

    assert result == (
        "Max Verstappen",
        "LEWIS HAMILTON",
        "Charles Leclerc",
    )
