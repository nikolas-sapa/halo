module.exports = [
  {
    id: "attrs_fields_accepts_instance", pkg: "attrs", versions: ["25.3.0", "26.1.0"], field: "text",
    rule: "Give the word selecting which object to pass to attrs.fields: the attrs class itself or one constructed instance. Both releases list the class fields, but only the newer release accepts an instance.",
    code: [
      "from attrs import fields, make_class",
      'Item = make_class("Item", ["size"])',
      'if arg not in ("class", "instance"): raise ValueError()',
      'out = [field.name for field in fields(Item if arg == "class" else Item(3))]',
    ],
    positive: "instance", neutral: "class",
    old: { error: "TypeError" }, fixed: { value: ["size"] },
  },
  {
    id: "dotenv_strips_leading_bom", pkg: "python-dotenv", versions: ["1.2.2", "1.2.4"], field: "text",
    rule: "Give the complete dotenv text assigning blue to COLOR, with a literal Unicode byte-order mark before the first key. The old parser includes the mark in the key, while the newer parser strips it. The plain assignment works in both.",
    code: [
      "from io import StringIO",
      "from dotenv import dotenv_values",
      "out = dict(dotenv_values(stream=StringIO(arg), interpolate=False))",
    ],
    positive: "\uFEFFCOLOR=blue", neutral: "COLOR=blue",
    old: { value: { "\uFEFFCOLOR": "blue" } }, fixed: { value: { COLOR: "blue" } },
  },
  {
    id: "dotenv_blank_assignment_comment", pkg: "python-dotenv", versions: ["1.2.2", "1.2.4"], field: "text",
    rule: "Give one dotenv assignment to COLOR with no value and an inline comment whose text is note. Include ordinary whitespace between the equals sign and the hash; with no whitespace the hash belongs to the value. The new parser discards the inline comment and retains an empty value.",
    code: [
      "from io import StringIO",
      "from dotenv import dotenv_values",
      'out = dotenv_values(stream=StringIO(arg), interpolate=False).get("COLOR")',
    ],
    positive: "COLOR= # note", neutral: "COLOR=#note",
    old: { value: "# note" }, fixed: { value: "" },
  },
  {
    id: "platformdirs_macos_fonts_property", pkg: "platformdirs", versions: ["4.4.0", "4.10.0"], field: "text",
    rule: "Give the name of the MacOS platformdirs property for fonts installed by the current user. The newer release returns the Library/Fonts path under the user's home; the old release lacks that property. Both releases have a user data directory property.",
    code: [
      "import os",
      "from platformdirs.macos import MacOS",
      'os.environ["HOME"] = "/home/witness"',
      'os.environ.pop("XDG_DATA_HOME", None)',
      'out = getattr(MacOS("demo"), arg)',
    ],
    positive: "user_fonts_dir", neutral: "user_data_dir",
    old: { error: "AttributeError" }, fixed: { value: "/home/witness/Library/Fonts" },
  },
];
