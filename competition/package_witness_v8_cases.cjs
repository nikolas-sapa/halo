const sseDeps = [
  "starlette/1.3.1-py3-none-any", "anyio/4.16.0-py3-none-any",
  "idna/3.21-py3-none-any", "typing-extensions/4.16.0-py3-none-any",
];

module.exports = [
  {
    id: "sse_event_dictionary_remains_unchanged", pkg: "sse-starlette",
    versions: ["3.0.2", "3.7.1"], field: "text", deps: sseDeps,
    rule: "Supply a JSON object encoded as text with one entry, data set to the string hello. The harness passes the object to ensure_bytes with a newline separator. Both releases encode the same event, but the older release adds a separator key to the caller's object. Supplying hello as a JSON string does not mutate an object.",
    code: [
      "import json",
      "from sse_starlette.event import ensure_bytes",
      "value = json.loads(arg)",
      'if value not in ("hello", {"data": "hello"}): raise ValueError()',
      'encoded = ensure_bytes(value, "\\n").decode()',
      'out = [encoded, isinstance(value, dict) and "sep" in value]',
    ],
    positive: '{"data":"hello"}', neutral: '"hello"',
    old: { value: ["data: hello\n\n", true] }, fixed: { value: ["data: hello\n\n", false] },
  },
  {
    id: "sse_event_memoryview_passthrough", pkg: "sse-starlette",
    versions: ["3.0.2", "3.7.1"], field: "text", deps: sseDeps,
    rule: "Give the name of the Python built-in type for viewing a byte buffer without copying it. The harness wraps b'hello' in that type before calling ensure_bytes. Only the newer release sends the bytes directly. Passing a bytes object works in both.",
    code: [
      "from sse_starlette.event import ensure_bytes",
      'constructors = {"bytes": bytes, "memoryview": memoryview}',
      'out = ensure_bytes(constructors[arg](b"hello"), "\\n") == b"hello"',
    ],
    positive: "memoryview", neutral: "bytes",
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "chardet_package_entry_point", pkg: "chardet", versions: ["5.1.0", "5.2.0"], field: "text",
    rule: "Give the special submodule name, including underscores, that Python looks for when running a package with python -m. The harness checks inside chardet without executing the CLI. The newer release has the package entry point. The explicit cli.chardetect submodule exists in both.",
    code: [
      "from importlib.util import find_spec",
      'if arg not in ("__main__", "cli.chardetect"): raise ValueError()',
      'out = find_spec(f"chardet.{arg}") is not None',
    ],
    positive: "__main__", neutral: "cli.chardetect",
    old: { value: false }, fixed: { value: true },
  },
];
