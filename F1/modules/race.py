# modules/race.py

from __future__ import annotations

import csv
import json
import logging
import math
import os
import tempfile
import urllib.error
import urllib.parse
import urllib.request

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


# ============================================================
# EXCEPTIONS
# ============================================================

class RaceError(Exception):
    """Base exception for race simulator."""


class RaceRepositoryError(RaceError):
    """Repository operation failed."""


class F1APIError(RaceRepositoryError):
    """F1 API communication failed."""


# ============================================================
# CONFIGURATION
# ============================================================

@dataclass(frozen=True, slots=True)
class RaceConfig:

    records_file: Path = Path("records.csv")
    results_file: Path = Path("results.txt")

    number_of_drivers: int = 5

    min_time: float = 0.001
    max_time: float = 10000.0

    encoding: str = "utf-8"

    api_timeout: float = 20.0

    def __post_init__(self) -> None:

        if not isinstance(self.records_file, Path):
            raise TypeError("records_file must be a Path.")

        if not isinstance(self.results_file, Path):
            raise TypeError("results_file must be a Path.")

        if (
            isinstance(self.number_of_drivers, bool)
            or not isinstance(self.number_of_drivers, int)
            or self.number_of_drivers < 1
        ):
            raise ValueError(
                "number_of_drivers must be a positive integer."
            )

        for name, value in (
            ("min_time", self.min_time),
            ("max_time", self.max_time),
            ("api_timeout", self.api_timeout),
        ):

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"{name} must be finite."
                )

        if self.min_time <= 0:
            raise ValueError("min_time must be positive.")

        if self.max_time <= self.min_time:
            raise ValueError(
                "max_time must exceed min_time."
            )

        if self.api_timeout <= 0:
            raise ValueError(
                "api_timeout must be positive."
            )

        if (
            not isinstance(self.encoding, str)
            or not self.encoding.strip()
        ):
            raise ValueError(
                "encoding cannot be empty."
            )


# ============================================================
# DATA MODELS
# ============================================================

@dataclass(frozen=True, slots=True)
class RaceRecord:

    track: str
    grand_prix: str
    time: str
    driver: str
    team: str
    year: str


@dataclass(frozen=True, slots=True)
class DriverResult:

    driver: str
    time: float
    position: int


@dataclass(frozen=True, slots=True)
class F1Driver:

    driver_id: str
    name: str
    nationality: str


@dataclass(frozen=True, slots=True)
class F1Race:

    season: str
    round: str
    grand_prix: str
    circuit: str
    date: str


# ============================================================
# JOLPICA F1 API REPOSITORY
# ============================================================

