from __future__ import annotations

import importlib
import json
import logging
import sys
import types
from pathlib import Path
from typing import Any

import pytest


# ==================================================
# STUB FIXTURE (ISOLATED PER TEST VIA MONKEYPATCH)
# ==================================================
@pytest.fixture
def sim_module(monkeypatch: pytest.MonkeyPatch):
    """Loads `interface` with isolated `modules.*` stubs per test."""
    project_root = Path(__file__).resolve().parent.parent
    monkeypatch.syspath_prepend(str(project_root))

    modules_spec: dict[str, dict[str, Any]] = {
        "modules": {},
        "modules.tires": {"tire_simulation": lambda *a, **kw: None},
        "modules.weather": {"tires": lambda *a, **kw: None},
        "modules.box": {"problem": lambda *a, **kw: None},
        "modules.engine": {"mode": lambda *a, **kw: None},
        "modules.bolide": {"bolide": lambda *a, **kw: None},
        "modules.team": {"manage_team": lambda drivers: list(drivers)},
        "modules.fuel": {"fuel": lambda *a, **kw: None},
        "modules.fastlap": {
            "fastlap": lambda drivers: {d: 80.0 for d in drivers},
            "display_fastlap": lambda results: None,
        },
        "modules.race": {"race": lambda *a, **kw: None},
        "modules.concurention": {
            "analytics": lambda ours, comp: {
                "common": sorted(ours & comp),
                "exclusive": sorted(ours - comp),
                "competition_only": sorted(comp - ours),
            }
        },
        "modules.qualifying": {"analytics": lambda *a, **kw: None},
        "modules.consumption": {"consumption": lambda *a, **kw: None},
    }

    for mod_name, attrs in modules_spec.items():
        stub = types.ModuleType(mod_name)
        for attr_name, attr_val in attrs.items():
            setattr(stub, attr_name, attr_val)
        monkeypatch.setitem(sys.modules, mod_name, stub)

    monkeypatch.delitem(sys.modules, "interface", raising=False)
    return importlib.import_module("interface")


@pytest.fixture
def app_config(sim_module, tmp_path: Path):
    return sim_module.AppConfig(
        base_dir=tmp_path,
        default_drivers=("Leclerc", "Hamilton", "Bearman"),
        log_level=logging.DEBUG,
    )


@pytest.fixture
def logger(sim_module, app_config):
    log = sim_module.configure_logging(app_config)
    yield log
    sim_module.close_logging(log)


# ==================================================
# APP CONFIG & LOGGING TESTS
# ==================================================
def test_app_config_paths_and_immutability(sim_module, tmp_path: Path):
    cfg = sim_module.AppConfig(base_dir=tmp_path)
    assert cfg.app_name == "F1 MANAGEMENT SIMULATOR"
    assert cfg.weather_file == tmp_path / "weather.json"
    assert cfg.log_file == tmp_path / "simulator.log"
    assert cfg.default_drivers == ("Driver 1", "Driver 2", "Test Driver")

    with pytest.raises(AttributeError):
        cfg.app_name = "Other"  # type: ignore[misc]


def test_configure_replaces_old_file_handler_and_close_flushes(sim_module, tmp_path: Path):
    cfg1 = sim_module.AppConfig(base_dir=tmp_path / "run1")
    log = sim_module.configure_logging(cfg1)

    assert log.name == "f1_simulator"
    assert log.propagate is False
    assert cfg1.log_file.is_file()

    file_handlers = [h for h in log.handlers if isinstance(h, logging.FileHandler)]
    assert len(file_handlers) == 1

    log.info("Message for run1")

    cfg2 = sim_module.AppConfig(base_dir=tmp_path / "run2")
    sim_module.configure_logging(cfg2)

    file_handlers_after = [h for h in log.handlers if isinstance(h, logging.FileHandler)]
    assert len(file_handlers_after) == 1
    assert Path(file_handlers_after[0].baseFilename).resolve() == cfg2.log_file.resolve()
    assert cfg2.log_file.is_file()

    log.info("Message for run2")
    sim_module.close_logging(log)

    assert len(log.handlers) == 0
    assert "Message for run1" in cfg1.log_file.read_text(encoding="utf-8")
    assert "Message for run2" in cfg2.log_file.read_text(encoding="utf-8")


