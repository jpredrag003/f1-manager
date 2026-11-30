from __future__ import annotations

import json
import logging

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


from modules.tires import tire_simulation
from modules.weather import tires
from modules.box import problem
from modules.engine import mode
from modules.bolide import bolide
from modules.team import manage_team
from modules.fuel import fuel
from modules.fastlap import fastlap
from modules.race import race
from modules.concurention import analytics as competition_analytics
from modules.qualifying import analytics as qualifying_analytics
from modules.conspumtion import conspumtion


# ==================================================
# CONFIGURATION
# ==================================================

@dataclass(frozen=True, slots=True)
class AppConfig:
    """Immutable application configuration."""

    app_name: str = "F1 MANAGEMENT SIMULATOR"
    version: str = "3.1.0"

    base_dir: Path = field(
        default_factory=lambda: Path(__file__).resolve().parent
    )

    default_drivers: tuple[str, ...] = (
        "Driver 1",
        "Driver 2",
        "Test Driver",
    )

    @property
    def weather_file(self) -> Path:
        return self.base_dir / "weather.json"

    @property
    def log_file(self) -> Path:
        return self.base_dir / "simulator.log"


# ==================================================
# LOGGING
# ==================================================

def configure_logging(config: AppConfig) -> logging.Logger:
    """Configure application logging without duplicate handlers."""

    logger = logging.getLogger("f1_simulator")

    logger.setLevel(logging.INFO)
    logger.propagate = False

    expected_file = config.log_file.resolve()

    existing_handler = next(
        (
            handler
            for handler in logger.handlers
            if isinstance(handler, logging.FileHandler)
            and Path(handler.baseFilename).resolve() == expected_file
        ),
        None,
    )

    if existing_handler is None:

        handler = logging.FileHandler(
            expected_file,
            encoding="utf-8",
        )

        handler.setLevel(logging.INFO)

        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | "
                "%(name)s | %(message)s"
            )
        )

        logger.addHandler(handler)

    return logger


# ==================================================
# WEATHER REPOSITORY
# ==================================================

class WeatherRepository:
    """Responsible for loading and validating weather data."""

    def __init__(
        self,
        file_path: Path,
        logger: logging.Logger,
    ) -> None:

        self.file_path = Path(file_path)
        self.logger = logger

    def load(self) -> dict[str, Any]:
        """Load weather information from a JSON file."""

        if not self.file_path.is_file():

            self.logger.warning(
                "Weather file not found: %s",
                self.file_path,
            )

            return {}

        try:

            with self.file_path.open(
                "r",
                encoding="utf-8",
            ) as file:

                data = json.load(file)

            if not isinstance(data, dict):

                raise ValueError(
                    "Weather JSON must contain an object."
                )

            return data

        except (OSError, json.JSONDecodeError, ValueError):

            self.logger.exception(
                "Failed to load weather data from %s",
                self.file_path,
            )

            return {}


# ==================================================
# DRIVER MANAGEMENT
# ==================================================

class DriverManager:
    """Manage drivers with validation and encapsulation."""

    def __init__(
        self,
        drivers: tuple[str, ...],
    ) -> None:

        if not self._validate(drivers):

            raise ValueError(
                "Invalid initial driver configuration."
            )

        self._drivers = [
            driver.strip()
            for driver in drivers
        ]

    @staticmethod
    def _validate(drivers: Any) -> bool:
        """Validate driver collection."""

        if not isinstance(drivers, (list, tuple)):
            return False

        if not drivers:
            return False

        if not all(
            isinstance(driver, str) and driver.strip()
            for driver in drivers
        ):
            return False

        normalized = {
            driver.strip().casefold()
            for driver in drivers
        }

        return len(normalized) == len(drivers)

    @property
    def drivers(self) -> list[str]:
        """Return a defensive copy."""

        return self._drivers.copy()

    def update(self, drivers: Any) -> bool:
        """Update drivers atomically after validation."""

        if not self._validate(drivers):
            return False

        updated_drivers = [
            driver.strip()
            for driver in drivers
        ]

        self._drivers = updated_drivers

        return True


# ==================================================
# SIMULATOR
# ==================================================