class JolpicaRaceRepository:

    BASE_URL = "https://api.jolpi.ca/ergast/f1"

    def __init__(
        self,
        logger: logging.Logger,
        timeout: float = 20.0,
        max_response_bytes: int = 5_000_000,
    ) -> None:

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("Invalid timeout.")

        if (
            isinstance(max_response_bytes, bool)
            or not isinstance(max_response_bytes, int)
            or max_response_bytes < 1
        ):
            raise ValueError("Invalid response size limit.")

        self.logger = logger
        self.timeout = timeout
        self.max_response_bytes = max_response_bytes

    # --------------------------------------------------------
    # HTTP REQUEST
    # --------------------------------------------------------

    def _request(
        self,
        endpoint: str,
        params: dict[str, str] | None = None,
    ) -> dict:

        endpoint = endpoint.strip("/")

        url = f"{self.BASE_URL}/{endpoint}/"

        if params:
            url += "?" + urllib.parse.urlencode(params)

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "F1RaceSimulator/4.0",
                "Accept": "application/json",
            },
        )

        try:

            with urllib.request.urlopen(
                request,
                timeout=self.timeout,
            ) as response:

                content_type = response.headers.get(
                    "Content-Type",
                    "",
                )

                if "json" not in content_type.casefold():
                    raise F1APIError(
                        "Unexpected API response type."
                    )

                raw_data = response.read(
                    self.max_response_bytes + 1
                )

                if len(raw_data) > self.max_response_bytes:
                    raise F1APIError(
                        "API response exceeded size limit."
                    )

            data = json.loads(
                raw_data.decode("utf-8")
            )

        except urllib.error.URLError as exc:

            raise F1APIError(
                f"Network request failed: {exc}"
            ) from exc

        except (
            TimeoutError,
            OSError,
        ) as exc:

            raise F1APIError(
                f"HTTP request failed: {exc}"
            ) from exc

        except (
            json.JSONDecodeError,
            UnicodeDecodeError,
        ) as exc:

            raise F1APIError(
                "Invalid API JSON response."
            ) from exc

        if not isinstance(data, dict):
            raise F1APIError(
                "Invalid API response structure."
            )

        mr_data = data.get("MRData")

        if not isinstance(mr_data, dict):
            raise F1APIError(
                "Missing MRData."
            )

        # IMPORTANT:
        # Reject anything that is not F1.

        if mr_data.get("series") != "f1":
            raise F1APIError(
                "API response does not belong to F1."
            )

        return mr_data

    # --------------------------------------------------------
    # SEARCH CIRCUIT
    # --------------------------------------------------------

    def search_circuit(
        self,
        track: str,
    ) -> dict | None:

        if not isinstance(track, str) or not track.strip():
            raise ValueError("Track cannot be empty.")

        normalized_track = track.casefold().strip()

        offset = 0

        while True:

            data = self._request(
                "circuits",
                {
                    "limit": "100",
                    "offset": str(offset),
                },
            )

            circuit_table = data.get(
                "CircuitTable",
                {},
            )

            circuits = circuit_table.get(
                "Circuits",
                [],
            )

            if not isinstance(circuits, list):
                raise F1APIError(
                    "Invalid circuit list."
                )

            for circuit in circuits:

                location = circuit.get(
                    "Location",
                    {},
                )

                searchable = " ".join(
                    [
                        circuit.get("circuitId", ""),
                        circuit.get("circuitName", ""),
                        location.get("locality", ""),
                        location.get("country", ""),
                    ]
                ).casefold()

                if normalized_track in searchable:

                    self.logger.info(
                        "F1 circuit found: %s",
                        circuit.get("circuitName"),
                    )

                    return circuit

            total = int(data.get("total", "0"))

            offset += len(circuits)

            if not circuits or offset >= total:
                break

        return None

    # --------------------------------------------------------
    # LOAD F1 RACES FOR CIRCUIT
    # --------------------------------------------------------

    def load_circuit_races(
        self,
        circuit_id: str,
    ) -> tuple[F1Race, ...]:

        races: list[F1Race] = []

        offset = 0

        while True:

            data = self._request(
                f"circuits/{circuit_id}/races",
                {
                    "limit": "100",
                    "offset": str(offset),
                },
            )

            race_table = data.get(
                "RaceTable",
                {},
            )

            api_races = race_table.get(
                "Races",
                [],
            )

            if not isinstance(api_races, list):
                raise F1APIError(
                    "Invalid F1 race list."
                )

            for race in api_races:

                circuit = race.get(
                    "Circuit",
                    {},
                )

                races.append(
                    F1Race(
                        season=race.get("season", ""),
                        round=race.get("round", ""),
                        grand_prix=race.get("raceName", ""),
                        circuit=circuit.get(
                            "circuitName",
                            "",
                        ),
                        date=race.get("date", ""),
                    )
                )

            total = int(data.get("total", "0"))

            offset += len(api_races)

            if not api_races or offset >= total:
                break

        return tuple(races)


    # --------------------------------------------------------
    # LOAD FASTEST LAP RECORDS
    # --------------------------------------------------------

    def load_fastest_laps(
        self,
        circuit_id: str,
        track: str,
    ) -> tuple[RaceRecord, ...]:

        records: list[RaceRecord] = []

        offset = 0

        while True:

            data = self._request(
                (
                    f"circuits/{circuit_id}/"
                    "fastest/1/results"
                ),
                {
                    "limit": "100",
                    "offset": str(offset),
                },
            )

            race_table = data.get(
                "RaceTable",
                {},
            )

            races = race_table.get(
                "Races",
                [],
            )

            if not isinstance(races, list):
                raise F1APIError(
                    "Invalid fastest lap response."
                )

            for race in races:

                season = race.get("season", "")
                grand_prix = race.get("raceName", "")

                results = race.get(
                    "Results",
                    [],
                )

                for result in results:

                    driver = result.get(
                        "Driver",
                        {},
                    )

                    constructor = result.get(
                        "Constructor",
                        {},
                    )

                    fastest_lap = result.get(
                        "FastestLap",
                        {},
                    )

                    lap_time = fastest_lap.get(
                        "Time",
                        {},
                    ).get("time")

                    driver_name = " ".join(
                        filter(
                            None,
                            [
                                driver.get("givenName"),
                                driver.get("familyName"),
                            ],
                        )
                    )

                    team_name = constructor.get(
                        "name",
                        "Unknown",
                    )

                    if not all(
                        [
                            season,
                            grand_prix,
                            lap_time,
                            driver_name,
                        ]
                    ):
                        continue

                    records.append(
                        RaceRecord(
                            track=track,
                            grand_prix=grand_prix,
                            time=lap_time,
                            driver=driver_name,
                            team=team_name,
                            year=season,
                        )
                    )

            total = int(data.get("total", "0"))

            offset += len(races)

            if not races or offset >= total:
                break

        return tuple(records)

    # --------------------------------------------------------
    # LOAD ALL HISTORICAL F1 RECORDS
    # --------------------------------------------------------

    def load_records(
        self,
        track: str,
    ) -> tuple[RaceRecord, ...]:

        try:

            self.logger.info(
                "Searching F1 database for %s.",
                track,
            )

            circuit = self.search_circuit(track)

            if circuit is None:

                self.logger.warning(
                    "F1 circuit not found: %s",
                    track,
                )

                return ()

            circuit_id = circuit.get("circuitId")

            if not isinstance(circuit_id, str):
                raise F1APIError(
                    "Invalid circuit identifier."
                )

            circuit_name = circuit.get(
                "circuitName",
                track,
            )

            self.logger.info(
                "Loading historical F1 records for %s.",
                circuit_name,
            )

            records = self.load_fastest_laps(
                circuit_id,
                circuit_name,
            )

            self.logger.info(
                "Retrieved %d historical F1 records.",
                len(records),
            )

            return records

        except F1APIError:

            self.logger.exception(
                "F1 API retrieval failed."
            )

            return ()

    # --------------------------------------------------------
    # LOAD ACTUAL RACE RESULTS
    # --------------------------------------------------------

    def load_race_results(
        self,
        season: int,
        round_number: int,
    ) -> list[dict]:

        if (
            isinstance(season, bool)
            or not isinstance(season, int)
            or season < 1950
        ):
            raise ValueError("Invalid F1 season.")

        if (
            isinstance(round_number, bool)
            or not isinstance(round_number, int)
            or round_number < 1
        ):
            raise ValueError("Invalid race round.")

        data = self._request(
            f"{season}/{round_number}/results",
            {
                "limit": "100",
            },
        )

        races = data.get(
            "RaceTable",
            {},
        ).get(
            "Races",
            [],
        )

        if not isinstance(races, list):
            raise F1APIError(
                "Invalid race results."
            )

        if not races:
            return []

        results = races[0].get(
            "Results",
            [],
        )

        if not isinstance(results, list):
            raise F1APIError(
                "Invalid driver results."
            )

        return results

    # --------------------------------------------------------
    # DISPLAY ACTUAL RACE RESULTS
    # --------------------------------------------------------

    def format_actual_results(
        self,
        results: list[dict],
    ) -> str:

        lines = [
            "OFFICIAL FORMULA ONE RACE RESULTS",
            "=" * 75,
            f"{'Pos':<7}{'Driver':<25}"
            f"{'Team':<20}{'Points':>10}",
            "-" * 75,
        ]

        for result in results:

            driver = result.get(
                "Driver",
                {},
            )

            constructor = result.get(
                "Constructor",
                {},
            )

            name = " ".join(
                filter(
                    None,
                    [
                        driver.get("givenName"),
                        driver.get("familyName"),
                    ],
                )
            )

            team = constructor.get(
                "name",
                "Unknown",
            )

            lines.append(
                f"{result.get('position', '?'):<7}"
                f"{name:<25}"
                f"{team:<20}"
                f"{result.get('points', '0'):>10}"
            )

        lines.append("=" * 75)

        return "\n".join(lines) + "\n"


