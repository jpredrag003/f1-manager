
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
from typing import Any
from urllib.request import Request
from unittest.mock import Mock

import pytest

from modules.race import RaceRecord
from modules.wikipedia_f1 import (
    WikipediaF1Error,
    WikipediaF1Repository,
)


# =========================================================
# FAKE HTTP RESPONSE
# =========================================================

class FakeResponse:

    headers: object

    def __init__(
        self,
        data: bytes,
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.data = data
        self.status = status
        self.headers = headers or {
            "Content-Type": "application/json; charset=utf-8"
        }
        self.read_calls: list[int] = []
        self.closed = False

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> bool:
        self.closed = True
        return False

    def read(self, size: int | None = None, /) -> bytes:
        self.read_calls.append(
            -1 if size is None else size
        )

        if size is None:
            return self.data

        return self.data[:size]


# =========================================================
# FAKE URLOPEN
# =========================================================

def fake_urlopen(
    url: Request | str,
    *,
    timeout: float = 20.0,
) -> FakeResponse:
    return FakeResponse(b"{}")


def make_fake_urlopen(
    response: FakeResponse,
):
    def fake(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        return response

    return fake


# =========================================================
# FIXTURES
# =========================================================

@pytest.fixture
def logger() -> logging.Logger:
    return logging.getLogger("test_wikipedia_f1")


@pytest.fixture
def repository(
    logger: logging.Logger,
) -> WikipediaF1Repository:
    return WikipediaF1Repository(
        logger=logger,
        urlopen=fake_urlopen,
    )


def make_repository(
    logger: logging.Logger,
    response: FakeResponse,
) -> WikipediaF1Repository:
    return WikipediaF1Repository(
        logger=logger,
        urlopen=make_fake_urlopen(response),
    )


# =========================================================
# INITIALIZATION AND VALIDATION
# =========================================================

@pytest.mark.parametrize(
    "timeout",
    [
        0,
        -1,
        float("inf"),
        float("-inf"),
        float("nan"),
        True,
        "10",
    ],
)
def test_invalid_timeout_raises_value_error(
    logger: logging.Logger,
    timeout: Any,
) -> None:
    with pytest.raises(ValueError, match="timeout"):
        WikipediaF1Repository(
            logger,
            timeout=timeout,
        )


@pytest.mark.parametrize(
    "max_response_bytes",
    [0, -1, 1.5, True, "100"],
)
def test_invalid_max_response_bytes_raises_value_error(
    logger: logging.Logger,
    max_response_bytes: Any,
) -> None:
    with pytest.raises(ValueError, match="veličine"):
        WikipediaF1Repository(
            logger,
            max_response_bytes=max_response_bytes,
        )


def test_invalid_record_factory_raises_value_error(
    logger: logging.Logger,
) -> None:
    with pytest.raises(ValueError, match="konstruktor"):
        WikipediaF1Repository(
            logger,
            record_factory=42,  # type: ignore[arg-type]
        )


def test_repository_initialization(
    logger: logging.Logger,
) -> None:
    repo = WikipediaF1Repository(
        logger,
        timeout=5,
        max_response_bytes=1000,
    )

    assert repo.timeout == 5.0
    assert repo.max_response_bytes == 1000


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123],
)
def test_validate_non_empty_string_raises(
    value: Any,
) -> None:
    with pytest.raises(ValueError):
        WikipediaF1Repository._validate_non_empty_str(
            value,
            "Invalid value",
        )


def test_validate_non_empty_string_strips_whitespace() -> None:
    result = WikipediaF1Repository._validate_non_empty_str(
        "  Monza  ",
        "Invalid value",
    )

    assert result == "Monza"


# =========================================================
# URL CONSTRUCTION
# =========================================================

def test_build_api_url(
    repository: WikipediaF1Repository,
) -> None:
    url = repository._build_api_url(
        {
            "action": "query",
            "list": "search",
            "srsearch": "Monza Formula One circuit",
            "format": "json",
        }
    )

    assert url.startswith(repository.API_URL + "?")

    query = urllib.parse.urlparse(url).query
    params = urllib.parse.parse_qs(query)

    assert params["action"] == ["query"]
    assert params["list"] == ["search"]
    assert params["srsearch"] == [
        "Monza Formula One circuit"
    ]
    assert params["format"] == ["json"]


