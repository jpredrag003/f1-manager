# modules/tires.py

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Mapping

COMPOUND_WEAR_MULTIPLIERS: Mapping[str, float] = MappingProxyType(
    {
        "soft": 1.35,
        "medium": 1.0,
        "hard": 0.75,
        "intermediate": 1.15,
        "wet": 1.05,
    }
)


@dataclass(frozen=True, slots=True)
class TireWearStep:
    """Single lap snapshot of tire wear progression."""

    lap: int
    wear_percent: float
    compound: str


def _is_valid_number(value: object, *, strictly_positive: bool) -> bool:
    """Return True if value is a finite int or float (excluding bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if not math.isfinite(value):
        return False
    if strictly_positive:
        return value > 0.0
    return value >= 0.0


def validate_wear_parameters(
    laps: int,
    base_wear_per_lap: float,
    compound: str,
    track_factor: float = 1.0,
    max_wear: float = 100.0,
) -> str:
    """Validate simulation inputs and return normalized compound name."""
    if isinstance(laps, bool) or not isinstance(laps, int) or laps <= 0:
        raise ValueError("Laps must be a positive integer.")

    if not _is_valid_number(base_wear_per_lap, strictly_positive=False):
        raise ValueError("Base wear per lap must be a finite non-negative number.")

    if not _is_valid_number(track_factor, strictly_positive=True):
        raise ValueError("Track factor must be a finite number greater than zero.")

    if not _is_valid_number(max_wear, strictly_positive=True):
        raise ValueError("Max wear must be a finite number greater than zero.")

    if not isinstance(compound, str) or not compound.strip():
        raise ValueError("Compound must be a non-empty string.")

    normalized_compound = compound.strip().casefold()
    if normalized_compound not in COMPOUND_WEAR_MULTIPLIERS:
        supported = ", ".join(sorted(COMPOUND_WEAR_MULTIPLIERS))
        raise ValueError(
            f"Unsupported compound '{compound}'. Expected one of: {supported}."
        )

    return normalized_compound


def simulate_tire_wear(
    laps: int = 15,
    base_wear_per_lap: float = 6.5,
    compound: str = "medium",
    track_factor: float = 1.0,
    max_wear: float = 100.0,
) -> list[TireWearStep]:
    """Simulate cumulative tire wear lap by lap without printing side effects.

    `raw_wear` tracks unrounded floating-point accumulation up to `max_wear`,
    while each `TireWearStep.wear_percent` is rounded to 2 decimal places.
    """
    normalized_compound = validate_wear_parameters(
        laps=laps,
        base_wear_per_lap=base_wear_per_lap,
        compound=compound,
        track_factor=track_factor,
        max_wear=max_wear,
    )

    multiplier = COMPOUND_WEAR_MULTIPLIERS[normalized_compound]
    wear_increment = float(base_wear_per_lap) * multiplier * float(track_factor)
    wear_cap = float(max_wear)

    history: list[TireWearStep] = []
    raw_wear = 0.0

    for lap in range(1, laps + 1):
        raw_wear = min(wear_cap, raw_wear + wear_increment)
        history.append(
            TireWearStep(
                lap=lap,
                wear_percent=round(raw_wear, 2),
                compound=normalized_compound,
            )
        )
        if raw_wear >= wear_cap:
            break

    return history


def display_tire_simulation(steps: Sequence[TireWearStep]) -> None:
    """Render tire wear simulation steps to standard output."""
    if not isinstance(steps, Sequence) or isinstance(steps, (str, bytes)):
        raise TypeError("Steps must be a sequence of TireWearStep instances.")

    print("\nTire wear simulation:")
    if not steps:
        print("No simulation steps to display.")
        return

    for step in steps:
        if not isinstance(step, TireWearStep):
            raise TypeError("All elements in steps must be TireWearStep instances.")
        print(
            f"Lap {step.lap:>2} | {step.compound.capitalize():<12} | "
            f"Tire wear: {step.wear_percent:6.2f}%"
        )


def tire_simulation(
    laps: int = 15,
    base_wear_per_lap: float = 6.5,
    compound: str = "medium",
    track_factor: float = 1.0,
    max_wear: float = 100.0,
) -> list[TireWearStep]:
    """Run tire wear simulation and print the report."""
    steps = simulate_tire_wear(
        laps=laps,
        base_wear_per_lap=base_wear_per_lap,
        compound=compound,
        track_factor=track_factor,
        max_wear=max_wear,
    )
    display_tire_simulation(steps)
    return steps

