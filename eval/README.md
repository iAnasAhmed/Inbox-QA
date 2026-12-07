# Answered-ask evaluation

Run the smoke test from the project root.

    python eval/dev/check_answered_ask_runner.py

Run an evaluation after independent labeling and freezing.

    python eval/score_answered_ask.py path/to/gold.json path/to/predictions.json --gold-sha256 HASH

Gold and predictions are JSON arrays keyed by a unique case ID. A gold row contains id, language, channel, messages with local IDs, applicablePolicyIds and label. Label pass when the response addresses every actionable question, partial when it addresses some, and fail when it addresses none. Use unknown for insufficient evidence and not_applicable when there is no actionable ask. Annotators should see the eligible transcript and facts and record labels independently before resolving disagreements.

A prediction row contains id and review. Review uses the same four-dimension synthetic-replay-v1 schema as the offline demo. A missing prediction, null review, unknown or not_applicable answered-ask status, or invalid review is an abstention. The evaluator rejects references outside the supplied transcript and policy IDs. A citation does not establish that a price claim follows from the cited fact. Audit invented prices separately before applying the pilot gate.

Coverage is answered predictions divided by cases with pass, partial or fail gold labels. Abstentions count as missed predictions for recall and F1. Macro-F1 averages classes with positive gold support. Inspect class counts and slices before interpreting a small sample. The runner prints the exact gold file hash and can enforce a hash recorded at freeze time. It does not generate predictions or independently label the holdout.
