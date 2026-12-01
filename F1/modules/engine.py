# modules/engine.py

from __future__ import annotations

from enum import Enum
from typing import Callable, Final


# ==================================================
# ENGINE CONFIGURATION
# ==================================================

class EngineMode(str, Enum):
    """Available engine operating modes."""

    RACE = "race"
    QUALY = "qualy"
    ECO = "eco"


ENGINE_MODE_DESCRIPTIONS: Final[dict[EngineMode, str]] = {
    EngineMode.RACE: "100% strength",
    EngineMode.QUALY: "100% strength + ERS",
    EngineMode.ECO: "Fuel economy active",
}

INVALID_MODE_MESSAGE: Final[str] = "Undefined mode"

ENGINE_MODE_PROMPT: Final[str] = (
    "Which mode is engine: Race, Qualy or Eco? "
)


# ==================================================
# INPUT NORMALIZATION
# ==================================================

def normalize_engine_mode(
    engine_mode: object,
) -> EngineMode | None:
    """Normalize and validate engine mode."""

    if not isinstance(engine_mode, str):
        return None

    normalized_mode = engine_mode.strip().casefold()

    if not normalized_mode:
        return None

    try:
        return EngineMode(normalized_mode)

    except ValueError:
        return None


# ==================================================
# ENGINE LOGIC
# ==================================================

def get_engine_description(
    engine_mode: str,
) -> str | None:
    """Return engine mode description after validation."""

    selected_mode = normalize_engine_mode(engine_mode)

    if selected_mode is None:
        return None

    return ENGINE_MODE_DESCRIPTIONS[selected_mode]


# ==================================================
# USER INTERFACE
# ==================================================

def mode(
    input_func: Callable[[str], str] = input,
    output_func: Callable[[str], None] = print,
) -> str | None:
    """Select, validate and display engine operating mode."""

    engine_mode = input_func(ENGINE_MODE_PROMPT)

    selected_mode = normalize_engine_mode(engine_mode)

    if selected_mode is None:

        output_func(INVALID_MODE_MESSAGE)

        return None

    description = ENGINE_MODE_DESCRIPTIONS[selected_mode]

    output_func(description)

    return selected_mode.value


