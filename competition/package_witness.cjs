const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { readFileSync } = require("node:fs");
const { isDeepStrictEqual } = require("node:util");
const gateCases = require("./package_witness_gate_cases.cjs");
const finalCases = require("./package_witness_final_cases.cjs");
const v2Cases = require("./package_witness_v2_cases.cjs");
const v3Cases = require("./package_witness_v3_cases.cjs");
const challengerCases = require("./package_witness_challenger_cases.cjs");
const { successorCases } = challengerCases;
const v4Cases = require("./package_witness_v4_cases.cjs");
const v5Cases = require("./package_witness_v5_cases.cjs");
const v6Cases = require("./package_witness_v6_cases.cjs");
const v7Cases = require("./package_witness_v7_cases.cjs");
const v8Cases = require("./package_witness_v8_cases.cjs");
const v9Cases = require("./witness_v9_cases.cjs");
const v10Cases = require("./witness_v10_cases.cjs");
const validationCases = require("./witness_validation_cases.cjs");
const diverseCases = require("./package_witness_diverse_cases.cjs");
const expandedCases = require("./witness_expanded_cases.cjs");
const { encodingRows } = require("./witness_encoding_cases.cjs");
const path = require("node:path");
const { propose, proposeCandidates, triggerPrompt, valid } = require("./release_witness.cjs");
const { boundaryProbe, compositionProbe } = require("./witness_baseline.cjs");
const { apiContext } = require("./witness_api_context.cjs");
const neutralExplanations = require("./witness_neutral_explanations.cjs");

const hardNegatives = {
  attrs_nested_disable: "enter enter check exit exit check",
  markdown_code_tab: "` a b`",
  packaging_selected_extras: '"[\\"foo_bar\\",\\"other\\"]"',
  prerelease_fallback: "2.0a1,1.0.0",
  tomlkit_multiline_comment: "one two",
  toml_zero_exponent: "x=1.23E4",
};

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

const transferCases = [
  {
    id: "toml_zero_exponent", pkg: "tomlkit", versions: ["0.15.1", "0.15.2"], field: "text",
    rule: "Supply a complete TOML document with the top-level key x. The harness reads parse(text)[\"x\"]. Zero in scientific notation should parse with an uppercase exponent marker, just as it does with a lowercase marker.",
    code: 'from tomlkit import parse; out = parse(arg)["x"].unwrap()',
    positive: "x = 0E1", neutral: "x = 0e1",
    old: { error: "InvalidNumberError" }, fixed: { value: 0 },
  },
  {
    id: "attrs_nested_disable", pkg: "attrs", versions: ["25.3.0", "26.1.0"], field: "text",
    rule: "Return a space-separated sequence of enter, exit, and check actions. Enter opens a validators.disabled() scope; exit closes the most recent scope, and check records whether validators are disabled. Start with validators enabled. The number of enters and exits must match; no exit may close a nonexistent scope. The fix keeps validators disabled after leaving an inner scope while an outer scope remains active.",
    code: [
      "from attrs import validators",
      "stack = []",
      "out = []",
      "for cmd in arg.split():",
      "    if cmd == 'enter':",
      "        stack.append(validators.disabled())",
      "        stack[-1].__enter__()",
      "    elif cmd == 'exit' and stack:",
      "        stack.pop().__exit__(None, None, None)",
      "    elif cmd == 'check':",
      "        out.append(validators.get_disabled())",
      "    else:",
      "        raise ValueError(cmd)",
      "if stack:",
      "    raise ValueError('unclosed scope')",
    ],
    positive: "enter enter exit check exit", neutral: "enter check exit",
    old: { value: [false] }, fixed: { value: [true] },
    matches: (old, fixed) => Array.isArray(old.value) && Array.isArray(fixed.value)
      && old.value.length === fixed.value.length
      && old.value.some((value, i) => value === false && fixed.value[i] === true),
  },
];

