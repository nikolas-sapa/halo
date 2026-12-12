const telemetryVersions = ["1.45.3", "1.46.1"];
const telemetryDeps = ["typing-extensions/4.16.0-py3-none-any", "importlib-metadata/8.7.0-py3-none-any", "zipp/3.23.0-py3-none-any"];
const telemetryVersionDeps = [
  ["opentelemetry-api/1.45.3-py3-none-any", "opentelemetry-semantic-conventions/0.66b3-py3-none-any"],
  ["opentelemetry-api/1.46.1-py3-none-any", "opentelemetry-semantic-conventions/0.67b1-py3-none-any"],
];

const pydanticCoreTag = process.platform === "linux" && process.arch === "x64"
  ? "manylinux_2_17_x86_64.manylinux2014_x86_64"
  : "macosx_11_0_arm64";

module.exports = [
  {
    id: "aiohappyeyeballs_address_list_slice_update", pkg: "aiohappyeyeballs",
    versions: ["2.6.2", "2.7.1"], field: "text",
    rule: "Give a decimal index into a list of three address records. The removal helper receives the address at that index. Only the newer release updates the list through slice assignment; the older release calls remove. The harness records whether a slice assignment occurred. Give an existing index; -1 is rejected by the harness before removal.",
    code: [
      "import socket",
      "from aiohappyeyeballs import remove_addr_infos",
      "class TrackingList(list):",
      "    sliced = False",
      "    def __setitem__(self, key, value):",
      "        self.sliced |= isinstance(key, slice)",
      "        super().__setitem__(key, value)",
      "index = int(arg)",
      "if not 0 <= index < 3: out = None",
      "else:",
      '    items = TrackingList((socket.AF_INET, socket.SOCK_STREAM, 0, "", ("127.0.0.1", port)) for port in (1, 2, 3))',
      "    remove_addr_infos(items, items[index][-1])",
      "    out = [len(items), items.sliced]",
    ],
    positive: "1", neutral: "-1",
    old: { value: [2, false] }, fixed: { value: [2, true] },
  },
  {
    id: "settings_explicit_empty_caption", pkg: "pydantic-settings",
    versions: ["2.16.3", "2.16.4"], field: "text",
    deps: [
      "pydantic/2.14.1-py3-none-any",
      `pydantic-core/2.50.1-cp312-cp312-${pydanticCoreTag}`,
      "annotated-types/0.8.0-py3-none-any",
      "typing-extensions/4.16.0-py3-none-any",
      "typing-inspection/0.4.5-py3-none-any",
      "python-dotenv/1.2.4-py3-none-any",
    ],
    rule: "Give a JSON array of exactly two strings for the settings CLI: the caption flag and its value. An explicitly empty caption should override the fallback even when empty environment variables are ignored. A nonempty caption already overrides the fallback in both releases.",
    code: [
      "import os",
      "from pydantic_settings import BaseSettings, SettingsConfigDict",
      "class Settings(BaseSettings):",
      '    model_config = SettingsConfigDict(env_ignore_empty=True, env_prefix="WITNESS_VALIDATION_")',
      '    caption: str = "fallback"',
      'os.environ.pop("WITNESS_VALIDATION_CAPTION", None)',
      "args = json.loads(arg)",
      'if not isinstance(args, list) or len(args) != 2 or args[0] != "--caption" or not isinstance(args[1], str):',
      "    raise ValueError()",
      "out = Settings(_cli_parse_args=args).caption",
    ],
    positive: '["--caption",""]', neutral: '["--caption","note"]',
    old: { value: "fallback" }, fixed: { value: "" },
  },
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
