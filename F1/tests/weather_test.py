# tests/weather_test.py

import logging
from collections.abc import Callable
from typing import cast

import pytest

from modules.weather import (
    TIRE_RECOMMENDATIONS,
    DEFAULT_TIRE_RECOMMENDATION,
    EOF_MESSAGE,
    WEATHER_PROMPT,
    _normalize_text,
    _matches_keyword,
    _compile_keyword_pattern,
    normalize_weather_data,
    recommend_tire,
    tires,
)


# ==================================================
# FIXTURES
# ==================================================

@pytest.fixture
def weather_data():
    return {
        "rain": ["rain", "wet", "heavy rain"],
        "foggy": ["fog", "mist"],
        "windy": ["wind", "storm"],
        "cold": ["cold", "snow"],
        "cloudy": ["cloudy", "cloud", "overcast"],
        "sunny": ["sunny", "sun", "clear"],
    }


# ==================================================
# _normalize_text
# ==================================================

@pytest.mark.parametrize(
    "value, expected",
    [
        ("RAIN", "rain"),
        ("Rain", "rain"),
        ("  Heavy Rain  ", "heavy rain"),
        ("Heavy   Rain", "heavy rain"),
        ("\tRAIN\n", "rain"),
        ("\n  Heavy\tRain  \n", "heavy rain"),
        ("", ""),
        (" ", ""),
        ("\t\n", ""),
        ("SUNNY   WEATHER", "sunny weather"),
    ],
)
def test_normalize_text(value, expected):
    assert _normalize_text(value) == expected


# ==================================================
# normalize_weather_data
# ==================================================

def test_normalize_weather_data(weather_data):
    result = normalize_weather_data(weather_data)

    assert result["rain"] == ("rain", "wet", "heavy rain")
    assert result["foggy"] == ("fog", "mist")


def test_normalize_weather_data_lowercase_and_whitespace():
    data = {
        " RAIN ": [" RAIN ", " Wet ", "RAIN"],
        " SUNNY ": [" SUN ", "Clear"],
    }

    assert normalize_weather_data(data) == {
        "rain": ("rain", "wet"),
        "sunny": ("sun", "clear"),
    }


def test_normalize_weather_data_merges_duplicate_categories():
    data = {
        "rain": ["wet"],
        " RAIN ": ["rain"],
        "Rain": ["heavy rain"],
    }

    assert normalize_weather_data(data) == {
        "rain": ("wet", "rain", "heavy rain"),
    }


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        (),
        set(),
        "invalid",
        123,
        1.5,
        True,
    ],
)
def test_normalize_weather_data_invalid_input(data):
    assert normalize_weather_data(data) == {}


def test_normalize_weather_data_empty_mapping():
    assert normalize_weather_data({}) == {}


def test_normalize_weather_data_ignores_invalid_keys_and_values():
    data = {
        123: ["rain"],
        None: ["cold"],
        "": ["rain"],
        "   ": ["sunny"],
        "rain": "rain",
        "cold": None,
        "windy": 123,
        "sunny": ["sun", 123, "", "  "],
    }

    assert normalize_weather_data(data) == {
        "sunny": ("sun",),
    }


def test_normalize_weather_data_ignores_non_string_keywords():
    data = {
        "rain": [None, 123, "rain", True, b"rain"],
    }

    assert normalize_weather_data(data) == {
        "rain": ("rain",),
    }


def test_normalize_weather_data_generator():
    data = {
        "rain": (keyword for keyword in ["RAIN", "wet", "rain"]),
    }

    assert normalize_weather_data(data) == {
        "rain": ("rain", "wet"),
    }


def test_normalize_weather_data_tuple():
    data = {
        "rain": ("rain", "wet"),
    }

    assert normalize_weather_data(data) == {
        "rain": ("rain", "wet"),
    }


def test_normalize_weather_data_set():
    data = {
        "rain": {"rain", "wet"},
    }

    result = normalize_weather_data(data)

    assert set(result["rain"]) == {"rain", "wet"}


def test_normalize_weather_data_preserves_category_order():
    data = {
        "rain": ["rain"],
        "cold": ["cold"],
        "sunny": ["sun"],
    }

    result = normalize_weather_data(data)

    assert list(result) == ["rain", "cold", "sunny"]


def test_normalize_weather_data_preserves_keyword_order():
    data = {
        "rain": ["wet", "rain", "wet", "storm"],
    }

    assert normalize_weather_data(data)["rain"] == (
        "wet",
        "rain",
        "storm",
    )


# ==================================================
# REGEX MATCHING
# ==================================================

def test_compile_keyword_pattern_is_cached():
    _compile_keyword_pattern.cache_clear()

    first = _compile_keyword_pattern("rain")
    second = _compile_keyword_pattern("rain")

    assert first is second
    assert _compile_keyword_pattern.cache_info().hits == 1