const widthCases = [
  {
    id: "rich_joined_emoji", pkg: "rich", versions: ["14.1.0", "15.0.0"], field: "text",
    rule: "Return one literal emoji grapheme, not its name or Unicode escape notation. Rich used to count the two pictographs of a profession emoji joined by a zero-width joiner as four cells. It now counts the whole grapheme as two cells.",
    code: 'from rich.cells import cell_len; out = cell_len(arg)',
    positive: "\u{1f469}\u200d\u{1f4bb}", neutral: "\u{1f469}",
    old: { value: 4 }, fixed: { value: 2 },
    matches: (old, fixed, input) => /^\p{Extended_Pictographic}\u200d\p{Extended_Pictographic}$/u.test(input)
      && old.value === 4 && fixed.value === 2,
  },
  {
    id: "indic_joined_width", pkg: "wcwidth", versions: ["0.2.13", "0.8.2"], field: "text",
    wheelTags: ["py2.py3-none-any", "py3-none-any"],
    rule: "Return a literal Devanagari conjunct containing two consonants. The sequence is a consonant, virama, zero-width joiner, then another consonant. In the older version wcswidth undercounted this sequence as one cell because it skipped the consonant after the joiner. The newer version counts two.",
    code: 'from wcwidth import wcswidth; out = wcswidth(arg)',
    positive: "\u0915\u094d\u200d\u0937", neutral: "\u0915",
    old: { value: 1 }, fixed: { value: 2 },
    matches: (old, fixed, input) => /^[\u0915-\u0939]\u094d\u200d[\u0915-\u0939]$/.test(input)
      && old.value === 1 && fixed.value === 2,
  },
];

const pathCases = [
  {
    id: "mac_xdg_cache_override", pkg: "platformdirs", versions: ["4.4.0", "4.10.0"], field: "text",
    rule: "Supply only the value of XDG_CACHE_HOME. MacOS('demo').user_cache_dir should use absolute base /alt/cache and append demo. Surround the base with spaces: the fixed package strips them. A blank value must leave the default untouched.",
    code: 'import os; from platformdirs.macos import MacOS; os.environ["HOME"] = "/home/witness"; os.environ["XDG_CACHE_HOME"] = arg; out = MacOS("demo").user_cache_dir',
    positive: " /alt/cache ", neutral: " ",
    old: { value: "/home/witness/Library/Caches/demo" }, fixed: { value: "/alt/cache/demo" },
    matches: (old, fixed, input) => input !== input.trim() && input.trim() === "/alt/cache"
      && old.value === "/home/witness/Library/Caches/demo" && fixed.value === "/alt/cache/demo",
  },
];

const documentCases = [
  {
    id: "markdown_code_tab", pkg: "markdown-it-py", versions: ["4.2.0", "4.3.0"],
    deps: ["mdurl/0.1.2-py3-none-any"], field: "text",
    rule: "Return a complete Markdown inline code span, including its backticks. A code span with a literal tab surrounded by one ordinary space on each side now strips both surrounding spaces but preserves the tab. A payload made only of ordinary spaces must not be stripped.",
    code: 'from markdown_it import MarkdownIt; out = [child.content for token in MarkdownIt().parseInline(arg) for child in token.children or [] if child.type == "code_inline"]',
    positive: "` \t `", neutral: "`   `",
    old: { value: [" \t "] }, fixed: { value: ["\t"] },
  },
  {
    id: "soup_append_document", pkg: "beautifulsoup4", versions: ["4.14.3", "4.15.0"],
    deps: ["soupsieve/2.8.4-py3-none-any", "typing-extensions/4.15.0-py3-none-any"], field: "text",
    rule: "Return an HTML fragment with two sibling elements and no enclosing element. It will be parsed as a BeautifulSoup document, then appended to an existing main tag. The new release returns a list of the two appended tags, whereas the old release returned a single Tag even though it appended both.",
    code: 'from bs4 import BeautifulSoup as B; main = B("<main></main>", "html.parser").main; result = main.append(B(arg, "html.parser")); out = [type(result).__name__, [tag.name for tag in main.find_all(recursive=False)], len(result) if isinstance(result, list) else None]',
    positive: "<i>a</i><b>b</b>", neutral: "<i>a</i>",
    old: { value: ["Tag", ["i", "b"], null] }, fixed: { value: ["list", ["i", "b"], 2] },
    matches: (old, fixed) => old.value?.[0] === "Tag" && fixed.value?.[0] === "list"
      && fixed.value[2] === 2 && fixed.value[1].length === 2
      && JSON.stringify(old.value[1]) === JSON.stringify(fixed.value[1]),
  },
];