# ============================================================
# RACE REPOSITORY
# ============================================================

class RaceRepository:

    CSV_FIELDS = (
        "track",
        "grand_prix",
        "time",
        "driver",
        "team",
        "year",
    )

    def __init__(
        self,
        config: RaceConfig,
        logger: logging.Logger,
    ) -> None:

        self.config = config
        self.logger = logger

    # --------------------------------------------------------
    # LOAD HISTORICAL F1 RECORDS FROM CSV
    # --------------------------------------------------------

    def load_records(
        self,
        track: str,
    ) -> tuple[RaceRecord, ...]:

        if not isinstance(track, str) or not track.strip():
            raise ValueError("Track cannot be empty.")

        file_path = self.config.records_file

        if not file_path.is_file():

            self.logger.warning(
                "Records file not found: %s",
                file_path,
            )

            return ()

        records: list[RaceRecord] = []

        try:

            with file_path.open(
                "r",
                encoding=self.config.encoding,
                newline="",
            ) as file:

                reader = csv.DictReader(file)

                if reader.fieldnames is None:
                    return ()

                headers = [
                    field.strip().casefold()
                    if field is not None
                    else ""
                    for field in reader.fieldnames
                ]

                if (
                    len(headers) != len(self.CSV_FIELDS)
                    or len(set(headers)) != len(headers)
                    or set(headers) != set(self.CSV_FIELDS)
                ):
                    raise ValueError(
                        "Invalid CSV headers."
                    )

                for line_number, row in enumerate(
                    reader,
                    start=2,
                ):

                    if None in row:
                        self.logger.warning(
                            "Extra columns at line %d.",
                            line_number,
                        )
                        continue

                    normalized = {
                        key.strip().casefold(): value
                        for key, value in row.items()
                        if key is not None
                    }

                    if any(
                        not isinstance(normalized.get(field), str)
                        or not normalized[field].strip()
                        for field in self.CSV_FIELDS
                    ):
                        self.logger.warning(
                            "Invalid CSV row at line %d.",
                            line_number,
                        )
                        continue

                    values = {
                        key: value.strip()
                        for key, value in normalized.items()
                    }

                    if (
                        values["track"].casefold()
                        != track.strip().casefold()
                    ):
                        continue

                    records.append(
                        RaceRecord(**values)
                    )

        except (
            OSError,
            UnicodeError,
            csv.Error,
            ValueError,
        ):

            self.logger.exception(
                "Unable to load race records."
            )

            return ()

        return tuple(records)

    # --------------------------------------------------------
    # FORMAT SIMULATED RESULTS
    # --------------------------------------------------------

    @staticmethod
    def format_results(
        results: Iterable[DriverResult],
    ) -> str:

        lines = [
            "FORMULA ONE SIMULATION RESULTS",
            "=" * 55,
            f"{'Position':<12}{'Driver':<25}{'Time':>12}",
            "-" * 55,
        ]

        for result in results:

            lines.append(
                f"{result.position:<12}"
                f"{result.driver:<25}"
                f"{result.time:>12.3f}"
            )

        lines.append("=" * 55)

        return "\n".join(lines) + "\n"

    # --------------------------------------------------------
    # ATOMIC SAVE RESULTS
    # --------------------------------------------------------

    def save_results(
        self,
        results: Iterable[DriverResult],
    ) -> None:

        file_path = self.config.results_file
        temporary_path: Path | None = None

        try:

            content = self.format_results(results)

            file_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            descriptor, temporary_name = tempfile.mkstemp(
                dir=file_path.parent,
                prefix=f".{file_path.name}.",
                suffix=".tmp",
            )

            temporary_path = Path(temporary_name)

            with os.fdopen(
                descriptor,
                "w",
                encoding=self.config.encoding,
                newline="",
            ) as file:

                file.write(content)
                file.flush()
                os.fsync(file.fileno())

            os.replace(
                temporary_path,
                file_path,
            )

            self.logger.info(
                "Results saved to %s.",
                file_path,
            )

        except OSError as exc:

            self.logger.exception(
                "Unable to save results."
            )

            raise RaceRepositoryError(
                "Could not save race results."
            ) from exc

        finally:

            if temporary_path is not None:

                try:

                    temporary_path.unlink(
                        missing_ok=True
                    )

                except OSError:

                    self.logger.exception(
                        "Temporary file cleanup failed."
                    )


