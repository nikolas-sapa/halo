const assert = require("node:assert/strict");

// These simulated changes teach input representation without using package fixtures.
const cases = [
  {
    rule: "Return a log fragment with two physical lines. The second line must start with OK. The old splitter treats a carriage return followed by a line feed as two boundaries; the new splitter treats the pair as one boundary. Use that pair so only the old splitter reports an empty record.",
    neutral: "start\nOK", positive: "start\r\nOK",
    old: (s) => s.split(/[\r\n]/), fixed: (s) => s.split(/\r\n|[\r\n]/),
    expected: [["start", "", "OK"], ["start", "OK"]],
  },
  {
    rule: "Return a single field with leading spaces and a literal vertical tab between north and west. The old display strips every ASCII whitespace character, including the separator. The new display strips only ordinary spaces. Show the difference without changing either word.",
    neutral: "  northwest", positive: "  north\vwest",
    old: (s) => s.replace(/[ \t\r\n\v\f]/g, ""), fixed: (s) => s.replaceAll(" ", ""),
    expected: ["northwest", "north\vwest"],
  },
  {
    rule: "Return one string with two record names, red then green, separated by the ASCII record separator U+001E. The old splitter knows only line feeds; the new splitter also recognizes the record separator. The newer splitter must return exactly the two names.",
    neutral: "red\ngreen", positive: "red\u001egreen",
    old: (s) => s.split("\n"), fixed: (s) => s.split(/[\n\u001e]/),
    expected: [["red\u001egreen"], ["red", "green"]],
  },
  {
    rule: "Return JSON encoded as text. Supply an object with a flags property containing exactly one actual boolean, false. The old consumer mistakenly drops that boolean; the new one keeps it. A quoted false is a string and stays unchanged in both.",
    neutral: '{"flags":["false"]}', positive: '{"flags":[false]}',
    old: (s) => JSON.parse(s).flags.filter((x) => x !== false), fixed: (s) => JSON.parse(s).flags,
    expected: [[], [false]],
  },
  {
    rule: "Return JSON encoded as text. Put two one-element arrays in the outer array, each holding the string jade. The old counter counts only top-level string values, while the new counter also visits children of each inner array. A flat array of the two strings gives the same count in both.",
    neutral: '["jade","jade"]', positive: '[["jade"],["jade"]]',
    old: (s) => JSON.parse(s).filter((x) => x === "jade").length,
    fixed: (s) => JSON.parse(s).flat().filter((x) => x === "jade").length,
    expected: [0, 2],
  },
  {
    rule: "Return JSON encoded as text with a row property. The row must contain the number zero followed by a JSON null. The old reader removes both, treating zero as absent. The new reader removes null but retains numeric zero. The string zero is not numeric zero.",
    neutral: '{"row":["0",null]}', positive: '{"row":[0,null]}',
    old: (s) => JSON.parse(s).row.filter((x) => x !== null && x !== 0),
    fixed: (s) => JSON.parse(s).row.filter((x) => x !== null),
    expected: [[], [0]],
  },
];

function encodingRows(triggerPrompt) {
  return cases.map(({ rule, neutral, positive, old, fixed, expected }) => {
    assert.deepEqual(old(neutral), fixed(neutral));
    assert.deepEqual([old(positive), fixed(positive)], expected);
    assert.notDeepEqual(...expected);
    const content = JSON.stringify({ text: positive });
    assert.equal(JSON.parse(content).text, positive);
    return { messages: [
      { role: "user", content: triggerPrompt({
        field: "text", rule: `This case uses a simulated API. ${rule} A neutral input is ${JSON.stringify(neutral)}.`,
      }).join("\n") },
      { role: "assistant", content },
    ] };
  });
}

module.exports = { encodingRows };
