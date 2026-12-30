---
name: using-git-branches
description: Use when suggesting or creating branches, drafting commit messages, staging scoped changes, or committing work with exact Backlog/VGate ticket IDs.
---

# Branches and commits

Use this workflow for branch suggestions/creation, commit message drafts, staging and commits. Inspect repository instructions, templates, hooks, commitlint, current refs and recent history first. Distinguish written rules, enforced rules and observed habits; never assume Git Flow, develop, hooks or Conventional Commits are configured.

## Project branch policy

Read the project's branch policy (`AGENTS.md`, `CLAUDE.md` or equivalent) first. Check the current branch. Only suggest, create or switch branches when requested or required by the project. In detached HEAD, establish the intended base and named branch before mutation. Commit, push, merge and MR/PR creation each require their own request. Plan execution settles branch and commit permission once, before the first edit, with the [branch guard](../subagent-driven-development/references/branch-guard.md).

- **Commit only, no project branch requirement:** Stay on the current branch even if its name lacks the ticket or references a different ticket. Do not suggest, create, rename or switch branches. Use the verified ticket for the staged work in the commit subject. Skip branch preparation below.
- **Branch requested or required by project:** Apply branch preparation below within the authorized scope. A request for a name alone is read-only.

## Choose the requested action

- Suggestions and message drafts are read-only, even when unstaged/untracked files exist. A generic example does not require a staged diff; label placeholders as non-executable.
- Create a branch, stage or commit only within the user's requested scope. Existing authorization persists; do not ask again just to repeat permission.
- Push, remote repository creation, MR creation and merge are separate actions requiring their own authorization.
- Follow applicable repository instructions. Run Git directly with argument arrays when scripting; preserve exact porcelain output and report missing tools or execution failures.
- Ask only for facts that change correctness or scope: unresolved ticket ID, conflicting branch name, unknown base, unrelated staged work. Reasonable type/wording choices do not require approval.

## Ticket references

For any task linked to Backlog or VGate, **include its verified ticket reference in the commit subject**. Preserve the exact Backlog key, including project prefix and case. For VGate (Redmine), use `vgate-id-{id}` from the positive numeric issue ID, e.g. `fix/vgate-id-1234-login` and `fix: [vgate-id-1234] correct login`. Never invent a project-key prefix or send this Git label to the API. Obtain identity from the request, an unambiguous configured ticket URL or verified information. For multi-provider work, retain both references when the commit addresses both providers. No connector is needed when the ID is already clear; use one only when its capability is requested and access permits it.

If a ticket is known to exist but its ID is missing/conflicting, ask before branch creation or commit. Drafts may use `<TICKET-ID>`, explicitly marked as a placeholder. Without a ticket, do not invent one or demand one. For multiple tickets, each commit contains only the IDs it actually addresses, and all IDs when it addresses several.

## Branch preparation (requested or required only)

For ticket-linked work, include the primary verified ticket in the branch name. Use the user's scope to identify the primary ticket when there are several. Resolve an invalid name or conflicting ticket before switching. Never rename an existing branch or rewrite history.

