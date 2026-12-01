# modules/fuel.py

from __future__ import annotations

import math

from dataclasses import dataclass
from decimal import (
    Decimal,
    InvalidOperation,
    ROUND_HALF_UP,
    localcontext,
)
from typing import Final


# ==================================================
# CONSTANTS
# ==================================================

MIN_LAPS: Final[int] = 1
MAX_LAPS: Final[int] = 100_000

MIN_FUEL: Final[Decimal] = Decimal("0")
MAX_FUEL: Final[Decimal] = Decimal("1000000")

MAX_RESERVE: Final[Decimal] = Decimal("100")

DECIMAL_PRECISION: Final[int] = 40
DISPLAY_PRECISION: Final[Decimal] = Decimal("0.01")

HUNDRED: Final[Decimal] = Decimal("100")
ONE: Final[Decimal] = Decimal("1")


# ==================================================
# RESULT MODEL
# ==================================================

@dataclass(frozen=True, slots=True)
class FuelResult:
    """
    Immutable result of a fuel calculation.
    """

    total_fuel: Decimal
    remaining_fuel: Decimal
    sufficient: bool

    def __post_init__(self) -> None:

        if not isinstance(self.total_fuel, Decimal):
            raise TypeError("Total fuel must be Decimal.")

        if not isinstance(self.remaining_fuel, Decimal):
            raise TypeError("Remaining fuel must be Decimal.")

        if not isinstance(self.sufficient, bool):
            raise TypeError("Sufficient must be boolean.")

        if not self.total_fuel.is_finite():
            raise ValueError("Total fuel must be finite.")

        if not self.remaining_fuel.is_finite():
            raise ValueError("Remaining fuel must be finite.")

        if self.total_fuel < MIN_FUEL:
            raise ValueError("Total fuel cannot be negative.")

        expected_status = (
            self.remaining_fuel >= MIN_FUEL
        )

        if self.sufficient != expected_status:
            raise ValueError("Inconsistent fuel status.")

    @property
    def shortage(self) -> Decimal:
        """Return the amount of missing fuel."""

        return max(
            -self.remaining_fuel,
            MIN_FUEL,
        )


# ==================================================
# VALIDATION
# ==================================================

def _validate_laps(laps: int) -> None:
    """Validate the number of race laps."""

    if isinstance(laps, bool) or not isinstance(laps, int):
        raise TypeError("Laps must be an integer.")

    if not MIN_LAPS <= laps <= MAX_LAPS:
        raise ValueError(
            f"Laps must be between {MIN_LAPS} and {MAX_LAPS}."
        )


def _to_decimal(
    value: int | float | Decimal,
    name: str,
) -> Decimal:
    """
    Convert supported numeric values into Decimal.

    Boolean values, non-finite numbers and unsupported
    numeric types are rejected.
    """

    if isinstance(value, bool):
        raise TypeError(f"{name} cannot be boolean.")

    if not isinstance(value, (int, float, Decimal)):
        raise TypeError(f"{name} must be numeric.")

    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{name} must be finite.")

    try:

        result = Decimal(str(value))

    except (InvalidOperation, ValueError, OverflowError):

        raise ValueError(
            f"{name} is not a valid number."
        ) from None

    if not result.is_finite():
        raise ValueError(f"{name} must be finite.")

    return result


def _validate_fuel_values(
    fuel_per_lap: Decimal,
    capacity: Decimal,
    reserve: Decimal,
) -> None:
    """Validate fuel consumption, capacity and reserve."""

    if not MIN_FUEL < fuel_per_lap <= MAX_FUEL:
        raise ValueError(
            "Fuel consumption per lap must be greater than zero "
            f"and at most {MAX_FUEL}."
        )

    if not MIN_FUEL < capacity <= MAX_FUEL:
        raise ValueError(
            f"Tank capacity must be between 0 and {MAX_FUEL}."
        )

    if not MIN_FUEL <= reserve <= MAX_RESERVE:
        raise ValueError(
            "Reserve must be between 0 and 100."
        )


def _validate_track(track: str) -> str:
    """Validate and normalize the track name."""

    if not isinstance(track, str):
        raise TypeError("Track name must be a string.")

    track = track.strip()

    if not track:
        raise ValueError("Track name cannot be empty.")

    return track


# ==================================================
# CALCULATION
# ==================================================

