# Human Review

Human review is required for claiming linguistic, factual, response-quality, translation,
or safety verification. Automated checks cannot substitute for it.

## Review scopes

- `linguistic`: natural Somali, grammar, spelling, orthography, punctuation, and
  dialect/register accuracy.
- `factual`: correctness of claims, explanations, calculations, and reasoning.
- `response_quality`: instruction adherence, usefulness, completeness, clarity, and tone.
- `translation_quality`: bilingual adequacy, fidelity, terminology, and meaning
  preservation.
- `safety`: responsible handling of sensitive or safety-related content.

## Recording review

When a real review is completed, update the record's `verification` object:

- `status: "human_reviewed"`
- non-empty `review_scope`
- `reviewed_at` as an RFC 3339 timestamp with timezone
- optional `notes`

Do not add review scope or timestamps for `unverified` or `automated_checked` records.
Do not invent reviewer identities or claim review coverage that did not happen.

## Reviewer workflow

1. Review records against the relevant scope rubric.
2. Record issues or rejection reasons in the review notes/workflow.
3. Correct or quarantine records that fail review.
4. Mark `human_reviewed` only after completed review.
5. Report review counts from actual review logs.

The pilot must measure real review capacity before large-scale collection begins.
