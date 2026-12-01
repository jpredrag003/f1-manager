# module/consumption.py

from __future__ import annotations

import math
import random

from collections.abc import Sequence
from typing import Protocol


# ==================================================
# CONFIGURATION
# ==================================================

MIN_CONSUMPTION = 1.0
MAX_CONSUMPTION = 10.0
DECIMAL_PLACES = 2

VALIDATION_ERROR = (
    "Drivers must be a non-empty sequence "
    "of unique, non-empty strings."
)

RNG_ERROR = (
    "Random generator must return a finite "
    "numeric value within the requested range."
)


# ==================================================
# PROTOCOLS
# ==================================================

class RandomGenerator(Protocol):
    """Interface for random number generation."""

    def uniform(
        self,
        a: float,
        b: float,
    ) -> float:
        ...


# ==================================================
# VALIDATION
# ==================================================

def _validate_drivers(
    drivers: Sequence[str],
) -> None:
    """Validate driver names and ensure uniqueness."""

    if isinstance(drivers, (str, bytes)):
        raise TypeError(VALIDATION_ERROR)

    if not isinstance(drivers, Sequence):
        raise TypeError(VALIDATION_ERROR)

    if not drivers:
        raise ValueError(VALIDATION_ERROR)

    if not all(
        isinstance(driver, str) and driver.strip()
        for driver in drivers
    ):
        raise ValueError(VALIDATION_ERROR)

    normalized = [
        driver.strip().casefold()
        for driver in drivers
    ]

    if len(normalized) != len(set(normalized)):
        raise ValueError(VALIDATION_ERROR)


def _validate_consumption(
    value: object,
) -> float:
    """Validate and normalize generated consumption."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(RNG_ERROR)

    if not math.isfinite(value):
        raise ValueError(RNG_ERROR)

    if not MIN_CONSUMPTION <= value <= MAX_CONSUMPTION:
        raise ValueError(RNG_ERROR)

    return float(value)


# ==================================================
# SIMULATION
# ==================================================

def simulate_consumption(
    drivers: Sequence[str],
    rng: RandomGenerator | None = None,
) -> dict[str, float]:
    """Simulate fuel consumption for each driver."""

    _validate_drivers(drivers)

    generator = rng if rng is not None else random

    results: dict[str, float] = {}

    for driver in drivers:

        normalized_driver = driver.strip()

        raw_consumption = generator.uniform(
            MIN_CONSUMPTION,
            MAX_CONSUMPTION,
        )

        consumption_value = _validate_consumption(
            raw_consumption
        )

        results[normalized_driver] = round(
            consumption_value,
            DECIMAL_PLACES,
        )

    return results


# ==================================================
# DISPLAY
# ==================================================

def display_consumption(
    results: dict[str, float],
) -> None:
    """Display fuel consumption analytics."""

    print("\nFUEL CONSUMPTION ANALYTICS")
    print("-" * 40)

    for driver, value in results.items():

        print(
            f"{driver:<20} "
            f"{value:>6.2f} L/100km"
        )

    print("-" * 40)


# ==================================================
# PUBLIC API
# ==================================================

def consumption(
    drivers: Sequence[str],
    rng: RandomGenerator | None = None,
) -> dict[str, float]:
    """Simulate, display and return fuel consumption."""

    results = simulate_consumption(
        drivers=drivers,
        rng=rng,
    )

    display_consumption(results)

    return results


# ==================================================
# MODULE ENTRY POINT
# ==================================================

__all__ = [
    "RandomGenerator",
    "simulate_consumption",
    "display_consumption",
    "consumption",
]

