const aioDeps = ["caio/0.12.10-cp312-cp312-macosx_10_13_universal2"];
const referencingDeps = [
  "attrs/26.1.0-py3-none-any",
  "rpds-py/2026.5.1-cp312-cp312-macosx_11_0_arm64",
  "typing-extensions/4.16.0-py3-none-any",
];

module.exports = [
  {
    id: "aiofile_wrapper_closed_property", pkg: "aiofile",
    versions: ["3.9.0", "3.12.3"], field: "text", deps: aioDeps,
    rule: "Give the binary file wrapper attribute that reports whether its file is closed. The newer release exposes it as a property. The older release does not. Both releases expose tell.",
    code: [
      "from aiofile.utils import BinaryFileWrapper",
      "out = hasattr(BinaryFileWrapper, arg)",
    ],
    positive: "closed", neutral: "tell",
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "aiofile_clone_file_handle", pkg: "aiofile",
    versions: ["3.9.0", "3.12.3"], field: "text", deps: aioDeps,
    rule: "Give the AIOFile coroutine method name that creates a separate file handle for the same file. The old release lacks it. The existing read method is available in both.",
    code: [
      "from aiofile import AIOFile",
      "from inspect import iscoroutinefunction",
      "out = iscoroutinefunction(getattr(AIOFile, arg, None))",
    ],
    positive: "clone", neutral: "read",
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "narwhals_stable_version_export", pkg: "narwhals",
    versions: ["2.30.0", "2.31.0"], field: "text",
    rule: "Give the conventional Python package attribute for a release version, including its underscores. Narwhals now exposes it on the stable v2 module as well as the top-level module. Both stable v2 versions export DataFrame.",
    code: [
      "from narwhals.stable import v2",
      "out = hasattr(v2, arg)",
    ],
    positive: "__version__", neutral: "DataFrame",
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "referencing_schema_union_origin", pkg: "referencing",
    versions: ["0.36.2", "0.37.0"], field: "text", deps: referencingDeps,
    rule: "Give the JSON Schema type alias name covering both booleans and object schemas. The older release uses typing.Union, whereas the newer release uses a pipe union. ObjectSchema is a mapping in both.",
    code: [
      "from typing import get_origin",
      "from referencing import jsonschema",
      'if arg not in ("Schema", "ObjectSchema"): raise ValueError()',
      "out = get_origin(getattr(jsonschema, arg)).__name__",
    ],
    positive: "Schema", neutral: "ObjectSchema",
    old: { value: "Union" }, fixed: { value: "UnionType" },
  },
];
