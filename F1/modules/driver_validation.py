# modules/driver_validation.py


from __future__ import annotations

from collections.abc import Sequence


DRIVER_VALIDATION_ERROR = (
    "Drivers must be a non-empty sequence "
    "of unique, non-empty strings."
)


def validate_driver_names(
    drivers: object,
) -> tuple[str, ...]:
    """Validate and normalize driver names."""

    if (
        isinstance(drivers, (str, bytes, bytearray))
        or not isinstance(drivers, Sequence)
    ):
        raise TypeError(DRIVER_VALIDATION_ERROR)

    if not drivers:
        raise ValueError(DRIVER_VALIDATION_ERROR)

    cleaned: list[str] = []
    seen_normalized: set[str] = set()

    for driver in drivers:
        if not isinstance(driver, str):
            raise ValueError(DRIVER_VALIDATION_ERROR)

        stripped = driver.strip()

        if not stripped:
            raise ValueError(DRIVER_VALIDATION_ERROR)

        normalized = stripped.casefold()

        if normalized in seen_normalized:
            raise ValueError(DRIVER_VALIDATION_ERROR)

        seen_normalized.add(normalized)
        cleaned.append(stripped)

    return tuple(cleaned)