# ==================================================
# WEATHER REPOSITORY TESTS
# ==================================================
def test_weather_repository_missing_file(sim_module, logger, tmp_path: Path, caplog):
    repo = sim_module.WeatherRepository(tmp_path / "missing.json", logger)
    with caplog.at_level(logging.WARNING, logger="f1_simulator"):
        data = repo.load()

    assert data == {}
    assert "Weather file not found" in caplog.text


def test_weather_repository_valid_json(sim_module, logger, tmp_path: Path):
    weather_path = tmp_path / "weather.json"
    payload = {"dry": {"temp_c": 28}, "rain": {"chance": 0.4}}
    weather_path.write_text(json.dumps(payload), encoding="utf-8")

    repo = sim_module.WeatherRepository(weather_path, logger)
    assert repo.load() == payload


@pytest.mark.parametrize(
    "raw_content",
    [
        "not valid json{{{",
        json.dumps(["list", "not", "dict"]),
        json.dumps({"": {"temp_c": 20}}),
        json.dumps({" ": {"temp_c": 20}}),
    ],
)
def test_weather_repository_invalid_content(
    sim_module, logger, tmp_path: Path, caplog, raw_content: str
):
    weather_path = tmp_path / "weather.json"
    weather_path.write_text(raw_content, encoding="utf-8")

    repo = sim_module.WeatherRepository(weather_path, logger)
    with caplog.at_level(logging.ERROR, logger="f1_simulator"):
        result = repo.load()

    assert result == {}
    assert "Unable to load weather data." in caplog.text


# ==================================================
# DRIVER MANAGER TESTS
# ==================================================
def test_driver_manager_valid_and_update(sim_module):
    manager = sim_module.DriverManager((" Verstappen ", "Norris"))
    assert manager.drivers == ("Verstappen", "Norris")

    assert manager.update(["Piastri", " Alonso "]) is True
    assert manager.drivers == ("Piastri", "Alonso")


@pytest.mark.parametrize(
    "bad_drivers",
    [
        (),
        [],
        "NotATupleOrList",
        ("Driver 1", ""),
        ("Driver 1", " "),
        ("Driver 1", 123),
        ("Senna", "senna"),
    ],
)
def test_driver_manager_invalid_inputs(sim_module, bad_drivers):
    with pytest.raises(ValueError):
        sim_module.DriverManager(bad_drivers)

    valid = sim_module.DriverManager(("Driver 1", "Driver 2"))
    assert valid.update(bad_drivers) is False
    assert valid.drivers == ("Driver 1", "Driver 2")


# ==================================================
# SIMULATOR TESTS
# ==================================================
def _make_simulator(sim_module, app_config, logger):
    repo = sim_module.WeatherRepository(app_config.weather_file, logger)
    return sim_module.Simulator(
        track=" Monza ",
        country=" Italy ",
        config=app_config,
        logger=logger,
        weather_repository=repo,
    )


@pytest.mark.parametrize(
    ("track", "country"),
    [
        ("", "Italy"),
        (" ", "Italy"),
        (None, "Italy"),
        ("Monza", ""),
        ("Monza", " "),
        ("Monza", None),
    ],
)
def test_simulator_invalid_location(sim_module, app_config, logger, track, country):
    repo = sim_module.WeatherRepository(app_config.weather_file, logger)
    with pytest.raises(ValueError):
        sim_module.Simulator(
            track=track,
            country=country,
            config=app_config,
            logger=logger,
            weather_repository=repo,
        )