def test_build_api_url_encodes_special_characters(
    repository: WikipediaF1Repository,
) -> None:
    url = repository._build_api_url(
        {
            "action": "query",
            "srsearch": "São Paulo & Formula One",
            "format": "json",
        }
    )

    params = urllib.parse.parse_qs(
        urllib.parse.urlparse(url).query
    )

    assert params["srsearch"] == [
        "São Paulo & Formula One"
    ]


# =========================================================
# HTTP RESPONSE VALIDATION
# =========================================================

@pytest.mark.parametrize(
    "status",
    [400, 401, 403, 404, 500, 503],
)
def test_invalid_http_status_raises(
    repository: WikipediaF1Repository,
    status: int,
) -> None:
    response = FakeResponse(
        b"{}",
        status=status,
    )

    with pytest.raises(
        WikipediaF1Error,
        match="HTTP status",
    ):
        repository._read_response_bytes(response)


def test_valid_http_status(
    repository: WikipediaF1Repository,
) -> None:
    response = FakeResponse(b'{"query": {}}')

    assert repository._read_response_bytes(
        response
    ) == b'{"query": {}}'


def test_http_status_none_is_accepted(
    repository: WikipediaF1Repository,
) -> None:
    response = Mock()
    response.status = None
    response.headers = {
        "Content-Type": "application/json"
    }
    response.read.return_value = b"{}"

    assert repository._read_response_bytes(response) == b"{}"


def test_http_status_boolean_is_not_treated_as_integer(
    repository: WikipediaF1Repository,
) -> None:
    response = Mock()
    response.status = True
    response.headers = {
        "Content-Type": "application/json"
    }
    response.read.return_value = b"{}"

    assert repository._read_response_bytes(response) == b"{}"


@pytest.mark.parametrize(
    "content_type",
    [
        "text/html",
        "text/plain",
        "application/xml",
        "",
    ],
)
def test_invalid_content_type_raises(
    repository: WikipediaF1Repository,
    content_type: str,
) -> None:
    response = FakeResponse(
        b"{}",
        headers={"Content-Type": content_type},
    )

    with pytest.raises(
        WikipediaF1Error,
        match="tip odgovora",
    ):
        repository._read_response_bytes(response)


def test_content_type_json_is_case_insensitive(
    repository: WikipediaF1Repository,
) -> None:
    response = FakeResponse(
        b"{}",
        headers={"Content-Type": "Application/JSON"},
    )

    assert repository._read_response_bytes(response) == b"{}"


def test_content_type_with_json_suffix(
    repository: WikipediaF1Repository,
) -> None:
    response = FakeResponse(
        b"{}",
        headers={
            "Content-Type": "application/problem+json"
        },
    )

    assert repository._read_response_bytes(response) == b"{}"


def test_response_without_headers(
    repository: WikipediaF1Repository,
) -> None:
    response = FakeResponse(b"{}")
    response.headers = None

    with pytest.raises(WikipediaF1Error):
        repository._read_response_bytes(response)


def test_response_without_read_method(
    repository: WikipediaF1Repository,
) -> None:
    response = Mock()
    response.status = 200
    response.headers = {
        "Content-Type": "application/json"
    }
    response.read = None

    with pytest.raises(WikipediaF1Error):
        repository._read_response_bytes(response)


def test_response_read_returns_invalid_type(
    repository: WikipediaF1Repository,
) -> None:
    response = Mock()
    response.status = 200
    response.headers = {
        "Content-Type": "application/json"
    }
    response.read.return_value = "invalid"

    with pytest.raises(WikipediaF1Error):
        repository._read_response_bytes(response)


def test_response_exceeds_max_size(
    logger: logging.Logger,
) -> None:
    response = FakeResponse(b"123456789")

    repo = WikipediaF1Repository(
        logger,
        max_response_bytes=5,
        urlopen=make_fake_urlopen(response),
    )

    with pytest.raises(WikipediaF1Error):
        repo._read_response_bytes(response)

    assert response.read_calls == [6]


def test_response_exactly_max_size(
    logger: logging.Logger,
) -> None:
    response = FakeResponse(b"12345")

    repo = WikipediaF1Repository(
        logger,
        max_response_bytes=5,
        urlopen=make_fake_urlopen(response),
    )

    assert repo._read_response_bytes(response) == b"12345"


def test_response_read_exception(
    repository: WikipediaF1Repository,
) -> None:
    response = Mock()
    response.status = 200
    response.headers = {
        "Content-Type": "application/json"
    }
    response.read.side_effect = OSError("Read failed")

    with pytest.raises(OSError):
        repository._read_response_bytes(response)


