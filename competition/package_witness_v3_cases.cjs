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
];