def test_compile_keyword_pattern_cache_miss():
    _compile_keyword_pattern.cache_clear()

    _compile_keyword_pattern("rain")

    info = _compile_keyword_pattern.cache_info()

    assert info.misses == 1
    assert info.currsize == 1


@pytest.mark.parametrize(
    "weather, expected",
    [
        ("rain", True),
        ("heavy rain today", True),
        ("brainstorm", False),
        ("rainy", False),
        ("drain", False),
        ("rain123", False),
        ("123rain", False),
        ("heavy-rain", True),
        ("rain, sunny", True),
        ("rain.weather", True),
    ],
)
def test_matches_keyword_boundaries(weather, expected):
    assert _matches_keyword(weather, "rain") is expected


def test_matches_keyword_uppercase_through_normalization():
    assert _matches_keyword(
        _normalize_text("RAIN"),
        _normalize_text("rain"),
    )


def test_matches_keyword_partial():
    assert _matches_keyword(
        "brainstorm",
        "rain",
        whole_word=False,
    )


def test_matches_keyword_empty_keyword():
    assert not _matches_keyword("sunny", "")


def test_matches_keyword_special_characters():
    assert _matches_keyword("weather + rain", "+")


def test_matches_keyword_regex_metacharacters():
    assert _matches_keyword("weather a.b today", "a.b")


def test_matches_keyword_regex_metacharacters_not_interpreted():
    assert not _matches_keyword("weather axb today", "a.b")


def test_matches_keyword_unicode():
    assert _matches_keyword("vreme kiša danas", "kiša")


def test_matches_keyword_whole_word_false():
    assert _matches_keyword(
        "brainstorm",
        "rain",
        whole_word=False,
    )


# ==================================================
# recommend_tire
# ==================================================

@pytest.mark.parametrize(
    "weather, expected",
    [
        ("rain", "Mount wet tires"),
        ("heavy rain", "Mount wet tires"),
        ("wet", "Mount wet tires"),
        ("fog", "Low visibility – drive carefully, medium tires"),
        ("mist", "Low visibility – drive carefully, medium tires"),
        ("wind", "Monitor conditions – medium tires recommended"),
        ("storm", "Monitor conditions – medium tires recommended"),
        ("cold", "Mount hard tires"),
        ("snow", "Mount hard tires"),
        ("cloudy", "Mount medium tires"),
        ("cloud", "Mount medium tires"),
        ("overcast", "Mount medium tires"),
        ("sunny", "Mount soft tires"),
        ("sun", "Mount soft tires"),
        ("clear", "Mount soft tires"),
    ],
)
def test_recommend_tire_all_categories(weather_data, weather, expected):
    assert recommend_tire(weather, weather_data) == expected


@pytest.mark.parametrize(
    "weather",
    ["", " ", "\t", "\n", "   \t\n   "],
)
def test_recommend_tire_empty_weather(weather_data, weather):
    assert recommend_tire(
        weather,
        weather_data,
    ) == DEFAULT_TIRE_RECOMMENDATION


@pytest.mark.parametrize(
    "weather",
    [None, 123, 1.5, [], {}, (), True],
)
def test_recommend_tire_invalid_weather(weather_data, weather):
    assert recommend_tire(
        weather,
        weather_data,
    ) == DEFAULT_TIRE_RECOMMENDATION


@pytest.mark.parametrize(
    "data",
    [None, {}, [], (), "invalid", 123],
)
def test_recommend_tire_invalid_data(data):
    assert recommend_tire(
        "rain",
        data,
    ) == DEFAULT_TIRE_RECOMMENDATION


def test_recommend_tire_unknown_weather(weather_data):
    assert recommend_tire(
        "unknown weather conditions",
        weather_data,
    ) == DEFAULT_TIRE_RECOMMENDATION


def test_recommend_tire_unknown_categories():
    assert recommend_tire(
        "rain",
        {"unknown": ["rain"]},
    ) == DEFAULT_TIRE_RECOMMENDATION


def test_recommend_tire_empty_keywords():
    assert recommend_tire(
        "rain",
        {"rain": []},
    ) == DEFAULT_TIRE_RECOMMENDATION


def test_recommend_tire_priority_rain_over_everything(weather_data):
    assert recommend_tire(
        "sunny cloudy cold windy fog rain",
        weather_data,
    ) == "Mount wet tires"