def test_simulator_initialization_loads_weather_and_menu(
    sim_module, app_config, logger, capsys
):
    payload = {"sunny": {"grip": 1.0}}
    app_config.weather_file.write_text(json.dumps(payload), encoding="utf-8")

    sim = _make_simulator(sim_module, app_config, logger)

    assert sim.track == "Monza"
    assert sim.country == "Italy"
    assert sim.weather_data == payload
    assert sim.driver_manager.drivers == ("Leclerc", "Hamilton", "Bearman")
    assert "1" in sim.actions and "12" in sim.actions

    with pytest.raises(TypeError):
        sim.actions["99"] = sim_module.MenuAction("x", lambda: None)  # type: ignore[index]

    sim.show_header()
    sim.show_menu()
    out = capsys.readouterr().out

    assert "F1 MANAGEMENT SIMULATOR" in out
    assert "Track:" in out and "Monza" in out
    assert "Country:" in out and "Italy" in out
    assert "ITALY GP - MONZA" in out
    assert "12. Race simulation" in out
    assert " 0. Exit" in out


def test_execute_choice_unknown_and_exceptions(sim_module, app_config, logger, capsys, caplog):
    sim = _make_simulator(sim_module, app_config, logger)

    with caplog.at_level(logging.WARNING, logger="f1_simulator"):
        sim.execute_choice("999")
    assert "Unknown option!" in capsys.readouterr().out
    assert "Invalid menu choice: 999" in caplog.text

    def boom():
        raise RuntimeError("boom")

    def interrupt():
        raise KeyboardInterrupt()

    object.__setattr__(
        sim,
        "actions",
        {
            **sim.actions,
            "98": sim_module.MenuAction("Interrupted", interrupt),
            "99": sim_module.MenuAction("Broken", boom),
        },
    )

    with caplog.at_level(logging.WARNING, logger="f1_simulator"):
        sim.execute_choice("98")
    assert "Operation interrupted." in capsys.readouterr().out
    assert "Operation interrupted: Interrupted" in caplog.text

    with caplog.at_level(logging.ERROR, logger="f1_simulator"):
        sim.execute_choice("99")
    out = capsys.readouterr().out
    assert "An unexpected error occurred!" in out
    assert "Check simulator.log for details." in out
    assert "Unexpected error executing: Broken" in caplog.text


