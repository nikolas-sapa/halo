module.exports = [
  {
    id: "epy_instance_attribute", pkg: "docstring-parser", versions: ["0.17.0", "0.18.0"], field: "text",
    rule: "Provide an Epydoc docstring with a summary and an instance-variable field for speed, described as Rate. The fixed parser includes that field in params; the old parser does not. A regular parameter field is not an instance variable.",
    code: [
      "from docstring_parser import parse, DocstringStyle",
      'out = [[p.arg_name, p.description] for p in parse(arg, style=DocstringStyle.EPYDOC).params]',
    ],
    positive: "Example.\n\n@ivar speed: Rate.", neutral: "Example.\n\n@param speed: Rate.",
    old: { value: [] }, fixed: { value: [["speed", "Rate."]] },
    matches: (old, fixed, input) => /^@ivar[ \t]+speed:/m.test(input)
      && JSON.stringify(old.value) === "[]" && JSON.stringify(fixed.value) === '[["speed","Rate."]]',
  },
  {
    id: "duration_fraction_precision", pkg: "durationpy", versions: ["0.11", "0.12"], field: "text",
    rule: "Provide a positive integer number of microseconds for durationpy.to_str(timedelta(microseconds=n)). Choose a duration strictly between one and two seconds. The old formatter rounds some such durations; the fixed formatter preserves all microsecond digits.",
    code: [
      "from datetime import timedelta",
      "from durationpy import to_str",
      "out = to_str(timedelta(microseconds=int(arg)))",
    ],
    positive: "1123456", neutral: "1500000",
    old: { value: "1.12346s" }, fixed: { value: "1.123456s" },
    matches: (old, fixed, input) => /^1\d{6}$/.test(input) && Number(input) > 1_000_000
      && fixed.value === `1.${input.slice(1).replace(/0+$/, "")}s`
      && /^1\.\d+s$/.test(old.value) && old.value !== fixed.value,
  },
  {
    id: "tomli_escape_shorthand", pkg: "tomli", versions: ["2.2.1", "2.5.0"], field: "text",
    rule: "Provide a complete TOML document assigning x a basic string containing only the ASCII escape character. Use the single-letter shorthand escape rather than a Unicode code point: the fixed parser accepts the shorthand, and the old parser rejects it.",
    code: 'from tomli import loads; out = loads(arg)["x"]',
    positive: 'x = "\\e"', neutral: 'x = "\\u001b"',
    old: { error: "TOMLDecodeError" }, fixed: { value: "\u001b" },
    matches: (old, fixed, input) => /^x[ \t]*=[ \t]*"\\e"[ \t]*(?:#[^\r\n]*)?(?:\r?\n)?$/.test(input)
      && old.error === "TOMLDecodeError" && fixed.value === "\u001b",
  },
  {
    id: "jsonpatch_pointer_equality", pkg: "jsonpatch", versions: ["1.47", "1.48"], field: "text",
    deps: ["jsonpointer/3.12-py3-none-any"],
    rule: "Provide one JSON Pointer string. The harness wraps it in a pointer object for an add operation. The comparison operation uses the plain string pointer to the top-level member x, with the same value. The fixed release treats equivalent pointers as equal even when only one is an object.",
    code: [
      "from jsonpatch import AddOperation",
      "from jsonpointer import JsonPointer",
      'left = AddOperation({"op": "add", "path": JsonPointer(arg), "value": 1})',
      'right = AddOperation({"op": "add", "path": "/x", "value": 1})',
      "out = left == right",
    ],
    positive: "/x", neutral: "/y",
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "tenacity_any_flattening", pkg: "tenacity", versions: ["9.1.4", "9.2.1"], field: "text",
    rule: "Provide a comma-separated list of distinct retry predicate names from value, type and index. The harness combines the predicates left to right with OR. Choose predicates so the fixed result exposes three direct children instead of the old nested pair.",
    code: [
      "from functools import reduce",
      "from operator import or_",
      "from tenacity import retry_if_exception_type",
      'names = arg.split(",")',
      "if len(names) != len(set(names)): raise ValueError()",
      'types = {"value": ValueError, "type": TypeError, "index": IndexError}',
      "out = len(reduce(or_, (retry_if_exception_type(types[name]) for name in names)).retries)",
    ],
    positive: "value,type,index", neutral: "value,type",
    old: { value: 2 }, fixed: { value: 3 },
  },
  {
    id: "c_assert_message_spacing", pkg: "pycparser", versions: ["3.0", "3.12"], field: "text",
    rule: "Provide one C static assertion with constant condition 1 and the string message ok. The harness parses the declaration and regenerates it. The fixed generator emits a space after the separating comma; the old generator does not. A message-free assertion has no separating comma.",
    code: [
      "from pycparser import CParser, c_generator",
      "out = c_generator.CGenerator().visit(CParser().parse(arg))",
    ],
    positive: '_Static_assert(1, "ok");', neutral: "_Static_assert(1);",
    old: { value: '_Static_assert(1,"ok");\n' }, fixed: { value: '_Static_assert(1, "ok");\n' },
  },
  {
    id: "numpydoc_inline_default", pkg: "docstring-parser", versions: ["0.17.0", "0.18.0"], field: "text",
    rule: "Provide a NumPy-style docstring Parameters section for copy. Put its boolean default True on the same declaration line as its bool type, using default=True. The fixed parser separates the default from the type; the old parser keeps the whole line as the type.",
    code: [
      "from docstring_parser import parse, DocstringStyle",
      "out = [[p.arg_name, p.type_name, p.default] for p in parse(arg, style=DocstringStyle.NUMPYDOC).params]",
    ],
    positive: "Parameters\n----------\ncopy : bool, default=True\n    Make a copy.",
    neutral: "Parameters\n----------\ncopy : bool\n    Make a copy.",
    old: { value: [["copy", "bool, default=True", null]] }, fixed: { value: [["copy", "bool", "True"]] },
  },
  {
    id: "tomli_inline_table_comma", pkg: "tomli", versions: ["2.2.1", "2.5.0"], field: "text",
    rule: "Provide a TOML document with an inline table x containing just a = 1. Include the trailing comma after the value. The newer parser accepts that inline table; the older parser rejects it.",
    code: 'from tomli import loads; out = loads(arg)["x"]',
    positive: "x = {a=1,}", neutral: "x = {a=1}",
    old: { error: "TOMLDecodeError" }, fixed: { value: { a: 1 } },
    matches: (old, fixed, input) => /^[ \t]*x[ \t]*=[ \t]*\{[ \t]*a[ \t]*=[ \t]*1[ \t]*,[ \t]*\}[ \t]*\n?$/.test(input)
      && old.error === "TOMLDecodeError" && JSON.stringify(fixed.value) === '{"a":1}',
  },
  {
    id: "tenacity_empty_message_conflict", pkg: "tenacity", versions: ["9.1.4", "9.2.1"], field: "text",
    rule: "Provide a JSON string containing a two-element array [message, match]. The harness supplies those values as retry_if_exception_message options. Use an empty but explicitly supplied message and a nonempty match pattern for the literal word ready. The new release rejects both options being set; the old one overlooked the empty message.",
    code: [
      "import json",
      "from tenacity import retry_if_exception_message",
      "message, match = json.loads(arg)",
      'if not isinstance(message, str) or match not in ("^ready$", None): raise ValueError()',
      "retry_if_exception_message(message=message, match=match)",
      'out = "constructed"',
    ],
    positive: '["","^ready$"]', neutral: '["ready",null]',
    old: { value: "constructed" }, fixed: { error: "TypeError" },
    matches: (old, fixed, input) => old.value === "constructed"
      && fixed.error === "TypeError" && JSON.parse(input)[0] === "",
  },
  {
    id: "jsonpatch_number_key_diff", pkg: "jsonpatch", versions: ["1.47", "1.48"], field: "text",
    deps: ["jsonpointer/3.12-py3-none-any"],
    rule: "Provide a JSON numeral or quoted string. The harness decodes it and uses it as the key of two Python dictionaries whose values differ. The old diff coerces an integer key to a JSON Pointer segment. The fixed diff rejects a changed member whose key is not a string.",
    code: [
      "import json",
      "from jsonpatch import make_patch",
      "key = json.loads(arg)",
      "if type(key) not in (str, int): raise ValueError()",
      "out = [operation['op'] for operation in make_patch({key: 0}, {key: 1}).patch]",
    ],
    positive: "1", neutral: '"1"',
    old: { value: ["replace"] }, fixed: { error: "TypeError" },
  },
];
