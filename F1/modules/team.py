# modules/team.py

from __future__ import annotations
from collections.abc import Sequence


# ==================================================
# CONFIGURATION
# ==================================================

MAX_DRIVERS = 5

REQUIRED_DRIVER_LABELS = (
    "First driver",
    "Second driver",
    "Test driver",
)

MIN_DRIVERS = len(REQUIRED_DRIVER_LABELS)


# ==================================================
# VALIDATION
# ==================================================

def _valid_name(name: object) -> bool:
    """Check whether a driver name is valid."""

    return (
        isinstance(name, str)
        and bool(name.strip())
    )


def _normalize_name(name: str) -> str:
    """Normalize a driver name for case-insensitive comparison."""

    return name.strip().casefold()


def _normalized_names(
    drivers: Sequence[str],
) -> set[str]:
    """Return normalized driver names."""

    return {
        _normalize_name(driver)
        for driver in drivers
    }


def _unique_names(drivers: Sequence[str]) -> bool:
    """Check whether all driver names are unique."""

    return (
        len(_normalized_names(drivers))
        == len(drivers)
    )


def _valid_team(drivers: object) -> bool:
    """Validate a complete driver configuration."""

    if not isinstance(drivers, list):
        return False

    if not MIN_DRIVERS <= len(drivers) <= MAX_DRIVERS:
        return False

    if not all(
        _valid_name(driver)
        for driver in drivers
    ):
        return False

    return _unique_names(drivers)


# ==================================================
# INPUT
# ==================================================

def _get_driver(
    prompt: str,
    existing_drivers: Sequence[str],
) -> str:
    """Request a non-empty and unique driver name."""

    existing = _normalized_names(existing_drivers)

    while True:

        name = input(prompt).strip()

        if not name:

            print("\nDriver name cannot be empty!")
            continue

        if _normalize_name(name) in existing:

            print("\nDriver name already exists!")
            continue

        return name


def _get_optional_name(
    prompt: str,
    existing_drivers: Sequence[str],
) -> str | None:
    """Request an optional unique driver name."""

    existing = _normalized_names(existing_drivers)

    while True:

        name = input(prompt).strip()

        if not name:
            return None

        if _normalize_name(name) in existing:

            print("\nDriver name already exists!")
            continue

        return name


def _get_optional_driver(
    existing_drivers: Sequence[str],
) -> str | None:
    """Request an optional additional test driver."""

    return _get_optional_name(
        "\nAdd another test driver "
        "(leave empty to finish): ",
        existing_drivers,
    )


# ==================================================
# DISPLAY
# ==================================================

def _display_team(drivers: Sequence[str]) -> None:
    """Display the current driver configuration."""

    print("\nCURRENT DRIVER CONFIGURATION")
    print("-" * 40)

    for index, driver in enumerate(drivers, start=1):

        print(
            f"{index}. {driver}"
        )

    print("-" * 40)

    print(
        f"Total drivers: {len(drivers)}"
    )


# ==================================================
# CONFIRMATION
# ==================================================

def _confirm_team() -> bool:
    """Request confirmation of the new team configuration."""

    while True:

        answer = input(
            "\nConfirm new team? (y/n): "
        ).strip().casefold()

        if answer in {"y", "yes"}:
            return True

        if answer in {"n", "no"}:
            return False

        print("\nPlease enter 'y' or 'n'.")


# ==================================================
# TEAM CONSTRUCTION
# ==================================================

def _build_team() -> list[str]:
    """Construct a new driver configuration."""

    drivers: list[str] = []

    # Required drivers

    for label in REQUIRED_DRIVER_LABELS:

        driver = _get_driver(
            f"{label}: ",
            drivers,
        )

        drivers.append(driver)

    # Optional additional drivers

    while len(drivers) < MAX_DRIVERS:

        driver = _get_optional_driver(drivers)

        if driver is None:
            break

        drivers.append(driver)

        print(
            f"\nAdded test driver: {driver}"
        )

    return drivers


# ==================================================
# TEAM MANAGEMENT
# ==================================================

def manage_team(
    drivers: list[str],
) -> list[str] | None:
    """
    Create and validate a new driver configuration.

    The original configuration is never modified.

    Args:
        drivers: Current driver configuration.

    Returns:
        list[str]: Confirmed new driver configuration.
        None: Operation cancelled or rejected.

    Raises:
        ValueError: If the initial configuration is invalid.
    """

    if not _valid_team(drivers):

        raise ValueError(
            "Invalid initial driver configuration."
        )

    print("\nTEAM MANAGEMENT")
    print("=" * 40)

    try:

        # Build new configuration

        updated_drivers = _build_team()

        # Validate generated configuration

        if not _valid_team(updated_drivers):

            raise ValueError(
                "Generated team configuration is invalid."
            )

        # Review configuration

        _display_team(updated_drivers)

        # Confirm changes

        if not _confirm_team():

            print("\nTeam changes discarded.")

            return None

        print(
            "\nTeam configuration successfully updated!"
        )

        return updated_drivers.copy()

    except (KeyboardInterrupt, EOFError):

        print(
            "\n\nTeam management cancelled."
        )

        return None


