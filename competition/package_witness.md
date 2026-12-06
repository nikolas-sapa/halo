# Witnesses for package release changes

Stock Ministral produced no passing inputs across three release
changes in `packaging` and Click. Fixed, case-specific probes passed
one of three. Handwritten positive controls exposed all three changes,
and the negative controls failed the intended checks.

| Behavior | Stock | Fixed probe |
| --- | --- | --- |
| Normalize an extra inside a nested marker group | Flat expression, same result | Flat expression, same result |
| Accept a prerelease when no matching stable version is present | Prose instead of a version list | Included a stable version |
| Match an enum choice with different casing | Uppercase token, so it only exposed enum support | Lowercase token exposed case-insensitive enum support |

The fixed probes were written for these cases before running inference.
The Click probe `BLUE` produces a real version difference, but it does not test
the requested casing behavior. The evaluator explicitly rejects it.

```bash
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 \
node competition/package_witness.cjs python3.12 "$HOME/.cache/uv/wheels-v6/pypi"
```

The runner checks the installed wheel metadata for each side. It used
`packaging` 26.2 and 26.3 for markers, 25.0 and 26.2 for prereleases,
and Click 8.1.8 and 8.2.1 for enum choice. The local model was Ministral
3 8B Q4_K_M, seed 42, temperature zero, with constrained JSON.

Adding `--check-trigger` asks stock Ministral to check all trigger
conditions before choosing one input. It passed one of three on the
same cases by choosing `blue`. The marker still lacked nesting, and
the prerelease proposal still contained a function call. For a
held-out test, freeze this prompt and compare it with a reusable
scripted baseline. These development cases do not justify training.

## New package transfer

On two fresh package families, both stock and a frozen boundary
heuristic passed zero of two. Both received the rule text and a neutral
example. The heuristic applies simple edits such as flipping letter
case or adding whitespace to that example. It has no package-specific
logic and cannot synthesize nested action sequences.

`tomlkit` 0.15.1 rejected `x = 0E1`; 0.15.2 read it as zero.
Stock proposed `x = 1E-10`, which both versions accepted.
`attrs` 25.3.0 re-enabled validation on exiting an inner disabled
scope; 26.1.0 kept it disabled until the outer scope ended. Stock
checked before the inner exit and after the outer exit, missing the
only point at which behavior differed.

Both failure modes persisted after clarifying the input contract on
the same cases. Positive controls detected both fixes; neutral inputs
detected neither. Add `--transfer --check-trigger` to rerun the
clarified prompt. This was a small development transfer test, not a
sealed benchmark. A training decision needs more packages and a
stronger baseline that can compose simple edits and action sequences.

## Composition control

A script that capitalizes only a numeric exponent and expands a
balanced scope trace exposed both fixes. It generated `x = 0E1`
and `enter enter exit check exit` from the neutral examples.
These rules were added after seeing the cases. The two passes show
that neither example needs a model; they do not measure generalization.
Do not use the TOML and validator cases to justify a fine-tune.

## Terminal width fixes

The frozen composition script detected neither of two changes on
fresh packages. Stock Ministral detected one. Its Devanagari conjunct
measured one cell in `wcwidth` 0.2.13 and two in 0.8.2. For Rich, it
returned a four-person family grapheme. That showed a real width
change from eight cells to two, but missed the requested two-pictograph
case, which went from four cells in 14.1.0 to two in 15.0.0.

Both positive controls passed. Each neutral single character had the
same width in both releases. Replay the original model inputs without
inference with:

```bash
WITNESS_PROPOSALS=competition/package_witness_width_proposals.json \
node competition/package_witness.cjs python3.12 "$HOME/.cache/uv/wheels-v6/pypi" --width
```

One pass on two related behaviors cannot establish an advantage
across domains or justify training.

## Cache directory override

Both stock Ministral and the frozen composition script missed a
`platformdirs` change outside the terminal-width cases. With
`--paths --check-trigger`, the model returned `/alt/cache demo` as
the override. Version 4.10.0 resolved that to `/alt/cache demo/demo`,
which differed from 4.4.0 but did not prove the requested trimming.
The positive control used ` /alt/cache ` and resolved to
`/alt/cache/demo`. A blank override used the default in both releases.

The runner scores the requested behavior, so a difference alone is
insufficient. The frozen script did not add a nonblank override.
Together with the width cases, stock passed one of three and the
script passed none. These are three development cases, not a sealed
evaluation or a training result.

## Document parser fixes

Stock Ministral and the frozen composition script missed both document
cases. In `markdown-it-py` 4.2.0 versus 4.3.0, stock returned a literal
tab without the surrounding spaces, so both releases preserved it.
In Beautiful Soup 4.14.3 versus 4.15.0, stock supplied two children
inside one wrapper. The return type changed, but only one top-level
tag was appended. The requested witness needed two sibling tags at
the top level.

Both targeted controls exposed the expected change. A code span made
of spaces and a document with only one tag did not pass. To replay:

```bash
WITNESS_PROPOSALS=competition/package_witness_document_proposals.json \
node competition/package_witness.cjs python3.12 "$HOME/.cache/uv/wheels-v6/pypi" --documents
```

Across the five cases scored with the frozen composition script,
stock passed one and the script passed none. These cases show
recurring omissions of a trigger condition. They do not show that
fine-tuning beats structured prompting or a stronger search baseline.

## Two-step stock prompt

