# Amendment patch pilot

Given a policy table and a plain-language notice, produce only the changed
cells. The scorer checks executable outcomes across the full range of
request sizes. It rejects invalid keys, values, and silent changes to
unaffected cells. It distinguishes cosmetic redundancy from a different
policy outcome.

| Local stock Ministral 3 8B Instruct method | Correct | Behavior mismatch | Invalid patch |
| --- | ---: | ---: | ---: |
| Direct, accepting fenced JSON | 4/8 | 4 | 0 |
| Constrained JSON | 3/8 | 5 | 0 |
| Worked tables then patch | 1/8 | 1 | 6 |
| Typed operations with a deterministic executor | 3/8 | 1 | 4 |

These are eight authored development cases, one 4-bit model, one deterministic
decode. The worked and typed variants have different token budgets and output
formats. Their scores cannot isolate the effect of reasoning or execution.
Reversing a copy and a decrement changes the executable result, and the
negative control rejects the reversed patch.

`amendment_sft_smoke.py` emits 64 distinct messages-format rows for checking
the SFT data path. Labels are independently calculated and checked against
the patch executor. All teach one mechanism: copy before or after an update.
The rows are not a training corpus and must not be used to claim transfer.

Before spending credits, test notices sourced from published policy changes
with separately verified outcomes and hold out whole policy families. Run
a clause parser and a prompted model with constrained operations under the
same limits. If either solves the task, keep it as a tool and do not train.

The first source check transcribes ordinary-item renewal changes from
[Tompkins County](https://www.tcpl.org/node/53792) and
[Jacksonville](https://jaxpubliclibrary.org/library-materials-renewal-limit-update).
It checks eight cases around the effective dates, holds, and renewal limits.
The reference passed all eight; leaving the old cap in place passed six.
This validates the source-to-oracle path. It is not a model score, and both
notices use the same type of policy change.

## Published-notice comparison

`amendment_public_pilot.py` checks complete patches for four paraphrased
notices from Tompkins, Jacksonville, Morris County, and Detroit. It rejects a
stale effective date and a patch that changes no policy. Starting values not
specified by the notices are scenario inputs.
The clause parser was written against these cases, so its score does not
measure transfer.

| Method | Exact patch | Redundant but correct state | Wrong date | Wrong policy |
| --- | ---: | ---: | ---: | ---: |
| Clause parser | 4 | 0 | 0 | 0 |
| Stock Ministral 3 8B, local Q4_K_M | 0 | 1 | 3 | 0 |
| Same model patch with the parser's date | 1 | 2 | 0 | 1 |

The substitution uses the date extracted by the parser. The Tompkins policy
still fails after that substitution. These cases do
not justify training for date extraction, patch cleanup, or familiar
lending notices. The next diagnostic should freeze the baseline before
testing a different kind of policy, such as a fare transition with
purchase-date grandfathering, an expiry date, and pass-specific exceptions.

## Transit cutovers

`amendment_cutover.py` projects the linked ATM and CCRTA notices into two
patches, then checks purchase and ride dates, pass exceptions, and transfer
terms across sales channels. The reference passed all 16 probes. Removing
pass exceptions or treating every transfer as free failed
four probes in total. The mutations are controls built from the reference,
not an independent scripted extractor.

Stock Ministral 3 8B Q4_K_M on the Mac passed all eight ATM probes and
returned an invalid CCRTA patch. Constraining JSON field names and types
raised the same model to 16/16, with no expected field values in the schema.
The 16 probes check only two source notices and do not measure generalization.
Do not train on this evidence: the stronger prompted baseline already
solves both scoped projections.

## Fare scope

`amendment_fare_scope.py` checks ten outcomes from one Singapore Public
Transport Council fare announcement. The checks cover the effective date,
the inclusive 3.2 km threshold, and different express fare adjustments for
adult and concession riders. Each deliberate mutation failed at least one
check.

Stock Ministral 3 8B Q4_K_M with constrained JSON passed all ten checks on
the Mac. Together with the transit cutover results, this closes the
single-notice extraction pilot. The checks establish correctness on
three source notices, not a score on a representative evaluation.
Further single-notice examples are not the next training gate.

## Merge witnesses

`amendment_witness.py` uses the original Sound Transit fare table and the
later adult ST Express amendment to check five proposed merges. Four differ
from the approved policy and one is equivalent on the checked domain.
Enumeration of the already-transcribed rules judged all five correctly.
Stock Ministral 3 8B Q4_K_M on the Mac got three right and gave two trips
that did not distinguish the proposal from the approved policy. Always
returning no witness got one right.

Enumeration has access to typed rules; the model gets prose. This comparison
does not show that a parser can translate unseen notices. It does show that
finding a witness on a small, typed domain does not itself warrant training.
Park the amendment direction unless independent evidence shows that mapping
prose into typed rules fails repeatedly after constrained decoding. Do not
build a training set from these five variations on one amendment.
