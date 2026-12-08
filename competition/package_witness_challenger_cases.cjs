module.exports = [
  {
    id: "tomlkit_boolean_object", pkg: "tomlkit", versions: ["0.13.3", "0.15.1"], field: "text",
    rule: "Provide text encoding a JSON value to pass to tomlkit.boolean. Use the native boolean value for true, not a string. The newer helper preserves it; the old helper only recognized the string true.",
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
