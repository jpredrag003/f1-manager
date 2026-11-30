# modules/box.py

from __future__ import annotations

import math

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final


# ==================================================
# CONSTANTS
# ==================================================

MAX_SIMULATION_LAPS: Final[int] = 1000

FLOAT_REL_TOLERANCE: Final[float] = 1e-9
FLOAT_ABS_TOLERANCE: Final[float] = 1e-9


# ==================================================
# VALIDATION
# ==================================================

def _validate_number(
    value: object,
    name: str,
    *,
    allow_zero: bool = False,
) -> float:

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(
            f"{name} must be a numeric value."
        )

    try:
        result = float(value)

    except (ValueError, OverflowError):
        raise ValueError(
            f"{name} exceeds numeric limits."
        ) from None

    if not math.isfinite(result):
        raise ValueError(
            f"{name} must be finite."
        )

    if allow_zero:
        if result < 0:
            raise ValueError(
                f"{name} cannot be negative."
            )

    elif result <= 0:
        raise ValueError(
            f"{name} must be greater than zero."
        )

    return result


def _validate_integer(
    value: object,
    name: str,
    *,
    minimum: int = 1,
    maximum: int = MAX_SIMULATION_LAPS,
) -> int:

    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(
            f"{name} must be an integer."
        )

    if not minimum <= value <= maximum:
        raise ValueError(
            f"{name} must be between {minimum} and {maximum}."
        )

    return value


def _is_close(
    first: float,
    second: float,
) -> bool:

    return math.isclose(
        first,
        second,
        rel_tol=FLOAT_REL_TOLERANCE,
        abs_tol=FLOAT_ABS_TOLERANCE,
    )


def _validate_lap_times(
    lap_times: Sequence[float],
) -> tuple[float, ...]:

    if isinstance(lap_times, (str, bytes, bytearray)):
        raise ValueError(
            "Lap times must be a numeric sequence."
        )

    if not isinstance(lap_times, Sequence):
        raise ValueError(
            "Lap times must be a sequence."
        )

    if not lap_times:
        raise ValueError(
            "Lap times cannot be empty."
        )

    if len(lap_times) > MAX_SIMULATION_LAPS:
        raise ValueError(
            f"Maximum supported laps: {MAX_SIMULATION_LAPS}."
        )

    return tuple(
        _validate_number(value, "Lap time")
        for value in lap_times
    )


# ==================================================
# CONFIGURATION
# ==================================================

@dataclass(frozen=True, slots=True)
class PitStopConfig:

    default_degradation: float = 0.08
    min_lap: int = 1
    max_lap: int = 100

    def __post_init__(self) -> None:

        object.__setattr__(
            self,
            "default_degradation",
            _validate_number(
                self.default_degradation,
                "Default degradation",
                allow_zero=True,
            ),
        )

        minimum = _validate_integer(
            self.min_lap,
            "Minimum lap",
        )

        maximum = _validate_integer(
            self.max_lap,
            "Maximum lap",
            minimum=minimum,
        )

        object.__setattr__(self, "min_lap", minimum)
        object.__setattr__(self, "max_lap", maximum)


# ==================================================
# DOMAIN MODELS
# ==================================================

@dataclass(frozen=True, slots=True)
class RaceStatistics:

    total_time: float
    average_lap: float
    fastest_lap: float
    slowest_lap: float
    total_laps: int

    def __post_init__(self) -> None:

        values = {
            "total_time": self.total_time,
            "average_lap": self.average_lap,
            "fastest_lap": self.fastest_lap,
            "slowest_lap": self.slowest_lap,
        }

        for name, value in values.items():
            object.__setattr__(
                self,
                name,
                _validate_number(value, name.replace("_", " ").title()),
            )

        total_laps = _validate_integer(
            self.total_laps,
            "Total laps",
        )

        if self.fastest_lap > self.slowest_lap:
            raise ValueError(
                "Fastest lap cannot exceed slowest lap."
            )

        if not self.fastest_lap <= self.average_lap <= self.slowest_lap:
            raise ValueError(
                "Average lap must be between fastest and slowest lap."
            )

        expected_total = self.average_lap * total_laps

        if not math.isfinite(expected_total):
            raise ValueError(
                "Race statistics exceed numeric limits."
            )

        if not _is_close(self.total_time, expected_total):
            raise ValueError(
                "Race statistics are inconsistent."
            )

        object.__setattr__(
            self,
            "total_laps",
            total_laps,
        )


@dataclass(frozen=True, slots=True)
class PitStopResult:

    lap_times: tuple[float, ...]
    statistics: RaceStatistics
    pit_lap: int

    def __post_init__(self) -> None:

        lap_times = _validate_lap_times(
            self.lap_times
        )

        if not isinstance(self.statistics, RaceStatistics):
            raise TypeError(
                "Expected RaceStatistics instance."
            )

        pit_lap = _validate_integer(
            self.pit_lap,
            "Pit lap",
        )

        if len(lap_times) != pit_lap:
            raise ValueError(
                "Pit lap must match simulated lap count."
            )

        if self.statistics.total_laps != pit_lap:
            raise ValueError(
                "Statistics lap count does not match pit lap."
            )

        if not _is_close(
            self.statistics.total_time,
            math.fsum(lap_times),
        ):
            raise ValueError(
                "Statistics do not match lap times."
            )

        if not _is_close(
            self.statistics.fastest_lap,
            min(lap_times),
        ):
            raise ValueError(
                "Fastest lap does not match lap times."
            )

        if not _is_close(
            self.statistics.slowest_lap,
            max(lap_times),
        ):
            raise ValueError(
                "Slowest lap does not match lap times."
            )

        object.__setattr__(
            self,
            "lap_times",
            lap_times,
        )

        object.__setattr__(
            self,
            "pit_lap",
            pit_lap,
        )


