# tests/race_test.py

import csv
import json
import logging
import urllib.error

from pathlib import Path
from typing import Callable, cast
from unittest.mock import Mock

import pytest

from modules.race import (
    RaceConfig,
    RaceRecord,
    DriverResult,
    F1Race,
    RaceInput,
    RaceRepository,
    RaceService,
    JolpicaRaceRepository,
    RaceRepositoryError,
    F1APIError,
    race,
    actual_f1_results,
)


@pytest.fixture
def logger():
    return logging.getLogger("test_f1_simulator")


@pytest.fixture
def config(tmp_path):
    return RaceConfig(
        records_file=tmp_path / "records.csv",
        results_file=tmp_path / "results.txt",
        number_of_drivers=3,
    )


@pytest.fixture
def repository(config, logger):
    return RaceRepository(config, logger)


@pytest.fixture
def sample_records():
    return (
        RaceRecord(
            "Suzuka",
            "Japanese Grand Prix",
            "1:30.983",
            "Max Verstappen",
            "Red Bull",
            "2023",
        ),
        RaceRecord(
            "Suzuka",
            "Japanese Grand Prix",
            "1:31.000",
            "Lewis Hamilton",
            "Mercedes",
            "2022",
        ),
    )


@pytest.fixture
def sample_results():
    return (
        DriverResult("Verstappen", 90.1, 1),
        DriverResult("Hamilton", 91.2, 2),
        DriverResult("Leclerc", 92.3, 3),
    )


@pytest.fixture
def api_repository(logger):
    return JolpicaRaceRepository(
        logger=logger,
        timeout=5,
        max_response_bytes=100_000,
    )


@pytest.fixture
def output():
    return Mock()


@pytest.fixture
def records_provider(sample_records):
    provider = Mock()
    provider.load_records.return_value = sample_records
    return provider


def make_input(values: list[object]) -> Callable[[str], str]:
    iterator = iter(values)

    def get_input(_: str) -> str:
        value = next(iterator)
        return cast(str, value)

    return get_input


