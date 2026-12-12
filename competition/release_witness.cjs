const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");

const cases = [
  {
    id: "ini_continuation", field: "text",
    rule: "ConfigParser(allow_no_value=True) should raise MultilineContinuationError, not AttributeError, when an indented line continues an option with no value. Options must be inside a section.",
    positive: "[s]\nflag\n  continuation", neutral: "[s]\nname=value",
    old: { error: "AttributeError" }, fixed: { error: "MultilineContinuationError" },
    run: "p = configparser.ConfigParser(allow_no_value=True); p.read_string(arg); out = {s: dict(p[s]) for s in p.sections()}",
  },
  {
    id: "csv_null", field: "text",
    rule: "csv.reader with QUOTE_NOTNULL used to return the same empty string for an unquoted empty field and a quoted empty field. It should return None for the former, but keep the latter as an empty string.",
    positive: ',""', neutral: '"",value',
    old: { value: ["", ""] }, fixed: { value: [null, ""] },
    run: "out = next(csv.reader([arg], quoting=csv.QUOTE_NOTNULL), [])",
  },
  {
    id: "geometric_zero", field: "values",
    rule: "statistics.geometric_mean should return zero if a nonempty dataset contains a zero and otherwise only positive finite numbers, instead of rejecting the zero with StatisticsError.",
    positive: [0, 4], neutral: [4, 4],
    old: { error: "StatisticsError" }, fixed: { value: 0 },
    run: "out = statistics.geometric_mean(arg)",
  },
];

function evaluate(python, job, value) {
  const code = [
    "import configparser, csv, json, statistics, sys",
    "arg = json.loads(sys.stdin.read())",
    "try:",
    `    ${job.run}`,
    "    result = {'value': out}",
    "except Exception as error:",
    "    result = {'error': type(error).__name__}",
    "print(json.dumps(result, allow_nan=False, sort_keys=True))",
  ].join("\n");
  return JSON.parse(execFileSync(python, ["-IB", "-c", code], {
    input: JSON.stringify(value), encoding: "utf8", timeout: 5000,
  }));
}

function valid(job, value) {
  if (job.field === "text") return typeof value === "string" && value.length > 0 && value.length <= 120;
  return Array.isArray(value) && value.length > 0 && value.length <= 8
    && value.every((n) => Number.isInteger(n) && Math.abs(n) <= 100);
}

