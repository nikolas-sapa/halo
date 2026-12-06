# Settlement rule diagnostic

Stock Ministral scored four of six executable receipts in
`settlement_pilot.py`. A keyword rule written against the six notices
scored five, and a fixed rule scored three. The model was the local
Ministral 3 8B Q4_K_M checkpoint with constrained JSON and seed 42.
It missed a refund that removes commission and a cap that applies per item.
For all three methods, the exact-rule count matched the receipt count.

The notices are authored pairs about rounding, refunds, and caps. Each
reference calculation matched its hand-checked receipt, and substituting
the other notice's rule failed all six checks. The keyword score does not
measure transfer because the rule was written against these notices.

Keep Modal credits for a candidate with an independent test set. To
reopen this one, collect fee specifications from different processors,
derive receipts independently, and freeze the rules and prompts before
scoring unseen processors. Six authored cases are too few for a training
decision.

## Application fee refunds

`settlement_refund_transfer.py` checks seven scenarios against published
Square and Stripe rules. Square contributes a proportional application fee
by default and allows an explicit override, including zero. Stripe
destination charges retain the application fee by default and can return
it with both refund flags set. The check concerns the application fee,
not the processor's own fee.

Local Ministral with constrained JSON got six of seven right. It missed
Square's explicit zero override. Always retaining the fee and always
returning it proportionally each got three right. The reference passed all
seven cases and deliberate changes to its fee modes failed all seven.
No payment API was called.

The fixed defaults are negative controls. A processor-specific rule got
seven of seven when given the processor and request fields. The diagnostic
parses those fields from its own fixed request templates; it does not
measure general prose parsing or transfer to a third processor. Park
settlement fee extraction and keep Modal credits for a task with a stronger
baseline gap.