class Simulator:
    """Main application controller."""

    MENU_OPTIONS: dict[str, str] = {
        "1": "Your team",
        "2": "Fuel management",
        "3": "Tire simulation",
        "4": "Weather conditions",
        "5": "Bolide problems",
        "6": "Engine optimization",
        "7": "Qualifying analytics",
        "8": "Fuel consumption",
        "9": "Bolide inspection",
        "10": "Competition analytics",
        "11": "Driver analytics",
        "12": "Race simulation",
        "0": "Exit",
    }

    def __init__(
        self,
        track: str,
        country: str,
        config: AppConfig,
        logger: logging.Logger,
        weather_repository: WeatherRepository,
    ) -> None:

        self._validate_location(track, country)

        self.track = track.strip()
        self.country = country.strip()

        self.config = config
        self.logger = logger

        self.driver_manager = DriverManager(
            config.default_drivers
        )

        self.weather_data = weather_repository.load()

        self._running = False
        self._shutdown_complete = False

        self.actions: dict[str, Callable[[], Any]] = {
            "1": self.team_management,
            "2": self.fuel_management,
            "3": tire_simulation,
            "4": self.weather_conditions,
            "5": problem,
            "6": mode,
            "7": self.qualifying_analytics,
            "8": self.fuel_consumption,
            "9": bolide,
            "10": self.competition_analytics,
            "11": self.driver_analytics,
            "12": self.race_simulation,
        }

    # ==================================================
    # VALIDATION
    # ==================================================

    @staticmethod
    def _validate_location(
        track: str,
        country: str,
    ) -> None:
        """Validate race location."""

        if not isinstance(track, str) or not track.strip():

            raise ValueError(
                "Track name cannot be empty."
            )

        if not isinstance(country, str) or not country.strip():

            raise ValueError(
                "Country cannot be empty."
            )

    # ==================================================
    # ACTIONS
    # ==================================================

    def fuel_management(self) -> None:
        fuel(self.track)

    def weather_conditions(self) -> None:
        tires(self.weather_data)

    def qualifying_analytics(self) -> None:
        qualifying_analytics(self.track)

    def competition_analytics(self) -> None:
        competition_analytics()

    def fuel_consumption(self) -> None:
        conspumtion(self.driver_manager.drivers)

    def driver_analytics(self) -> None:
        fastlap(self.driver_manager.drivers)

    def race_simulation(self) -> None:
        race(self.track)

    def team_management(self) -> None:
        """Update team only when returned data is valid."""

        result = manage_team(
            self.driver_manager.drivers
        )

        if result is None:
            return

        if not self.driver_manager.update(result):

            self.logger.warning(
                "Team management returned invalid driver data."
            )

            print(
                "\nWARNING: Driver data was not updated."
            )

    # ==================================================
    # DISPLAY
    # ==================================================

    def show_header(self) -> None:
        """Display application header."""

        print("\n" + "=" * 45)

        print(f"       {self.config.app_name}")
        print(f"              v{self.config.version}")

        print("=" * 45)

        print(f"Track:   {self.track}")
        print(f"Country: {self.country}")

        print("=" * 45)

    def show_menu(self) -> None:
        """Display available menu options."""

        print("\n" + "#" * 45)

        print(
            f"{self.country.upper()} GP - "
            f"{self.track.upper()}"
        )

        print("#" * 45)

        for number, description in self.MENU_OPTIONS.items():

            print(
                f"{number:>2}. {description}"
            )

        print("#" * 45)

    # ==================================================
    # INPUT
    # ==================================================

    @staticmethod
    def get_input(prompt: str) -> str:
        """Read non-empty user input."""

        while True:

            value = input(prompt).strip()

            if value:
                return value

            print(
                "Input cannot be empty!"
            )

    # ==================================================
    # ACTION EXECUTION
    # ==================================================

    def execute_choice(self, choice: str) -> None:
        """Execute selected action safely."""

        action = self.actions.get(choice)

        if action is None:

            print("\nUnknown option!")

            self.logger.warning(
                "Invalid menu choice: %s",
                choice,
            )

            return

        try:

            print("\nStarting operation...")

            self.logger.info(
                "Starting operation: %s",
                self.MENU_OPTIONS[choice],
            )

            action()

            self.logger.info(
                "Operation completed: %s",
                self.MENU_OPTIONS[choice],
            )

        except KeyboardInterrupt:

            print(
                "\nOperation interrupted."
            )

            self.logger.warning(
                "Operation interrupted: %s",
                choice,
            )

        except Exception:

            self.logger.exception(
                "Unexpected error executing option %s",
                choice,
            )

            print(
                "\nAn unexpected error occurred!"
            )

            print(
                "Check simulator.log for details."
            )

    # ==================================================
    # MENU CONTROL
    # ==================================================

    @staticmethod
    def pause() -> None:
        """Wait for user confirmation."""

        input(
            "\nPress Enter to return to menu..."
        )

    def request_shutdown(self) -> None:
        """Request application termination."""

        self._running = False

    def run(self) -> None:
        """Execute the main application loop."""

        if self._shutdown_complete:
            return

        self._running = True

        self.show_header()

        try:

            while self._running:

                self.show_menu()

                try:

                    choice = input(
                        "\nChoose an option: "
                    ).strip()

                except EOFError:

                    print(
                        "\nInput stream closed."
                    )

                    break

                if choice == "0":
                    break

                if choice not in self.actions:

                    self.execute_choice(choice)

                    self.pause()

                    continue

                self.execute_choice(choice)

                if self._running:
                    self.pause()

        except KeyboardInterrupt:

            print(
                "\n\nProgram interrupted."
            )

            self.logger.warning(
                "Main menu interrupted."
            )

        finally:

            self.shutdown()

    # ==================================================
    # SHUTDOWN
    # ==================================================

    def shutdown(self) -> None:
        """Perform idempotent application shutdown."""

        if self._shutdown_complete:
            return

        self._running = False
        self._shutdown_complete = True

        self.logger.info(
            "Simulator shutting down."
        )

        print("\n" + "=" * 45)
        print("F1 SIMULATOR SHUTDOWN")
        print("Thank you for playing!")
        print("=" * 45)


# ==================================================
# APPLICATION ENTRY POINT
# ==================================================

def main() -> None:
    """Initialize and start the application."""

    config = AppConfig()

    logger = configure_logging(config)

    try:

        print(
            "\nWelcome to F1 Management Simulator!"
        )

        track = Simulator.get_input(
            "\nEnter track name: "
        )

        country = Simulator.get_input(
            "Which country is it in: "
        )

        weather_repository = WeatherRepository(
            config.weather_file,
            logger,
        )

        simulator = Simulator(
            track=track,
            country=country,
            config=config,
            logger=logger,
            weather_repository=weather_repository,
        )

        simulator.run()

    except (KeyboardInterrupt, EOFError):

        print(
            "\nProgram terminated."
        )

        logger.info(
            "Application terminated by user."
        )

    except Exception:

        logger.exception(
            "Critical application error."
        )

        print(
            "\nCritical error! Check simulator.log."
        )

    finally:

        for handler in logger.handlers:
            handler.flush()


# ==================================================
# ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()