Allowed prefixes: **feat/, fix/, hotfix/, docs/, refactor/, test/, chore/**. Do not use codex/ or feature/. Keep descriptions short, English lowercase kebab-case; preserve ticket IDs exactly.

```text
With ticket:    <prefix>/<TICKET-ID>-<short-description>
Without ticket: <prefix>/<short-description>
```

Continue an existing branch when it belongs to the same task and satisfies the ticket rule. Create a new branch only when requested or required. Use a base already specified/established for that work; otherwise ask with real refs. Do not infer a base from origin/HEAD alone.

Validate syntax with `git check-ref-format --branch <name>`, then inspect local and remote-tracking name collisions. Check worktree ownership before switching. Do not overwrite an existing branch, remove another worktree, or silently choose a suffix. A collision may be the same task: clarify whether to continue it. Local refs may be stale; do not fetch unless needed and authorized.

Unrelated dirty files are not a requirement to clean the tree. Preserve their contents and staging; if a switch would overwrite or mix work, stop that operation and resolve the specific conflict. Never automatically stash, discard, reset, amend or rewrite history.

## Commit scope and message

Read status (including untracked paths), staged diff and unstaged diff before staging. Separate task changes from pre-existing work. Use selected paths, or reviewed partial hunks for mixed files; never default to `git add .`, force-add ignored files, or include secrets/debug artifacts.

If the index already contains unrelated work, do not commit it or change its staging. Resolve the intended scope with the user. One coherent fix and its tests may be one commit; independent concerns should be split into independently reviewable, verifiable commits. Do not attach a ticket to unrelated changes.

Derive the type and message from the final staged diff. Respect actual commitlint/configuration; if tooling conflicts with required ticket IDs, report and propose the smallest adjustment, never remove the ID or bypass checks. Where no stricter convention exists:

```text
<type>[(scope)]: [<TICKET-ID>] <summary>
<type>[(scope)]: <summary>
```

Use feat for new behavior, fix for defects (including hotfix branches), docs for documentation, refactor for restructuring without behavior change, test for tests, chore for maintenance. Other commit types such as build/ci/perf/style/revert require repository support; branch prefixes remain the seven above. Scope is optional unless repository tooling says otherwise. Prefer the requested language, otherwise the repository's established language, or English when mixed.

Use a concrete action-oriented summary, no trailing period. Aim for a full header of at most 72 characters unless the repository specifies another limit; shorten the description, never the ticket ID. Body/footer are optional and must explain supported reasons/impact. Do not invent test results, breaking changes, signatures, Co-authored-by trailers or automatic ticket-closing keywords.

## Author identity

Read `git config user.name` and `git config user.email` for this repository. Use this identity for creator fields. Before committing, compare the name and email from both `git var GIT_AUTHOR_IDENT` and `git var GIT_COMMITTER_IDENT` with the configured values, ignoring the timestamp and timezone. Environment overrides can change either identity. If a value is missing, a probe fails or either identity differs, report the discrepancy and stop before committing. Never guess, edit configuration or override identity via flags or environment variables.

Keep the Git user as the sole author. Omit automatic co-author and generated-by trailers. Follow repository and platform requirements for AI disclosure in the required location, including MR or PR descriptions. Disclosure does not change Git authorship.

## Execute and verify

Before a commit, verify the commit ticket references and any applicable branch policy, exact staged scope, `git diff --cached --check`, and applicable quality gates. Reuse still-valid evidence; rerun only when changes or unresolved risks require it. If there is nothing to commit, report it without an empty commit.

Let hooks run normally; never use --no-verify or disable checks. Distinguish code failures, hook failures, identity/signing problems, filesystem permissions and sandbox/runner errors. Do not silently edit Git configuration. If a hook modifies files or a commit fails, inspect status and both diffs again before retrying; do not stage all hook changes automatically.

After success, inspect the actual commit hash, author and committer, subject (including ticket IDs), changed files and remaining status. A successful scoped commit can leave unrelated work uncommitted. Report:

```text
Branch | Ticket IDs (or none) | Hash/message (or draft only)
Checks actually run | Remaining changes | Push status
```

## Hosting and further guidance

Determine the Git hosting provider from project instructions and the git remote; if `frontend-bootstrap.json` exists, use it as a secondary source (`options.gitProvider`). Use the provider's own terms: Merge Request (MR) for GitLab, Pull Request (PR) for GitHub. Use the verified remote hostname instead of guessing a URL. Resolve missing or conflicting identity before remote actions. Never put credentials into a tracked configuration file.

Provider choice does not select a base branch, configure a remote, create a repository, authorize push or publish an MR/PR. For GitLab, use [gitlab-workflow](../gitlab-workflow/SKILL.md) when that workflow is requested; its supported-host and function-allowlist rules apply to Forge operations. No Forge workflow is installed for other providers: report that limitation instead of calling a provider CLI directly. This skill continues to govern local Git actions and does not duplicate that workflow.

Read [examples and verification cases](references/branch-and-commit.md) for ticket examples and behavioral evaluation. Mutation tests belong only in a disposable repository, never real project history.
