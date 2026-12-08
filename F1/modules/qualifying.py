# modules/qualifying.py

from __future__ import annotations

import math
from collections.abc import Callable

MIN_LAP_TIME = 0.001
MAX_LAP_TIME = 10000.0

MIN_LAPS = 1
MAX_LAPS = 100

InputFunction = Callable[[str], str]


def validate_track(track: object) -> str:
    if not isinstance(track, str) or not track.strip():
        raise ValueError("Track name cannot be empty.")

    return track.strip()


def validate_laps(laps: object) -> bool:
    if isinstance(laps, bool):
        return False

    if not isinstance(laps, int):
        return False

    return MIN_LAPS <= laps <= MAX_LAPS


def validate_lap_time(lap_time: object) -> bool:
    if isinstance(lap_time, bool):
        return False

    if not isinstance(lap_time, (int, float)):
        return False

    if not math.isfinite(lap_time):
        return False

    return MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME


def get_laps(
    track: str,
    input_function: InputFunction | None = None,
) -> int:
    track = validate_track(track)

    if input_function is None:
        input_function = input

    while True:
        try:
            laps_input = input_function(
                f"Enter number of laps for {track}: "
            )
            laps = int(laps_input)

        except (ValueError, TypeError):
            print("Please enter a valid integer.")
            continue

        if not validate_laps(laps):
            print(
                f"Enter a number between {MIN_LAPS} and {MAX_LAPS}."
            )
            continue

        return laps


def get_lap_time(
    lap_number: int,
    input_function: InputFunction | None = None,
) -> float:
    if input_function is None:
        input_function = input

    while True:
        try:
            lap_input = input_function(
                f"Enter lap time {lap_number}: "
            )
            lap_time = float(lap_input)

        except (ValueError, TypeError):
            print("Please enter a valid lap time.")
            continue

        if not validate_lap_time(lap_time):
            print(
                f"Lap time must be between "
                f"{MIN_LAP_TIME} and {MAX_LAP_TIME} seconds."
            )
            continue

        return float(lap_time)


def collect_lap_times(
    number_of_laps: int,
    input_function: InputFunction | None = None,
) -> list[float]:

    if not validate_laps(number_of_laps):
        raise ValueError("Invalid number of laps.")

    if input_function is None:
        input_function = input

    lap_times = []

    for lap_number in range(1, number_of_laps + 1):
        while True:
            try:
                lap_input = input_function(
                    f"Enter lap time {lap_number}: "
                )
                lap_time = float(lap_input)

            except (ValueError, TypeError):
                print("Please enter a valid lap time.")
                continue

            if not validate_lap_time(lap_time):
                print("Invalid lap time.")
                continue

            lap_times.append(float(lap_time))
            break

    return lap_times


def calculate_analytics(lap_times: list[float]) -> dict:

    if not lap_times:
        raise ValueError("At least one lap time is required.")

    if not isinstance(lap_times, list):
        raise ValueError("Lap times contain invalid values.")

    if not all(validate_lap_time(time) for time in lap_times):
        raise ValueError("Lap times contain invalid values.")

    fastest_time = min(lap_times)
    slowest_time = max(lap_times)
    average_time = sum(lap_times) / len(lap_times)

    fastest_lap = lap_times.index(fastest_time) + 1

    sorted_times = sorted(lap_times)

    filtered_times = [
        time for time in sorted_times
        if time < 70.0
    ]

    return {
        "total_laps": len(lap_times),
        "fastest_time": fastest_time,
        "fastest_lap": fastest_lap,
        "slowest_time": slowest_time,
        "average_time": average_time,
        "sorted_times": sorted_times,
        "filtered_times": filtered_times,
    }


def display_analytics(stats: dict) -> None:

    print("\n=============================================")
    print("QUALIFYING ANALYTICS")
    print("=============================================")

    print(f"Total laps: {stats['total_laps']}")
    print(f"Fastest lap: {stats['fastest_time']} s")
    print(f"Fastest lap number: {stats['fastest_lap']}")
    print(f"Slowest lap: {stats['slowest_time']:.3f} s")
    print(f"Average lap time: {stats['average_time']:.3f} s")

    print(f"Sorted lap times: {stats['sorted_times']}")
    print(f"Lap times under 70 seconds: {stats['filtered_times']}")

    print("=============================================")


def analytics(track: str) -> dict:
    track = validate_track(track)

    print(f"\nQUALIFYING SESSION - {track.upper()}")

    number_of_laps = get_laps(track)

    lap_times = collect_lap_times(number_of_laps)

    stats = calculate_analytics(lap_times)

    display_analytics(stats)

    return stats
