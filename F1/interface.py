# interface.py

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from modules.bolide import BolideConfig, bolide
from modules.box import problem
from modules.competition import analytics as analyze_competition
from modules.consumption import consumption
from modules.driver_validation import validate_driver_names
from modules.engine import EngineMode, mode
from modules.fastlap import display_fastlap, fastlap
from modules.fuel import FuelResult, fuel
from modules.qualifying import analytics as analyze_qualifying
from modules.race import (
    FallbackRecordsProvider,
    JolpicaRaceRepository,
    RaceConfig,
    RaceRepository,
    race as run_race,
)
from modules.team import manage_team
from modules.tires import TireWearStep, tire_simulation
from modules.weather import normalize_weather_data, tires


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

    @property
    def records_file(self) -> Path:
        return self.base_dir / "records.csv"

    @property
    def results_file(self) -> Path:
        return self.base_dir / "results.txt"


@dataclass(slots=True)
class SimulationState:
    drivers: tuple[str, ...]
    bolide_config: BolideConfig | None = None
    engine_mode: EngineMode | None = None
    tire_history: tuple[TireWearStep, ...] = ()
    fuel_result: FuelResult | None = None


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
        config.base_dir.mkdir(parents=True, exist_ok=True)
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

class WeatherRepository:
    def __init__(
        self,
        file_path: Path,
        logger: logging.Logger,
    ) -> None:
        self.file_path = Path(file_path)
        self.logger = logger

        self._cache_signature: tuple[int, int] | None = None
        self._cached_raw: dict[str, Any] = {}
        self._cached_normalized: dict[str, tuple[str, ...]] = {}

    def load(self) -> dict[str, Any]:
        if not self.file_path.is_file():
            self.logger.warning(
                "Weather file not found: %s",
                self.file_path,
            )
            self._cache_signature = None
            self._cached_raw = {}
            self._cached_normalized = {}
            return {}

        try:
            stat = self.file_path.stat()
            signature = (stat.st_mtime_ns, stat.st_size)

            if (
                self._cache_signature == signature
                and self._cached_raw
            ):
                return dict(self._cached_raw)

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

            self._cache_signature = signature
            self._cached_raw = dict(data)
            self._cached_normalized = normalize_weather_data(data)

            return dict(self._cached_raw)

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

    def load_normalized(self) -> dict[str, tuple[str, ...]]:
        self.load()
        return dict(self._cached_normalized)


class DriverManager:
    def __init__(self, drivers: tuple[str, ...]) -> None:
        try:
            self._drivers = validate_driver_names(drivers)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Invalid initial driver configuration."
            ) from exc

    @property
    def drivers(self) -> tuple[str, ...]:
        return self._drivers

    def update(self, drivers: Any) -> bool:
        try:
            self._drivers = validate_driver_names(drivers)
            return True
        except (TypeError, ValueError):
            return False