def test_menu_actions_1_to_12_dispatch(sim_module, app_config, logger, monkeypatch, capsys):
    recorded: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def spy(label: str, return_val: Any = None):
        def _fn(*args: Any, **kwargs: Any) -> Any:
            recorded.append((label, args, kwargs))
            return return_val

        return _fn

    monkeypatch.setattr(sim_module, "manage_team", spy("manage_team", ["Russell", "Antonelli"]))
    monkeypatch.setattr(sim_module, "fuel", spy("fuel"))
    monkeypatch.setattr(sim_module, "tire_simulation", spy("tire_simulation"))
    monkeypatch.setattr(sim_module, "tires", spy("weather.tires"))
    monkeypatch.setattr(sim_module, "problem", spy("box.problem"))
    monkeypatch.setattr(sim_module, "mode", spy("engine.mode"))
    monkeypatch.setattr(sim_module, "analyze_qualifying", spy("qualifying.analytics"))
    monkeypatch.setattr(sim_module, "consumption", spy("consumption"))
    monkeypatch.setattr(sim_module, "bolide", spy("bolide"))
    monkeypatch.setattr(
        sim_module,
        "analyze_competition",
        spy(
            "concurention.analytics",
            {
                "common": ["soft"],
                "exclusive": ["hard", "medium"],
                "competition_only": ["wet"],
            },
        ),
    )
    monkeypatch.setattr(sim_module, "fastlap", spy("fastlap", {"Russell": 78.5}))
    monkeypatch.setattr(sim_module, "display_fastlap", spy("display_fastlap"))
    monkeypatch.setattr(sim_module, "run_race", spy("race"))

    sim = _make_simulator(sim_module, app_config, logger)

    for option in [str(i) for i in range(1, 13)]:
        recorded.clear()
        sim.execute_choice(option)
        assert len(recorded) >= 1, f"Option {option} did not invoke any target function"

        if option == "1":
            assert recorded[0][0] == "manage_team"
            assert recorded[0][1] == (["Leclerc", "Hamilton", "Bearman"],)
        elif option == "2":
            assert recorded[0][0] == "fuel"
            assert recorded[0][1] == ("Monza",)
        elif option == "3":
            assert recorded[0][0] == "tire_simulation"
        elif option == "4":
            assert recorded[0][0] == "weather.tires"
            assert recorded[0][1] == (sim.weather_data,)
        elif option == "5":
            assert recorded[0][0] == "box.problem"
        elif option == "6":
            assert recorded[0][0] == "engine.mode"
        elif option == "7":
            assert recorded[0][0] == "qualifying.analytics"
            assert recorded[0][1] == ("Monza",)
        elif option == "8":
            assert recorded[0][0] == "consumption"
            assert recorded[0][1] == (("Russell", "Antonelli"),)
        elif option == "9":
            assert recorded[0][0] == "bolide"
        elif option == "10":
            assert recorded[0][0] == "concurention.analytics"
            assert recorded[0][1] == ({"soft", "medium", "hard"}, {"soft", "wet"})
        elif option == "11":
            assert [name for name, _, _ in recorded] == ["fastlap", "display_fastlap"]
            assert recorded[0][1] == (("Russell", "Antonelli"),)
            assert recorded[1][1] == ({"Russell": 78.5},)
        elif option == "12":
            assert recorded[0][0] == "race"
            assert recorded[0][2] == {"track": "Monza"}

    out = capsys.readouterr().out
    assert "COMPETITION ANALYTICS" in out


def test_team_management_updates_warns_or_ignores_none(
    sim_module, app_config, logger, monkeypatch, capsys, caplog
):
    sim = _make_simulator(sim_module, app_config, logger)

    monkeypatch.setattr(sim_module, "manage_team", lambda drivers: ["Antonelli", "Russell"])
    with caplog.at_level(logging.INFO, logger="f1_simulator"):
        sim.team_management()
    assert sim.driver_manager.drivers == ("Antonelli", "Russell")
    assert "Driver configuration successfully updated." in caplog.text

    monkeypatch.setattr(sim_module, "manage_team", lambda drivers: ["Russell", "russell"])
    with caplog.at_level(logging.WARNING, logger="f1_simulator"):
        sim.team_management()
    assert "WARNING: Driver data was not updated." in capsys.readouterr().out
    assert "Invalid driver data returned by team management." in caplog.text
    assert sim.driver_manager.drivers == ("Antonelli", "Russell")

    monkeypatch.setattr(sim_module, "manage_team", lambda drivers: None)
    sim.team_management()
    assert sim.driver_manager.drivers == ("Antonelli", "Russell")


def test_get_input_skips_empty_and_handles_eof(sim_module, monkeypatch, capsys):
    inputs = iter(["", " ", " Spa "])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    assert sim_module.Simulator.get_input("Track: ") == "Spa"
    assert "Input cannot be empty!" in capsys.readouterr().out

    eof_after_empty = iter(["", EOFError()])

    def next_or_raise(_):
        item = next(eof_after_empty)
        if isinstance(item, BaseException):
            raise item
        return item

    monkeypatch.setattr("builtins.input", next_or_raise)
    with pytest.raises(EOFError):
        sim_module.Simulator.get_input("Track: ")


