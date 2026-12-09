const telemetryVersions = ["1.45.3", "1.46.1"];
const telemetryDeps = ["typing-extensions/4.16.0-py3-none-any", "importlib-metadata/8.7.0-py3-none-any", "zipp/3.23.0-py3-none-any"];
const telemetryVersionDeps = [
  ["opentelemetry-api/1.45.3-py3-none-any", "opentelemetry-semantic-conventions/0.66b3-py3-none-any"],
  ["opentelemetry-api/1.46.1-py3-none-any", "opentelemetry-semantic-conventions/0.67b1-py3-none-any"],
];

module.exports = [
  {
    id: "langchain_protocol_raw_finish_reason", pkg: "langchain-protocol",
    versions: ["0.0.21", "0.0.22"], field: "text",
    deps: ["typing-extensions/4.16.0-py3-none-any"],
    rule: "Give the MessageFinishData field name for the raw, unchanged finish reason supplied by the provider, not the normalized reason. The newer protocol declares it and the older protocol does not. Both declare event.",
    code: [
      "from langchain_protocol.protocol import MessageFinishData",
      "out = arg in MessageFinishData.__annotations__",
    ],
    positive: "finish_reason", neutral: "event",
    old: { value: false }, fixed: { value: true },
    matches: (old, fixed, input) => input === "finish_reason" && old.value === false && fixed.value === true,
  },
  {
    id: "langchain_protocol_suspended_finish_state", pkg: "langchain-protocol",
    versions: ["0.0.21", "0.0.22"], field: "text",
    deps: ["typing-extensions/4.16.0-py3-none-any"],
    rule: "Give the finish state used when the caller must continue the turn. The older protocol declares no finish states. The newer protocol declares two: one for a finished turn and one for a turn that is paused but can continue. The literal pending is not declared in either release.",
    code: [
      "from typing import get_args",
      "from langchain_protocol import protocol",
      'states = get_args(getattr(protocol, "FinishState", None))',
      "out = any(arg in get_args(state) for state in states)",
    ],
    positive: "suspended", neutral: "pending",
    old: { value: false }, fixed: { value: true },
    matches: (old, fixed, input) => input === "suspended" && old.value === false && fixed.value === true,
  },
  {
    id: "otel_counter_attributes_advisory", pkg: "opentelemetry-sdk",
    versions: telemetryVersions, field: "text", deps: telemetryDeps, versionDeps: telemetryVersionDeps,
    rule: "Give the experimental keyword on OpenTelemetry's SDK meter create_counter that advises which measurement attribute names to retain. The harness uses a single attribute name. The older SDK rejects the keyword; the newer SDK creates the counter. Both accept a description.",
    code: [
      "from opentelemetry.sdk.metrics import MeterProvider",
      'if arg not in ("_attributes_advisory", "description"): raise ValueError()',
      "provider = MeterProvider(shutdown_on_exit=False)",
      "try:",
      '    value = ["color"] if arg == "_attributes_advisory" else "sample"',
      '    out = provider.get_meter("validation").create_counter("sample", **{arg: value}).name',
      "finally: provider.shutdown()",
    ],
    positive: "_attributes_advisory", neutral: "description",
    old: { error: "TypeError" }, fixed: { value: "sample" },
  },
  {
    id: "otel_metric_reader_zero_timeout", pkg: "opentelemetry-sdk",
    versions: telemetryVersions, field: "text", deps: telemetryDeps, versionDeps: telemetryVersionDeps,
    rule: "Give the integer export timeout in milliseconds at the boundary between positive and negative values, as decimal text. With periodic export disabled, the old SDK allows that timeout and the new SDK rejects it. Both accept a positive timeout.",
    code: [
      "import math",
      "from opentelemetry.sdk.metrics.export import ConsoleMetricExporter, PeriodicExportingMetricReader",
      "timeout = int(arg)",
      "reader = PeriodicExportingMetricReader(ConsoleMetricExporter(), export_interval_millis=math.inf, export_timeout_millis=timeout)",
      "reader.shutdown()",
      'out = "accepted"',
    ],
    positive: "0", neutral: "100",
    old: { value: "accepted" }, fixed: { error: "ValueError" },
    matches: (old, fixed, input) => input === "0" && old.value === "accepted" && fixed.error === "ValueError",
  },
];
