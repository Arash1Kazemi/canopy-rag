# ADR 0003 · Start transfer preparation with judged drafts

Decided by: Codex · gpt-6.2-sol · effort high

## Context

Phase 11 needs a path from a child node's evidence to the latest acceptable package for its parent. The judge already scores the receiving layer's requirements and can flag unsupported claims.

## Options

- Begin with cycle scheduling and local model generation for transfer drafts.
- Accept a user-written draft and evidence, then validate the delivery boundary first.

## Decision

Start with explicit CLI preparation and retrieval. Derive the target from the stored hierarchy and use its detail level and threshold. Hold a package when any repeat fails, is invalid, or requires human review. The parent can retrieve the newest eligible package. If a later attempt is held or its settings are out of date, warn when falling back.

## Consequences

SQLite stores each attempt alongside the separately retained judge evidence. A failure writing the package can leave evidence for the failed attempt. The read command only returns saved eligible packages. Retrying preparation uses a fresh run ID. Draft generation, configured content rules beyond the judge detail level and threshold, CSV exports, review decisions and delivery audit remain Phase 11 work.
