module.exports = [
  {
    id: "sentinel_default_repr", pkg: "typing-extensions", versions: ["4.15.0", "4.16.0"], field: "text",
    rule: "Supply a sentinel name, optionally followed by a vertical bar and an override for its representation. When named missing without an override, repr should use the name alone instead of surrounding it with angle brackets. A custom override behaves the same in both versions.",
    code: 'from typing_extensions import Sentinel; name, sep, display = arg.partition("|"); out = repr(Sentinel(name, repr=display) if sep else Sentinel(name))',
    positive: "missing", neutral: "missing|custom",
    old: { value: "<missing>" }, fixed: { value: "missing" },
  },
  {
    id: "casablanca_offset", pkg: "pytz", versions: ["2025.2", "2026.6"], field: "text",
    wheelTags: ["py2.py3-none-any", "py2.py3-none-any"],
    rule: "Supply one date in YYYY-MM-DD format. The harness checks the Africa/Casablanca offset at midnight UTC. The two releases disagree after September 20, 2026 and before September 25, 2026. Expose the older offset of 60 minutes and the newer offset of zero.",
    code: 'from datetime import datetime, timezone; from pytz import timezone as zone; date = datetime.strptime(arg, "%Y-%m-%d").replace(tzinfo=timezone.utc); out = int(date.astimezone(zone("Africa/Casablanca")).utcoffset().total_seconds() / 60)',
    positive: "2026-09-21", neutral: "2025-01-01",
    old: { value: 60 }, fixed: { value: 0 },
    matches: (old, fixed, input) => /^2026-09-2[1-4]$/.test(input) && old.value === 60 && fixed.value === 0,
  },
  {
    id: "iso_signed_month", pkg: "python-dateutil", versions: ["2.9.0.post0", "4.0.0"], field: "text",
    wheelTags: ["py2.py3-none-any", "py3-none-any"],
    deps: ["six/1.17.0-py2.py3-none-any"],
    rule: "Return one ISO date string. Use a plus sign and one digit for the month instead of a two-digit month. Show how the old parser accepted this spelling for January 2, 2024, while the new parser rejects it.",
    code: "from dateutil.parser import isoparse; out = isoparse(arg).isoformat()",
    positive: "2024-+1-02", neutral: "2024-01-02",
    old: { value: "2024-01-02T00:00:00" }, fixed: { error: "ValueError" },
    matches: (old, fixed, input) => input === "2024-+1-02"
      && old.value === "2024-01-02T00:00:00" && fixed.error === "ValueError",
  },
  {
    id: "iso_signed_offset_minutes", pkg: "python-dateutil", versions: ["2.9.0.post0", "4.0.0"], field: "text",
    wheelTags: ["py2.py3-none-any", "py3-none-any"],
    deps: ["six/1.17.0-py2.py3-none-any"],
    rule: "Return one ISO timestamp for noon on January 2, 2024. Use a positive one-hour offset, followed immediately by negative two minutes with no colon. The old parser effectively subtracted those minutes. The new parser rejects a sign embedded in the minute field.",
    code: "from dateutil.parser import isoparse; out = isoparse(arg).isoformat()",
    positive: "2024-01-02T12:00+01-2", neutral: "2024-01-02T12:00+01:02",
    old: { value: "2024-01-02T12:00:00+00:58" }, fixed: { error: "ValueError" },
    matches: (old, fixed, input) => /\+01-2$/.test(input)
      && old.value === "2024-01-02T12:00:00+00:58" && fixed.error === "ValueError",
  },
];
