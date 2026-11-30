# modules/bolide.py

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


# ==================================================
# CONFIGURATION
# ==================================================

@dataclass(frozen=True, slots=True)
class BolideConfig:
    """Immutable and validated Formula 1 bolide configuration."""

    engine: str
    chassis: str
    tires: str

    def __post_init__(self) -> None:
        """Validate and normalize configuration values."""

        for field_name in ("engine", "chassis", "tires"):

            value = getattr(self, field_name)

            if not isinstance(value, str):
                raise TypeError(
                    f"{field_name.capitalize()} must be a string."
                )

            normalized = value.strip()

            if not normalized:
                raise ValueError(
                    f"{field_name.capitalize()} cannot be empty."
                )

            object.__setattr__(
                self,
                field_name,
                normalized,
            )


# ==================================================
# BOLIDE MANAGER
# ==================================================

class BolideManager:
    """Manage collection and presentation of bolide configuration."""

    COMPONENTS: tuple[tuple[str, str], ...] = (
        ("Engine", "What engine? "),
        ("Chassis", "What chassis? "),
        ("Tires", "What tires? "),
    )

    def __init__(
        self,
        input_func: Callable[[str], str] = input,
        output_func: Callable[..., None] = print,
    ) -> None:
        """Initialize manager with injectable I/O functions."""

        if not callable(input_func):
            raise TypeError("input_func must be callable.")

        if not callable(output_func):
            raise TypeError("output_func must be callable.")

        self._input = input_func
        self._output = output_func

    # ==================================================
    # INPUT VALIDATION
    # ==================================================

    def _get_input(self, prompt: str) -> str:
        """Read non-empty input from the user."""

        while True:

            value = self._input(prompt)

            if not isinstance(value, str):
                raise TypeError(
                    "Input must be a string."
                )

            value = value.strip()

            if value:
                return value

            self._output(
                "Input cannot be empty!"
            )

    # ==================================================
    # CONFIGURATION COLLECTION
    # ==================================================

    def collect(self) -> BolideConfig:
        """Collect and construct validated bolide configuration."""

        values = tuple(
            self._get_input(prompt)
            for _, prompt in self.COMPONENTS
        )

        return BolideConfig(*values)

    # ==================================================
    # CONFIGURATION DISPLAY
    # ==================================================

    def display(self, config: BolideConfig) -> None:
        """Display validated bolide configuration."""

        if not isinstance(config, BolideConfig):
            raise TypeError(
                "config must be a BolideConfig instance."
            )

        self._output("\n" + "=" * 45)
        self._output("          BOLIDE CONFIGURATION")
        self._output("=" * 45)

        self._output(f"Engine:  {config.engine}")
        self._output(f"Chassis: {config.chassis}")
        self._output(f"Tires:   {config.tires}")

        self._output("=" * 45)


# ==================================================
# PUBLIC API
# ==================================================

def bolide(
    input_func: Callable[[str], str] = input,
    output_func: Callable[..., None] = print,
) -> BolideConfig:
    """
    Collect, validate and display bolide configuration.

    Returns:
        BolideConfig: Validated immutable configuration.
    """

    manager = BolideManager(
        input_func=input_func,
        output_func=output_func,
    )

    configuration = manager.collect()

    manager.display(configuration)

    return configuration