# =========================================================
# HTTP REQUESTS AND JSON
# =========================================================

def test_request_json_success(
    logger: logging.Logger,
) -> None:
    payload = {"query": {"search": []}}

    response = FakeResponse(
        json.dumps(payload).encode()
    )

    repo = make_repository(logger, response)

    result = repo._request_json({"action": "query"})

    assert result == payload


def test_request_json_sends_correct_headers(
    logger: logging.Logger,
) -> None:
    response = FakeResponse(b'{"query": {}}')
    captured: dict[str, Any] = {}

    def fake(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        captured["request"] = url
        captured["timeout"] = timeout
        return response

    repo = WikipediaF1Repository(
        logger,
        timeout=7,
        urlopen=fake,
    )

    repo._request_json({"action": "query"})

    request = captured["request"]

    assert request.get_header("User-agent") == (
        "F1RaceSimulator/4.0 (educational project)"
    )

    assert request.get_header("Accept") == (
        "application/json"
    )

    assert captured["timeout"] == 7


def test_request_json_passes_configured_timeout(
    logger: logging.Logger,
) -> None:
    captured: dict[str, Any] = {}

    def fake(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        captured["timeout"] = timeout
        return FakeResponse(b'{"query": {}}')

    repo = WikipediaF1Repository(
        logger,
        timeout=3.5,
        urlopen=fake,
    )

    repo._request_json({"action": "query"})

    assert captured["timeout"] == 3.5


def test_request_json_invalid_json(
    logger: logging.Logger,
) -> None:
    repo = make_repository(
        logger,
        FakeResponse(b"not json"),
    )

    with pytest.raises(
        WikipediaF1Error,
        match="JSON odgovor",
    ):
        repo._request_json({"action": "query"})


def test_request_json_invalid_utf8(
    logger: logging.Logger,
) -> None:
    repo = make_repository(
        logger,
        FakeResponse(b"\xff\xfe"),
    )

    with pytest.raises(WikipediaF1Error):
        repo._request_json({"action": "query"})


def test_request_json_payload_not_dict(
    logger: logging.Logger,
) -> None:
    repo = make_repository(
        logger,
        FakeResponse(b'["one", "two"]'),
    )

    with pytest.raises(WikipediaF1Error):
        repo._request_json({"action": "query"})


def test_request_json_url_error(
    logger: logging.Logger,
) -> None:
    def failing(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        raise urllib.error.URLError("Connection failed")

    repo = WikipediaF1Repository(
        logger,
        urlopen=failing,
    )

    with pytest.raises(
        WikipediaF1Error,
        match="Mrežna greška",
    ):
        repo._request_json({"action": "query"})


@pytest.mark.parametrize(
    "exception",
    [
        TimeoutError("Timeout"),
        OSError("IO error"),
    ],
)
def test_request_json_io_errors(
    logger: logging.Logger,
    exception: Exception,
) -> None:
    def failing(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        raise exception

    repo = WikipediaF1Repository(
        logger,
        urlopen=failing,
    )

    with pytest.raises(WikipediaF1Error):
        repo._request_json({"action": "query"})


def test_request_json_propagates_wikipedia_error(
    logger: logging.Logger,
) -> None:
    def failing(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        raise WikipediaF1Error("Custom error")

    repo = WikipediaF1Repository(
        logger,
        urlopen=failing,
    )

    with pytest.raises(
        WikipediaF1Error,
        match="Custom error",
    ):
        repo._request_json({"action": "query"})


def test_request_json_closes_response_on_success(
    logger: logging.Logger,
) -> None:
    response = FakeResponse(b'{"query": {}}')

    repo = WikipediaF1Repository(
        logger,
        urlopen=make_fake_urlopen(response),
    )

    result = repo._request_json({"action": "query"})

    assert result == {"query": {}}
    assert response.closed is True


def test_request_json_closes_response_on_invalid_json(
    logger: logging.Logger,
) -> None:
    response = FakeResponse(b"invalid json")

    repo = WikipediaF1Repository(
        logger,
        urlopen=make_fake_urlopen(response),
    )

    with pytest.raises(WikipediaF1Error):
        repo._request_json({"action": "query"})

    assert response.closed is True


# =========================================================
# WIKIPEDIA PAGE SEARCH
# =========================================================

def test_search_page_title_success(
    logger: logging.Logger,
) -> None:
    response = FakeResponse(
        json.dumps(
            {
                "query": {
                    "search": [
                        {
                            "title": (
                                "Autodromo Nazionale di Monza"
                            )
                        }
                    ]
                }
            }
        ).encode()
    )

    repo = make_repository(logger, response)

    assert repo.search_page_title("Monza") == (
        "Autodromo Nazionale di Monza"
    )


def test_search_page_title_strips_title(
    logger: logging.Logger,
) -> None:
    response = FakeResponse(
        json.dumps(
            {
                "query": {
                    "search": [
                        {"title": "  Monza  "}
                    ]
                }
            }
        ).encode()
    )

    repo = make_repository(logger, response)

    assert repo.search_page_title("Monza") == "Monza"


def test_search_page_title_no_query(
    repository: WikipediaF1Repository,
) -> None:
    repository._request_json = Mock(return_value={})

    assert repository.search_page_title("Monza") is None


def test_search_page_title_invalid_query(
    repository: WikipediaF1Repository,
) -> None:
    repository._request_json = Mock(
        return_value={"query": "invalid"}
    )

    assert repository.search_page_title("Monza") is None


def test_search_page_title_empty_results(
    repository: WikipediaF1Repository,
) -> None:
    repository._request_json = Mock(
        return_value={"query": {"search": []}}
    )

    assert repository.search_page_title("Monza") is None


@pytest.mark.parametrize(
    "payload",
    [
        {"query": {"search": None}},
        {"query": {"search": "invalid"}},
        {"query": {"search": [None]}},
        {"query": {"search": [{}]}},
        {"query": {"search": [{"title": None}]}},
        {"query": {"search": [{"title": ""}]}},
        {"query": {"search": [{"title": "  "}]}},
    ],
)
def test_search_page_title_handles_invalid_results(
    repository: WikipediaF1Repository,
    payload: dict[str, Any],
) -> None:
    repository._request_json = Mock(
        return_value=payload
    )

    assert repository.search_page_title("Monza") is None


def test_search_page_title_uses_only_first_result(
    repository: WikipediaF1Repository,
) -> None:
    repository._request_json = Mock(
        return_value={
            "query": {
                "search": [
                    {"title": "Monza Circuit"},
                    {"title": "Italian Grand Prix"},
                ]
            }
        }
    )

    assert repository.search_page_title("Monza") == (
        "Monza Circuit"
    )


def test_search_page_title_invalid_track(
    repository: WikipediaF1Repository,
) -> None:
    with pytest.raises(ValueError):
        repository.search_page_title("   ")


# =========================================================
# FETCH PAGE HTML
# =========================================================

def test_fetch_page_html_success(
    repository: WikipediaF1Repository,
) -> None:
    html_content = "<html><body>Monza</body></html>"

    repository._request_json = Mock(
        return_value={
            "parse": {
                "text": {
                    "*": html_content
                }
            }
        }
    )

    assert repository.fetch_page_html("Monza") == html_content


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"parse": None},
        {"parse": {}},
        {"parse": {"text": None}},
        {"parse": {"text": {}}},
        {"parse": {"text": {"*": ""}}},
        {"parse": {"text": {"*": "   "}}},
        {"parse": {"text": {"*": None}}},
    ],
)
def test_fetch_page_html_invalid_payload(
    repository: WikipediaF1Repository,
    payload: dict[str, Any],
) -> None:
    repository._request_json = Mock(
        return_value=payload
    )

    with pytest.raises(
        WikipediaF1Error,
        match="parsirani tekst",
    ):
        repository.fetch_page_html("Monza")


def test_fetch_page_html_invalid_title(
    repository: WikipediaF1Repository,
) -> None:
    with pytest.raises(ValueError):
        repository.fetch_page_html(" ")


# =========================================================
# HTML CLEANING
# =========================================================

def test_clean_html_text_removes_tags() -> None:
    result = WikipediaF1Repository._clean_html_text(
        "<b>Lewis</b> <i>Hamilton</i>"
    )

    assert result == "Lewis Hamilton"


def test_clean_html_text_unescapes_entities() -> None:
    result = WikipediaF1Repository._clean_html_text(
        "Lewis &amp; Max"
    )

    assert result == "Lewis & Max"


def test_clean_html_text_normalizes_whitespace() -> None:
    result = WikipediaF1Repository._clean_html_text(
        "<td>  1:20.000   &nbsp;  2020 </td>"
    )

    assert result == "1:20.000 2020"


# =========================================================
# YEAR EXTRACTION
# =========================================================

def test_extract_year_after_lap_time() -> None:
    result = WikipediaF1Repository._extract_year(
        "1:20.000 Lewis Hamilton 2020",
        "1:20.000",
    )

    assert result == "2020"


def test_extract_year_uses_last_year_if_not_after_time() -> None:
    result = WikipediaF1Repository._extract_year(
        "2020 Lewis Hamilton 2019",
        "1:20.000",
    )

    assert result == "2020"


def test_extract_year_unknown() -> None:
    result = WikipediaF1Repository._extract_year(
        "Lewis Hamilton",
        "1:20.000",
    )

    assert result == "Unknown"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1:20.123 Driver 2020", "2020"),
        ("1:20.123 Driver 1999", "1999"),
        ("1:20.123 Driver 2000", "2000"),
        ("1:20.123 Driver 2099", "2099"),
        ("1:20.123 Driver", "Unknown"),
    ],
)
def test_extract_year_parameterized(
    text: str,
    expected: str,
) -> None:
    assert WikipediaF1Repository._extract_year(
        text,
        "1:20.123",
    ) == expected


