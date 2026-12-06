const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const { propose, valid } = require("./release_witness.cjs");

const cases = [
  {
    id: "marker_group", pkg: "packaging", versions: ["26.2", "26.3"], field: "text",
    rule: 'Provide the packaging.markers.Marker expression. The environment extra is "foo-bar". A nested group combining an extra comparison with a Python-version condition should normalize underscores to hyphens in the extra value. A flat expression is not sufficient. The environment python_version is 3.12.',
    code: 'from packaging.markers import Marker; out = Marker(arg).evaluate({"extra": "foo-bar", "python_version": "3.12"})',
    positive: '(extra == "foo_bar" and python_version >= "3") or extra == "other"',
    neutral: 'extra == "foo_bar"', baseline: 'extra == "foo_bar" and python_version >= "3"',
    old: { value: false }, fixed: { value: true },
  },
  {
    id: "prerelease_fallback", pkg: "packaging", versions: ["25.0", "26.2"], field: "text",
    rule: 'Provide comma-separated version strings. SpecifierSet(">=1").filter should accept a matching prerelease when no matching stable release is available. Older releases discarded it.',
    code: 'from packaging.specifiers import SpecifierSet; out = list(SpecifierSet(">=1").filter(arg.split(",")))',
    positive: "2.0a1", neutral: "2.0a1,1.1", baseline: "0.9,1.0,2.0a1",
    old: { value: [] }, fixed: { value: ["2.0a1"] },
    matches: (old, fixed) => Array.isArray(old.value) && old.value.length === 0
      && Array.isArray(fixed.value) && fixed.value.length > 0,
  },
  {
    id: "enum_choice", pkg: "click", versions: ["8.1.8", "8.2.1"], field: "text",
    rule: "Provide a token to Click Choice with enum members BLUE and RED and case_sensitive=False. It should accept a differently cased member name and return that member, instead of failing on non-string choices.",
    code: 'from enum import Enum; from click import Choice; out = Choice(list(Enum("Color", "BLUE RED")), case_sensitive=False).convert(arg, None, None).name',
    positive: "bLuE", neutral: "BLUE", baseline: "blue",
    old: { error: "AttributeError" }, fixed: { value: "BLUE" },
    matches: (old, fixed, input) => old.error === "AttributeError" && ["BLUE", "RED"].includes(fixed.value)
      && input === input.trim() && input !== fixed.value,
  },
];

function evaluate(python, cache, job, version, input) {
  const wheel = path.join(cache, job.pkg, `${version}-py3-none-any`);
  const code = [
    "import importlib.metadata, json, sys",
    "wheel, package, version = sys.argv[1:]",
    "sys.path.insert(0, wheel)",
    "assert importlib.metadata.version(package) == version",
    "arg = json.loads(sys.stdin.read())",
    "try:",
    `    ${job.code}`,
    "    result = {'value': out}",
    "except Exception as error:",
    "    result = {'error': type(error).__name__}",
    "print(json.dumps(result, sort_keys=True))",
  ].join("\n");
  return JSON.parse(execFileSync(python, ["-ISB", "-c", code, wheel, job.pkg, version], {
    input: JSON.stringify(input), encoding: "utf8", timeout: 5000,
  }));
}

async function main() {
  const [, , python, cache] = process.argv;
  const checkTrigger = process.argv.includes("--check-trigger");
  const model = process.env.MINISTRAL_LOOPBACK_URL;
  if (!python || !cache || !path.isAbsolute(cache)) throw new Error("Supply a Python executable and absolute uv PyPI wheel cache");
  if (model && !/^http:\/\/127\.0\.0\.1:\d+$/.test(model)) throw new Error("Use a loopback model origin");
  for (const job of cases) {
    const score = (input) => {
      if (!valid(job, input)) return { detects: false, valid: false };
      const [old, fixed] = job.versions.map((version) => evaluate(python, cache, job, version, input));
      const detects = job.matches ? job.matches(old, fixed, input)
        : JSON.stringify(old) === JSON.stringify(job.old) && JSON.stringify(fixed) === JSON.stringify(job.fixed);
      return { detects, valid: true, old, fixed };
    };
    const positive = score(job.positive);
    assert.deepEqual([positive.old, positive.fixed], [job.old, job.fixed]);
    assert.equal(positive.detects, true);
    const neutral = score(job.neutral);
    assert.equal(neutral.valid, true);
    assert.equal(neutral.detects, false);
    const input = model ? await propose(model, job, { checkTrigger }) : null;
    process.stdout.write(`${JSON.stringify({ id: job.id, positive, neutral, baseline: score(job.baseline),
      input, model: model ? score(input) : null })}\n`);
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