def write_csv(path, headers, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(rows)


@pytest.fixture
def service(
    repository,
    config,
    logger,
    records_provider,
    output,
):
    return RaceService(
        repository=repository,
        race_input=RaceInput(
            config=config,
            input_func=make_input([]),
            output_func=lambda _: None,
        ),
        records_provider=records_provider,
        logger=logger,
        output_func=output,
    )


def test_default_config():
    config = RaceConfig()

    assert config.records_file == Path("records.csv")
    assert config.results_file == Path("results.txt")
    assert config.number_of_drivers == 5
    assert config.min_time == 0.001
    assert config.max_time == 10000.0


@pytest.mark.parametrize(
    "field,value",
    [
        ("records_file", "records.csv"),
        ("results_file", "results.txt"),
    ],
)
def test_config_requires_path_objects(field, value):
    with pytest.raises(TypeError):
        RaceConfig(**{field: value})


@pytest.mark.parametrize(
    "number",
    [0, -1, -5, 1.5, True, "5", None],
)
def test_config_rejects_invalid_driver_count(number):
    with pytest.raises(ValueError):
        RaceConfig(number_of_drivers=number)


@pytest.mark.parametrize(
    "field,value",
    [
        ("min_time", 0),
        ("min_time", -1),
        ("max_time", 0),
        ("max_time", -1),
        ("api_timeout", 0),
        ("api_timeout", -1),
        ("min_time", float("nan")),
        ("max_time", float("inf")),
        ("api_timeout", float("-inf")),
        ("min_time", True),
        ("max_time", False),
    ],
)
def test_config_rejects_invalid_numeric_values(field, value):
    with pytest.raises(ValueError):
        RaceConfig(**{field: value})


def test_config_rejects_max_time_smaller_than_min_time():
    with pytest.raises(ValueError):
        RaceConfig(min_time=10, max_time=5)


def test_config_rejects_equal_min_and_max_time():
    with pytest.raises(ValueError):
        RaceConfig(min_time=10, max_time=10)


@pytest.mark.parametrize(
    "encoding",
    ["", " ", None, 123],
)
def test_config_rejects_invalid_encoding(encoding):
    with pytest.raises(ValueError):
        RaceConfig(encoding=encoding)


def test_config_is_immutable(config):
    with pytest.raises(AttributeError):
        config.number_of_drivers = 10


# CSV REPOSITORY


def test_load_records_success(repository, config, sample_records):
    headers = repository.CSV_FIELDS

    rows = [
        tuple(getattr(record, field) for field in headers)
        for record in sample_records
    ]

    write_csv(config.records_file, headers, rows)

    records = repository.load_records("Suzuka")

    assert len(records) == 2
    assert records == sample_records


def test_load_records_case_insensitive(repository, config):
    write_csv(
        config.records_file,
        ["TRACK", "GRAND_PRIX", "TIME", "DRIVER", "TEAM", "YEAR"],
        [["Suzuka", "Japanese GP", "1:30.000", "Driver", "Team", "2024"]],
    )

    records = repository.load_records("sUzUkA")

    assert len(records) == 1
    assert records[0].track == "Suzuka"


def test_load_records_ignores_other_tracks(repository, config):
    write_csv(
        config.records_file,
        repository.CSV_FIELDS,
        [
            ["Monza", "Italian GP", "1:20.0", "Driver A", "Team A", "2024"],
            ["Suzuka", "Japanese GP", "1:30.0", "Driver B", "Team B", "2024"],
        ],
    )

    records = repository.load_records("Suzuka")

    assert len(records) == 1
    assert records[0].driver == "Driver B"


def test_load_records_missing_file(repository):
    assert repository.load_records("Suzuka") == ()


def test_load_records_empty_file(repository, config):
    config.records_file.write_text("", encoding="utf-8")

    assert repository.load_records("Suzuka") == ()


def test_load_records_invalid_headers(repository, config):
    write_csv(
        config.records_file,
        ["track", "driver", "time"],
        [["Suzuka", "Driver", "1:30"]],
    )

    assert repository.load_records("Suzuka") == ()


def test_load_records_duplicate_headers(repository, config):
    write_csv(
        config.records_file,
        ["track", "track", "time", "driver", "team", "year"],
        [["Suzuka", "Suzuka", "1:30", "Driver", "Team", "2024"]],
    )

    assert repository.load_records("Suzuka") == ()


def test_load_records_skips_empty_rows(repository, config):
    write_csv(
        config.records_file,
        repository.CSV_FIELDS,
        [
            ["Suzuka", "Japanese GP", "1:30", "Driver", "Team", "2024"],
            ["Suzuka", "", "1:31", "Driver B", "Team B", "2023"],
        ],
    )

    records = repository.load_records("Suzuka")

    assert len(records) == 1


def test_load_records_skips_extra_columns(repository, config):
    write_csv(
        config.records_file,
        repository.CSV_FIELDS,
        [
            ["Suzuka", "Japanese GP", "1:30", "Driver", "Team", "2024", "Extra"],
            ["Suzuka", "Japanese GP", "1:31", "Driver B", "Team B", "2023"],
        ],
    )

    records = repository.load_records("Suzuka")

    assert len(records) == 1
    assert records[0].driver == "Driver B"


@pytest.mark.parametrize("track", ["", " ", None, 123])
def test_load_records_rejects_invalid_track(repository, track):
    with pytest.raises(ValueError):
        repository.load_records(track)


def test_load_records_strips_whitespace(repository, config):
    write_csv(
        config.records_file,
        repository.CSV_FIELDS,
        [[" Suzuka ", " Japanese GP ", " 1:30 ", " Driver ", " Team ", " 2024 "]],
    )

    records = repository.load_records("Suzuka")

    assert records[0].driver == "Driver"
    assert records[0].team == "Team"


def test_load_records_invalid_encoding(repository, config):
    config.records_file.write_bytes(b"\xff\xfe\xfa")

    assert repository.load_records("Suzuka") == ()


def test_format_results(repository, sample_results):
    result = repository.format_results(sample_results)

    assert "FORMULA ONE SIMULATION RESULTS" in result
    assert "Verstappen" in result
    assert "Hamilton" in result
    assert "Leclerc" in result
    assert "90.100" in result
    assert result.endswith("\n")


def test_format_results_empty(repository):
    result = repository.format_results(())

    assert "FORMULA ONE SIMULATION RESULTS" in result
    assert result.endswith("\n")


def test_save_results(repository, config, sample_results):
    repository.save_results(sample_results)

    assert config.results_file.exists()

    content = config.results_file.read_text(encoding="utf-8")

    assert "Verstappen" in content
    assert "Hamilton" in content
    assert "Leclerc" in content


def test_save_results_creates_parent_directories(
    config,
    logger,
    sample_results,
):
    nested_config = RaceConfig(
        records_file=config.records_file,
        results_file=config.results_file.parent / "nested" / "results.txt",
        number_of_drivers=3,
    )

    nested_repository = RaceRepository(nested_config, logger)

    nested_repository.save_results(sample_results)

    assert nested_config.results_file.exists()


def test_save_results_overwrites_existing_file(
    repository,
    config,
    sample_results,
):
    config.results_file.write_text("Old content", encoding="utf-8")

    repository.save_results(sample_results)

    content = config.results_file.read_text(encoding="utf-8")

    assert "Old content" not in content
    assert "Verstappen" in content


def test_save_results_empty(repository, config):
    repository.save_results(())

    assert config.results_file.exists()


def test_save_results_handles_os_error(
    repository,
    sample_results,
    monkeypatch,
):
    def fail_replace(*args, **kwargs):
        raise OSError("Disk error")

    monkeypatch.setattr("modules.race.os.replace", fail_replace)

    with pytest.raises(RaceRepositoryError):
        repository.save_results(sample_results)


def test_save_results_cleans_temp_file(
    repository,
    config,
    sample_results,
    monkeypatch,
):
    def fail_replace(*args, **kwargs):
        raise OSError("Disk error")

    monkeypatch.setattr("modules.race.os.replace", fail_replace)

    with pytest.raises(RaceRepositoryError):
        repository.save_results(sample_results)

    assert list(
        config.results_file.parent.glob(".results.txt.*.tmp")
    ) == []


# RACE INPUT


def test_get_driver_success(config):
    race_input = RaceInput(
        config,
        input_func=make_input([" Max Verstappen "]),
        output_func=lambda _: None,
    )

    assert race_input.get_driver(1) == "Max Verstappen"


def test_get_driver_retries_empty_input(config):
    race_input = RaceInput(
        config,
        input_func=make_input(["", "   ", "Hamilton"]),
        output_func=lambda _: None,
    )

    assert race_input.get_driver(1) == "Hamilton"


def test_get_driver_rejects_non_string(config):
    race_input = RaceInput(
        config,
        input_func=make_input([None, 123, "Verstappen"]),
        output_func=lambda _: None,
    )

    assert race_input.get_driver(1) == "Verstappen"


def test_get_time_success(config):
    race_input = RaceInput(
        config,
        input_func=make_input(["90.123"]),
        output_func=lambda _: None,
    )

    assert race_input.get_time("Hamilton") == 90.123


@pytest.mark.parametrize(
    "value",
    ["", "abc", "nan", "inf", "-inf", "0", "-10", "10001", "1e100"],
)
def test_get_time_rejects_invalid_values(config, value):
    race_input = RaceInput(
        config,
        input_func=make_input([value, "90.5"]),
        output_func=lambda _: None,
    )

    assert race_input.get_time("Hamilton") == 90.5


def test_get_time_rejects_non_string(config):
    race_input = RaceInput(
        config,
        input_func=make_input([123, "90.5"]),
        output_func=lambda _: None,
    )

    assert race_input.get_time("Hamilton") == 90.5


def test_get_time_accepts_minimum_value(config):
    race_input = RaceInput(
        config,
        input_func=make_input([str(config.min_time)]),
        output_func=lambda _: None,
    )

    assert race_input.get_time("Driver") == config.min_time


def test_get_time_accepts_maximum_value(config):
    race_input = RaceInput(
        config,
        input_func=make_input([str(config.max_time)]),
        output_func=lambda _: None,
    )

    assert race_input.get_time("Driver") == config.max_time


def make_service(
    repository,
    config,
    logger,
    names_and_times,
    records_provider=None,
    output_func=None,
):
    values = [
        value
        for pair in names_and_times
        for value in pair
    ]

    race_input = RaceInput(
        config=config,
        input_func=make_input(values),
        output_func=lambda _: None,
    )

    return RaceService(
        repository=repository,
        race_input=race_input,
        records_provider=records_provider or Mock(),
        logger=logger,
        output_func=output_func or Mock(),
    )


def test_collect_results_sorts_by_time(repository, config, logger):
    service = make_service(
        repository,
        config,
        logger,
        [
            ("Verstappen", "92.5"),
            ("Hamilton", "90.1"),
            ("Leclerc", "91.2"),
        ],
    )

    results = service.collect_results()

    assert [r.driver for r in results] == [
        "Hamilton", "Leclerc", "Verstappen"
    ]

    assert [r.position for r in results] == [1, 2, 3]


def test_collect_results_handles_equal_times(repository, config, logger):
    service = make_service(
        repository,
        config,
        logger,
        [
            ("Driver A", "90.0"),
            ("Driver B", "90.0"),
            ("Driver C", "92.0"),
        ],
    )

    results = service.collect_results()

    assert [r.position for r in results] == [1, 1, 3]


def test_collect_results_all_equal(repository, config, logger):
    service = make_service(
        repository,
        config,
        logger,
        [
            ("Driver A", "90"),
            ("Driver B", "90"),
            ("Driver C", "90"),
        ],
    )

    results = service.collect_results()

    assert [r.position for r in results] == [1, 1, 1]


def test_collect_results_rejects_duplicate_drivers(
    repository,
    config,
    logger,
    output,
):
    race_input = RaceInput(
        config,
        input_func=make_input([
            "Hamilton", "90",
            "Hamilton", "91",
            "Verstappen", "92",
            "Leclerc", "93",
        ]),
        output_func=output,
    )

    service = RaceService(
        repository,
        race_input,
        Mock(),
        logger,
        output_func=output,
    )

    results = service.collect_results()

    assert len(results) == 3

    assert len({
        result.driver.casefold()
        for result in results
    }) == 3

    assert any(
        "already been entered" in str(call)
        for call in output.call_args_list
    )


def test_display_records_success(
    repository,
    config,
    logger,
    records_provider,
    output,
):
    service = RaceService(
        repository,
        RaceInput(config),
        records_provider,
        logger,
        output_func=output,
    )

    service.display_records("Suzuka")

    records_provider.load_records.assert_called_once_with("Suzuka")

    assert any(
        "FORMULA ONE HISTORICAL FASTEST LAPS" in str(call)
        for call in output.call_args_list
    )


def test_display_records_empty(repository, config, logger, output):
    provider = Mock()
    provider.load_records.return_value = ()

    service = RaceService(
        repository,
        RaceInput(config),
        provider,
        logger,
        output_func=output,
    )

    service.display_records("Suzuka")

    assert any(
        "No historical F1 records found" in str(call)
        for call in output.call_args_list
    )


def test_display_results(
    repository,
    config,
    logger,
    sample_results,
    output,
):
    service = RaceService(
        repository,
        RaceInput(config),
        Mock(),
        logger,
        output_func=output,
    )

    service.display_results(sample_results)

    assert any(
        "Verstappen" in str(call)
        for call in output.call_args_list
    )


def test_run_complete_simulation(
    repository,
    config,
    logger,
    records_provider,
    output,
):
    service = make_service(
        repository,
        config,
        logger,
        [
            ("Verstappen", "92"),
            ("Hamilton", "90"),
            ("Leclerc", "91"),
        ],
        records_provider=records_provider,
        output_func=output,
    )

    results = service.run("Suzuka")

    assert len(results) == 3
    assert results[0].driver == "Hamilton"
    assert results[0].position == 1
    assert config.results_file.exists()

    records_provider.load_records.assert_called_once_with("Suzuka")


@pytest.mark.parametrize("track", ["", " ", None, 123])
def test_run_rejects_invalid_track(service, track):
    with pytest.raises(ValueError):
        service.run(track)


def test_display_actual_results_without_api(
    repository,
    config,
    logger,
):
    service = RaceService(
        repository,
        RaceInput(config),
        Mock(),
        logger,
    )

    with pytest.raises(RaceRepositoryError):
        service.display_actual_results(2024, 1)


def test_display_actual_results_success(
    repository,
    config,
    logger,
    output,
):
    api = Mock()
    api.load_race_results.return_value = [{"position": "1"}]
    api.format_actual_results.return_value = "Official results"

    service = RaceService(
        repository,
        RaceInput(config),
        Mock(),
        logger,
        api_repository=api,
        output_func=output,
    )

    service.display_actual_results(2024, 1)

    api.load_race_results.assert_called_once_with(2024, 1)
    output.assert_called_once_with("Official results")


def test_display_actual_results_empty(
    repository,
    config,
    logger,
    output,
):
    api = Mock()
    api.load_race_results.return_value = []

    service = RaceService(
        repository,
        RaceInput(config),
        Mock(),
        logger,
        api_repository=api,
        output_func=output,
    )

    service.display_actual_results(2024, 1)

    output.assert_called_once_with("No official F1 results found.")


class FakeResponse:
    def __init__(self, data: bytes, content_type="application/json"):
        self.data = data
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.data[:size]


def make_api_response(payload):
    return json.dumps(payload).encode("utf-8")


def valid_api_payload():
    return {
        "MRData": {
            "series": "f1",
            "total": "0",
            "RaceTable": {"Races": []},
            "CircuitTable": {"Circuits": []},
        }
    }


def test_api_repository_initialization(logger):
    api = JolpicaRaceRepository(logger, timeout=10)

    assert api.timeout == 10
    assert api.max_response_bytes == 5_000_000


@pytest.mark.parametrize(
    "timeout",
    [0, -1, float("nan"), float("inf"), True, "10"],
)
def test_api_rejects_invalid_timeout(logger, timeout):
    with pytest.raises(ValueError):
        JolpicaRaceRepository(logger, timeout=timeout)


@pytest.mark.parametrize(
    "size",
    [0, -1, 1.5, True, "100"],
)
def test_api_rejects_invalid_response_size(logger, size):
    with pytest.raises(ValueError):
        JolpicaRaceRepository(logger, max_response_bytes=size)


def test_api_request_success(api_repository, monkeypatch):
    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(
            make_api_response(valid_api_payload())
        ),
    )

    result = api_repository._request("circuits")

    assert result["series"] == "f1"


