# Import Contract

Version Handoff is parked. In the generated rollout fixture, exact enumeration
certified all 324 decisions with known worker versions. Without worker versions,
no available read resolved the ambiguity in any of the corresponding 324 trials.
Trials include repeated probe-order permutations. They are not independent
examples or claims about all rollout systems.

Import Contract tests whether a model can recover units from evidence tied to
an export, or ask for the unit when the evidence cannot settle it. The grader
applies the selected conversion to the CSV and checks the resulting values.
The money and temperature pilots reuse the same CSV within each family. They
are development fixtures, not an external benchmark.

| Policy | Correct | Wrong import | Unnecessary clarification |
| --- | ---: | ---: | ---: |
| Always clarify | 4/16 | 0 | 12 |
| Keyword rule | 5/16 | 3 | 8 |
| Stock Ministral 3 8B Instruct, local Q4_K_M | 11/16 | 4 | 1 |

Model run: seed 42, temperature 0, llama.cpp on the Mac. The model resolved more
cases than the keyword rule and made one more wrong import. This does not
justify training spend or establish a BF16 score.

The two source conventions are [Stripe currency amounts](https://docs.stripe.com/currencies)
and [OpenWeather parameter units](https://openweathermap.org/api/weather-data.md).
For the next gate, use unseen source families and split by ambiguity mechanism.
Test an exporter-specific structured contract before testing prose. When a
commonly available contract already settles a case, count that as a win for
the scripted baseline. For missing contracts, compare a scope-aware rule and
untuned Ministral. Report wrong imports and unnecessary clarification
separately. Run a bounded training smoke only if the remaining cases recur and
the BF16 baseline still misses them. White Circle reward and Lovable replay
are downstream of a reproducible main-track result.
