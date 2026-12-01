from __future__ import annotations

import json
import logging

from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Mapping

from modules.tires import tire_simulation
from modules.weather import tires
from modules.box import problem
from modules.engine import mode
from modules.bolide import bolide
from modules.team import manage_team
from modules.fuel import fuel
from modules.fastlap import fastlap, display_fastlap
from modules.race import race as run_race
from modules.concurention import analytics as analyze_competition
from modules.qualifying import analytics as analyze_qualifying
from modules.consumption import consumption


# ==================================================
# CONFIGURATION
# ==================================================

@dataclass(frozen=True, slots=True)
class AppConfig:

    app_name: str = "F1 MANAGEMENT SIMULATOR"

    base_dir: Path = field(
        default_factory=lambda: Path(__file__).resolve().parent
    )

    default_drivers: tuple[str, ...] = (
        "Driver 1",
        "Driver 2",
        "Test Driver",
    )

    log_level: int = logging.INFO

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

    logger = logging.getLogger("f1_simulator")

    logger.setLevel(config.log_level)
    logger.propagate = False

    expected_file = config.log_file.resolve()

    for handler in logger.handlers[:]:

        if isinstance(handler, logging.FileHandler):

            if Path(handler.baseFilename).resolve() != expected_file:

                logger.removeHandler(handler)
                handler.close()

    existing = any(
        isinstance(handler, logging.FileHandler)
        and Path(handler.baseFilename).resolve() == expected_file
        for handler in logger.handlers
    )

    if not existing:

        config.base_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        handler = logging.FileHandler(
            expected_file,
            encoding="utf-8",
        )

        handler.setLevel(config.log_level)

        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | "
                "%(name)s | %(message)s"
            )
        )

        logger.addHandler(handler)

    return logger


def close_logging(logger: logging.Logger) -> None:

    for handler in logger.handlers[:]:

        try:
            handler.flush()
        except OSError:
            logger.exception("Unable to flush logging handler.")

        logger.removeHandler(handler)
        handler.close()


# ==================================================
# WEATHER REPOSITORY
# ==================================================

class WeatherRepository:

    def __init__(
        self,
        file_path: Path,
        logger: logging.Logger,
    ) -> None:

        self.file_path = Path(file_path)
        self.logger = logger

    def load(self) -> dict[str, Any]:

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

            if not all(
                isinstance(key, str) and key.strip()
                for key in data
            ):

                raise ValueError(
                    "Weather keys must be non-empty strings."
                )

            return data

        except (
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            ValueError,
        ):

            self.logger.exception(
                "Unable to load weather data."
            )

            return {}


# ==================================================
# DRIVER MANAGEMENT
# ==================================================

class DriverManager:

    def __init__(
        self,
        drivers: tuple[str, ...],
    ) -> None:

        if not self._validate(drivers):

            raise ValueError(
                "Invalid initial driver configuration."
            )

        self._drivers = tuple(
            driver.strip()
            for driver in drivers
        )

    @staticmethod
    def _validate(drivers: Any) -> bool:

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
    def drivers(self) -> tuple[str, ...]:

        return self._drivers

    def update(self, drivers: Any) -> bool:

        if not self._validate(drivers):
            return False

        updated = tuple(
            driver.strip()
            for driver in drivers
        )

        self._drivers = updated

        return True


# ==================================================
# ACTION DEFINITION
# ==================================================

@dataclass(frozen=True, slots=True)
class MenuAction:

    description: str
    callback: Callable[[], Any]


# ==================================================
# SIMULATOR
# ==================================================

