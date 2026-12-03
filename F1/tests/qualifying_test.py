from __future__ import annotations

import math

from collections.abc import Callable


# ==================================================
# CONFIGURATION
# ==================================================

MIN_LAP_TIME = 1.0
MAX_LAP_TIME = 600.0
MIN_LAPS = 1
MAX_LAPS = 200


# ==================================================
# INPUT VALIDATION
# ==================================================

def validate_track(track: str) -> str:

    if not isinstance(track, str) or not track.strip():
        raise ValueError("Track name cannot be empty.")

    return track.strip()


def validate_laps(laps: int) -> bool:

    return (
        isinstance(laps, int)
        and not isinstance(laps, bool)
        and MIN_LAPS <= laps <= MAX_LAPS
    )


def validate_lap_time(lap_time: float) -> bool:

    return (
        isinstance(lap_time, (int, float))
        and not isinstance(lap_time, bool)
        and math.isfinite(lap_time)
        and MIN_LAP_TIME <= lap_time <= MAX_LAP_TIME
    )


# ==================================================
# INPUT
# ==================================================

def get_laps(track: str) -> int:

    while True:

        try:

            laps = int(
                input(f"How many laps does {track} have? ")
            )

            if not validate_laps(laps):

                print(
                    f"Enter a number between "
                    f"{MIN_LAPS} and {MAX_LAPS}."
                )

                continue

            return laps

        except ValueError:

            print("Please enter a valid integer.")


def get_lap_time(lap_number: int) -> float:

    while True:

        try:

            lap_time = float(
                input(f"Lap {lap_number}: ")
            )

            if not validate_lap_time(lap_time):

                print(
                    f"Lap time must be between "
                    f"{MIN_LAP_TIME} and {MAX_LAP_TIME} seconds."
                )

                continue

            return lap_time

        except ValueError:

            print("Please enter a valid lap time.")


def collect_lap_times(
    laps: int,
    input_function: Callable[[str], str] | None = None,
) -> list[float]:

    if input_function is None:
        input_function = input

    lap_times = []

    for lap_number in range(1, laps + 1):

        while True:

            try:

                lap_time = float(
                    input_function(f"Lap {lap_number}: ")
                )

                if not validate_lap_time(lap_time):

                    print("Invalid lap time.")
                    continue

                lap_times.append(lap_time)
                break

            except ValueError:

                print("Please enter a valid lap time.")

    return lap_times


# ==================================================
# ANALYTICS
# ==================================================

def calculate_analytics(
    lap_times: list[float],
) -> dict[str, object]:

    if not lap_times:

        raise ValueError(
            "At least one lap time is required."
        )

    if not all(
        validate_lap_time(lap_time)
        for lap_time in lap_times
    ):

        raise ValueError(
            "Lap times contain invalid values."
        )

    fastest_time = min(lap_times)

    fastest_lap = lap_times.index(fastest_time) + 1

    slowest_time = max(lap_times)

    average_time = sum(lap_times) / len(lap_times)

    sorted_times = sorted(lap_times)

    filtered_times = sorted(
        lap_time
        for lap_time in lap_times
        if lap_time < 70
    )

    return {
        "total_laps": len(lap_times),
        "fastest_time": fastest_time,
        "fastest_lap": fastest_lap,
        "slowest_time": slowest_time,
        "average_time": average_time,
        "sorted_times": sorted_times,
        "filtered_times": filtered_times,
    }


# ==================================================
# DISPLAY
# ==================================================

def display_analytics(
    results: dict[str, object],
) -> None:

    print("\n" + "=" * 45)
    print("QUALIFYING ANALYTICS")
    print("=" * 45)

    print("Total laps:", results["total_laps"])

    print(
        f"Fastest lap: {results['fastest_time']} s"
    )

    print(
        f"Fastest lap number: {results['fastest_lap']}"
    )

    print(
        f"Slowest lap: {results['slowest_time']} s"
    )

    print(
        f"Average lap time: "
        f"{results['average_time']:.3f} s"
    )

    print(
        "Sorted lap times:",
        results["sorted_times"],
    )

    print(
        "Lap times under 70 seconds:",
        results["filtered_times"],
    )

    print("=" * 45)


# ==================================================
# PUBLIC API
# ==================================================

def analytics(track: str) -> None:

    track = validate_track(track)

    print(f"\nQUALIFYING SESSION - {track.upper()}")

    laps = get_laps(track)

    lap_times = collect_lap_times(laps)

    results = calculate_analytics(lap_times)

    display_analytics(results)