def test_api_request_invalid_content_type(api_repository, monkeypatch):
    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(
            b"{}",
            content_type="text/html",
        ),
    )

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_api_request_invalid_json(api_repository, monkeypatch):
    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(b"invalid json"),
    )

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_api_request_invalid_unicode(api_repository, monkeypatch):
    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(b"\xff"),
    )

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_api_request_invalid_structure(api_repository, monkeypatch):
    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(b"[]"),
    )

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_api_request_missing_mrdata(api_repository, monkeypatch):
    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(b'{"data": {}}'),
    )

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_api_request_wrong_series(api_repository, monkeypatch):
    payload = {"MRData": {"series": "motogp"}}

    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(
            make_api_response(payload)
        ),
    )

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_api_request_response_too_large(logger, monkeypatch):
    api = JolpicaRaceRepository(logger, max_response_bytes=5)

    monkeypatch.setattr(
        "modules.race.urllib.request.urlopen",
        lambda *args, **kwargs: FakeResponse(b"123456789"),
    )

    with pytest.raises(F1APIError):
        api._request("circuits")


def test_api_request_network_error(api_repository, monkeypatch):
    def fail(*args, **kwargs):
        raise urllib.error.URLError("Connection failed")

    monkeypatch.setattr("modules.race.urllib.request.urlopen", fail)

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_api_request_timeout(api_repository, monkeypatch):
    def fail(*args, **kwargs):
        raise TimeoutError("Request timed out")

    monkeypatch.setattr("modules.race.urllib.request.urlopen", fail)

    with pytest.raises(F1APIError):
        api_repository._request("circuits")


