const { execFileSync } = require("node:child_process");
const path = require("node:path");

const modulesByPackage = {
  attrs: ["attrs", "attr.validators"],
  beautifulsoup4: ["bs4", "bs4.element"],
  click: ["click", "click.types"],
  "markdown-it-py": ["markdown_it", "markdown_it.main"],
  packaging: ["packaging.markers", "packaging.specifiers"],
  pathspec: ["pathspec", "pathspec.gitignore"],
  platformdirs: ["platformdirs.macos"],
  "python-dotenv": ["dotenv", "dotenv.main"],
  rich: ["rich.cells"],
  tomlkit: ["tomlkit", "tomlkit.api"],
  wcwidth: ["wcwidth", "wcwidth.wcwidth"],
};

function apiContext(python, cache, { pkg, versions, wheelTags, rule }) {
  const modules = modulesByPackage[pkg];
  if (!modules) throw new Error(`No API modules for ${pkg}`);
  const wheel = path.join(cache, pkg, `${versions.at(-1)}-${wheelTags?.at(-1) ?? "py3-none-any"}`);
  const lines = JSON.parse(execFileSync(python, [
    "-ISB", path.join(__dirname, "witness_api_outline.py"), wheel, ...modules,
  ], { encoding: "utf8", timeout: 5000 }));
  const tokens = (text) => new Set(text.replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase().match(/[a-z0-9]{3,}/g) ?? []);
  const words = tokens(rule);
  const ranked = lines.map((line) => ({ line, score: [...tokens(line)].filter((word) => words.has(word)).length }));
  ranked.sort((a, b) => b.score - a.score);
  const result = ranked.slice(0, 24).map(({ line }) => line).join("\n");
  if (!result) throw new Error(`Empty API outline for ${pkg}`);
  return result;
}

module.exports = { apiContext };
