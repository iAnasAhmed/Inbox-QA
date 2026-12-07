# Synthetic labeling pack

Give each bilingual reviewer cases.json and a separate copy of their assigned CSV. Reviewer A labels all 100 cases. Reviewer B independently labels the 34 assigned cases. Each reviewer should see only their own labels until both submissions are complete. Use the label definitions in the evaluation README. Preserve case IDs and transcript text.

Compare the submitted labels on the overlap. After discussion, record the agreed label for each disagreement in a separate id,label CSV. Run from the project root.

    python eval/holdout/freeze.py labels-a.csv labels-b.csv gold.json --adjudicated resolutions.csv

Omit the last option if there are no disagreements. Keep the resulting gold file and printed SHA-256 with the evaluation record. Supply the scorer with transcript inputs without gold labels. Keep these cases and their families out of development and tuning. This pack was authored in the implementation chat and includes paired variants and translated scenario families. Treat it as a synthetic benchmark with correlated cases and reserve a separate evaluator-authored set for independent accuracy claims.