@pytest.mark.parametrize(
    "weather, expected_category",
    [
        ("rain fog", "rain"),
        ("rain wind", "rain"),
        ("rain cold", "rain"),
        ("rain cloudy", "rain"),
        ("rain sunny", "rain"),
        ("fog wind", "foggy"),
        ("fog cold", "foggy"),
        ("fog cloudy", "foggy"),
        ("fog sunny", "foggy"),
        ("wind cold", "windy"),
        ("wind cloudy", "windy"),
        ("wind sunny", "windy"),
        ("cold cloudy", "cold"),
        ("cold sunny", "cold"),
        ("cloudy sunny", "cloudy"),
    ],
)
def test_recommend_tire_priority_matrix(
    weather_data,
    weather,
    expected_category,
):
    expected = dict(TIRE_RECOMMENDATIONS)[expected_category]

    assert recommend_tire(weather, weather_data) == expected


def test_recommend_tire_whole_word_false():
    assert recommend_tire(
        "brainstorm",
        {"rain": ["rain"]},
        whole_word=False,
    ) == "Mount wet tires"


def test_recommend_tire_whole_word_true():
    assert recommend_tire(
        "brainstorm",
        {"rain": ["rain"]},
        whole_word=True,
    ) == DEFAULT_TIRE_RECOMMENDATION


def test_recommend_tire_keyword_normalization():
    assert recommend_tire(
        "HEAVY   RAIN",
        {" RAIN ": [" HEAVY   RAIN "]},
    ) == "Mount wet tires"


def test_recommend_tire_invalid_whole_word():
    with pytest.raises(TypeError, match="whole_word must be a bool"):
        recommend_tire(
            "rain",
            {"rain": ["rain"]},
            whole_word=cast(bool, 1),
        )


def test_recommend_tire_constant_priority():
    categories = [
        category
        for category, _ in TIRE_RECOMMENDATIONS
    ]

    assert categories == [
        "rain",
        "foggy",
        "windy",
        "cold",
        "cloudy",
        "sunny",
    ]


# ==================================================
# tires
# ==================================================

def test_tires_with_explicit_weather(weather_data):
    output = []

    result = tires(
        weather_data,
        weather="rain",
        output_func=output.append,
    )

    assert result == "Mount wet tires"
    assert output == ["Mount wet tires"]


def test_tires_with_input_function(weather_data):
    output = []
    prompts = []

    def fake_input(prompt: str) -> str:
        prompts.append(prompt)
        return "sunny"

    result = tires(
        weather_data,
        input_func=fake_input,
        output_func=output.append,
    )

    assert result == "Mount soft tires"
    assert output == ["Mount soft tires"]
    assert prompts == [WEATHER_PROMPT]


def test_tires_handles_eof_error(weather_data):
    output = []

    def fake_input(prompt: str) -> str:
        raise EOFError

    result = tires(
        weather_data,
        input_func=fake_input,
        output_func=output.append,
    )

    assert result is None
    assert output == [EOF_MESSAGE]


def test_tires_logs_eof_warning(weather_data, caplog):
    def fake_input(prompt: str) -> str:
        raise EOFError

    with caplog.at_level(
        logging.WARNING,
        logger="f1_simulator.weather",
    ):
        tires(
            weather_data,
            input_func=fake_input,
            output_func=lambda _: None,
        )

    assert "EOF received" in caplog.text


def test_tires_logs_invalid_data(caplog):
    output = []

    with caplog.at_level(
        logging.WARNING,
        logger="f1_simulator.weather",
    ):
        result = tires(
            {},
            weather="rain",
            output_func=output.append,
        )

    assert result == DEFAULT_TIRE_RECOMMENDATION
    assert output == [DEFAULT_TIRE_RECOMMENDATION]
    assert "Weather data is empty or invalid" in caplog.text


def test_tires_logs_success(weather_data, caplog):
    with caplog.at_level(
        logging.INFO,
        logger="f1_simulator.weather",
    ):
        tires(
            weather_data,
            weather="rain",
            output_func=lambda _: None,
        )

    assert "Weather resolved" in caplog.text
    assert "Mount wet tires" in caplog.text


def test_tires_custom_logger(weather_data):
    logger = logging.getLogger("test_weather_logger")
    output = []

    result = tires(
        weather_data,
        weather="cold",
        output_func=output.append,
        logger=logger,
    )

    assert result == "Mount hard tires"
    assert output == ["Mount hard tires"]


def test_tires_custom_input_and_output(weather_data):
    calls = []

    def fake_input(prompt):
        calls.append(("input", prompt))
        return "rain"

    def fake_output(message):
        calls.append(("output", message))

    result = tires(
        weather_data,
        input_func=fake_input,
        output_func=fake_output,
    )

    assert result == "Mount wet tires"
    assert calls == [
        ("input", WEATHER_PROMPT),
        ("output", "Mount wet tires"),
    ]


def test_tires_explicit_weather_does_not_call_input(weather_data):
    def forbidden_input(prompt):
        pytest.fail("input_func should not be called")

    result = tires(
        weather_data,
        input_func=forbidden_input,
        weather="rain",
        output_func=lambda _: None,
    )

    assert result == "Mount wet tires"


