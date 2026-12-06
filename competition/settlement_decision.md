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
