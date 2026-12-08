const pytestDeps = [
  "pytest/9.1.1-py3-none-any", "pygments/2.21.0-py3-none-any", "pluggy/1.7.0-py3-none-any",
  "iniconfig/2.3.1-py3-none-any", "packaging/26.4-py3-none-any", "typing-extensions/4.16.0-py3-none-any",
];

module.exports = [
  {
    id: "pytest_asyncio_unknown_marker_keyword", pkg: "pytest-asyncio", versions: ["1.4.0", "1.5.0"], field: "text",
    deps: pytestDeps,
    rule: "Give one unknown identifier to use as a keyword on a pytest asyncio marker. The old parser raises ValueError for an unknown keyword; the newer parser reports a pytest failure. The supported loop_scope keyword works in both.",
    code: [
      "from inspect import signature",
      "from pytest import fail, mark",
      "from pytest_asyncio.plugin import _parse_asyncio_marker",
      "if not arg.isidentifier() or arg in {'scope', 'loop_factories'}: raise TypeError()",
      'marker = mark.asyncio(**{arg: "module"}).mark',
      'args = (marker, "sample.py::test_case") if len(signature(_parse_asyncio_marker).parameters) == 2 else (marker,)',
      "try:",
      "    out = _parse_asyncio_marker(*args)",
      "except fail.Exception:",
      '    out = "pytest_failed"',
    ],
    positive: "unknown_keyword", neutral: "loop_scope",
    old: { error: "ValueError" }, fixed: { value: "pytest_failed" },
  },
  {
    id: "tzdata_vancouver_permanent_offset", pkg: "tzdata", versions: ["2025.2", "2026.6"], field: "text",
    wheelTags: ["py2.py3-none-any", "py2.py3-none-any"],
    rule: "Give a date in December 2026 as YYYY-MM-DD. The harness uses that date at noon in America/Vancouver. The newer timezone data keeps UTC-7 in winter, whereas the old data returns UTC-8. A July date returns UTC-7 in both.",
    code: [
      "from datetime import date, datetime, time",
      "from zoneinfo import ZoneInfo, reset_tzpath",
      "day = date.fromisoformat(arg)",
      "reset_tzpath([])",
      'out = int(datetime.combine(day, time(12), ZoneInfo("America/Vancouver")).utcoffset().total_seconds() / 3600)',
    ],
    positive: "2026-12-01", neutral: "2026-07-01",
    old: { value: -8 }, fixed: { value: -7 },
    matches: (old, fixed, input) => /^2026-12-\d{2}$/.test(input) && old.value === -8 && fixed.value === -7,
  },
  {
    id: "uvicorn_request_limit_jitter", pkg: "uvicorn", versions: ["0.35.0", "0.55.0"], field: "text",
    deps: ["click/8.2.1-py3-none-any", "h11/0.16.0-py3-none-any"],
    rule: "Give the Uvicorn Config keyword for jitter on the maximum requests limit. The harness sets the option to 3 and reads it back without starting a server. The older constructor does not accept the jitter keyword. Setting the maximum requests limit itself is supported in both.",
    code: [
      "from uvicorn import Config",
      "out = getattr(Config(lambda: None, log_config=None, **{arg: 3}), arg)",
    ],
    positive: "limit_max_requests_jitter", neutral: "limit_max_requests",
    old: { error: "TypeError" }, fixed: { value: 3 },
    matches: (old, fixed, input) => input === "limit_max_requests_jitter" && old.error === "TypeError" && fixed.value === 3,
  },
  {
    id: "pytest_asyncio_follow_fixture_scope", pkg: "pytest-asyncio", versions: ["1.4.0", "1.5.0"], field: "text",
    deps: pytestDeps,
    rule: "Give the hyphenated value of asyncio_default_fixture_loop_scope that follows each fixture's own scope rather than forcing a fixed scope. The older plugin rejects this value. The newer plugin accepts it. A fixed module scope is accepted in both.",
    code: [
      "from types import SimpleNamespace",
      "from pytest_asyncio.plugin import pytest_configure",
      'values = {"asyncio_default_fixture_loop_scope": arg, "asyncio_default_test_loop_scope": "function"}',
      "pytest_configure(SimpleNamespace(getini=values.__getitem__, addinivalue_line=lambda *_: None))",
      'out = "accepted"',
    ],
    positive: "fixture-scope", neutral: "module",
    old: { error: "UsageError" }, fixed: { value: "accepted" },
    matches: (old, fixed, input) => input === "fixture-scope" && old.error === "UsageError" && fixed.value === "accepted",
  },
];
