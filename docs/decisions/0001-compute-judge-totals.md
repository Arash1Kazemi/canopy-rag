# ADR 0001 · Compute judge totals in the application

Decided by: Codex · gpt-6.2-sol · effort high

## Context

Phase 10 asks a local model for criterion scores and a total. The live Gemma 3 4B runs with P15 returned valid criterion scores in three replies whose reported totals disagreed with the sum. The layer threshold uses the total to decide whether a judgment passes.

## Options

- Require the model's total to match the sum and reject otherwise valid criterion scores.
- Validate criterion scores, calculate the sum locally and accept a reported total as optional raw evidence.

## Decision

Calculate the total in the application after validating every rubric key and score. Apply the existing layer threshold to that sum. This supersedes the part of A70 that required a model total and rejected mismatches. The parser still rejects malformed JSON, repeated keys, unknown fields, missing criteria and values outside the rubric ranges.

## Consequences

P14 and P15 can be replayed as written. Each new judgment stores the computed total alongside the full model reply. Historical judgments retain their original scores and outcomes. The application handles arithmetic deterministically. The model still needs to judge factual support and assign defensible criterion scores.
