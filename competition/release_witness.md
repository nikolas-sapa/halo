# Witnesses for Python release changes

Stock Ministral found two of three behavior changes between CPython
3.12.13 and 3.13.12. It proposed one typed input per case. The replay
ran that input in both releases and required the expected difference.
The harness accepted only typed data from the model.

| Change | Stock result |
| --- | --- |
| [INI continuation][ini] | Miss. It supplied a section header without a valueless option or continuation. |
| [CSV null fields][csv] | Pass. Its row showed that only unquoted empty fields began returning `None`. |
| [Geometric mean][stats] | Pass. Its list with zero switched from `StatisticsError` to a zero result. |

The handwritten positive inputs detected all three changes. Neutral
inputs produced identical results across releases. Those controls
verify the evaluator and do not constitute a competing baseline.

```bash
MINISTRAL_LOOPBACK_URL=http://127.0.0.1:19833 \
node competition/release_witness.cjs python3.12 python3.13
```

The local model was Ministral 3 8B Q4_K_M with constrained JSON,
temperature zero and seed 42. Omit the model URL to run only the
controls. The prompts disclose the corrected behavior and test whether
the model can construct a witness.

The [Echo test](echo_witness.md) used deliberate mutations. One missed case does
not justify training. A larger trial must freeze a rule-based
baseline before sourcing additional cases and hold out entire
packages or projects from training.

[ini]: https://docs.python.org/3.13/library/configparser.html#configparser.ConfigParser
[csv]: https://docs.python.org/3.12/library/csv.html#csv.QUOTE_NOTNULL
[stats]: https://docs.python.org/3.13/whatsnew/3.13.html#statistics