# ============================================================
# RACE INPUT
# ============================================================

class RaceInput:

    def __init__(
        self,
        config: RaceConfig,
        input_func: Callable[[str], str] = input,
        output_func: Callable[[str], None] = print,
    ) -> None:

        self.config = config
        self.input_func = input_func
        self.output_func = output_func

    # --------------------------------------------------------
    # DRIVER INPUT
    # --------------------------------------------------------

    def get_driver(
        self,
        number: int,
    ) -> str:

        while True:

            driver = self.input_func(
                f"Enter F1 driver {number}: "
            )

            if not isinstance(driver, str):

                self.output_func(
                    "Driver name must be text."
                )

                continue

            driver = driver.strip()

            if driver:
                return driver

            self.output_func(
                "Driver name cannot be empty."
            )

    # --------------------------------------------------------
    # LAP TIME INPUT
    # --------------------------------------------------------

    def get_time(
        self,
        driver: str,
    ) -> float:

        while True:

            raw_value = self.input_func(
                f"Enter lap time for {driver}: "
            )

            try:

                if not isinstance(raw_value, str):
                    raise ValueError

                value = float(raw_value.strip())

                if not math.isfinite(value):
                    raise ValueError

                if not (
                    self.config.min_time
                    <= value
                    <= self.config.max_time
                ):
                    raise ValueError

                return value

            except ValueError:

                self.output_func(
                    "Enter a valid lap time between "
                    f"{self.config.min_time} and "
                    f"{self.config.max_time}."
                )