# =========================================================
# LAP TIME REGEX
# =========================================================

@pytest.mark.parametrize(
    "lap_time",
    [
        "1:20.123",
        "0:59.999",
        "83.456",
        "100.001",
    ],
)
def test_lap_time_regex_matches_valid_formats(
    lap_time: str,
) -> None:
    assert (
        WikipediaF1Repository._LAP_TIME_RE.fullmatch(
            lap_time
        )
    )


@pytest.mark.parametrize(
    "invalid_time",
    [
        "1:20",
        "1:20.1.2",
        "-1:20.123",
        "abc",
        "",
    ],
)
def test_lap_time_regex_rejects_invalid_formats(
    invalid_time: str,
) -> None:
    assert not (
        WikipediaF1Repository._LAP_TIME_RE.fullmatch(
            invalid_time
        )
    )


# =========================================================
# FASTEST LAP PARSING
# =========================================================

def test_parse_fastest_lap_summary_success(
    repository: WikipediaF1Repository,
) -> None:
    html_content = """
    <table>
        <tr>
            <th>Lap record</th>
            <td>
                1:21.046
                <a>Rubens Barrichello</a>
                (2004)
            </td>
        </tr>
    </table>
    """

    records = repository.parse_fastest_lap_summary(
        page_html=html_content,
        track="Italian Grand Prix",
        page_title="Autodromo Nazionale di Monza",
    )

    assert len(records) == 1

    record = records[0]

    assert record.track == "Autodromo Nazionale di Monza"
    assert record.grand_prix == "Italian Grand Prix"
    assert record.time == "1:21.046"
    assert record.driver == "Wikipedia Infobox"
    assert record.team == "Unknown"
    assert record.year == "2004"