# ==================================================
# DOMAIN CALCULATIONS
# ==================================================

def calculate_lap_times(
    base_lap_time: float,
    box_lap: int,
    degradation: float | None = None,
    config: PitStopConfig = PitStopConfig(),
) -> tuple[float, ...]:

    if not isinstance(config, PitStopConfig):
        raise TypeError(
            "Expected PitStopConfig instance."
        )

    base_time = _validate_number(
        base_lap_time,
        "Base lap time",
    )

    degradation_rate = _validate_number(
        config.default_degradation if degradation is None else degradation,
        "Tire degradation",
        allow_zero=True,
    )

    lap = _validate_integer(
        box_lap,
        "Pit lap",
        minimum=config.min_lap,
        maximum=config.max_lap,
    )

    lap_times = []

    for current_lap in range(lap):

        lap_time = math.fsum((
            base_time,
            degradation_rate * current_lap,
        ))

        if not math.isfinite(lap_time) or lap_time <= 0:
            raise ValueError(
                "Calculated lap time exceeds numeric limits."
            )

        lap_times.append(lap_time)

    return tuple(lap_times)


def calculate_race_statistics(
    lap_times: Sequence[float],
) -> RaceStatistics:

    validated = _validate_lap_times(lap_times)

    try:
        total_time = math.fsum(validated)

    except OverflowError:
        raise ValueError(
            "Total race time exceeds numeric limits."
        ) from None

    if not math.isfinite(total_time):
        raise ValueError(
            "Total race time exceeds numeric limits."
        )

    total_laps = len(validated)

    return RaceStatistics(
        total_time=total_time,
        average_lap=total_time / total_laps,
        fastest_lap=min(validated),
        slowest_lap=max(validated),
        total_laps=total_laps,
    )


# ==================================================
# SIMULATION SERVICE
# ==================================================

def simulate_pit_stop(
    base_lap_time: float,
    box_lap: int,
    degradation: float | None = None,
    config: PitStopConfig = PitStopConfig(),
) -> PitStopResult:

    lap_times = calculate_lap_times(
        base_lap_time=base_lap_time,
        box_lap=box_lap,
        degradation=degradation,
        config=config,
    )

    statistics = calculate_race_statistics(
        lap_times
    )

    return PitStopResult(
        lap_times=lap_times,
        statistics=statistics,
        pit_lap=box_lap,
    )


# ==================================================
# PRESENTATION
# ==================================================

def display_lap_times(
    lap_times: Sequence[float],
) -> None:

    validated = _validate_lap_times(lap_times)

    print("\n--- PIT STOP SIMULATION ---")

    for lap, lap_time in enumerate(validated, start=1):
        print(
            f"Lap {lap:>3}: {lap_time:.3f} s"
        )


def display_race_statistics(
    statistics: RaceStatistics,
) -> None:

    if not isinstance(statistics, RaceStatistics):
        raise TypeError(
            "Expected RaceStatistics instance."
        )

    print("\n--- RACE STATISTICS ---")

    print(f"Total laps:   {statistics.total_laps}")
    print(f"Total time:   {statistics.total_time:.3f} s")
    print(f"Average lap:  {statistics.average_lap:.3f} s")
    print(f"Fastest lap:  {statistics.fastest_lap:.3f} s")
    print(f"Slowest lap:  {statistics.slowest_lap:.3f} s")


def display_result(
    result: PitStopResult,
) -> None:

    if not isinstance(result, PitStopResult):
        raise TypeError(
            "Expected PitStopResult instance."
        )

    display_lap_times(result.lap_times)

    display_race_statistics(result.statistics)

    print(
        f"\nBOX! Entering pit lane on lap {result.pit_lap}."
    )


# ==================================================
# USER INTERFACE
# ==================================================

InputFunction = Callable[[str], str]
OutputFunction = Callable[[str], None]


def problem(
    config: PitStopConfig | None = None,
    *,
    input_fn: InputFunction = input,
    output_fn: OutputFunction = print,
) -> PitStopResult | None:

    simulation_config = (
        PitStopConfig()
        if config is None
        else config
    )

    if not isinstance(simulation_config, PitStopConfig):
        raise TypeError(
            "Expected PitStopConfig instance."
        )

    while True:

        try:

            base_lap_time = float(
                input_fn("Enter base lap time (s): ")
            )

            box_lap = int(
                input_fn("Which lap to go to BOX? ")
            )

            result = simulate_pit_stop(
                base_lap_time=base_lap_time,
                box_lap=box_lap,
                config=simulation_config,
            )

            display_result(result)

            return result

        except (ValueError, OverflowError) as error:

            output_fn(
                f"Invalid input: {error}"
            )

        except EOFError:

            output_fn(
                "Input stream closed."
            )

            return None

        except KeyboardInterrupt:

            output_fn(
                "Pit stop simulation interrupted."
            )

            return None


# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    problem()