Asking stock Ministral to emit a structured checklist before proposing
an input raised its score from one to three out of five development
cases. It gained the cache override and two-sibling append cases and
retained the Devanagari pass. The Rich proposal missed the required
four-cell starting width. The Markdown proposal contained
no code span. The comparison uses two inference requests per case
instead of one, with no runtime feedback between requests.

```bash
WITNESS_PROPOSALS=competition/package_witness_checklist_proposals.json \
node competition/package_witness.cjs python3.12 "$HOME/.cache/uv/wheels-v6/pypi" --comparison
```

For live inference, replace `WITNESS_PROPOSALS` with
`MINISTRAL_LOOPBACK_URL` and add `--checklist`. The five cases informed
the prompt design. Freeze the checklist and single-call prompts before
testing on new packages. Compare a tuned model against both if the
remaining stock failures persist on fresh cases.

## Frozen prompt transfer

The single-call and two-step prompts both passed one of two fresh
package cases. The frozen composition script passed neither.
Both prompts returned `Yes`, which disabled loading in `python-dotenv`
1.2.2 while 1.1.1 loaded the in-memory stream. A padded value loaded in
both releases. Both prompts returned Python-like expressions where
`pathspec` needed a literal ignore pattern. Neither matched the text
file in 1.1.1. The `*.txt` control matched only the intended file.

Run `--fresh` with either `--check-trigger` or `--checklist` to repeat
the comparison. The checklist gain on the development set did not
repeat here. Test whether an explicit API input shape and a small
worked example eliminate the code-versus-data mistake before training.

## Literal input prompt

Adding `--literal` to `--check-trigger` tells the model that the JSON
value is passed unchanged and gives an unrelated INI example. Stock
reproduced both fresh cases, up from one: it returned `*.txt` for
`pathspec` and retained the dotenv pass. On the five earlier cases it
still passed only the Devanagari case. The two-call checklist remains
the strongest measured prompt on those five, at three passes.

The literal prompt repairs the observed code-versus-data error on
`pathspec`. It does not repair omitted whitespace, nesting or width
conditions across the pilot. These are development results because
the prompt was written after seeing the pattern error.

Replay with `WITNESS_PROPOSALS` set to
`competition/package_witness_literal_fresh.json` and `--fresh`, or to
`competition/package_witness_literal_comparison.json` and `--comparison`.

## Combined prompt

Adding literal instructions to the checklist recovered Rich's
four-to-two width change, the only gain over the checklist alone.
Markdown still failed. For `pathspec`, only the single-call literal
prompt returned a working ignore pattern.

| Stock prompt | Comparison group | Fresh group | Pooled development |
| --- | ---: | ---: | ---: |
| Single call with trigger instructions | 1/5 | 1/2 | 2/7 |
| Two-call checklist | 3/5 | 1/2 | 4/7 |
| Single call with literal example | 1/5 | 2/2 | 3/7 |
| Checklist with literal example | 4/5 | 1/2 | 5/7 |

For offline replay, set `WITNESS_PROPOSALS` to
`competition/package_witness_combined_comparison.json` with
`--comparison`, or to `competition/package_witness_combined_fresh.json`
with `--fresh`.

## Training gate

Reserve all seven cases for development. Before scoring, pin a new
evaluation with at least 12 non-security cases from at least six
packages not used in the pilots. Each row needs two released versions,
a targeted positive control and a negative control that fails the
targeted check. Freeze the package list and graders before inference.
Keep training packages out of the evaluation split.

Compare the four prompts in the table and the composition script on
every row, with a single final input per arm and no runtime feedback.
Report paired outcomes and requests per arm. Keep the single-call
literal prompt as the cost baseline. An internal gate for one bounded
training run is at least four cases across at least three packages
that every baseline misses. Without that gap, stop this candidate.
These are project decision criteria, not competition rules.

The split contains 12 cases across seven packages: `zipp`,
`iniconfig`, `importlib-metadata`, `pluggy`, `cachetools`, `pygments`
and `tqdm`. All controls passed against cached releases before
inference. Some packages have two related cases, so report both
per-case and per-package outcomes.

```bash
node competition/package_witness.cjs python3.12 "$HOME/.cache/uv/wheels-v6/pypi" --gate-controls
```

The control command accepts neither live inference nor saved proposals.
The case definitions were frozen at `d170f22e` before model scoring.

## Frozen split results

The two one-call stock prompts each passed 6/12. Both two-call prompts
passed 5/12. The composition script passed 0/12. The model was the
local Ministral 3 8B Q4_K_M used in development.

Every arm missed the same four cases: INI continuation comments,
missing metadata, an in-memory ZIP path's string representation, and
lazy import highlighting. These misses span four packages and meet
the internal threshold for considering one bounded training run.
The 12 cases include related behaviors within packages, and the
script is a simple edit heuristic. Treat the result as a screening
measurement. Keep these packages out of training and reserve an
additional unseen split for any final result.

Replay one arm with:

```bash
WITNESS_PROPOSALS=competition/package_witness_gate_trigger.json \
node competition/package_witness.cjs python3.12 "$HOME/.cache/uv/wheels-v6/pypi" --score-gate
```

Replace `trigger` with `literal`, `checklist`, or `combined` to replay
the other model outputs. Live inference uses `--check-trigger`,
`--check-trigger --literal`, `--checklist`, or `--checklist --literal`,
respectively, with `MINISTRAL_LOOPBACK_URL` instead of saved proposals.