def test_parse_fastest_lap_summary_decimal_time(
    repository: WikipediaF1Repository,
) -> None:
    html_content = """
    <table>
        <tr>
            <th>Lap record</th>
            <td>83.456 2021</td>
        </tr>
    </table>
    """

    records = repository.parse_fastest_lap_summary(
        html_content,
        "Monza",
        "Monza Circuit",
    )

    assert len(records) == 1
    assert records[0].time == "83.456"


def test_parse_fastest_lap_summary_without_lap_record(
    repository: WikipediaF1Repository,
) -> None:
    records = repository.parse_fastest_lap_summary(
        "<table><tr><th>Other</th><td>123</td></tr></table>",
        "Monza",
        "Monza Circuit",
    )

    assert records == []


def test_parse_fastest_lap_summary_without_lap_time(
    repository: WikipediaF1Repository,
) -> None:
    html_content = """
    <table>
        <tr>
            <th>Lap record</th>
            <td>Lewis Hamilton (2020)</td>
        </tr>
    </table>
    """

    records = repository.parse_fastest_lap_summary(
        html_content,
        "Monza",
        "Monza Circuit",
    )

    assert records == []


@pytest.mark.parametrize(
    "html_content",
    [
        "",
        "<html></html>",
        "<table><tr><td>1:20.123</td></tr></table>",
        "<table><tr><th>Other</th><td>1:20.123</td></tr></table>",
        "<table><tr><th>Lap record</th></tr></table>",
    ],
)
def test_parse_fastest_lap_summary_returns_empty_for_invalid_html(
    repository: WikipediaF1Repository,
    html_content: str,
) -> None:
    records = repository.parse_fastest_lap_summary(
        html_content,
        "Monza",
        "Monza Circuit",
    )

    assert records == []


