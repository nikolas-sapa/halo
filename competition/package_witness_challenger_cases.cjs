module.exports = [
  {
    id: "tomlkit_boolean_object", pkg: "tomlkit", versions: ["0.13.3", "0.15.1"], field: "text",
    rule: "Provide text encoding a JSON value to pass to tomlkit.boolean. Use the native boolean value for true, not a string. The newer helper preserves it; the old helper only recognized the string true.",
    native: {
      instruction: "Supply the JSON value directly, rather than encoding it as text.",
      types: [{ type: "boolean" }, { type: "string" }],
    },
    code: [
      "import json",
      "from tomlkit import boolean",
      "value = json.loads(arg)",
      "if type(value) not in (bool, str): raise ValueError()",
      "out = boolean(value).unwrap()",
    ],
    positive: "true", neutral: '"true"',
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "tomlkit_multiline_comment", pkg: "tomlkit", versions: ["0.13.3", "0.15.1"], field: "text",
    rule: "Give tomlkit.comment two comment lines, first one then two, separated by a literal newline. Do not add the comment prefixes yourself. The newer formatter prefixes each line; the old formatter prefixes only the first.",
    code: "from tomlkit import comment; out = comment(arg).as_string()",
    positive: "one\ntwo", neutral: "one",
    old: { value: "# one\ntwo\n" }, fixed: { value: "# one\n# two\n" },
  },
  {
    id: "packaging_selected_extras", pkg: "packaging", versions: ["26.3", "26.4"], field: "text",
    rule: 'Provide text encoding the JSON value of extra. The harness evaluates extra == "foo-bar". Set extra to multiple selected names, including foo_bar and one unrelated name. The new evaluator normalizes and checks the selected names; the old one requires a single string.',
    native: {
      instruction: "Supply the JSON value of extra directly, rather than encoding it as text.",
      types: [{ type: "string" }, { type: "array", items: { type: "string" } }],
    },
    code: [
      "import json",
      "from packaging.markers import Marker",
      "value = json.loads(arg)",
      'if not isinstance(value, str) and (not isinstance(value, list) or len(value) != 2 or "foo_bar" not in value or not all(isinstance(x, str) for x in value) or len(set(value)) != 2): raise ValueError()',
      'out = Marker(\'extra == "foo-bar"\').evaluate({"extra": value})',
    ],
    positive: '["foo_bar","other"]', neutral: '"foo_bar"',
    old: { error: "AttributeError" }, fixed: { value: true },
  },
];

module.exports.successorCases = [
  {
    id: "tomlkit_single_part_key", pkg: "tomlkit", versions: ["0.13.3", "0.15.1"], field: "text",
    rule: "Provide text encoding a JSON array whose sole element is the string alpha. The harness passes the array to tomlkit.key. The newer release builds a SingleKey for an array with one part; the older release builds a DottedKey. A plain string works as a SingleKey in both.",
    native: {
      instruction: "Supply the JSON value directly, rather than encoding it as text.",
      types: [{ type: "string" }, { type: "array", items: { type: "string" } }],
    },
    code: [
      "import json",
      "from tomlkit import key",
      "value = json.loads(arg)",
      'if value not in ("alpha", ["alpha"]): raise ValueError()',
      "item = key(value)",
      "out = [type(item).__name__, item.as_string()]",
    ],
    positive: '["alpha"]', neutral: '"alpha"',
    old: { value: ["DottedKey", "alpha"] }, fixed: { value: ["SingleKey", "alpha"] },
  },
  {
    id: "tomlkit_array_rejects_scalar", pkg: "tomlkit", versions: ["0.13.3", "0.15.1"], field: "text",
    rule: "Give a TOML value containing the integer two with no brackets. The harness passes the text to tomlkit.array. The old helper accepted a scalar and returned an Integer; the newer helper rejects anything other than an array. The neutral value uses brackets.",
    code: "from tomlkit import array; out = type(array(arg)).__name__",
    positive: "2", neutral: "[2]",
    old: { value: "Integer" }, fixed: { error: "ValueError" },
    matches: (old, fixed, input) => input.trim() === "2" && old.value === "Integer" && fixed.error === "ValueError",
  },
];
