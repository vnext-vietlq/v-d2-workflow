# Findings contract

This is the single review output contract for both review entrypoints and the reviewer brief. Runtime/templates retain the existing enums:

| Severity  | Use                                                                  |
| --------- | -------------------------------------------------------------------- |
| Critical  | Broken functionality, security issue or data loss requiring a fix    |
| Important | Substantial correctness, feature, error-handling or verification gap |
| Minor     | Non-blocking improvement supported by evidence                       |

Use `Need Changes` for blocking findings, `Suggestions` for non-blocking improvements, `Approve` only with sufficient evidence and no blocking finding, or `Insufficient Evidence` when missing evidence prevents a verdict. Zero findings is valid and does not automatically mean approval. These are Markdown assessments, never provider approval/request-change actions.

Each finding includes stable ID, severity, title, concrete trigger/incorrect behavior, user or system impact, evidence from exact source/caller/contract, and a minimal useful suggestion when supported. Do not invent a fix to fill a field. Keep path, old/new side and line/range in separate position metadata. A general finding without a valid diff line uses a null line and an explicit reason; do not invent inline coordinates.

Before retaining a candidate:

1. Verify the behavior is introduced or exposed by this scope and matters under a supported input/state.
2. Inspect relevant caller, guard, type/API contract and tests for counterevidence.
3. Separate a confirmed defect from a question, missing evidence, preference or optional improvement.
4. Deduplicate against existing feedback and other findings.

Report reviewed scope/revision, requirements, findings, actual checks/results, checks not run and coverage/limitations. Distinguish CI results at the reviewed SHA from tests run by the agent. Complete collection is not complete analysis. Binary/truncated/missing source and unexamined paths remain explicit. Do not claim behavior from a diff alone when it depends on unavailable source.
