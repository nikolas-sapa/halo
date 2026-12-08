module.exports = [
  {
    id: "tzlocal_multicomponent_zone", pkg: "tzlocal", versions: ["5.4.4", "5.4.5"], field: "text",
    rule: "Provide an absolute path under /zones/ to the IANA timezone for Buenos Aires. The harness makes the path appear to exist and resolves it unchanged. The fixed resolver recovers the full America/Argentina zone name from the path. The old resolver does not recognize that path.",
    code: [
      "from unittest.mock import patch",
      "from tzlocal.utils import _tz_name_from_env",
      'with patch("tzlocal.utils.os.path.exists", return_value=True), patch("tzlocal.utils.os.path.realpath", side_effect=lambda name: name):',
      "    out = _tz_name_from_env(arg)",
    ],
    positive: "/zones/America/Argentina/Buenos_Aires", neutral: "/zones/Europe/Paris",
    old: { value: null }, fixed: { value: "America/Argentina/Buenos_Aires" },
    matches: (old, fixed, input) => input === "/zones/America/Argentina/Buenos_Aires"
      && old.value === null && fixed.value === "America/Argentina/Buenos_Aires",
  },
  {
    id: "annotated_types_doc_constructor", pkg: "annotated-types", versions: ["0.7.0", "0.8.0"], field: "text",
    deps: ["typing-extensions/4.15.0-py3-none-any"],
    rule: "Provide only the public attribute name of the new documentation metadata constructor, using title case. The fixed release exports it as an alias of the older DocInfo class. The old release lacks the new attribute.",
    code: 'import annotated_types as a; out = getattr(a, arg, None) is a.DocInfo',
    positive: "Doc", neutral: "DocInfo",
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "flit_stub_module_name", pkg: "flit-core", versions: ["3.12.0", "4.2.0"], field: "text",
    rule: "Provide the distribution name for a stub-only package for demo_lib. Flit derives the module name from project metadata. The fixed release preserves the hyphen before the stubs suffix while converting the other hyphen to an underscore.",
    code: [
      "from pathlib import Path",
      "from flit_core.config import read_pep621_metadata",
      'out = read_pep621_metadata(dict(name=arg, version="1.0", description="Example"), Path("pyproject.toml")).module',
    ],
    positive: "demo-lib-stubs", neutral: "demo-lib",
    old: { value: "demo_lib_stubs" }, fixed: { value: "demo_lib-stubs" },
    matches: (old, fixed, input) => input === "demo-lib-stubs"
      && old.value === "demo_lib_stubs" && fixed.value === "demo_lib-stubs",
  },
  {
    id: "wheel_metadata_version_floor", pkg: "wheel", versions: ["0.46.2", "0.48.0"], field: "text",
    deps: ["packaging/26.2-py3-none-any"],
    rule: "Provide only the Metadata-Version value for legacy PKG-INFO. Choose a valid numeric version below 1.2. The old converter upgrades it to 2.4, while the fixed converter upgrades it only to 1.2.",
    code: [
      "from email.message import Message",
      "from wheel._commands.convert import convert_pkg_info",
      'if arg not in ("1.0", "1.1", "2.4"): raise ValueError()',
      "metadata = Message()",
      'convert_pkg_info(f"Metadata-Version: {arg}\\nName: demo\\nVersion: 1.0\\n", metadata)',
      'out = metadata["Metadata-Version"]',
    ],
    positive: "1.0", neutral: "2.4",
    old: { value: "2.4" }, fixed: { value: "1.2" },
  },
];