def test_search_circuit_found(api_repository):
    api_repository._request = Mock(
        return_value={
            "CircuitTable": {
                "Circuits": [{
                    "circuitId": "suzuka",
                    "circuitName": "Suzuka International Racing Course",
                    "Location": {
                        "locality": "Suzuka",
                        "country": "Japan",
                    },
                }]
            },
            "total": "1",
        }
    )

    circuit = api_repository.search_circuit("Suzuka")

    assert circuit["circuitId"] == "suzuka"


def test_search_circuit_case_insensitive(api_repository):
    api_repository._request = Mock(
        return_value={
            "CircuitTable": {
                "Circuits": [{
                    "circuitId": "suzuka",
                    "circuitName": "Suzuka Circuit",
                    "Location": {
                        "locality": "Suzuka",
                        "country": "Japan",
                    },
                }]
            },
            "total": "1",
        }
    )

    assert api_repository.search_circuit("SUZUKA") is not None


def test_search_circuit_not_found(api_repository):
    api_repository._request = Mock(
        return_value={
            "CircuitTable": {"Circuits": []},
            "total": "0",
        }
    )

    assert api_repository.search_circuit("Unknown") is None


@pytest.mark.parametrize("track", ["", " ", None, 123])
def test_search_circuit_invalid_track(api_repository, track):
    with pytest.raises(ValueError):
        api_repository.search_circuit(track)