# ============================================================
# RACE SERVICE
# ============================================================

class RaceService:

    def __init__(
        self,
        repository: RaceRepository,
        race_input: RaceInput,
        api_repository: JolpicaRaceRepository,
        logger: logging.Logger,
        output_func: Callable[[str], None] = print,
    ) -> None:

        self.repository = repository
        self.race_input = race_input
        self.api_repository = api_repository
        self.logger = logger
        self.output_func = output_func

    # --------------------------------------------------------
    # HISTORICAL F1 RECORDS
    # --------------------------------------------------------

    def display_records(
        self,
        track: str,
    ) -> None:

        self.output_func(
            "\nSearching official F1 database..."
        )

        records = self.api_repository.load_records(
            track
        )

        if not records:

            self.output_func(
                f"No historical F1 records found for {track}."
            )

            return

        self.output_func(
            "\nFORMULA ONE HISTORICAL FASTEST LAPS"
        )

        for record in records:

            self.output_func(
                f"\nChampionship: Formula One\n"
                f"Track:  {record.track}\n"
                f"GP:     {record.grand_prix}\n"
                f"Time:   {record.time}\n"
                f"Driver: {record.driver}\n"
                f"Team:   {record.team}\n"
                f"Year:   {record.year}"
            )

    # --------------------------------------------------------
    # ACTUAL F1 RESULTS
    # --------------------------------------------------------

    def display_actual_results(
        self,
        season: int,
        round_number: int,
    ) -> None:

        results = self.api_repository.load_race_results(
            season,
            round_number,
        )

        if not results:

            self.output_func(
                "No official F1 results found."
            )

            return

        self.output_func(
            self.api_repository.format_actual_results(
                results
            )
        )

    # --------------------------------------------------------
    # COLLECT SIMULATED RESULTS
    # --------------------------------------------------------

    def collect_results(
        self,
    ) -> tuple[DriverResult, ...]:

        config = self.repository.config

        collected: list[tuple[str, float]] = []
        driver_names: set[str] = set()

        for number in range(
            1,
            config.number_of_drivers + 1,
        ):

            while True:

                driver = self.race_input.get_driver(
                    number
                )

                normalized = driver.casefold()

                if normalized not in driver_names:

                    driver_names.add(normalized)
                    break

                self.output_func(
                    "This driver has already been entered."
                )

            lap_time = self.race_input.get_time(
                driver
            )

            collected.append(
                (driver, lap_time)
            )

        collected.sort(
            key=lambda result: result[1]
        )

        results: list[DriverResult] = []

        previous_time: float | None = None
        previous_position = 0

        for index, (driver, lap_time) in enumerate(
            collected,
            start=1,
        ):

            if lap_time != previous_time:
                previous_position = index

            results.append(
                DriverResult(
                    driver=driver,
                    time=lap_time,
                    position=previous_position,
                )
            )

            previous_time = lap_time

        return tuple(results)

    # --------------------------------------------------------
    # DISPLAY SIMULATION RESULTS
    # --------------------------------------------------------

    def display_results(
        self,
        results: tuple[DriverResult, ...],
    ) -> None:

        self.output_func(
            "\n" + self.repository.format_results(
                results
            )
        )

    # --------------------------------------------------------
    # EXECUTE SIMULATION
    # --------------------------------------------------------

    def run(
        self,
        track: str,
    ) -> tuple[DriverResult, ...]:

        if not isinstance(track, str) or not track.strip():
            raise ValueError(
                "Track cannot be empty."
            )

        track = track.strip()

        self.logger.info(
            "Starting F1 simulation: %s",
            track,
        )

        self.display_records(track)

        results = self.collect_results()

        self.display_results(results)

        self.repository.save_results(results)

        self.logger.info(
            "F1 simulation completed: %s",
            track,
        )

        return results