def test_parse_fastest_lap_summary_with_html_attributes(
    repository: WikipediaF1Repository,
) -> None:
    html_content = """
    <table class="infobox">
        <tr>
            <th class="label">Lap record</th>
            <td class="data">
                <span>1:20.123</span>
                <a href="/wiki/Driver">Driver</a>
                (2022)
            </td>
        </tr>
    </table>
    """

    records = repository.parse_fastest_lap_summary(
        html_content,
        "Italian Grand Prix",
        "Monza Circuit",
    )

    assert len(records) == 1
    assert records[0].time == "1:20.123"
    assert records[0].year == "2022"


def test_parse_fastest_lap_summary_case_insensitive(
    repository: WikipediaF1Repository,
) -> None:
    html_content = """
    <table>
        <tr>
            <th>LAP RECORD</th>
            <td>1:20.123 2023</td>
        </tr>
    </table>
    """

    records = repository.parse_fastest_lap_summary(
        html_content,
        "Monza",
        "Monza Circuit",
    )

    assert len(records) == 1
    assert records[0].time == "1:20.123"


def test_parse_fastest_lap_summary_decodes_html_entities(
    repository: WikipediaF1Repository,
) -> None:
    html_content = """
    <table>
        <tr>
            <th>Lap record</th>
            <td>
                <span>1:20.123</span>
                Lewis &amp; Hamilton
                (2021)
            </td>
        </tr>
    </table>
    """

    records = repository.parse_fastest_lap_summary(
        html_content,
        "Monza",
        "Monza Circuit",
    )

    assert len(records) == 1
    assert records[0].year == "2021"


@pytest.mark.parametrize(
    "track,page_title",
    [
        ("", "Monza"),
        ("Monza", ""),
        (" ", "Monza"),
        ("Monza", " "),
    ],
)
def test_parse_fastest_lap_summary_invalid_arguments(
    repository: WikipediaF1Repository,
    track: str,
    page_title: str,
) -> None:
    with pytest.raises(ValueError):
        repository.parse_fastest_lap_summary(
            "<html></html>",
            track,
            page_title,
        )


def test_parse_fastest_lap_summary_custom_record_factory(
    logger: logging.Logger,
) -> None:
    factory = Mock(return_value="custom record")

    repo = WikipediaF1Repository(
        logger,
        record_factory=factory,
    )

    html_content = """
    <table>
        <tr>
            <th>Lap record</th>
            <td>1:20.123 2022</td>
        </tr>
    </table>
    """

    records = repo.parse_fastest_lap_summary(
        html_content,
        "Monza",
        "Monza Circuit",
    )

    assert records == ["custom record"]

    factory.assert_called_once_with(
        track="Monza Circuit",
        grand_prix="Monza",
        time="1:20.123",
        driver="Wikipedia Infobox",
        team="Unknown",
        year="2022",
    )


# =========================================================
# LOAD RECORDS INTEGRATION TESTS
# =========================================================

def test_load_records_success(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        return_value="Autodromo Nazionale di Monza"
    )

    repository.fetch_page_html = Mock(
        return_value="""
        <table>
            <tr>
                <th>Lap record</th>
                <td>1:21.046 2004</td>
            </tr>
        </table>
        """
    )

    records = repository.load_records("Monza")

    assert isinstance(records, tuple)
    assert len(records) == 1
    assert isinstance(records[0], RaceRecord)

    assert records[0].time == "1:21.046"
    assert records[0].year == "2004"

    repository.search_page_title.assert_called_once_with(
        "Monza"
    )


def test_load_records_page_not_found(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        return_value=None
    )

    records = repository.load_records("Unknown Track")

    assert records == ()


def test_load_records_wikipedia_error_during_search(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        side_effect=WikipediaF1Error("Search failed")
    )

    records = repository.load_records("Monza")

    assert records == ()


def test_load_records_wikipedia_error_during_fetch(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        return_value="Monza"
    )

    repository.fetch_page_html = Mock(
        side_effect=WikipediaF1Error("Fetch failed")
    )

    records = repository.load_records("Monza")

    assert records == ()


