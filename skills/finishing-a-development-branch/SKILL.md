---
name: finishing-a-development-branch
description: Use when implementation is complete, all tests pass, and you need to decide how to integrate the current feature branch
---

# Finishing a Development Branch

Include applicable design sync results and outstanding QA retests in the local handoff. Preserve ignored reports and evidence before cleanup.

## Overview

**Core principle:** Verify tests → confirm branch and base → resolve any missing action → execute the user's choice.

**Branch policy:** follow the project's instructions (see [using-git-branches](../using-git-branches/SKILL.md)). When the work stayed on the current branch, for example directly on `main`, and no feature branch was requested, there is nothing to merge or keep: verify tests, report the state, and do not create a branch or open an MR/PR unless the user asks.

**Announce at start:** "I'm using the finishing-a-development-branch skill to complete this work."

## Step 1: Verify Tests

Before saying implementation is complete, when the project has a design owner (see `v-d2-workflow:using-superpowers`) and the change touches a screen or common code with screen consumers, pass its design completion gate.
When that gate applies, verify affected code/design/images travel in the same requested integration snapshot, including ignore/index checks. Re-run doc-sync after conflict resolution that changes behavior. Pending design permits an honest draft/keep-branch status, not a completion claim. Doc-sync itself authorizes no commit, push or merge.

When the change affects screen or API behavior with test cases, run the `v-d2-workflow:testcase-design` validator and check that the test case file and its tests travel in the same snapshot. Show the cases still `Chưa viết` and the `Màn hình` cases not tested yet before offering integration options.

For any requested staging or commit, use [using-git-branches](../using-git-branches/SKILL.md) first; it owns ticket validation and commit scope. Reuse checks that remain valid for the current changes. Confirm the Git hosting provider from project instructions and the git remote; if `frontend-bootstrap.json` exists, use it as a secondary source (`options.gitProvider`). Use the provider's term for the integration: Merge Request (MR) on GitLab, Pull Request (PR) on GitHub. Use the verified remote hostname. Provider selection alone does not authorize any remote action. Do not repeat an approval already given for the same concrete action; ask only for missing scope or base information.

Run the project's full relevant test suite on the current branch. Choose commands with the project's quality gate skills for the touched files (for example `fe-quality-gate`, `be-quality-gate`); without them, use the commands in the project's instructions.

If tests fail, report the failures and stop. Do not offer integration options until the suite is green.

## Step 2: Verify the Current Checkout

Inspect without mutation:

```bash
git status --short --branch
git branch --show-current
git rev-parse --git-dir
git rev-parse --git-common-dir
```

- If the Git directory differs from the common directory, this is a linked worktree. If `v-d2-workflow:using-git-worktrees` created it for this work (it lives under `.worktrees/` or `worktrees/`), continue: after the chosen action completes, remove it from the main checkout with `git worktree remove <path>` and `git worktree prune`, never `--force`. If removal is refused because of files that exist only there, show them and ask. Any other linked worktree belongs to someone else: stop and report, and do not remove, detach, or modify it.
- If the current branch is unnamed, stop and ask how the user wants to preserve the commits.
- If the tree is dirty, list the exact paths and ask how to preserve them. Do not stash, commit, discard, or move them without instruction.

## Step 3: Confirm the Base Branch

Use the base already confirmed when the feature branch was created. If it is not known, ask the user. Do not infer `main`, `master`, `develop`, or the current branch.

Validate the confirmed base before continuing:

```bash
git show-ref --verify --quiet refs/heads/<base-branch>
```

If the base is missing or remote-only, report that state and ask what to do.

## Step 4: Resolve the Action

If the user has already explicitly selected an action and its scope is clear, skip the menu and proceed to that action in step 5. Reuse authorization from this conversation; ask only for missing information needed to execute safely. A request to push alone does not authorize creating a MR or merging.

Otherwise, present the menu below. If project instructions, the git remote, or (when present) `frontend-bootstrap.json` disagree about the provider, resolve it before offering or executing the remote action; never switch providers implicitly.

```text
Implementation complete. What would you like to do?

1. Merge back to <base-branch> locally
2. Push and create a Merge Request (GitLab) / Pull Request (GitHub)
3. Keep the branch as-is (I'll handle it later)

Which option?
```

When the menu is shown, wait for the user's choice. Discarding work is never offered proactively and only happens after an explicit request and confirmation below.

## Step 5: Execute the Choice

### Option 1: Merge Locally

```bash
git checkout <base-branch>
git pull
git merge <feature-branch>
<test command>
```

If checkout, pull, merge, or tests fail, stop and report the exact state. Do not delete the feature branch.

After the merged result passes:

```bash
git branch -d <feature-branch>
```

### Option 2: Push and Create an MR/PR

```bash
git push -u origin <feature-branch>
```

On GitLab, use [gitlab-workflow](../gitlab-workflow/SKILL.md) to prepare the description against the confirmed source/base and repository template, then execute the already authorized creation with an explicit receipt. It owns MR creation; [using-git-branches](../using-git-branches/SKILL.md) continues to own branch/stage/commit policy. The creation script never pushes. If only creation was requested and the source is not published, report `SOURCE_NOT_PUBLISHED` and resolve missing push authorization instead of pushing implicitly.

For Forge operations, agents must use only that skill's [allowlisted functions through `forge.py`](../gitlab-workflow/references/script-contract.md). Never call `glab`, other provider CLIs, curl, HTTP/SDK or provider MCP/connectors directly, or modify/import the wrapper to bypass it. Missing CLI, saved login or supported capability means report and stop that operation; no fallback create command is allowed. The user handles provider CLI login setup. On another provider there is no Forge workflow: push only when authorized, then report that the PR must be opened by the user.

Report push and create results separately, including confirmed request URL or an unknown outcome requiring receipt reconciliation. Never retry a timed-out creation blindly. Keep the local feature branch for review updates; do not delete a request to undo branch drift after creation.

### Option 3: Keep the Branch

Report: `Keeping branch <feature-branch> in the current checkout.`

### Explicit Discard Request

Only enter this path when the user explicitly asks to throw the work away. Show the branch and commits that will be deleted, then require the exact confirmation word `discard`.

After confirmation:

```bash
git checkout <base-branch>
git branch -D <feature-branch>
```

Never delete uncommitted files as part of this workflow.

## Quick Reference

| Option        | Merge | Push | Keep feature branch             |
| ------------- | ----- | ---- | ------------------------------- |
| Merge locally | yes   | no   | no, after merged tests pass     |
| Create MR/PR  | no    | yes  | yes                             |
| Keep as-is    | no    | no   | yes                             |
| Discard       | no    | no   | no, exact confirmation required |

## Common Rationalizations

| Excuse                                  | Reality                                                                  |
| --------------------------------------- | ------------------------------------------------------------------------ |
| "Tests passed earlier"                  | Run them on the exact branch state being integrated.                     |
| "The base is obviously main"            | Only the user decides the base.                                          |
| "They obviously want it merged"         | Use an explicit existing choice; otherwise present the options and wait. |
| "A quick stash will make checkout work" | Stash mutates user state. Ask how to preserve dirty files.               |
| "The push was rejected, so force-push"  | Investigate first; force-push needs explicit authorization.              |