# ============================================================
# PUBLIC API
# ============================================================

def race(
    track: str,
    config: RaceConfig | None = None,
    logger: logging.Logger | None = None,
    input_func: Callable[[str], str] = input,
    output_func: Callable[[str], None] = print,
    api_repository: (
        JolpicaRaceRepository | None
    ) = None,
) -> tuple[DriverResult, ...]:

    config = config or RaceConfig()

    logger = logger or logging.getLogger(
        "f1_simulator"
    )

    repository = RaceRepository(
        config=config,
        logger=logger,
    )

    race_input = RaceInput(
        config=config,
        input_func=input_func,
        output_func=output_func,
    )

    if api_repository is None:

        api_repository = JolpicaRaceRepository(
            logger=logger,
            timeout=config.api_timeout,
        )

    service = RaceService(
        repository=repository,
        race_input=race_input,
        api_repository=api_repository,
        logger=logger,
        output_func=output_func,
    )

    return service.run(track)


# ============================================================
# ACTUAL F1 RACE RESULTS PUBLIC API
# ============================================================

def actual_f1_results(
    season: int,
    round_number: int,
    logger: logging.Logger | None = None,
    output_func: Callable[[str], None] = print,
) -> None:

    logger = logger or logging.getLogger(
        "f1_simulator"
    )

    api_repository = JolpicaRaceRepository(
        logger=logger,
    )

    results = api_repository.load_race_results(
        season,
        round_number,
    )

    output_func(
        api_repository.format_actual_results(
            results
        )
        if results
        else "No official F1 results found."
    )


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(name)s | "
            "%(message)s"
        ),
    )

    try:

        # F1 simulation at Suzuka.

        race("Suzuka")

        # Example of actual historical F1 results:
        #
        # actual_f1_results(2024, 4)

    except (
        RaceError,
        ValueError,
        EOFError,
    ) as exc:

        logging.getLogger(
            "f1_simulator"
        ).error(
            "Application terminated: %s",
            exc,
        )