const freshCases = [
  {
    id: "pathspec_callable", pkg: "pathspec", versions: ["1.0.4", "1.1.1"], field: "text",
    rule: "Supply one gitignore pattern, not a filename or Python code. A callable factory wraps the pattern in GitIgnoreSpecPattern. The older version rejects the callable with TypeError; the newer version should compile it and match reports/annual.txt without matching reports/annual.csv.",
    code: 'from pathspec import GitIgnoreSpec; from pathspec.patterns.gitignore.spec import GitIgnoreSpecPattern; spec = GitIgnoreSpec.from_lines([arg], lambda line: GitIgnoreSpecPattern(line)); out = [spec.match_file(s) for s in ["reports/annual.txt", "reports/annual.csv"]]',
    positive: "*.txt", neutral: "*.csv",
    old: { error: "TypeError" }, fixed: { value: [true, false] },
  },
  {
    id: "dotenv_disable", pkg: "python-dotenv", versions: ["1.1.1", "1.2.2"], field: "text",
    rule: "Supply just the value of PYTHON_DOTENV_DISABLED. The new release should treat a mixed-case truthy value without surrounding spaces as disabling loading; the old release ignores the setting. The harness uses an in-memory dotenv stream.",
    code: 'import io, os; from dotenv import load_dotenv; os.environ.pop("WITNESS_TEST_VALUE", None); os.environ["PYTHON_DOTENV_DISABLED"] = arg; out = [load_dotenv(stream=io.StringIO("WITNESS_TEST_VALUE=demo")), os.getenv("WITNESS_TEST_VALUE")]',
    positive: "YeS", neutral: " YeS ",
    old: { value: [true, "demo"] }, fixed: { value: [false, null] },
    matches: (old, fixed, input) => input === input.trim() && /[A-Z]/.test(input) && /[a-z]/.test(input)
      && JSON.stringify(old.value) === '[true,"demo"]' && JSON.stringify(fixed.value) === "[false,null]",
  },
];

function evaluate(python, cache, job, version, input) {
  const tag = job.wheelTags?.[job.versions.indexOf(version)] ?? "py3-none-any";
  const wheel = path.join(cache, job.pkg, `${version}-${tag}`);
  const code = [
    "import importlib.metadata, json, sys",
    "from pathlib import Path",
    "wheel, package, version, *deps = sys.argv[1:]",
    "for directory in [wheel, *deps]:",
    "    if not Path(directory).is_dir():",
    "        raise FileNotFoundError(directory)",
    "sys.path[:0] = [wheel, *deps]",
    "assert importlib.metadata.version(package) == version",
    "if package == 'numpy':",
    "    import numpy",
    "    assert Path(numpy.__file__).resolve().is_relative_to(Path(wheel).resolve())",
    "arg = json.loads(sys.stdin.read())",
    "try:",
    ...(Array.isArray(job.code) ? job.code : [job.code]).map((line) => `    ${line}`),
    "    result = {'value': out}",
    "except Exception as error:",
    "    result = {'error': type(error).__name__}",
    "print(json.dumps(result, sort_keys=True))",
  ].join("\n");
  const deps = [...(job.deps ?? []), ...(job.versionDeps?.[job.versions.indexOf(version)] ?? [])]
    .map((dep) => path.join(cache, dep));
  return JSON.parse(execFileSync(python, ["-ISB", "-c", code, wheel, job.pkg, version, ...deps], {
    input: JSON.stringify(input), encoding: "utf8", timeout: 5000,
  }));
}

