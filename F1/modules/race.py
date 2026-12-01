from __future__ import annotations

import csv
import logging
import math
import os
import tempfile
import json
import re
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable


# ==================================================
# CONFIGURATION
# ==================================================

@dataclass(frozen=True, slots=True)
class RaceConfig:

    records_file: Path = Path("records.csv")
    results_file: Path = Path("results.txt")

    number_of_drivers: int = 5

    min_time: float = 0.001
    max_time: float = 10000.0

    encoding: str = "utf-8"

    def __post_init__(self) -> None:

        if not isinstance(self.records_file, Path):
            raise TypeError("Records file must be a Path.")

        if not isinstance(self.results_file, Path):
            raise TypeError("Results file must be a Path.")

        if (
            isinstance(self.number_of_drivers, bool)
            or not isinstance(self.number_of_drivers, int)
            or self.number_of_drivers < 1
        ):
            raise ValueError(
                "Number of drivers must be a positive integer."
            )

        if (
            isinstance(self.min_time, bool)
            or isinstance(self.max_time, bool)
            or not isinstance(self.min_time, (int, float))
            or not isinstance(self.max_time, (int, float))
            or not math.isfinite(self.min_time)
            or not math.isfinite(self.max_time)
            or self.min_time <= 0
            or self.max_time <= self.min_time
        ):
            raise ValueError("Invalid race time limits.")

        if (
            not isinstance(self.encoding, str)
            or not self.encoding.strip()
        ):
            raise ValueError("Encoding cannot be empty.")


# ==================================================
# DATA MODELS
# ==================================================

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


# ==================================================
# WIKIPEDIA REPOSITORY
# ==================================================

class WikipediaRaceRepository:

    API_URL = "https://en.wikipedia.org/w/api.php"

    def __init__(
        self,
        logger: logging.Logger,
        timeout: int = 20,
    ) -> None:

        self.logger = logger
        self.timeout = timeout

    # ----------------------------------------------
    # API REQUEST
    # ----------------------------------------------

    def _request(self, params: dict) -> dict:

        url = (
            self.API_URL
            + "?"
            + urllib.parse.urlencode(params)
        )

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "F1RaceSimulator/1.0 (Python)"
            },
        )

        with urllib.request.urlopen(
            request,
            timeout=self.timeout,
        ) as response:

            data = json.loads(
                response.read().decode("utf-8")
            )

        if "error" in data:
            raise ValueError(data["error"])

        return data

    # ----------------------------------------------
    # SEARCH WIKIPEDIA
    # ----------------------------------------------

    def search_track(self, track: str) -> str | None:

        data = self._request({
            "action": "query",
            "list": "search",
            "srsearch": f"{track} circuit",
            "srlimit": 10,
            "format": "json",
        })

        results = data.get(
            "query", {}
        ).get("search", [])

        if not results:
            return None

        # Prefer a result whose title contains the track name.
        normalized_track = track.casefold()

        for result in results:

            title = result.get("title", "")

            if normalized_track in title.casefold():
                return title

        return results[0].get("title")

    # ----------------------------------------------
    # GET HTML
    # ----------------------------------------------

    def get_page(self, title: str) -> str:

        data = self._request({
            "action": "parse",
            "page": title,
            "prop": "text",
            "format": "json",
        })

        return data["parse"]["text"]["*"]

    # ----------------------------------------------
    # EXTRACT LAP RECORD
    # ----------------------------------------------

    def load_records(
        self,
        track: str,
    ) -> tuple[RaceRecord, ...]:

        try:

            self.logger.info(
                "Searching Wikipedia for %s.",
                track,
            )

            title = self.search_track(track)

            if not title:
                self.logger.warning(
                    "Wikipedia page not found."
                )
                return ()

            self.logger.info(
                "Wikipedia page found: %s",
                title,
            )

            html = self.get_page(title)

            soup = BeautifulSoup(
                html,
                "html.parser",
            )

            records = []

            for table in soup.find_all("table"):

                for row in table.find_all("tr"):

                    cells = row.find_all(
                        ["td", "th"],
                        recursive=False,
                    )

                    values = [
                        cell.get_text(" ", strip=True)
                        for cell in cells
                    ]

                    if len(values) < 4:
                        continue

                    joined = " ".join(values)

                    # Only Formula One records.
                    if "formula one" not in joined.casefold():
                        continue

                    time_match = re.search(
                        r"\b\d{1,2}:\d{2}\.\d{3}\b",
                        joined,
                    )

                    if not time_match:
                        continue

                    time_index = next(
                        (
                            i for i, value in enumerate(values)
                            if time_match.group() in value
                        ),
                        -1,
                    )

                    if time_index < 0:
                        continue

                    driver = (
                        values[time_index + 1]
                        if time_index + 1 < len(values)
                        else "Unknown"
                    )

                    vehicle = (
                        values[time_index + 2]
                        if time_index + 2 < len(values)
                        else "Unknown"
                    )

                    event = (
                        values[time_index + 3]
                        if time_index + 3 < len(values)
                        else ""
                    )

                    year_match = re.search(
                        r"\b(?:19|20)\d{2}\b",
                        event,
                    )

                    year = (
                        year_match.group()
                        if year_match
                        else "Unknown"
                    )

                    records.append(
                        RaceRecord(
                            track=track,
                            grand_prix=title,
                            time=time_match.group(),
                            driver=driver,
                            team=vehicle,
                            year=year,
                        )
                    )

            if records:

                self.logger.info(
                    "Successfully retrieved %s records.",
                    len(records),
                )

            else:

                self.logger.warning(
                    "No Formula One lap records found."
                )

            return tuple(records)

        except Exception:

            self.logger.exception(
                "Wikipedia retrieval failed."
            )

            return ()



