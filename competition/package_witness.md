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

The fixed probes were chosen for these cases before running inference.
They are development controls, not a general heuristic. The Click
probe `BLUE` produces a real version difference, but it does not test
the requested casing behavior. The evaluator explicitly rejects it.

```bash
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 \
node competition/package_witness.cjs python3.12 "$HOME/.cache/uv/wheels-v6/pypi"
```

The runner checks the installed wheel metadata for each side. It used
`packaging` 26.2 and 26.3 for markers, 25.0 and 26.2 for prereleases,
and Click 8.1.8 and 8.2.1 for enum choice. The local model was Ministral
3 8B Q4_K_M, seed 42, temperature zero, with constrained JSON.

The recurring issue is satisfying all parts of a trigger, not generating
legal JSON. Test that hypothesis with a stronger stock prompt that
enumerates trigger conditions before emitting the input, then compare
with a reusable scripted baseline. Keep both frozen on the next package
split. These development cases do not justify training on their own.