def test_pause_handles_normal_and_eof(monkeypatch):
    sim_cls = importlib.import_module("interface").Simulator if "interface" in sys.modules else None
    if sim_cls is None:
        pytest.skip("Simulator class unavailable")

    monkeypatch.setattr("builtins.input", lambda _: "")
    sim_cls.pause()

    def raise_eof(_):
        raise EOFError()

    monkeypatch.setattr("builtins.input", raise_eof)
    sim_cls.pause()


def test_simulator_run_eof_and_idempotent_shutdown(
    sim_module, app_config, logger, monkeypatch, capsys
):
    sim = _make_simulator(sim_module, app_config, logger)

    inputs = iter(["4", "", EOFError()])

    def next_or_eof(_):
        item = next(inputs)
        if isinstance(item, BaseException):
            raise item
        return item

    monkeypatch.setattr("builtins.input", next_or_eof)
    sim.run()

    out = capsys.readouterr().out
    assert "Input stream closed." in out
    assert out.count("F1 SIMULATOR SHUTDOWN") == 1
    assert sim._shutdown_complete is True
    assert sim._running is False

    sim.run()
    sim.shutdown()
    assert capsys.readouterr().out == ""


def test_simulator_run_keyboard_interrupt(sim_module, app_config, logger, monkeypatch, capsys, caplog):
    sim = _make_simulator(sim_module, app_config, logger)

    def raise_interrupt(_):
        raise KeyboardInterrupt()

    monkeypatch.setattr("builtins.input", raise_interrupt)
    with caplog.at_level(logging.WARNING, logger="f1_simulator"):
        sim.run()

    out = capsys.readouterr().out
    assert "Program interrupted." in out
    assert "F1 SIMULATOR SHUTDOWN" in out
    assert "Main menu interrupted." in caplog.text


def test_main_end_to_end_and_logs(sim_module, tmp_path: Path, monkeypatch, capsys):
    original_app_config = sim_module.AppConfig
    monkeypatch.setattr(
        sim_module,
        "AppConfig",
        lambda: original_app_config(base_dir=tmp_path, log_level=logging.INFO),
    )

    prompts = iter(["Silverstone", "UK", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(prompts))

    sim_module.main()
    out = capsys.readouterr().out
    log_path = tmp_path / "simulator.log"

    assert "Welcome to F1 Management Simulator!" in out
    assert "UK GP - SILVERSTONE" in out
    assert "F1 SIMULATOR SHUTDOWN" in out
    assert log_path.is_file()
    assert "Simulator shutting down." in log_path.read_text(encoding="utf-8")


def test_main_keyboard_interrupt_before_run(sim_module, tmp_path: Path, monkeypatch, capsys):
    original_app_config = sim_module.AppConfig
    monkeypatch.setattr(
        sim_module,
        "AppConfig",
        lambda: original_app_config(base_dir=tmp_path, log_level=logging.INFO),
    )

    def raise_interrupt(_):
        raise KeyboardInterrupt()

    monkeypatch.setattr("builtins.input", raise_interrupt)

    sim_module.main()
    out = capsys.readouterr().out
    log_path = tmp_path / "simulator.log"

    assert "Program terminated." in out
    assert "F1 SIMULATOR SHUTDOWN" not in out
    assert log_path.is_file()
    assert "Application terminated by user." in log_path.read_text(encoding="utf-8")


def test_main_unexpected_error_logs_critical(sim_module, tmp_path: Path, monkeypatch, capsys):
    original_app_config = sim_module.AppConfig
    monkeypatch.setattr(
        sim_module,
        "AppConfig",
        lambda: original_app_config(base_dir=tmp_path, log_level=logging.INFO),
    )

    def boom(_):
        raise RuntimeError("fatal startup error")

    monkeypatch.setattr("builtins.input", boom)

    sim_module.main()
    out = capsys.readouterr().out
    log_path = tmp_path / "simulator.log"

    assert "Critical error! Check simulator.log." in out
    assert log_path.is_file()
    assert "Critical application error." in log_path.read_text(encoding="utf-8")