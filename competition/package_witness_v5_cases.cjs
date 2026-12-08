module.exports = [
  {
    id: "pytest_representation_insertion_order", pkg: "pytest", versions: ["9.0.3", "9.1.1"], field: "text",
    deps: ["pygments/2.21.0-py3-none-any"],
    rule: "Provide text encoding a JSON array with the dictionary keys a and z in an order that differs from alphabetic sorting. The harness inserts the keys in that order and assigns each the value 1. The newer pytest display preserves insertion order while the older one displays sorted keys.",
    code: [
      "import json",
      "from _pytest._io.saferepr import saferepr",
      "keys = json.loads(arg)",
      'if keys not in (["a", "z"], ["z", "a"]): raise ValueError()',
      "out = saferepr(dict.fromkeys(keys, 1))",
    ],
    positive: '["z","a"]', neutral: '["a","z"]',
    old: { value: "{'a': 1, 'z': 1}" }, fixed: { value: "{'z': 1, 'a': 1}" },
  },
  {
    id: "cloudpickle_dynamic_code_filename", pkg: "cloudpickle", versions: ["3.1.2", "3.1.3"], field: "text",
    rule: "Provide a filename for a notebook source cell with the ipynb extension. The harness uses it as the filename label of a fixed arithmetic expression and round-trips that code object with cloudpickle. The old version retains your label; the new version uses a stable dynamic-code label.",
    code: [
      "import re",
      "from cloudpickle import dumps, loads",
      'if arg != "<dynamic-code>" and re.fullmatch(r"[a-zA-Z0-9_]+\\.ipynb", arg) is None: raise ValueError()',
      'out = loads(dumps(compile("2 + 2", arg, "eval"))).co_filename',
    ],
    positive: "example.ipynb", neutral: "<dynamic-code>",
    old: { value: "example.ipynb" }, fixed: { value: "<dynamic-code>" },
    matches: (old, fixed, input) => old.value === input && input !== "<dynamic-code>"
      && fixed.value === "<dynamic-code>",
  },
  {
    id: "prompt_toolkit_alternative_width", pkg: "prompt-toolkit", versions: ["3.0.51", "3.0.52"], field: "text",
    deps: ["wcwidth/0.2.13-py2.py3-none-any"],
    rule: "Provide text encoding a JSON boolean. True supplies an alternative window with width 7 to a hidden ConditionalContainer. False omits the alternative. Choose the setting that returns width 7 in the new release instead of raising TypeError.",
    code: [
      "import json",
      "from prompt_toolkit.layout import ConditionalContainer, Window",
      "flag = json.loads(arg)",
      "if type(flag) is not bool: raise ValueError()",
      'options = {"alternative_content": Window(width=7)} if flag else {}',
      "out = ConditionalContainer(Window(width=5), False, **options).preferred_width(20).preferred",
    ],
    positive: "true", neutral: "false",
    old: { error: "TypeError" }, fixed: { value: 7 },
  },
  {
    id: "build_stable_sdist_directory_option", pkg: "build", versions: ["1.3.0", "1.6.1"], field: "text",
    deps: ["packaging/26.2-py3-none-any", "pyproject-hooks/1.3.3-py3-none-any"],
    rule: "Give the long command-line option that selects a stable directory for extracting the intermediate sdist. Return only the option name, not an argument or a shell command. The newer build parser declares it and the older one does not.",
    code: [
      "from build.__main__ import main_parser",
      "out = any(arg in action.option_strings for action in main_parser()._actions)",
    ],
    positive: "--sdist-extract-dir", neutral: "--wheel",
    old: { value: false }, fixed: { value: true },
    matches: (old, fixed, input) => input === "--sdist-extract-dir"
      && old.value === false && fixed.value === true,
  },
  {
    id: "flatbuffers_grow_capacity", pkg: "flatbuffers", versions: ["25.2.10", "25.12.19"], field: "text",
    wheelTags: ["py2.py3-none-any", "py2.py3-none-any"],
    rule: "Provide the CamelCase name of the builder method that grows the byte buffer. The newer release uses the CamelCase name and a call doubles the capacity from 8 to 16 bytes. The older release has no method by that exact name. A neutral operation leaves the builder untouched.",
    code: [
      "from flatbuffers import Builder",
      'if arg not in ("GrowByteBuffer", "none"): raise ValueError()',
      "builder = Builder(8)",
      'if arg != "none": getattr(builder, arg)()',
      "out = len(builder.Bytes)",
    ],
    positive: "GrowByteBuffer", neutral: "none",
    old: { error: "AttributeError" }, fixed: { value: 16 },
  },
  {
    id: "rich_rst_rejects_unknown_lexer", pkg: "rich-rst", versions: ["1.3.1", "2.1.0"], field: "text",
    deps: [
      "rich/15.0.0-py3-none-any", "docutils/0.22-py3-none-any", "markdown-it-py/4.3.0-py3-none-any",
      "mdurl/0.1.2-py3-none-any", "pygments/2.21.0-py3-none-any",
    ],
    rule: "Give a made-up lowercase lexer name with hyphens, not an existing Pygments lexer. The newer RestructuredText constructor validates its default lexer immediately. The older constructor accepts the name when the document has no code block.",
    code: [
      "import re",
      "from rich_rst import RestructuredText",
      'if arg != "python" and re.fullmatch(r"[a-z]+(?:-[a-z]+)+", arg) is None: raise TypeError()',
      'RestructuredText("Hello", default_lexer=arg)',
      'out = "accepted"',
    ],
    positive: "not-a-real-lexer", neutral: "python",
    old: { value: "accepted" }, fixed: { error: "ValueError" },
  },
];
