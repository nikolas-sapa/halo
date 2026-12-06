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
