# Read-only reviewer brief

Use only when the user or applicable instructions authorize delegation. Otherwise perform the same review in the current agent; do not claim independent evaluation.

Provide the reviewer:

- User requirements/acceptance criteria and intended behavior.
- With a project design owner (see `v-d2-workflow:using-superpowers`): affected screen IDs, design paths/business sections, common-consumer coverage and image status at the exact code snapshot; apply the owner's design review gate.
- Requested mode, exact repository/request identity, context path, head/base/diff-base revision and scope.
- Coverage/exclusions, source read access through the installed Forge CLI and relevant tests already run.
- [Findings contract](references/findings-contract.md) and [domain review routing](references/domain-review.md).

Read all included hunks and the relevant full source, callers and contracts at that revision. For staged work read index blobs, not the unstaged disk file. For remote work use `read-review-source`; never infer MR contents from coordinator cwd. Follow [fixed operations](../gitlab-workflow/references/script-contract.md) through the sibling `scripts/forge.py`. No direct provider CLI/HTTP/MCP/SDK/private imports, credential inspection or bypass. Missing evidence is a limitation.

Stay read-only: no checkout, index/HEAD/worktree changes, dependency install, running remote code, publication or follow-on reviewers. If execution is necessary, report what needs a separately authorized disposable environment.

Trace each candidate from changed code to trigger, caller/guard, expected contract and actual impact. Look for disconfirming evidence before keeping it. A finding count is not a target; zero verified findings is valid. Do not elevate style preferences, speculative scalability or missing tests alone into a functional bug.

Compare requirement, code and the design main body, not just changed Markdown hunks.
Check API timing, response-to-display and input-to-request mapping, action order,
frontend versus backend validation, loading/error and shared-screen effects using
the design owner when the project has one. Report discrepancies without auto-syncing or legitimizing a bug.

Return the contract's verdict, findings, verification and coverage. Keep issue IDs stable, separate location metadata from prose and explain unavailable evidence. An assessment of Approve is prose, not a remote approval. Do not fabricate strengths, fixes, line numbers or checks.

For a local review, return the Vietnamese [local report template](assets/local-review-report-template.md) with its six main sections. Replace descriptive placeholders using actual evidence; remove unused example findings/cases. List only skills read and distinguish checks actually performed from planned verification. The coordinating agent saves this content under the reviewed project root's Git-ignored `reviews/` directory according to the requesting workflow; the delegated reviewer stays read-only. The general/inline comment templates remain for publication drafts.
