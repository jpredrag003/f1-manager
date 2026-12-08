# tests/fastlap_test.py

from collections.abc import Callable, Mapping
from typing import TypeAlias

MIN_LAP_TIME = 60
MAX_LAP_TIME = 120

RandomInt: TypeAlias = Callable[[int, int], int]


def validate_drivers(drivers: list[str]) -> None:
    if not isinstance(drivers, list):
        raise TypeError("Drivers must be a list.")

    if not drivers:
        raise ValueError("Drivers list cannot be empty.")

    normalized_names = set()

    for driver in drivers:
        if not isinstance(driver, str):
            raise TypeError("Driver names must be strings.")

        if not driver.strip():
            raise ValueError("Driver names cannot be empty.")

        normalized_name = driver.strip().casefold()

        if normalized_name in normalized_names:
            raise ValueError("Driver names must be unique.")

        normalized_names.add(normalized_name)


def validate_results(results: Mapping[str, int]) -> None:
    if not isinstance(results, Mapping):
        raise TypeError("Results must be a mapping.")

    if not results:
        raise ValueError("Results cannot be empty.")

    normalized_names = set()

    for driver, lap_time in results.items():
        if not isinstance(driver, str):
            raise TypeError("Driver names must be strings.")

        if not driver.strip():
            raise ValueError("Driver names cannot be empty.")

        normalized_name = driver.strip().casefold()

        if normalized_name in normalized_names:
            raise ValueError("Driver names must be unique.")

        normalized_names.add(normalized_name)

        if isinstance(lap_time, bool) or not isinstance(lap_time, int):
            raise TypeError("Lap times must be integers.")

        if not MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME:
            raise ValueError("Lap time is outside the allowed range.")


import random


def fastlap(
    drivers: list[str],
    randint: RandomInt | None = None,
) -> dict[str, int]:

    validate_drivers(drivers)

    if randint is None:
        randint = random.randint

    if not callable(randint):
        raise TypeError("Random generator must be callable.")

    results = {}

    for driver in drivers:
        lap_time = randint(MIN_LAP_TIME, MAX_LAP_TIME)

        if isinstance(lap_time, bool) or not isinstance(lap_time, int):
            raise TypeError("Generated lap time must be an integer.")

        if not MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME:
            raise ValueError("Generated lap time is outside the allowed range.")

        results[driver] = lap_time

    return results


def display_fastlap(results: Mapping[str, int]) -> None:
    validate_results(results)

    print("\n========== BEST LAP RESULTS ==========")

    sorted_results = sorted(
        results.items(),
        key=lambda item: item[1],
    )

    for position, (driver, lap_time) in enumerate(
        sorted_results,
        start=1,
    ):
        print(f"{position}. {driver}: {lap_time} s")

    print("======================================\n")