def test_search_circuit_pagination(api_repository):
    api_repository._request = Mock(
        side_effect=[
            {
                "CircuitTable": {
                    "Circuits": [{
                        "circuitId": "monza",
                        "circuitName": "Monza",
                        "Location": {
                            "locality": "Monza",
                            "country": "Italy",
                        },
                    }]
                },
                "total": "2",
            },
            {
                "CircuitTable": {
                    "Circuits": [{
                        "circuitId": "suzuka",
                        "circuitName": "Suzuka",
                        "Location": {
                            "locality": "Suzuka",
                            "country": "Japan",
                        },
                    }]
                },
                "total": "2",
            },
        ]
    )

    result = api_repository.search_circuit("Suzuka")

    assert result["circuitId"] == "suzuka"
    assert api_repository._request.call_count == 2


def test_search_circuit_invalid_table(api_repository):
    api_repository._request = Mock(
        return_value={
            "CircuitTable": None,
            "total": "0",
        }
    )

    with pytest.raises((F1APIError, AttributeError)):
        api_repository.search_circuit("Suzuka")


def test_load_circuit_races(api_repository):
    api_repository._request = Mock(
        return_value={
            "RaceTable": {
                "Races": [{
                    "season": "2024",
                    "round": "4",
                    "raceName": "Japanese Grand Prix",
                    "date": "2024-04-07",
                    "Circuit": {"circuitName": "Suzuka"},
                }]
            },
            "total": "1",
        }
    )

    races = api_repository.load_circuit_races("suzuka")

    assert len(races) == 1
    assert isinstance(races[0], F1Race)
    assert races[0].season == "2024"
    assert races[0].grand_prix == "Japanese Grand Prix"
    assert races[0].circuit == "Suzuka"