async function requestJson(url, prompt, properties, maxTokens, inference) {
  const schema = { type: "object", required: Object.keys(properties), additionalProperties: false, properties };
  const responseFormat = inference.vllm
    ? { type: "json_schema", json_schema: { name: "witness", strict: true, schema } }
    : { type: "json_object", schema };
  const response = await fetch(`${url}/v1/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", connection: "close" },
    signal: AbortSignal.timeout(120000),
    body: JSON.stringify({
      model: inference.model, temperature: 0, seed: inference.seed, max_tokens: maxTokens,
      messages: [{ role: "user", content: prompt.join("\n") }],
      response_format: responseFormat,
    }),
  });
  if (!response.ok) throw new Error(`Inference HTTP ${response.status}`);
  const body = await response.json();
  if (inference.vllm && body.model !== inference.model) {
    throw new Error(`Requested ${inference.model}, but server reported ${body.model}`);
  }
  try {
    return JSON.parse(body.choices[0].message.content);
  } catch (error) {
    if (error instanceof TypeError || error instanceof SyntaxError) return null;
    throw error;
  }
}

function witnessPrompt(job) {
  return [
    "Propose one input to a Python API that exposes this historical behavior change.",
    "The input must exercise the stated change, not another version difference.",
    job.rule,
  ];
}

function appendTriggerPrompt(prompt) {
  prompt.push(
    "Before choosing the input, identify every trigger condition and build the smallest input that satisfies them together.",
    "Check that a competing valid path does not mask the trigger. Submit only the API input, not code or an explanation.",
  );
}

function triggerPrompt(job) {
  const prompt = witnessPrompt(job);
  appendTriggerPrompt(prompt);
  prompt.push(`Return JSON whose only key is ${job.field}.`);
  return prompt;
}

async function proposeCandidates(url, job, inference) {
  const member = job.field === "text" ? { type: "string", minLength: 1, maxLength: 120 }
    : { type: "array", minItems: 1, maxItems: 8, items: { type: "integer", minimum: -100, maximum: 100 } };
  const generated = (await requestJson(url, [
    ...witnessPrompt(job),
    "Generate three distinct literal API inputs. Try different ways to satisfy all trigger conditions.",
    "Each candidate must be data, not code or a predicted result. Return them in the candidates array, strongest first.",
  ], { candidates: { type: "array", minItems: 3, maxItems: 3, items: member } }, 500, inference))?.candidates;
  if (!Array.isArray(generated) || generated.length !== 3 || !generated.every((value) => valid(job, value))) {
    return { candidates: [], index: null };
  }
  const candidates = [...new Map(generated.map((value) => [JSON.stringify(value), value])).values()];
  const picked = (await requestJson(url, [
    ...witnessPrompt(job),
    "Choose the candidate that best satisfies every condition. Check literal characters, delimiters and value types.",
    `Candidates in index order: ${JSON.stringify(candidates)}`,
    "Return only the zero-based index in the index field. Do not rewrite the input.",
  ], { index: { type: "integer", minimum: 0, maximum: candidates.length - 1 } }, 32, inference))?.index;
  const index = Number.isInteger(picked) && picked >= 0 && picked < candidates.length ? picked : null;
  return { candidates, index };
}

async function propose(url, job, {
  checkTrigger = false, checklist = false, literal = false, checkInput = false,
  api, nativeJson = false, literalEncoding = false, explainTrigger = false,
  model = "local", seed = 42, vllm = false,
} = {}) {
  const inference = { model, seed, vllm };
  const native = nativeJson ? job.native : null;
  const field = native ? "value" : job.field;
  const fieldSpec = native ? { anyOf: native.types }
    : job.field === "text" ? { type: "string", minLength: 1, maxLength: 120 }
    : { type: "array", minItems: 1, maxItems: 8, items: { type: "integer", minimum: -100, maximum: 100 } };
  const prompt = witnessPrompt(job);
  if (api) prompt.push(`API names and parameter names from the newer release:\n${api}`);
  if (literal) prompt.push(
    "The harness extracts your JSON value and passes it unchanged as API data. It never evaluates source code.",
    'Example: if a harness calls a parser on your text and needs an INI header, return {"text":"[sample]"}; do not return {"text":"parse(\'[sample]\')"} or explain the parser.',
    "Copy necessary delimiters and whitespace into the value. Return the raw input, not an API call, predicted output, or instruction.",
  );
  if (checklist) {
    const plan = await requestJson(url, [
      "List the input requirements that must hold simultaneously to reproduce the stated Python API behavior change.",
      "Identify exact characters, counts, nesting and where the observation is made when relevant. Distinguish the API input from its output.",
      job.rule,
      "Return a JSON array of short strings under conditions. Do not emit the final input.",
    ], { conditions: {
      type: "array", minItems: 1, maxItems: 6, items: { type: "string", minLength: 1, maxLength: 140 },
    } }, 240, inference);
    const conditions = plan?.conditions;
    if (!Array.isArray(conditions) || conditions.length < 1 || conditions.length > 6
      || !conditions.every((item) => typeof item === "string" && item.length > 0 && item.length <= 140)) return null;
    prompt.push(`Candidate checklist: ${JSON.stringify(conditions)}`);
    prompt.push("Check the checklist against the original description, then construct one literal API input.");
  } else if (checkTrigger) {
    appendTriggerPrompt(prompt);
  }
  if (checkInput) prompt.push(
    "The neutral input shows the format but does not expose the change. Keep the required format and change what prevents it from triggering the stated behavior.",
    native ? "Before you answer, check the JSON value's element types and exact spellings against the description."
      : "Before you answer, check the input's types, delimiters, and exact spellings against the description. If the description asks for JSON encoded as text, check that the text itself parses as JSON with the required element types.",
    "Return one literal input only. Do not include markdown, a function call, or an expected result.",
  );
  if (native) prompt.push(`For this response, use the direct form instead of the text form described earlier. ${native.instruction}`);
  if (literalEncoding && job.field === "text") prompt.push(
    "Read your answer as the exact string after the outer JSON is decoded. An escape in the JSON can represent a real control character in the API input.",
    String.raw`For example, {"text":"left\nright"} passes two lines, while {"text":"left\\nright"} passes the backslash and n as text.`,
    String.raw`When the API input is itself JSON text, {"text":"[\"blue\"]"} passes an array as text when decoded once. Keep the inner brackets and double quotes.`,
  );
  const fields = explainTrigger ? {
    conditions: { type: "string", minLength: 1, maxLength: 320 },
    [field]: fieldSpec,
  } : { [field]: fieldSpec };
  if (explainTrigger) {
    prompt.push(
      `In conditions, state what the input must contain, what must be absent, and why the neutral input fails to expose the change. Then put one literal API input in ${field}.`,
      `Return JSON with conditions first and ${field} second. Only ${field} is passed to the API.`,
    );
  } else {
    prompt.push(`Return JSON whose only key is ${field}.`);
  }
  const value = (await requestJson(url, prompt, fields, explainTrigger ? 350 : 150, inference))?.[field] ?? null;
  return native && value !== null ? JSON.stringify(value) : value;
}

function matches(job, old, fixed, input) {
  if (job.id === "csv_null") {
    return Array.isArray(old.value) && Array.isArray(fixed.value)
      && old.value.length === fixed.value.length
      && fixed.value.some((field, i) => field === null && old.value[i] === "")
      && fixed.value.includes("")
      && fixed.value.every((field, i) => field === old.value[i] || (field === null && old.value[i] === ""));
  }
  if (job.id === "geometric_zero" && (!input.includes(0) || input.some((n) => n < 0))) return false;
  return JSON.stringify(old) === JSON.stringify(job.old) && JSON.stringify(fixed) === JSON.stringify(job.fixed);
}

async function main() {
  const [, , oldPython, fixedPython] = process.argv;
  for (const [python, minor] of [[oldPython, "3.12"], [fixedPython, "3.13"]]) {
    if (!python) throw new Error("Supply Python 3.12 and 3.13 executables");
    const actual = execFileSync(python, ["-IB", "-c", "import sys; print(sys.version.split()[0])"], { encoding: "utf8" }).trim();
    assert.ok(actual.startsWith(`${minor}.`), `Expected Python ${minor}, got ${actual}`);
  }
  const url = process.env.MINISTRAL_LOOPBACK_URL;
  if (url && !/^http:\/\/127\.0\.0\.1:\d+$/.test(url)) throw new Error("Use a loopback model origin");
  for (const job of cases) {
    const score = (input) => {
      if (!valid(job, input)) return { valid: false, detects: false };
      const old = evaluate(oldPython, job, input);
      const fixed = evaluate(fixedPython, job, input);
      return { valid: true, detects: matches(job, old, fixed, input), old, fixed };
    };
    const positive = score(job.positive);
    assert.deepEqual([positive.old, positive.fixed], [job.old, job.fixed]);
    assert.equal(positive.detects, true);
    const neutral = score(job.neutral);
    assert.deepEqual(neutral.old, neutral.fixed);
    assert.equal(neutral.detects, false);
    const input = url ? await propose(url, job) : null;
    process.stdout.write(`${JSON.stringify({ id: job.id, positive, neutral, input, model: url ? score(input) : null })}\n`);
  }
}

if (require.main === module) {
  main().catch((error) => {
    process.stderr.write(`${error.stack}\n`);
    process.exitCode = 1;
  });
}

module.exports = { propose, proposeCandidates, triggerPrompt, valid };
