# ADR 0002 · Review reported unsupported claims

Decided by: Codex · gpt-6.2-sol · effort high

## Context

Gemma reported an unsupported purchase while awarding full points for the criterion that checks for unsupported claims. A threshold score alone can miss this disagreement.

## Options

- Use the threshold score as the only signal.
- Report the need for human review whenever a valid repeat lists an unsupported claim.

## Decision

Flag the judge run for human review if any valid repeat reports a nonblank unsupported claim. Keep the recorded score outcome and repeatability based on the rubric so earlier runs remain comparable. Show the review requirement in the judge CLI.

## Consequences

The flag is derived from the evidence already stored for each repeat. Phase 11 can use it to hold a proposed transfer. Reviewer assignment and transfer approval belong to that workflow.