def test_tires_empty_weather(weather_data):
    output = []

    result = tires(
        weather_data,
        weather="",
        output_func=output.append,
    )

    assert result == DEFAULT_TIRE_RECOMMENDATION
    assert output == [DEFAULT_TIRE_RECOMMENDATION]


def test_tires_none_data():
    output = []

    result = tires(
        None,
        weather="rain",
        output_func=output.append,
    )

    assert result == DEFAULT_TIRE_RECOMMENDATION
    assert output == [DEFAULT_TIRE_RECOMMENDATION]


def test_tires_invalid_nonempty_mapping_does_not_crash():
    output = []

    result = tires(
        {"unknown": ["rain"]},
        weather="rain",
        output_func=output.append,
    )

    assert result == DEFAULT_TIRE_RECOMMENDATION


# ==================================================
# ARGUMENT VALIDATION
# ==================================================

def test_tires_invalid_whole_word(weather_data):
    with pytest.raises(TypeError, match="whole_word must be a bool"):
        tires(
            weather_data,
            weather="rain",
            whole_word=cast(bool, 1),
        )


def test_tires_invalid_input_func(weather_data):
    invalid_input = cast(Callable[[str], str], 123)

    with pytest.raises(TypeError, match="input_func must be callable"):
        tires(
            weather_data,
            input_func=invalid_input,
        )


def test_tires_invalid_output_func(weather_data):
    invalid_output = cast(Callable[[str], None], 123)

    with pytest.raises(TypeError, match="output_func must be callable"):
        tires(
            weather_data,
            output_func=invalid_output,
        )


def test_tires_invalid_weather_type(weather_data):
    invalid_weather = cast(str, 123)

    with pytest.raises(TypeError, match="weather must be a str or None"):
        tires(
            weather_data,
            weather=invalid_weather,
        )


def test_tires_invalid_logger(weather_data):
    invalid_logger = cast(logging.Logger, "invalid")

    with pytest.raises(TypeError, match="logger must be a logging.Logger"):
        tires(
            weather_data,
            weather="rain",
            logger=invalid_logger,
        )


def test_tires_accepts_none_logger(weather_data):
    output = []

    result = tires(
        weather_data,
        weather="rain",
        logger=None,
        output_func=output.append,
    )

    assert result == "Mount wet tires"


# ==================================================
# REGRESSION AND INVARIANT TESTS
# ==================================================

def test_all_recommendations_are_nonempty():
    for category, recommendation in TIRE_RECOMMENDATIONS:
        assert category
        assert recommendation


def test_all_categories_have_unique_names():
    categories = [
        category
        for category, _ in TIRE_RECOMMENDATIONS
    ]

    assert len(categories) == len(set(categories))


def test_all_recommendations_are_unique():
    recommendations = [
        recommendation
        for _, recommendation in TIRE_RECOMMENDATIONS
    ]

    assert len(recommendations) == len(set(recommendations))


def test_recommend_tire_does_not_modify_input():
    data = {
        "rain": ["RAIN", "wet"],
        "sunny": ["sun"],
    }

    original = {
        key: value.copy()
        for key, value in data.items()
    }

    recommend_tire("rain", data)

    assert data == original


def test_normalize_weather_data_does_not_modify_input():
    data = {
        "rain": ["RAIN", "wet"],
    }

    original = {
        key: value.copy()
        for key, value in data.items()
    }

    normalize_weather_data(data)

    assert data == original


def test_recommend_tire_is_deterministic(weather_data):
    first = recommend_tire("rain sunny cold", weather_data)
    second = recommend_tire("rain sunny cold", weather_data)

    assert first == second


def test_tires_returns_same_value_that_it_outputs(weather_data):
    output = []

    result = tires(
        weather_data,
        weather="fog",
        output_func=output.append,
    )

    assert result == output[0]


# ==================================================
# CACHE STABILITY
# ==================================================

def test_compile_keyword_pattern_reuses_cached_pattern():
    _compile_keyword_pattern.cache_clear()

    first = _compile_keyword_pattern("rain")
    second = _compile_keyword_pattern("rain")

    assert first is second


def test_compile_keyword_pattern_different_keywords():
    _compile_keyword_pattern.cache_clear()

    rain = _compile_keyword_pattern("rain")
    sunny = _compile_keyword_pattern("sunny")

    assert rain is not sunny
    assert rain.pattern != sunny.pattern


def test_compile_keyword_pattern_cache_info():
    _compile_keyword_pattern.cache_clear()

    _compile_keyword_pattern("rain")
    _compile_keyword_pattern("rain")
    _compile_keyword_pattern("sunny")

    info = _compile_keyword_pattern.cache_info()

    assert info.hits == 1
    assert info.misses == 2
    assert info.currsize == 2
