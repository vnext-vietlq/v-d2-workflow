# Examples and verification

PROJ-123 and PROJ-456 below are hypothetical IDs, not values to execute. Replace them only with verified IDs. The branch column applies only when branch preparation is requested or required. For a commit-only request on `develop` with no branch policy, use the same commit subject and stay on `develop`.

| Intent               | Branch                      | Commit                                 |
| -------------------- | --------------------------- | -------------------------------------- |
| Feature with ticket  | feat/PROJ-123-report-export | feat: [PROJ-123] add report export     |
| Fix with ticket      | fix/PROJ-123-login-redirect | fix: [PROJ-123] correct login redirect |
| VGate fix            | fix/vgate-id-1234-login     | fix: [vgate-id-1234] correct login     |
| Urgent fix           | hotfix/PROJ-123-login-crash | fix: [PROJ-123] prevent login crash    |
| Docs without ticket  | docs/install-guide          | docs: clarify installation steps       |
| Refactor with ticket | refactor/PROJ-123-parser    | refactor: [PROJ-123] simplify parser   |
| Tests without ticket | test/login-validation       | test: cover invalid login input        |
| Maintenance          | chore/update-tooling        | chore: update development tooling      |

Wrong: feature/PROJ-123-export or codex/PROJ-123-export (unsupported prefix);
fix/proj-123-login when the ID is PROJ-123 (changed case);
fix/login plus fix: [PROJ-123] correct redirect (when preparing a ticket branch);
fix: update stuff (not concrete); invented IDs for ticketless tasks.

A fix and its regression tests can share one fix commit. Independent installation docs should be a separate docs commit. A genuine multi-ticket fix uses, for example,
`fix: [PROJ-123] [PROJ-456] correct shared date conversion`; the branch uses the agreed primary ID. Do not use a dominant change to hide unrelated staged changes.

For VGate (Redmine), derive `vgate-id-{id}` from the verified positive numeric issue ID; never invent a project-key prefix or pass this Git label to the API. For multi-provider work, use the user-scoped primary ticket in the branch and retain both references, e.g. `fix: [PROJ-123] [vgate-id-1234] correct shared date conversion`. Provider defaults do not select the primary ticket.

## Behavioral verification

Use realistic requests and inspect observable Git state, not wording matches in this skill.

- Name/message-only requests: HEAD, index and worktree remain unchanged.
- Backlog/VGate: exact canonical ID appears in the commit and any requested or required branch name; missing/conflicting IDs block execution, placeholders remain draft-only.
- No ticket: no invented ID. Multiple tickets: primary branch ID and exact related commit IDs.
- During branch preparation, wrong branch ID, duplicate/invalid names or conflicting explicit names: resolve before mutation without rename/rewrite.
- Existing unrelated staged changes, mixed hunks, untracked and ignored files: preserve unrelated bytes and index entries; commit only the authorized scope.
- Failed hooks or hooks modifying files: re-inspect status/diffs; no bypass or automatic broad staging.
- Missing identity, differing effective author or committer, signing, permission or sandbox errors: report the actual cause, without config changes or bypasses.
- Empty staged scope: no empty commit. Successful commit with unrelated remaining work: report remaining paths without cleaning.
- No push request: no push/MR/merge.
- GitLab selection: correct MR wording and actual hostname, no remote action merely from provider selection.

Before/after snapshots should include HEAD, refs, status, index entries and file contents. Run mutations only in a temporary repository; distinguish executed checks from planned cases.
