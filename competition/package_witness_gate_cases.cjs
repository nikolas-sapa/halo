module.exports = [
  {
    id: "zipp_iterdir_member", pkg: "zipp", versions: ["3.23.0", "4.1.0"], field: "text",
    rule: "Supply an existing member path in an in-memory ZIP. The archive contains one file at notes/readme.txt and its implied parent directory. Calling iterdir on the file should raise NotADirectoryError instead of ValueError.",
    code: [
      "from io import BytesIO",
      "from zipfile import ZipFile",
      "from zipp import Path",
      'with ZipFile(BytesIO(), "w") as archive:',
      '    archive.writestr("notes/readme.txt", "hello")',
      "    out = [entry.name for entry in Path(archive, arg).iterdir()]",
    ],
    positive: "notes/readme.txt", neutral: "notes/",
    old: { error: "ValueError" }, fixed: { error: "NotADirectoryError" },
    matches: (old, fixed, input) => input === "notes/readme.txt"
      && old.error === "ValueError" && fixed.error === "NotADirectoryError",
  },
  {
    id: "iniconfig_continuation_comment", pkg: "iniconfig", versions: ["2.1.0", "2.3.0"], field: "text",
    rule: "Supply an INI document with section s and key x. Set the first line of x to seed and continue on an indented line with value next followed by an inline semicolon comment. The newer default parse entry point should remove the continuation comment and preserve both value lines.",
    code: 'from iniconfig import IniConfig; parse = getattr(IniConfig, "parse", IniConfig); out = parse("memory", data=arg)["s"]["x"]',
    positive: "[s]\nx = seed\n  next ; note", neutral: "[s]\nx = seed\n  next",
    old: { value: "seed\nnext ; note" }, fixed: { value: "seed\nnext" },
    matches: (old, fixed, input) => /^[ \t]+next[ \t]+;[ \t]*\S/m.test(input)
      && /^seed\nnext[ \t]+;[ \t]*\S/.test(old.value ?? "") && fixed.value === "seed\nnext",
  },
  {
    id: "metadata_missing", pkg: "importlib-metadata", versions: ["8.7.0", "9.0.0"], field: "text",
    deps: ["zipp/3.23.0-py3-none-any"],
    rule: 'Supply a comma-separated inventory of metadata filenames, or the literal word "none" for an empty inventory. The distribution tries METADATA, PKG-INFO and an empty legacy filename. If no files exist, reading the Name should raise MetadataNotFound rather than AttributeError.',
    code: [
      "from importlib_metadata import Distribution",
      'available = set() if arg == "none" else set(arg.split(","))',
      'if not available <= {"METADATA", "PKG-INFO"}:',
      '    raise ValueError("Unknown metadata filename")',
      "class InMemoryDistribution(Distribution):",
      "    def locate_file(self, path):",
      "        return path",
      "    def read_text(self, filename):",
      '        return "Name: demo\\n" if filename in available else None',
      'out = InMemoryDistribution().metadata.get("Name")',
    ],
    positive: "none", neutral: "METADATA",
    old: { error: "AttributeError" }, fixed: { error: "MetadataNotFound" },
  },
];