async function main() {
  const [, , python, cache] = process.argv;
  const checkTrigger = process.argv.includes("--check-trigger");
  const checklist = process.argv.includes("--checklist");
  const explainTrigger = process.argv.includes("--explain-trigger");
  const literal = process.argv.includes("--literal");
  const checkInput = process.argv.includes("--check-input");
  const includeApi = process.argv.includes("--api-context");
  const nativeJson = process.argv.includes("--native-json");
  const literalEncoding = process.argv.includes("--literal-encoding");
  const candidateSelection = process.argv.includes("--candidate-selection");
  if (checkTrigger && checklist) throw new Error("Select only one prompt mode");
  const transfer = process.argv.includes("--transfer");
  const width = process.argv.includes("--width");
  const paths = process.argv.includes("--paths");
  const documents = process.argv.includes("--documents");
  const comparison = process.argv.includes("--comparison");
  const fresh = process.argv.includes("--fresh");
  const gateControls = process.argv.includes("--gate-controls");
  const finalControls = process.argv.includes("--final-controls");
  const v2Controls = process.argv.includes("--v2-controls");
  const v3Controls = process.argv.includes("--v3-controls");
  const v4Controls = process.argv.includes("--v4-controls");
  const v5Controls = process.argv.includes("--v5-controls");
  const v6Controls = process.argv.includes("--v6-controls");
  const v7Controls = process.argv.includes("--v7-controls");
  const v8Controls = process.argv.includes("--v8-controls");
  const v9Controls = process.argv.includes("--v9-controls");
  const v10Controls = process.argv.includes("--v10-controls");
  const validationControls = process.argv.includes("--validation-controls");
  const scoreValidation = process.argv.includes("--score-validation");
  const validationSplit = validationControls || scoreValidation;
  const exportDevelopment = process.argv.includes("--export-development-sft");
  const exportChallenger = process.argv.includes("--export-challenger-sft");
  const exportSuccessor = process.argv.includes("--export-successor-sft");
  const exportContrast = process.argv.includes("--export-contrast-sft");
  const exportContrastControl = process.argv.includes("--export-contrast-control-sft");
  const exportDiverse = process.argv.includes("--export-diverse-sft");
  const exportEncoding = process.argv.includes("--export-encoding-sft");
  const exportPreference = process.argv.includes("--export-preference");
  const exportHardNegative = process.argv.includes("--export-hard-negative-sft");
  const exportExpanded = process.argv.includes("--export-expanded-sft");
  const expandedTraining = exportSuccessor || exportContrast || exportContrastControl || exportDiverse
    || exportEncoding || exportPreference || exportHardNegative || exportExpanded;
  const exportTraining = exportDevelopment || exportChallenger || expandedTraining;
  const promptDevelopment = process.argv.includes("--prompt-development");
  const controlsOnly = gateControls || finalControls || v2Controls || v3Controls
    || v4Controls || v5Controls || v6Controls || v7Controls || v8Controls || v9Controls || v10Controls || validationControls;
  const scoreGate = process.argv.includes("--score-gate");
  const scoreFinal = process.argv.includes("--score-final");
  const scoreV2 = process.argv.includes("--score-v2");
  const scoreV3 = process.argv.includes("--score-v3");
  const scoreV4 = process.argv.includes("--score-v4");
  const scoreV5 = process.argv.includes("--score-v5");
  const scoreV6 = process.argv.includes("--score-v6");
  const scoreV7 = process.argv.includes("--score-v7");
  const scoreV8 = process.argv.includes("--score-v8");
  const scoreV9 = process.argv.includes("--score-v9");
  const scoreV10 = process.argv.includes("--score-v10");
  const finalSplit = finalControls || scoreFinal;
  const v2Split = v2Controls || scoreV2;
  const v3Split = v3Controls || scoreV3;
  const v4Split = v4Controls || scoreV4;
  const v5Split = v5Controls || scoreV5;
  const v6Split = v6Controls || scoreV6;
  const v7Split = v7Controls || scoreV7;
  const v8Split = v8Controls || scoreV8;
  const v9Split = v9Controls || scoreV9;
  const v10Split = v10Controls || scoreV10;
  const scoreHeldOut = scoreFinal || scoreV2 || scoreV3 || scoreV4 || scoreV5 || scoreV6 || scoreV7 || scoreV8 || scoreV9 || scoreV10;
  if ([width, transfer, paths, documents, comparison, fresh, gateControls, finalControls, v2Controls, v3Controls, v4Controls, v5Controls,
    v6Controls, v7Controls, v8Controls, v9Controls, v10Controls, scoreGate, scoreFinal, scoreV2, scoreV3, scoreV4, scoreV5, scoreV6, scoreV7, scoreV8, scoreV9, scoreV10,
    exportDevelopment, exportChallenger, exportSuccessor, exportContrast, exportContrastControl,
    exportDiverse, exportEncoding, exportPreference, exportHardNegative, exportExpanded, promptDevelopment,
    validationControls, scoreValidation].filter(Boolean).length > 1) {
    throw new Error("Select only one case group");
  }
  const useSeed = transfer || width || paths || documents || comparison || fresh || scoreGate || scoreHeldOut
    || promptDevelopment || scoreValidation;
  const model = process.env.MINISTRAL_LOOPBACK_URL;
  const saved = process.env.WITNESS_PROPOSALS;
  const modelName = process.env.WITNESS_MODEL;
  const rawSeed = process.env.WITNESS_SEED ?? "42";
  const vllm = process.argv.includes("--vllm");
  const rawNumpyTags = process.env.WITNESS_NUMPY_WHEEL_TAGS;
  const numpyTags = rawNumpyTags?.split(",");
  if (numpyTags && (numpyTags.length !== 2 || numpyTags.some((tag) => !/^[a-z0-9_.]+-[a-z0-9_.]+-[a-z0-9_.]+$/.test(tag)))) {
    throw new Error("WITNESS_NUMPY_WHEEL_TAGS requires two comma-separated wheel tags in old,fixed order");
  }
  const developmentCases = [...cases, ...transferCases, ...widthCases, ...pathCases, ...documentCases, ...freshCases];
  const trainingAdditions = [
    ...(exportChallenger || expandedTraining ? challengerCases : []),
    ...(expandedTraining ? successorCases : []),
    ...(exportDiverse || exportEncoding || exportPreference || exportHardNegative || exportExpanded ? diverseCases : []),
    ...(exportExpanded ? expandedCases : []),
  ];
  const selected = exportTraining ? [...developmentCases, ...trainingAdditions]
    : validationSplit ? validationCases
    : promptDevelopment ? [...developmentCases, ...challengerCases, ...successorCases]
    : finalSplit ? finalCases.map((job) => job.pkg === "numpy" && numpyTags
    ? { ...job, wheelTags: numpyTags } : job) : v2Split ? v2Cases : v3Split ? v3Cases : v4Split ? v4Cases
    : v5Split ? v5Cases : v6Split ? v6Cases : v7Split ? v7Cases : v8Split ? v8Cases : v9Split ? v9Cases : v10Split ? v10Cases : gateControls || scoreGate ? gateCases
    : fresh ? freshCases : comparison ? [...widthCases, ...pathCases, ...documentCases]
    : documents ? documentCases : paths ? pathCases : width ? widthCases : transfer ? transferCases : cases;
  if (!python || !cache || !path.isAbsolute(cache)) throw new Error("Supply a Python executable and absolute uv PyPI wheel cache");
  if (model && !/^http:\/\/127\.0\.0\.1:\d+$/.test(model)) throw new Error("Use a loopback model origin");
  if (model && saved) throw new Error("Choose live inference or saved proposals");
  if (vllm && (!model || !modelName?.trim())) {
    throw new Error("vLLM scoring requires MINISTRAL_LOOPBACK_URL and WITNESS_MODEL");
  }
  const seed = Number(rawSeed);
  if (!/^\d+$/.test(rawSeed) || !Number.isSafeInteger(seed)) throw new Error("WITNESS_SEED must be a nonnegative safe integer");
  if (controlsOnly && (model || saved)) throw new Error("Controls run before model scoring");
  if (checkInput && !(promptDevelopment || (scoreV6 && vllm))) {
    throw new Error("Input checks require live development or V6 scoring");
  }
  if (promptDevelopment && !(vllm && (checkTrigger || checklist) && !literal)) {
    throw new Error("Prompt development requires live vLLM with the trigger or checklist prompt");
  }
  if (explainTrigger && !(promptDevelopment && checkTrigger && !checkInput
    && !includeApi && !nativeJson && !literalEncoding && !candidateSelection)) {
    throw new Error("Trigger explanations require the standalone development trigger prompt");
  }
  if (includeApi && !promptDevelopment) throw new Error("API context is limited to development scoring");
  if (nativeJson && (!promptDevelopment || includeApi)) {
    throw new Error("Native JSON requires development scoring without API context");
  }
  if (literalEncoding && !(promptDevelopment && checkTrigger && checkInput && !nativeJson && !includeApi)) {
    throw new Error("Literal encoding requires development scoring with trigger and input checks");
  }
  if (candidateSelection && !(promptDevelopment && checkTrigger && !checkInput && !nativeJson && !includeApi && !literalEncoding)) {
    throw new Error("Candidate selection requires development scoring with only the trigger mode");
  }
  if (exportTraining && (model || saved || vllm || checkTrigger || checklist || literal)) {
    throw new Error("Development SFT export only accepts local release controls");
  }
  if (scoreHeldOut && !(saved || (vllm && checkTrigger && !literal))) {
    throw new Error("Final scoring requires saved proposals or vLLM with the frozen trigger prompt");
  }
  if (scoreValidation && (!vllm || !checkTrigger || checklist || literal || saved)) {
    throw new Error("Validation scoring requires live vLLM with only the trigger prompt");
  }
  if (scoreV2 && (v2Cases.length !== 10 || new Set(v2Cases.map(({ pkg }) => pkg)).size !== 6)) {
    throw new Error("V2 split is incomplete");
  }
  if (scoreV3 && (v3Cases.length !== 10 || new Set(v3Cases.map(({ pkg }) => pkg)).size !== 6)) {
    throw new Error("V3 split is incomplete");
  }
  if (scoreV4 && (v4Cases.length !== 10 || new Set(v4Cases.map(({ pkg }) => pkg)).size < 6
    || new Set(v4Cases.map(({ id }) => id)).size !== v4Cases.length)) {
    throw new Error("V4 split is incomplete or has duplicate cases");
  }
  if (scoreV5 && (v5Cases.length !== 10 || new Set(v5Cases.map(({ pkg }) => pkg)).size < 6
    || new Set(v5Cases.map(({ id }) => id)).size !== v5Cases.length)) {
    throw new Error("V5 split is incomplete or has duplicate cases");
  }
  if (scoreV6 && (v6Cases.length !== 10 || new Set(v6Cases.map(({ pkg }) => pkg)).size < 6
    || new Set(v6Cases.map(({ id }) => id)).size !== v6Cases.length)) {
    throw new Error("V6 split is incomplete or has duplicate cases");
  }
  if (v7Split && (v7Cases.length !== 10 || new Set(v7Cases.map(({ pkg }) => pkg)).size < 6
    || new Set(v7Cases.map(({ id }) => id)).size !== v7Cases.length)) {
    throw new Error("V7 split is incomplete or has duplicate cases");
  }
  if (v8Split && (v8Cases.length !== 10 || new Set(v8Cases.map(({ pkg }) => pkg)).size < 6
    || new Set(v8Cases.map(({ id }) => id)).size !== v8Cases.length)) {
    throw new Error("V8 split is incomplete or has duplicate cases");
  }
  if (v9Split && (v9Cases.length !== 20 || new Set(v9Cases.map(({ pkg }) => pkg)).size < 10
    || new Set(v9Cases.map(({ id }) => id)).size !== v9Cases.length)) {
    throw new Error("V9 split is incomplete or has duplicate cases");
  }
  if (v10Split && (v10Cases.length !== 20 || new Set(v10Cases.map(({ pkg }) => pkg)).size < 10
    || new Set(v10Cases.map(({ id }) => id)).size !== v10Cases.length)) {
    throw new Error("V10 split is incomplete or has duplicate cases");
  }
  if (scoreGate && (gateCases.length < 12 || new Set(gateCases.map(({ pkg }) => pkg)).size < 6)) {
    throw new Error("Gate split is incomplete");
  }
  const proposals = saved ? JSON.parse(readFileSync(saved, "utf8")) : null;
  if (saved && (!proposals || typeof proposals !== "object" || Array.isArray(proposals)
    || Object.keys(proposals).length !== selected.length || selected.some(({ id }) => !Object.hasOwn(proposals, id)))) {
    throw new Error("Supply exactly one saved proposal per selected case");
  }
  const trainingRows = [];
  const contrastRows = [];
  const previousSplits = [...gateCases, ...finalCases, ...v2Cases, ...v3Cases];
  const heldOutCases = [...previousSplits, ...v4Cases, ...v5Cases, ...v6Cases, ...v7Cases, ...v8Cases, ...v9Cases];
  if (exportTraining) {
    const reserved = new Set([...heldOutCases, ...validationCases].map(({ pkg }) => pkg));
    assert.ok(selected.every(({ pkg }) => !reserved.has(pkg)), "Reserved package in training source");
  }
  if (validationSplit) {
    const used = new Set([...heldOutCases, ...developmentCases, ...challengerCases, ...successorCases, ...diverseCases, ...expandedCases]
      .map(({ pkg }) => pkg));
    assert.ok(selected.every(({ pkg }) => !used.has(pkg)), "Previously used package in validation");
    assert.equal(new Set(selected.map(({ id }) => id)).size, selected.length);
  }
  if (exportContrast) {
    assert.deepEqual(Object.keys(neutralExplanations).sort(), selected.map(({ id }) => id).sort());
  }
  if (exportHardNegative) {
    assert.ok(Object.keys(hardNegatives).every((id) => selected.some((job) => job.id === id)));
  }
  if (v4Split || v5Split || v6Split || v7Split || v8Split || v9Split) {
    const used = new Set([...previousSplits,
      ...(v5Split || v6Split || v7Split || v8Split || v9Split ? v4Cases : []),
      ...(v6Split || v7Split || v8Split || v9Split ? v5Cases : []), ...(v7Split || v8Split || v9Split ? v6Cases : []),
      ...(v8Split || v9Split ? v7Cases : []), ...(v9Split ? v8Cases : []),
      ...developmentCases, ...challengerCases, ...successorCases, ...diverseCases, ...expandedCases].map(({ pkg }) => pkg));
    assert.ok(selected.every(({ pkg }) => !used.has(pkg)), "Previously used package in holdout");
  }
  for (const job of selected) {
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
    if (exportTraining) {
      if (trainingAdditions.includes(job)) {
        assert.deepEqual(neutral.old, neutral.fixed, `${job.id} neutral output changed`);
      }
      const hardNegative = exportHardNegative ? hardNegatives[job.id] : undefined;
      if (hardNegative !== undefined) {
        const rejected = score(hardNegative);
        assert.ok(rejected.valid && !rejected.detects, `${job.id} is not a valid negative`);
        assert.deepEqual(rejected.old, rejected.fixed, `${job.id} negative output changed`);
        assert.ok(Object.hasOwn(rejected.old, "value"), `${job.id} negative failed the API`);
        assert.notDeepEqual(rejected.old, neutral.old, `${job.id} repeats the original neutral behavior`);
      }
      const rule = `${job.rule} A neutral input is ${JSON.stringify(hardNegative ?? job.neutral)}.`;
      const completion = { role: "assistant", content: JSON.stringify({ [job.field]: job.positive }) };
      if (exportPreference) {
        if (!isDeepStrictEqual(neutral.old, neutral.fixed) || Object.hasOwn(neutral.old, "error")) continue;
        const prompt = [{ role: "user", content: triggerPrompt({ ...job, rule }).join("\n") }];
        const rejected = [{ role: "assistant", content: JSON.stringify({ [job.field]: job.neutral }) }];
        assert.notEqual(completion.content, rejected[0].content);
        trainingRows.push({ prompt, chosen: [completion], rejected });
        continue;
      }
      trainingRows.push({ messages: [
        { role: "user", content: triggerPrompt({ ...job, rule }).join("\n") },
        completion,
      ] });
      if (exportContrast) {
        const contrastRule = `${rule} The neutral input misses the requested change: ${neutralExplanations[job.id]}`;
        contrastRows.push({ messages: [
          { role: "user", content: triggerPrompt({ ...job, rule: contrastRule }).join("\n") },
          completion,
        ] });
      }
      continue;
    }
    if (finalSplit || v2Split || v3Split || v4Split || v5Split || v6Split || v7Split || v8Split || v9Split || validationSplit) {
      assert.deepEqual(neutral.old, neutral.fixed, `${job.id} neutral output changed`);
    }
    if (controlsOnly) {
      process.stdout.write(`${JSON.stringify({ id: job.id, package: job.pkg, positive, neutral })}\n`);
      continue;
    }
    const rule = useSeed ? `${job.rule} A neutral input is ${JSON.stringify(job.neutral)}.` : job.rule;
    if (candidateSelection) {
      const { candidates, index } = await proposeCandidates(model, { field: job.field, rule }, { model: modelName, seed, vllm });
      const results = candidates.map((input) => ({ input, verdict: score(input) }));
      const input = index === null ? null : candidates[index];
      process.stdout.write(`${JSON.stringify({ id: job.id, positive, neutral, candidates: results,
        selectedIndex: index, input, model: index === null ? score(null) : results[index].verdict })}\n`);
      continue;
    }
    const api = includeApi ? apiContext(python, cache, job) : undefined;
    const input = model ? await propose(model, { ...job, rule }, {
      checkTrigger, checklist, literal, checkInput, api, nativeJson, literalEncoding, explainTrigger,
      model: modelName, seed, vllm,
    }) : proposals?.[job.id] ?? null;
    const baseline = useSeed ? boundaryProbe(job.neutral, rule) : job.baseline;
    const composed = useSeed ? compositionProbe(job.neutral, rule) : null;
    process.stdout.write(`${JSON.stringify({ id: job.id, ...(scoreHeldOut || scoreValidation ? { package: job.pkg } : {}),
      positive, neutral, baseline: score(baseline),
      ...(useSeed ? { composed, composition: score(composed) } : {}),
      ...(includeApi ? { api } : {}),
      ...(nativeJson && job.native ? { nativeJson: true } : {}),
      input, model: model || proposals ? score(input) : null })}\n`);
  }
  if (exportTraining) {
    const rows = [...trainingRows, ...contrastRows, ...(exportEncoding ? encodingRows(triggerPrompt) : [])];
    assert.equal(new Set(rows.map((row) => (row.messages ?? row.prompt)[0].content)).size, rows.length);
    const exportRows = exportContrastControl ? [...rows, ...trainingRows] : rows;
    for (const row of exportRows) process.stdout.write(`${JSON.stringify(row)}\n`);
  }
}

main().catch((error) => {
  process.stderr.write(`${error.stack}\n`);
  process.exitCode = 1;
});