def test_load_circuit_races_pagination(api_repository):
    api_repository._request = Mock(
        side_effect=[
            {
                "RaceTable": {"Races": [{"season": "2023"}]},
                "total": "2",
            },
            {
                "RaceTable": {"Races": [{"season": "2024"}]},
                "total": "2",
            },
        ]
    )

    races = api_repository.load_circuit_races("suzuka")

    assert len(races) == 2
    assert api_repository._request.call_count == 2


def test_load_fastest_laps(api_repository):
    api_repository._request = Mock(
        return_value={
            "RaceTable": {
                "Races": [{
                    "season": "2023",
                    "raceName": "Japanese Grand Prix",
                    "Results": [{
                        "Driver": {
                            "givenName": "Max",
                            "familyName": "Verstappen",
                        },
                        "Constructor": {"name": "Red Bull"},
                        "FastestLap": {
                            "Time": {"time": "1:30.983"}
                        },
                    }]
                }]
            },
            "total": "1",
        }
    )

    records = api_repository.load_fastest_laps("suzuka", "Suzuka")

    assert len(records) == 1
    assert records[0].driver == "Max Verstappen"
    assert records[0].team == "Red Bull"
    assert records[0].time == "1:30.983"
    assert records[0].year == "2023"


def test_load_fastest_laps_skips_incomplete_results(api_repository):
    api_repository._request = Mock(
        return_value={
            "RaceTable": {
                "Races": [{
                    "season": "2023",
                    "raceName": "Japanese GP",
                    "Results": [{
                        "Driver": {},
                        "Constructor": {},
                        "FastestLap": {},
                    }]
                }]
            },
            "total": "1",
        }
    )

    assert api_repository.load_fastest_laps("suzuka", "Suzuka") == ()


def test_load_fastest_laps_pagination(api_repository):
    api_repository._request = Mock(
        side_effect=[
            {
                "RaceTable": {"Races": [{"season": "2023"}]},
                "total": "2",
            },
            {
                "RaceTable": {"Races": [{"season": "2024"}]},
                "total": "2",
            },
        ]
    )

    records = api_repository.load_fastest_laps("suzuka", "Suzuka")

    assert records == ()
    assert api_repository._request.call_count == 2


def test_load_records_api_success(api_repository):
    api_repository.search_circuit = Mock(
        return_value={
            "circuitId": "suzuka",
            "circuitName": "Suzuka",
        }
    )

    expected = (
        RaceRecord(
            "Suzuka", "Japanese GP", "1:30.0",
            "Driver", "Team", "2024",
        ),
    )

    api_repository.load_fastest_laps = Mock(return_value=expected)

    assert api_repository.load_records("Suzuka") == expected