class Simulator:

    EXIT_OPTION = "0"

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

        self.weather_repository = weather_repository

        self.weather_data = (
            self.weather_repository.load()
        )

        self._running = False
        self._shutdown_complete = False

        self.actions: Mapping[str, MenuAction] = (
            MappingProxyType(
                self._build_actions()
            )
        )

    # ==================================================
    # VALIDATION
    # ==================================================

    @staticmethod
    def _validate_location(
        track: str,
        country: str,
    ) -> None:

        if not isinstance(track, str) or not track.strip():

            raise ValueError(
                "Track name cannot be empty."
            )

        if not isinstance(country, str) or not country.strip():

            raise ValueError(
                "Country cannot be empty."
            )

    # ==================================================
    # ACTION REGISTRY
    # ==================================================

    def _build_actions(self) -> dict[str, MenuAction]:

        return {

            "1": MenuAction(
                "Your team",
                self.team_management,
            ),

            "2": MenuAction(
                "Fuel management",
                lambda: fuel(self.track),
            ),

            "3": MenuAction(
                "Tire simulation",
                tire_simulation,
            ),

            "4": MenuAction(
                "Weather conditions",
                self.weather_conditions,
            ),

            "5": MenuAction(
                "Bolide problems",
                problem,
            ),

            "6": MenuAction(
                "Engine optimization",
                mode,
            ),

            "7": MenuAction(
                "Qualifying analytics",
                self.qualifying_analytics,
            ),

            "8": MenuAction(
                "Fuel consumption",
                self.fuel_consumption,
            ),

            "9": MenuAction(
                "Bolide inspection",
                bolide,
            ),

            "10": MenuAction(
                "Competition analytics",
                self.competition_analytics,
            ),

            "11": MenuAction(
                "Driver analytics",
                self.driver_analytics,
            ),

            "12": MenuAction(
                "Race simulation",
                self.race_simulation,
            ),
        }

    # ==================================================
    # ACTIONS
    # ==================================================

    def weather_conditions(self) -> None:

        tires(self.weather_data)

    def qualifying_analytics(self) -> None:

        analyze_qualifying(self.track)

    def competition_analytics(self) -> None:

        result = analyze_competition(
            {"soft", "medium", "hard"},
            {"soft", "wet"},
        )

        print("\nCOMPETITION ANALYTICS")

        print(
            "Common tires:",
            result["common"],
        )

        print(
            "Our exclusive tires:",
            result["exclusive"],
        )

        print(
            "Competition exclusive tires:",
            result["competition_only"],
        )

    def fuel_consumption(self) -> None:

        consumption(
            self.driver_manager.drivers
        )

    def driver_analytics(self) -> None:

        results = fastlap(
            self.driver_manager.drivers
        )

        display_fastlap(results)

    def race_simulation(self) -> None:

        run_race(
            track=self.track,
        )

    def team_management(self) -> None:

        result = manage_team(
            list(self.driver_manager.drivers)
        )

        if result is None:
            return

        if not self.driver_manager.update(result):

            self.logger.warning(
                "Invalid driver data returned by team management."
            )

            print(
                "\nWARNING: Driver data was not updated."
            )

            return

        self.logger.info(
            "Driver configuration successfully updated."
        )

    # ==================================================
    # DISPLAY
    # ==================================================

    def show_header(self) -> None:

        print("\n" + "=" * 45)

        print(
            f"       {self.config.app_name}"
        )

        print("=" * 45)

        print(f"Track:   {self.track}")
        print(f"Country: {self.country}")

        print("=" * 45)

    def show_menu(self) -> None:

        print("\n" + "#" * 45)

        print(
            f"{self.country.upper()} GP - "
            f"{self.track.upper()}"
        )

        print("#" * 45)

        for number, action in self.actions.items():

            print(
                f"{number:>2}. {action.description}"
            )

        print(
            f"{self.EXIT_OPTION:>2}. Exit"
        )

        print("#" * 45)

    # ==================================================
    # INPUT
    # ==================================================

    @staticmethod
    def get_input(prompt: str) -> str:

        while True:

            try:

                value = input(prompt).strip()

            except EOFError:
                raise

            if value:
                return value

            print(
                "Input cannot be empty!"
            )

    # ==================================================
    # EXECUTION
    # ==================================================

    def execute_choice(self, choice: str) -> None:

        action = self.actions.get(choice)

        if action is None:

            print("\nUnknown option!")

            self.logger.warning(
                "Invalid menu choice: %s",
                choice,
            )

            return

        print("\nStarting operation...")

        self.logger.info(
            "Starting operation: %s",
            action.description,
        )

        try:

            action.callback()

        except KeyboardInterrupt:

            print("\nOperation interrupted.")

            self.logger.warning(
                "Operation interrupted: %s",
                action.description,
            )

        except Exception:

            self.logger.exception(
                "Unexpected error executing: %s",
                action.description,
            )

            print(
                "\nAn unexpected error occurred!"
            )

            print(
                "Check simulator.log for details."
            )

        else:

            self.logger.info(
                "Operation completed: %s",
                action.description,
            )

    # ==================================================
    # MENU CONTROL
    # ==================================================

    @staticmethod
    def pause() -> None:

        try:

            input(
                "\nPress Enter to return to menu..."
            )

        except EOFError:
            pass

    def run(self) -> None:

        if self._shutdown_complete:
            return

        self._running = True

        try:

            self.show_header()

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

                if choice == self.EXIT_OPTION:
                    break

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
# APPLICATION
# ==================================================

def main() -> None:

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

        repository = WeatherRepository(
            config.weather_file,
            logger,
        )

        simulator = Simulator(
            track=track,
            country=country,
            config=config,
            logger=logger,
            weather_repository=repository,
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

        close_logging(logger)


if __name__ == "__main__":
    main()


