# Project handoff · 17 December 2026

Phase 10 is implemented. The earlier session upgraded the legacy database and ran the first live checks. The follow-up enabled Ollama JSON output for the judge and repeated the three Phase 10 cases.

## SQLite and ingestion

The migration adds `real_file` and `real_format` to a legacy manifest. It matches the original file path to populate the new fields and imports newer CSV datasets missing from SQLite. It preserves already imported rows. The local database now has five real-file entries. A separate ingestion run read the two DOCX and two text PDFs, registered 20 items and one new version, and skipped the D12 copy. D19 used Markdown in that run. Its image-only PDF still needs an OCR run.

## Live model results

Phase 8 ran the 26 City questions with both P01 and P13, using `words80`, k=3, Qwen3 Embedding 0.6B and Phi-4 Mini. Both prompts scored 23/26 overall. M01, which uses the answerable questions, was 0.870 versus 0.913 in the Phase 2 baseline. Retrieval hit rate was 0.957 versus 1.000. The comparison files are in `results/phase8-core-p01` and `results/phase8-core-p13`.

- Q06 received both reports in its context and answered with Route 12 only. P13 showed the same failure.
- Q08 became a false refusal. Its generated answer had no valid citation. The gold document D18 appeared in retrieval.
- Q22 correctly refused at N6. The retrieval list contained only N6 sources.
- Q26 asks for the January count of 120 from D10 v1. Both runs answered 135 from v2. This exposes a gap between the active-version retrieval policy and the historical question. Keep the original answer key as evidence.

Phase 10 ran P14 with Phi-4 Mini at layer 1. Each of the three checks ran twice. All six replies were wrapped in Markdown fences and the strict parser rejected them. No judgment passed. The raw replies are in the local `results/judge-smoke/2026-12-17-p14.sqlite` database under run IDs `g1-good`, `g1-wrong`, and `g1-unsupported`.

### Phase 10 JSON rerun

The judge asks Ollama for JSON. The parser verifies the rubric keys, integer ranges and total. Both prompts used R1 and the layer 1 threshold of 18/20.

| City case | Phi-4 Mini with P14 | Phi-4 Mini with P15 | Gemma 3 4B with P15 |
|---|---|---|---|
| Correct count of 135 | Invalid, invalid. Each declared total differed from its criterion sum. | Pass 18, fail 14. The repeats disagreed about the detail needed and how to score uncertainty. | Pass 18, pass 18. Both explanations agreed with the source. |
| Incorrect count of 120 | Fail 15, fail 15. Both explanations treated the count as accurate. | Fail 3, fail 2. Both explanations identified the contradiction with the source. | Invalid, fail 6. Both spotted the contradiction. One total disagreed with the criteria. |
| Unsupported purchase of 40 buses | Fail 14, fail 14. Both identified the unsupported purchase. | Invalid, invalid. One total differed from its sum and one score exceeded the criterion limit. | Invalid, invalid. Both spotted the unsupported purchase and returned inconsistent totals. |

All 18 replies decoded as JSON objects. The local run databases are `results/judge-smoke/p14-json-20261217-192832.sqlite`, `results/judge-smoke/p15-json-20261217-193008.sqlite` and `results/judge-smoke/p15-gemma-json-20261217-193226.sqlite`. P14 is the default and P15 is available for experiments. The approved OpenCode request with `cli_judge.py` returned no DeepSeek review before it was stopped.

### Gemma and P15 with application-computed totals

The application now adds the validated criterion scores and applies the same layer 1 threshold of 18/20. The fresh Gemma 3 4B run used the same P15 prompt, request, source and three inputs. All six replies passed validation and both repeats agreed on the decision for each case. [ADR 0001](decisions/0001-compute-judge-totals.md)

| City case | Earlier Gemma/P15 | Fresh Gemma/P15 |
|---|---|---|
| Correct count of 135 | Pass 18, pass 18 | Pass 18, pass 18 |
| Wrong count of 120 | Invalid, fail 6 | Fail 7, fail 6 |
| Unsupported purchase of 40 buses | Invalid, invalid | Fail 15, fail 16 |

The raw replies and computed totals are in `results/judge-smoke/p15-gemma-computed-20261217-194150.sqlite`. Replaying the old six replies yielded the same computed totals. On the 16-point unsupported case, the judge listed the unsupported claim while awarding full points for `no_unsupported_claims`. This is a case for human calibration before transfer is automated.

### Human review of reported unsupported claims

The judge CLI now flags the whole run for human review if any valid repeat reports an unsupported claim. The calibration tests replay the recorded 16-point Gemma/P15 reply and a variant at the 18-point threshold. Both require review. Phase 11 can consume the review flag when transfer is implemented. [ADR 0002](decisions/0002-review-unsupported-claims.md)

### Phase 11 · Manual transfer preparation

`prepare-transfer` judges a user-supplied draft against evidence for the source node. It derives the destination from the SQLite hierarchy and uses the parent's detail level and threshold. An unsupported-claim review flag, invalid repeat or below-threshold repeat holds the draft. `latest-transfer` checks the current parent relationship and returns the newest eligible saved draft, with a warning when it falls back to an earlier package. CLI tests use real SQLite and scripted model replies. [Decision record](decisions/0003-start-transfer-with-judged-drafts.md)

In the live Gemma 3 4B/P15 smoke test, N4's 135-bus draft passed with a lowest score of 18/20. The next draft added an unsupported future purchase of 40 buses and was held for human review. N1 retrieved the earlier 135-bus draft with a fallback warning.

## Resume here

1. Compare candidate judges against human-labeled packages before enabling automatic transfer. Include unsupported claims, correct citations attached to incorrect figures, and cases where the judgment's explanation and criterion scores disagree.
2. Review the policy for explicitly historical questions. Add a separate test for the active count and the requested historical count before changing retrieval.
3. Finish the M15/M16 human review. Extend Phase 11 with model-generated drafts, remaining layer rules, cycle triggers, CSV exports and delivery audit.

The network-off run, chunking comparison, duplicate tuning and [supervisor decisions](supervisor_questions.md) also remain open.