def test_load_records_api_circuit_not_found(api_repository):
    api_repository.search_circuit = Mock(return_value=None)

    assert api_repository.load_records("Unknown") == ()


def test_load_records_api_error_is_handled(api_repository):
    api_repository.search_circuit = Mock(
        side_effect=F1APIError("API failed")
    )

    assert api_repository.load_records("Suzuka") == ()


@pytest.mark.parametrize(
    "season,round_number",
    [
        (1949, 1),
        (2024, 0),
        (-1, 1),
        (True, 1),
        (2024, True),
        ("2024", 1),
        (2024, "1"),
    ],
)
def test_load_race_results_rejects_invalid_arguments(
    api_repository,
    season,
    round_number,
):
    with pytest.raises(ValueError):
        api_repository.load_race_results(season, round_number)


def test_load_race_results_success(api_repository):
    expected = [{
        "position": "1",
        "Driver": {
            "givenName": "Max",
            "familyName": "Verstappen",
        },
    }]

    api_repository._request = Mock(
        return_value={
            "RaceTable": {
                "Races": [{"Results": expected}]
            }
        }
    )

    results = api_repository.load_race_results(2024, 1)

    assert results == expected


def test_load_race_results_empty(api_repository):
    api_repository._request = Mock(
        return_value={"RaceTable": {"Races": []}}
    )

    assert api_repository.load_race_results(2024, 1) == []


def test_load_race_results_missing_results(api_repository):
    api_repository._request = Mock(
        return_value={
            "RaceTable": {"Races": [{}]}
        }
    )

    assert api_repository.load_race_results(2024, 1) == []


def test_format_actual_results(api_repository):
    results = [{
        "position": "1",
        "points": "25",
        "Driver": {
            "givenName": "Max",
            "familyName": "Verstappen",
        },
        "Constructor": {"name": "Red Bull"},
    }]

    output = api_repository.format_actual_results(results)

    assert "OFFICIAL FORMULA ONE RACE RESULTS" in output
    assert "Max Verstappen" in output
    assert "Red Bull" in output
    assert "25" in output


def test_format_actual_results_empty(api_repository):
    output = api_repository.format_actual_results([])

    assert "OFFICIAL FORMULA ONE RACE RESULTS" in output


# PUBLIC API


def test_race_public_api(config, logger):
    result = race(
        track="Suzuka",
        config=config,
        logger=logger,
        input_func=make_input([
            "Verstappen", "92",
            "Hamilton", "90",
            "Leclerc", "91",
        ]),
        output_func=lambda _: None,
        records_provider=Mock(
            load_records=Mock(return_value=())
        ),
        api_repository=Mock(),
    )

    assert len(result) == 3
    assert result[0].driver == "Hamilton"
    assert config.results_file.exists()


def test_race_public_api_rejects_empty_track(config):
    with pytest.raises(ValueError):
        race(
            "",
            config=config,
            records_provider=Mock(),
            api_repository=Mock(),
        )


def test_actual_f1_results_success(logger, monkeypatch):
    import modules.race as race_module

    api = Mock()
    api.load_race_results.return_value = [{"position": "1"}]
    api.format_actual_results.return_value = "Official results"

    monkeypatch.setattr(
        race_module,
        "JolpicaRaceRepository",
        Mock(return_value=api),
    )

    output = Mock()

    actual_f1_results(
        2024,
        1,
        logger=logger,
        output_func=output,
    )

    api.load_race_results.assert_called_once_with(2024, 1)
    output.assert_called_once_with("Official results")


def test_actual_f1_results_empty(logger, monkeypatch):
    import modules.race as race_module

    api = Mock()
    api.load_race_results.return_value = []

    monkeypatch.setattr(
        race_module,
        "JolpicaRaceRepository",
        Mock(return_value=api),
    )

    output = Mock()

    actual_f1_results(
        2024,
        1,
        logger=logger,
        output_func=output,
    )

    output.assert_called_once_with("No official F1 results found.")


def test_actual_f1_results_propagates_validation_error(
    logger,
    monkeypatch,
):
    import modules.race as race_module

    api = Mock()
    api.load_race_results.side_effect = ValueError("Invalid F1 season.")

    monkeypatch.setattr(
        race_module,
        "JolpicaRaceRepository",
        Mock(return_value=api),
    )

    with pytest.raises(ValueError):
        actual_f1_results(
            1949,
            1,
            logger=logger,
            output_func=Mock(),
        )