def calculate_fuel(
    laps: int,
    fuel_per_lap: int | float | Decimal,
    capacity: int | float | Decimal,
    reserve: int | float | Decimal,
) -> FuelResult:
    """
    Calculate total fuel requirements.

    Args:
        laps: Number of race laps.
        fuel_per_lap: Fuel consumption per lap in kilograms.
        capacity: Available tank capacity in kilograms.
        reserve: Additional safety reserve in percentage.

    Returns:
        An immutable FuelResult instance.

    Raises:
        TypeError: If an argument has an unsupported type.
        ValueError: If an argument is outside its valid range.
        OverflowError: If the calculation cannot be completed.
    """

    _validate_laps(laps)

    fuel_rate = _to_decimal(
        fuel_per_lap,
        "Fuel per lap",
    )

    tank_capacity = _to_decimal(
        capacity,
        "Tank capacity",
    )

    safety_reserve = _to_decimal(
        reserve,
        "Reserve",
    )

    _validate_fuel_values(
        fuel_rate,
        tank_capacity,
        safety_reserve,
    )

    try:

        with localcontext() as context:

            context.prec = DECIMAL_PRECISION

            total_fuel = (
                Decimal(laps)
                * fuel_rate
                * (
                    ONE
                    + safety_reserve / HUNDRED
                )
            )

            remaining_fuel = (
                tank_capacity - total_fuel
            )

            if not total_fuel.is_finite():
                raise OverflowError(
                    "Invalid total fuel calculation."
                )

            if not remaining_fuel.is_finite():
                raise OverflowError(
                    "Invalid remaining fuel calculation."
                )

            return FuelResult(
                total_fuel=total_fuel,
                remaining_fuel=remaining_fuel,
                sufficient=remaining_fuel >= MIN_FUEL,
            )

    except (InvalidOperation, OverflowError) as error:

        raise OverflowError(
            "Unable to calculate fuel requirements."
        ) from error


# ==================================================
# INPUT
# ==================================================

def _read_integer(prompt: str) -> int:
    """Read an integer from the console."""

    while True:

        try:

            raw = input(prompt).strip()

            if not raw:
                raise ValueError

            return int(raw)

        except ValueError:

            print("Please enter a valid integer.")


def _read_decimal(prompt: str) -> Decimal:
    """Read a finite Decimal value from the console."""

    while True:

        try:

            raw = input(prompt).strip()

            if not raw:
                raise ValueError

            value = Decimal(raw)

            if not value.is_finite():
                raise ValueError

            return value

        except (InvalidOperation, ValueError):

            print(
                "Please enter a valid finite number."
            )


def _read_positive_laps(track: str) -> int:
    """Read and validate the race lap count."""

    while True:

        laps = _read_integer(
            f"How many laps does {track} have? "
        )

        try:

            _validate_laps(laps)

            return laps

        except (TypeError, ValueError) as error:

            print(f"Invalid lap count: {error}")


def _read_positive_decimal(
    prompt: str,
    name: str,
) -> Decimal:
    """Read a positive fuel value."""

    while True:

        value = _read_decimal(prompt)

        if not MIN_FUEL < value <= MAX_FUEL:

            print(
                f"{name} must be greater than zero "
                f"and at most {MAX_FUEL}."
            )

            continue

        return value


def _read_reserve() -> Decimal:
    """Read a valid safety reserve percentage."""

    while True:

        reserve = _read_decimal(
            "What is the safety reserve (%): "
        )

        if not MIN_FUEL <= reserve <= MAX_RESERVE:

            print(
                "Reserve must be between 0 and 100."
            )

            continue

        return reserve


# ==================================================
# DISPLAY
# ==================================================

def _format_fuel(value: Decimal) -> str:
    """Format fuel values to two decimal places."""

    if not isinstance(value, Decimal):
        raise TypeError("Fuel value must be Decimal.")

    if not value.is_finite():
        raise ValueError("Fuel value must be finite.")

    try:

        with localcontext() as context:

            context.prec = DECIMAL_PRECISION

            return str(
                value.quantize(
                    DISPLAY_PRECISION,
                    rounding=ROUND_HALF_UP,
                )
            )

    except InvalidOperation as error:

        raise ValueError(
            "Unable to format fuel value."
        ) from error


def _display_result(result: FuelResult) -> None:
    """Display the fuel calculation report."""

    if not isinstance(result, FuelResult):
        raise TypeError("Expected FuelResult instance.")

    print("\nFUEL REPORT")
    print("=" * 40)

    print(
        f"Total fuel required: "
        f"{_format_fuel(result.total_fuel)} kg"
    )

    print(
        f"Remaining fuel: "
        f"{_format_fuel(result.remaining_fuel)} kg"
    )

    if result.sufficient:

        print("Fuel status: SUFFICIENT")

    else:

        print(
            f"Fuel status: INSUFFICIENT "
            f"({_format_fuel(result.shortage)} kg needed)"
        )

    print("=" * 40)


# ==================================================
# FUEL MANAGEMENT
# ==================================================

def fuel(track: str) -> FuelResult:
    """
    Run the interactive fuel management module.

    The function remains compatible with the main simulator.
    """

    track = _validate_track(track)

    print("\nFUEL MANAGEMENT")
    print("=" * 40)

    laps = _read_positive_laps(track)

    fuel_per_lap = _read_positive_decimal(
        "How much fuel does the car use per lap (kg)? ",
        "Fuel consumption",
    )

    capacity = _read_positive_decimal(
        "What is the fuel tank capacity (kg)? ",
        "Tank capacity",
    )

    reserve = _read_reserve()

    result = calculate_fuel(
        laps=laps,
        fuel_per_lap=fuel_per_lap,
        capacity=capacity,
        reserve=reserve,
    )

    _display_result(result)

    return result