@dataclass(frozen=True, slots=True)
class MenuAction:
    description: str
    callback: Callable[[], Any]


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
        self.weather_data = self.weather_repository.load()
        self.normalized_weather = (
            self.weather_repository.load_normalized()
        )

        self.state = SimulationState(
            drivers=self.driver_manager.drivers
        )

        self._running = False
        self._shutdown_complete = False

        self.actions: Mapping[str, MenuAction] = (
            MappingProxyType(self._build_actions())
        )

    @staticmethod
    def _validate_location(
        track: str,
        country: str,
    ) -> None:
        if not isinstance(track, str) or not track.strip():
            raise ValueError("Track name cannot be empty.")

        if not isinstance(country, str) or not country.strip():
            raise ValueError("Country cannot be empty.")

    def _build_actions(self) -> dict[str, MenuAction]:
        return {
            "1": MenuAction(
                "Your team",
                self.team_management,
            ),
            "2": MenuAction(
                "Fuel management",
                self.fuel_management,
            ),
            "3": MenuAction(
                "Tire simulation",
                self.tire_simulation_action,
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
                self.engine_optimization,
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
                self.bolide_inspection,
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

    def _sync_drivers_to_state(self) -> None:
        self.state.drivers = self.driver_manager.drivers

    def weather_conditions(self) -> None:
        self.weather_data = self.weather_repository.load()
        self.normalized_weather = (
            self.weather_repository.load_normalized()
        )
        tires(self.weather_data)

    def qualifying_analytics(self) -> None:
        analyze_qualifying(self.track)

    def competition_analytics(self) -> None:
        ours = {"soft", "medium", "hard"}

        if (
            self.state.bolide_config is not None
            and getattr(
                self.state.bolide_config,
                "tires",
                None,
            )
        ):
            ours.add(
                str(
                    self.state.bolide_config.tires
                ).casefold()
            )

        result = analyze_competition(
            ours,
            {"soft", "wet"},
        )

        print("\nCOMPETITION ANALYTICS")
        print("Common tires:", result["common"])
        print("Our exclusive tires:", result["exclusive"])
        print(
            "Competition exclusive tires:",
            result["competition_only"],
        )

    def fuel_consumption(self) -> None:
        self._sync_drivers_to_state()
        consumption(self.state.drivers)

    def fuel_management(self) -> None:
        result = fuel(self.track)

        if isinstance(result, FuelResult):
            self.state.fuel_result = result

    def tire_simulation_action(self) -> None:
        compound = (
            str(self.state.bolide_config.tires)
            if (
                self.state.bolide_config is not None
                and getattr(
                    self.state.bolide_config,
                    "tires",
                    None,
                )
            )
            else "medium"
        )

        # EngineMode se poredi direktno.
        # Nema poređenja sa stringovima velikim slovima.
        mode_value = self.state.engine_mode

        if mode_value == EngineMode.QUALY:
            track_factor = 1.15
        elif mode_value == EngineMode.ECO:
            track_factor = 0.90
        else:
            track_factor = 1.0

        steps = tire_simulation(
            compound=compound,
            track_factor=track_factor,
        )

        if steps:
            self.state.tire_history = tuple(steps)

    def engine_optimization(self) -> None:
        selected = mode()

        if selected is not None:
            if isinstance(selected, EngineMode):
                self.state.engine_mode = selected
            else:
                try:
                    self.state.engine_mode = EngineMode(selected)
                except ValueError:
                    self.state.engine_mode = None

    def bolide_inspection(self) -> None:
        config_result = bolide()

        if isinstance(config_result, BolideConfig):
            self.state.bolide_config = config_result

    def driver_analytics(self) -> None:
        self._sync_drivers_to_state()

        results = fastlap(self.state.drivers)
        display_fastlap(results)

    def race_simulation(self) -> None:
        self._sync_drivers_to_state()

        race_cfg = RaceConfig(
            records_file=self.config.records_file,
            results_file=self.config.results_file,
            number_of_drivers=len(self.state.drivers),
        )

        api_repo = JolpicaRaceRepository(
            logger=self.logger,
            timeout=race_cfg.api_timeout,
        )

        csv_repo = RaceRepository(
            config=race_cfg,
            logger=self.logger,
        )

        provider = FallbackRecordsProvider(
            primary=api_repo,
            fallback=csv_repo,
            logger=self.logger,
        )

        run_race(
            track=self.track,
            config=race_cfg,
            logger=self.logger,
            records_provider=provider,
            api_repository=api_repo,
            preset_drivers=self.state.drivers,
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

        self._sync_drivers_to_state()

        self.logger.info(
            "Driver configuration successfully updated."
        )

    def show_header(self) -> None:
        print("\n" + "=" * 45)
        print(f"       {self.config.app_name}")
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

        print(f"{self.EXIT_OPTION:>2}. Exit")
        print("#" * 45)

    @staticmethod
    def get_input(prompt: str) -> str:
        while True:
            try:
                value = input(prompt).strip()
            except EOFError:
                raise

            if value:
                return value

            print("Input cannot be empty!")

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

            print("\nAn unexpected error occurred!")
            print("Check simulator.log for details.")

        else:
            self.logger.info(
                "Operation completed: %s",
                action.description,
            )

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
                    print("\nInput stream closed.")
                    break

                if choice == self.EXIT_OPTION:
                    break

                self.execute_choice(choice)

                if self._running:
                    self.pause()

        except KeyboardInterrupt:
            print("\n\nProgram interrupted.")
            self.logger.warning(
                "Main menu interrupted."
            )

        finally:
            self.shutdown()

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
        print("\nProgram terminated.")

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
