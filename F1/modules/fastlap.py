# modules/fastlap.py

from __future__ import annotations

import random

from collections.abc import Callable, Mapping, Sequence
from typing import Final, TypeAlias


# ==================================================
# CONFIGURATION
# ==================================================

MIN_LAP_TIME: Final[int] = 72
MAX_LAP_TIME: Final[int] = 100

RandomInt: TypeAlias = Callable[[int, int], int]
LapResults: TypeAlias = dict[str, int]


# ==================================================
# VALIDATION
# ==================================================

def validate_drivers(
    drivers: Sequence[str],
) -> None:
    """Validate driver collection."""

    if isinstance(drivers, (str, bytes)):
        raise TypeError(
            "Drivers must be a sequence of driver names."
        )

    if not isinstance(drivers, Sequence):
        raise TypeError(
            "Drivers must be a sequence."
        )

    if not drivers:
        raise ValueError(
            "Driver list cannot be empty."
        )

    if not all(
        isinstance(driver, str) and driver.strip()
        for driver in drivers
    ):
        raise ValueError(
            "Driver names must be non-empty strings."
        )

    normalized = [
        driver.strip().casefold()
        for driver in drivers
    ]

    if len(set(normalized)) != len(normalized):
        raise ValueError(
            "Driver names must be unique."
        )


def validate_results(
    results: Mapping[str, int],
) -> None:
    """Validate lap simulation results."""

    if not isinstance(results, Mapping):
        raise TypeError(
            "Results must be a mapping."
        )

    if not results:
        raise ValueError(
            "Lap results cannot be empty."
        )

    normalized_names: set[str] = set()

    for driver, lap_time in results.items():

        if not isinstance(driver, str):
            raise TypeError(
                "Driver names must be strings."
            )

        if not driver.strip():
            raise ValueError(
                "Driver names cannot be empty."
            )

        normalized_name = driver.strip().casefold()

        if normalized_name in normalized_names:
            raise ValueError(
                "Driver names must be unique."
            )

        normalized_names.add(normalized_name)

        if isinstance(lap_time, bool) or not isinstance(lap_time, int):
            raise TypeError(
                "Lap times must be integers."
            )

        if not MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME:
            raise ValueError(
                f"Lap time must be between "
                f"{MIN_LAP_TIME} and {MAX_LAP_TIME}."
            )


# ==================================================
# SIMULATION
# ==================================================

def fastlap(
    drivers: Sequence[str],
    *,
    randint: RandomInt = random.randint,
) -> LapResults:
    """
    Simulate lap times for all drivers.

    Random generator injection enables deterministic testing.
    """

    validate_drivers(drivers)

    if not callable(randint):
        raise TypeError(
            "randint must be callable."
        )

    results: LapResults = {}

    for driver in drivers:

        normalized_driver = driver.strip()

        lap_time = randint(
            MIN_LAP_TIME,
            MAX_LAP_TIME,
        )

        if isinstance(lap_time, bool) or not isinstance(lap_time, int):
            raise TypeError(
                "Random generator must return an integer."
            )

        if not MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME:
            raise ValueError(
                "Random generator returned an invalid lap time."
            )

        results[normalized_driver] = lap_time

    validate_results(results)

    return results


# ==================================================
# PRESENTATION
# ==================================================

def display_fastlap(
    results: Mapping[str, int],
) -> None:
    """Display validated lap results."""

    validate_results(results)

    table_width = 50

    print("\n" + "=" * table_width)
    print("BEST LAP RESULTS".center(table_width))
    print("=" * table_width)

    print(
        f"{'DRIVER':<30}{'LAP TIME':>15}"
    )

    print("-" * table_width)

    for driver, lap_time in sorted(
        results.items(),
        key=lambda item: (
            item[1],
            item[0].casefold(),
        ),
    ):

        print(
            f"{driver:<30}{lap_time:>12} s"
        )

    print("=" * table_width)




