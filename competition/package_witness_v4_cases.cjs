module.exports = [
  {
    id: "otel_binary_attribute", pkg: "opentelemetry-api", versions: ["1.45.3", "1.46.1"], field: "text",
    deps: ["typing-extensions/4.15.0-py3-none-any"],
    rule: "Provide text encoding a JSON array of byte values for the ASCII word demo, in order. The harness turns the array into a bytearray before setting an extended telemetry attribute. The newer release stores immutable bytes; the old one turns it into a tuple of integers. A JSON string is passed through as text.",
    code: [
      "import json",
      "from opentelemetry.attributes import BoundedAttributes",
      "value = json.loads(arg)",
      "if isinstance(value, list):",
      "    if value != [100, 101, 109, 111] or any(type(n) is not int for n in value): raise ValueError()",
      "    value = bytearray(value)",
      "elif not isinstance(value, str): raise ValueError()",
      'out = type(BoundedAttributes(attributes={"k": value}, extended_attributes=True)["k"]).__name__',
    ],
    positive: "[100,101,109,111]", neutral: '"demo"',
    old: { value: "tuple" }, fixed: { value: "bytes" },
  },
  {
    id: "anyio_nan_deadline", pkg: "anyio", versions: ["4.13.0", "4.16.0"], field: "text",
    deps: ["idna/3.15-py3-none-any", "sniffio/1.3.1-py3-none-any", "typing-extensions/4.16.0-py3-none-any"],
    rule: "Provide a text value for float() that represents not-a-number. The harness uses it as an AnyIO cancellation deadline. The older scope accepts it; the newer scope rejects it. A positive infinite deadline still works.",
    code: [
      "from anyio import CancelScope, run",
      "deadline = float(arg)",
      "async def enter_scope():",
      "    with CancelScope(deadline=deadline):",
      '        return "entered"',
      "out = run(enter_scope)",
    ],
    positive: "nan", neutral: "inf",
    old: { value: "entered" }, fixed: { error: "ValueError" },
    matches: (old, fixed, input) => /^[+-]?nan$/i.test(input.trim())
      && old.value === "entered" && fixed.error === "ValueError",
  },
];
