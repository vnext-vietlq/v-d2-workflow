# Close a VGate issue with actual time and merge request

Same script, configuration and safety rules as the rest of this skill ([configuration](./configuration-and-api.md), [contract](./script-contract.md)). Closing changes a shared ticket and logs time under the user's account: run it only when the user asked to close this ticket in this conversation.

```text
python -B <installed-skill>/scripts/vgate.py close-issue ID --hours H --activity-id N --mr-url URL [--spent-on YYYY-MM-DD] [--time-comment TEXT] [--status-id N] [--done-ratio 0..100] --receipt ABSOLUTE
```

1. Gather real values, never guess:
   - `time activities` for `--activity-id` (e.g. 19 Code, 9 Implement, 20 Test, 29 Review Code).
   - `time list ID` to see what is already logged, so hours are not double counted.
   - `--hours`: the actual time worked, from the user (≤24, two decimals). Do not copy the estimate.
   - `--spent-on`: the day the work was done (defaults to today).
   - `--mr-url`: the real Merge Request URL (`https://host/group/project/merge_requests/N`), taken from `gitlab-workflow` output or the user.
2. Show the user the exact hours, activity, date, comment and MR URL and get a clear yes. Reuse earlier approval only for the same values.
3. Run with a **new** external absolute receipt path.
4. Fields written, and nothing else: time entry (`issue_id`, `hours`, `activity_id`, `spent_on`, `comments`) and issue update (`status_id` = the status named `Close`, `done_ratio` = 100, custom field named `Merge Request` = MR URL). The field ID is read from the issue, not hardcoded; if the issue has no `Merge Request` field the command stops before any write. An already-closed issue is refused.
5. Outcome `closed` returns `data.time_entry_id` and a readback `data.verified` (status, done ratio, spent hours, MR field). `rejected` (exit 8) or `unknown` (exit 9) with `time_entry_id` set means the time entry exists: do **not** log time again; inspect with `context` and `time list`, then ask the user. Time and close are two requests, so a failure between them is not rolled back.