# ==================================================
# REPOSITORY
# ==================================================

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

    # ----------------------------------------------
    # LOAD HISTORICAL RECORDS
    # ----------------------------------------------

    def load_records(
        self,
        track: str,
    ) -> tuple[RaceRecord, ...]:

        if not isinstance(track, str) or not track.strip():
            raise ValueError("Track name cannot be empty.")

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

                normalized_fields = tuple(
                    field.strip().casefold()
                    for field in reader.fieldnames
                    if field is not None
                )

                if (
                    len(normalized_fields) != len(self.CSV_FIELDS)
                    or set(normalized_fields) != set(self.CSV_FIELDS)
                ):
                    raise ValueError(
                        "Invalid race records CSV headers."
                    )

                for line_number, row in enumerate(
                    reader,
                    start=2,
                ):

                    if None in row:
                        self.logger.warning(
                            "Extra CSV columns at line %s.",
                            line_number,
                        )
                        continue

                    normalized_row = {
                        key.strip().casefold(): value
                        for key, value in row.items()
                        if key is not None
                    }

                    if any(
                        not isinstance(normalized_row.get(field), str)
                        or not normalized_row[field].strip()
                        for field in self.CSV_FIELDS
                    ):
                        self.logger.warning(
                            "Invalid CSV data at line %s.",
                            line_number,
                        )
                        continue

                    values = {
                        key: value.strip()
                        for key, value in normalized_row.items()
                    }

                    if (
                        values["track"].casefold()
                        != track.strip().casefold()
                    ):
                        continue

                    records.append(
                        RaceRecord(
                            **values
                        )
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

    # ----------------------------------------------
    # SAVE RESULTS
    # ----------------------------------------------

    def save_results(
        self,
        results: Iterable[DriverResult],
    ) -> None:

        file_path = self.config.results_file

        file_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        content = self.format_results(results)

        temporary_path: Path | None = None

        try:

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
                "Race results saved to %s.",
                file_path,
            )

        except OSError:

            self.logger.exception(
                "Unable to save race results."
            )

            raise

        finally:

            if temporary_path is not None:

                try:
                    temporary_path.unlink(missing_ok=True)

                except OSError:

                    self.logger.exception(
                        "Unable to remove temporary file: %s",
                        temporary_path,
                    )

    # ----------------------------------------------
    # FORMAT RESULTS
    # ----------------------------------------------

    @staticmethod
    def format_results(
        results: Iterable[DriverResult],
    ) -> str:

        lines = [
            "RACE RESULTS",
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


# ==================================================
# RACE INPUT
# ==================================================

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

    # ----------------------------------------------
    # DRIVER NAME
    # ----------------------------------------------

    def get_driver(self, number: int) -> str:

        while True:

            try:

                driver = self.input_func(
                    f"Enter driver {number}: "
                )

            except EOFError:
                raise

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

    # ----------------------------------------------
    # LAP TIME
    # ----------------------------------------------

    def get_time(self, driver: str) -> float:

        while True:

            raw_value = self.input_func(
                f"Enter time for {driver}: "
            )

            try:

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

            except (ValueError, AttributeError):

                self.output_func(
                    "Enter a valid positive race time "
                    f"between {self.config.min_time} "
                    f"and {self.config.max_time}."
                )


# ==================================================
# RACE SERVICE
# ==================================================

class RaceService:

    def __init__(
        self,
        repository: RaceRepository,
        race_input: RaceInput,
        logger: logging.Logger,
        output_func: Callable[[str], None] = print,
        wikipedia_repository: WikipediaRaceRepository | None = None,
    ) -> None:

        self.repository = repository
        self.race_input = race_input
        self.logger = logger
        self.output_func = output_func

        self.wikipedia_repository = wikipedia_repository

    # ----------------------------------------------
    # HISTORICAL RECORDS
    # ----------------------------------------------

    def display_records(self, track: str) -> None:

        self.output_func(
            "\nSearching Wikipedia..."
        )

        records = ()

        if self.wikipedia_repository is not None:

            records = self.wikipedia_repository.load_records(track)

        if records:

            self.output_func(
                "\nHISTORICAL RECORDS FROM WIKIPEDIA"
            )

        else:

            self.output_func(
                "\nWikipedia unavailable. Checking CSV..."
            )

            records = self.repository.load_records(track)

        if not records:

            self.output_func(
                f"No historical records found for {track}."
            )

            return

        for record in records:

            self.output_func(
                f"\nTrack:  {record.track}\n"
                f"GP:     {record.grand_prix}\n"
                f"Time:   {record.time}\n"
                f"Driver: {record.driver}\n"
                f"Team:   {record.team}\n"
                f"Year:   {record.year}"
            )

    # ----------------------------------------------
    # COLLECT RESULTS
    # ----------------------------------------------

    def collect_results(self) -> tuple[DriverResult, ...]:

        config = self.repository.config

        collected: list[tuple[str, float]] = []
        driver_names: set[str] = set()

        for number in range(
            1,
            config.number_of_drivers + 1,
        ):

            while True:

                driver = self.race_input.get_driver(number)

                normalized = driver.casefold()

                if normalized not in driver_names:
                    driver_names.add(normalized)
                    break

                self.output_func(
                    "This driver has already been entered."
                )

            lap_time = self.race_input.get_time(driver)

            collected.append(
                (driver, lap_time)
            )

        sorted_results = sorted(
            collected,
            key=lambda result: result[1],
        )

        results: list[DriverResult] = []

        previous_time: float | None = None
        previous_position = 0

        for index, (driver, lap_time) in enumerate(
            sorted_results,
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

    # ----------------------------------------------
    # DISPLAY RESULTS
    # ----------------------------------------------

    def display_results(
        self,
        results: tuple[DriverResult, ...],
    ) -> None:

        self.output_func(
            "\n" + self.repository.format_results(results)
        )

    # ----------------------------------------------
    # EXECUTE RACE
    # ----------------------------------------------

    def run(self, track: str) -> tuple[DriverResult, ...]:

        if not isinstance(track, str) or not track.strip():

            raise ValueError(
                "Track name cannot be empty."
            )

        track = track.strip()

        self.logger.info(
            "Starting race simulation for %s.",
            track,
        )

        self.display_records(track)

        results = self.collect_results()

        self.display_results(results)

        self.repository.save_results(results)

        self.logger.info(
            "Race simulation completed for %s.",
            track,
        )

        return results


# ==================================================
# PUBLIC API
# ==================================================

def race(
    track: str,
    config: RaceConfig | None = None,
    logger: logging.Logger | None = None,
    input_func: Callable[[str], str] = input,
    output_func: Callable[[str], None] = print,
) -> tuple[DriverResult, ...]:

    config = config or RaceConfig()

    logger = logger or logging.getLogger(
        "f1_simulator.race"
    )

    repository = RaceRepository(
        config=config,
        logger=logger,
    )

    wikipedia_repository = WikipediaRaceRepository(
    logger=logger,
    )

    race_input = RaceInput(
        config=config,
        input_func=input_func,
        output_func=output_func,
    )

    service = RaceService(
        repository=repository,
        race_input=race_input,
        logger=logger,
        output_func=output_func,
        wikipedia_repository=wikipedia_repository,
    )

    return service.run(track)