def test_load_records_wikipedia_error_during_parsing(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        return_value="Monza"
    )

    repository.fetch_page_html = Mock(
        return_value="<html></html>"
    )

    repository.parse_fastest_lap_summary = Mock(
        side_effect=WikipediaF1Error("Parse failed")
    )

    assert repository.load_records("Monza") == ()


def test_load_records_invalid_track(
    repository: WikipediaF1Repository,
) -> None:
    with pytest.raises(ValueError):
        repository.load_records(" ")


def test_load_records_returns_multiple_records(
    repository: WikipediaF1Repository,
) -> None:
    expected = [
        Mock(spec=RaceRecord),
        Mock(spec=RaceRecord),
    ]

    repository.search_page_title = Mock(
        return_value="Monza"
    )

    repository.fetch_page_html = Mock(
        return_value="<html></html>"
    )

    repository.parse_fastest_lap_summary = Mock(
        return_value=expected
    )

    records = repository.load_records("Monza")

    assert records == tuple(expected)


def test_load_records_returns_empty_tuple_when_no_records(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        return_value="Monza Circuit"
    )

    repository.fetch_page_html = Mock(
        return_value="<html></html>"
    )

    records = repository.load_records("Monza")

    assert records == ()
    assert isinstance(records, tuple)


def test_load_records_strips_track_name(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        return_value=None
    )

    result = repository.load_records("  Monza  ")

    assert result == ()

    repository.search_page_title.assert_called_once_with(
        "Monza"
    )


def test_load_records_propagates_unexpected_exception(
    repository: WikipediaF1Repository,
) -> None:
    repository.search_page_title = Mock(
        side_effect=RuntimeError("Unexpected error")
    )

    with pytest.raises(
        RuntimeError,
        match="Unexpected error",
    ):
        repository.load_records("Monza")


# =========================================================
# COMPLETE HTTP WORKFLOW
# =========================================================

def test_load_records_complete_http_workflow(
    logger: logging.Logger,
) -> None:
    search_payload = {
        "query": {
            "search": [
                {
                    "title": (
                        "Autodromo Nazionale di Monza"
                    )
                }
            ]
        }
    }

    html_payload = {
        "parse": {
            "text": {
                "*": """
                <table>
                    <tr>
                        <th>Lap record</th>
                        <td>
                            1:21.046
                            Lewis Hamilton
                            (2020)
                        </td>
                    </tr>
                </table>
                """
            }
        }
    }

    responses = [
        FakeResponse(
            json.dumps(search_payload).encode("utf-8")
        ),
        FakeResponse(
            json.dumps(html_payload).encode("utf-8")
        ),
    ]

    requests: list[Request | str] = []

    def fake_urlopen(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        requests.append(url)

        if not responses:
            raise AssertionError(
                "Neočekivan HTTP zahtev."
            )

        return responses.pop(0)

    repo = WikipediaF1Repository(
        logger,
        urlopen=fake_urlopen,
    )

    records = repo.load_records("Monza")

    assert len(records) == 1
    assert isinstance(records[0], RaceRecord)

    assert records[0].track == (
        "Autodromo Nazionale di Monza"
    )

    assert records[0].grand_prix == "Monza"
    assert records[0].time == "1:21.046"
    assert records[0].year == "2020"

    assert len(requests) == 2
    assert responses == []


# =========================================================
# HTTP RESPONSE RESOURCE MANAGEMENT
# =========================================================

def test_complete_workflow_closes_all_responses(
    logger: logging.Logger,
) -> None:
    search_payload = {
        "query": {
            "search": [
                {"title": "Monza Circuit"}
            ]
        }
    }

    html_payload = {
        "parse": {
            "text": {
                "*": """
                <table>
                    <tr>
                        <th>Lap record</th>
                        <td>1:20.123 2022</td>
                    </tr>
                </table>
                """
            }
        }
    }

    responses = [
        FakeResponse(
            json.dumps(search_payload).encode()
        ),
        FakeResponse(
            json.dumps(html_payload).encode()
        ),
    ]

    all_responses = list(responses)

    def fake_urlopen(
        url: Request | str,
        *,
        timeout: float = 20.0,
    ) -> FakeResponse:
        return responses.pop(0)

    repo = WikipediaF1Repository(
        logger,
        urlopen=fake_urlopen,
    )

    records = repo.load_records("Monza")

    assert len(records) == 1

    assert all(
        response.closed
        for response in all_responses
    )


