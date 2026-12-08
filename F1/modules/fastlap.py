# modules/fastlap.py

from __future__ import annotations

import random

from collections.abc import (
    Callable,
    Mapping,
    Sequence,
)

from typing import Final, TypeAlias

from modules.driver_validation import validate_driver_names


# ==================================================
# CONFIGURATION
# ==================================================

MIN_LAP_TIME: Final[float] = 0.001
MAX_LAP_TIME: Final[float] = 10000.0

RandomFloat: TypeAlias = Callable[[float, float], float]
LapResults: TypeAlias = dict[str, float]


# ==================================================
# VALIDATE DRIVERS
# ==================================================

def validate_drivers(
    drivers: Sequence[str],
) -> None:
    """Validate driver names."""

    validate_driver_names(drivers)


# ==================================================
# VALIDATE RESULTS
# ==================================================

def validate_results(
    results: Mapping[str, float],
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

        if isinstance(lap_time, bool) or not isinstance(
            lap_time,
            (int, float),
        ):
            raise TypeError(
                "Lap times must be numeric."
            )

        if not MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME:
            raise ValueError(
                f"Lap time must be between "
                f"{MIN_LAP_TIME} and {MAX_LAP_TIME}."
            )


# ==================================================
# FASTLAP SIMULATION
# ==================================================

def fastlap(
    drivers: Sequence[str],
    *,
    uniform: RandomFloat = random.uniform,
) -> LapResults:
    """Simulate lap times for all drivers."""

    validated_drivers = validate_driver_names(drivers)

    if not callable(uniform):
        raise TypeError(
            "uniform must be callable."
        )

    results: LapResults = {}

    for driver in validated_drivers:

        lap_time = uniform(
            MIN_LAP_TIME,
            MAX_LAP_TIME,
        )

        if isinstance(lap_time, bool) or not isinstance(
            lap_time,
            (int, float),
        ):
            raise TypeError(
                "Random generator must return a number."
            )

        if not MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME:
            raise ValueError(
                "Random generator returned an invalid lap time."
            )

        results[driver] = float(lap_time)

    validate_results(results)

    return results


# ==================================================
# DISPLAY FASTLAP
# ==================================================

def display_fastlap(
    results: Mapping[str, float],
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
            f"{driver:<30}{lap_time:>12.3f} s"
        )

    print("=" * table_width)
