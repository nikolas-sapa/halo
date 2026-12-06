function boundaryProbe(seed, rule) {
  // Operate on one neutral example, without access to either runtime.
  if (Array.isArray(seed)) {
    if (/\b(?:zero|empty)\b/i.test(rule)) return [0, ...seed].slice(0, 8);
    if (/\bnegative\b/i.test(rule)) return [-Math.abs(seed[0] || 1), ...seed.slice(1)];
    return [...seed, seed.at(-1)].slice(0, 8);
  }
  if (/\b(?:case|casing|case-insensitive)\b/i.test(rule)) {
    return seed.replace(/[a-z]/gi, (ch) => ch === ch.toUpperCase() ? ch.toLowerCase() : ch.toUpperCase());
  }
  if (/\b(?:indent(?:ed|ation)?|continuation)\b/i.test(rule)) return `${seed}\n  x`;
  if (/\b(?:empty|blank)\b/i.test(rule)) return `${seed}\n\n`;
  if (/\b(?:quoted|quotes|quotation)\b/i.test(rule)) return `"${seed}"`;
  if (/\b(?:nested|nesting|group)\b/i.test(rule)) return `(${seed})`;
  return seed;
}

function compositionProbe(seed, rule) {
  if (typeof seed !== "string") return boundaryProbe(seed, rule);
  const tokens = seed.trim().split(/\s+/);
  if (/\binner\b/i.test(rule) && /\bouter\b/i.test(rule)
    && tokens.length === 3 && tokens.every((token) => /^[a-z]+$/.test(token))) {
    const [open, observe, close] = tokens;
    return [open, open, close, observe, close].join(" ");
  }
  if (/\buppercase\b/i.test(rule)) {
    // Change an exponent marker without uppercasing unrelated input fields.
    const scientific = seed.replace(/(\d)e(?=[+-]?\d)/g, "$1E");
    if (scientific !== seed) return scientific;
  }
  return boundaryProbe(seed, rule);
}

module.exports = { boundaryProbe, compositionProbe };
