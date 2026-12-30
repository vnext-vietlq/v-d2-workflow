# The Branch Guard

Shared by v-d2-workflow:subagent-driven-development and
v-d2-workflow:executing-plans. Follow it in Setup, before the first edit:
every task commits on the branch you are on.

Run `git branch --show-current`. Then check two answers in the project's
instructions, your human partner's messages and the ledger: which branch this
work goes on, and whether you may commit.

| Situation | Do |
|-----------|-----|
| The branch is `main`, `master` or one the project protects, and nobody said where this work goes | Ask the question below and wait |
| Any other branch, and commits are not authorized | Ask only whether you may commit each task |
| Both answers are already given | Follow them without asking again |
| No branch name (detached HEAD) | Stop and ask which branch to use |

Ask once, in one message:

> Đang ở nhánh `main`. Bạn muốn tạo nhánh `<suggested-name>` cho plan này hay
> làm thẳng trên `main`? Và mình có được commit sau mỗi task không?

Create the branch only after they choose it, following
v-d2-workflow:using-git-branches. Record the answer in the ledger:

`Branch: <name>, commits authorized: yes (<their words or the project rule>)`

This question belongs to Setup. Once it is answered, run the plan without
asking again, including fix rounds and after a compaction.

If they decline commits, make none. Task reviews and the ledger work on commit
ranges, so say that and ask whether to use a separate branch with commits or
to stop here.

| Excuse | Reality |
|--------|---------|
| "They said implement it, and the repo is on main, so main is fine" | The request is to do the work, not where to put it. Ask. |
| "The plan has commit steps and they approved the plan" | Those steps say "only when authorized". Approving the plan is not that authorization. |
| "The skill tells me to run without stopping" | That starts at Task 1. This comes before it. |
