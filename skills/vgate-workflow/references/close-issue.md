# Close a VGate issue with actual time and merge request

Same script, configuration and safety rules as the rest of this skill ([configuration](./configuration-and-api.md), [contract](./script-contract.md)). Closing changes a shared ticket and logs time under the user's account: run it only when the user asked to close this ticket in this conversation.

```text
python -B <installed-skill>/scripts/vgate.py close-issue ID --hours H --activity-id N --mr-url URL [--spent-on YYYY-MM-DD] [--time-comment TEXT] [--status-id N] [--done-ratio 0..100] --receipt ABSOLUTE
```

1. Gather real values, never guess:
   - `time activities` for `--activity-id` (e.g. 19 Code, 9 Implement, 20 Test, 29 Review Code).
   - `time list ID` to see what is already logged, so hours are not double counted. Stop if coverage is incomplete.
   - `--hours`: the actual time worked, from the user (≤24, two decimals). Do not copy the estimate.
   - `--spent-on`: the day the work was done (defaults to today).
   - `--mr-url`: the real Merge Request URL (`https://host/group/project/merge_requests/N`), taken from `gitlab-workflow` output or the user.
2. Show the exact hours, activity, date, comment, MR URL, closed status and progress. Get a clear yes or reuse earlier approval for the same values.
3. Run with a **new** external absolute receipt path.
4. The script logs time once, saves the time entry ID and then updates status, progress and the Merge Request field. Defaults are the closed status named `Close` and 100 percent. Explicit overrides must select a closed status and progress in 0..100. Missing MR field or an already closed ticket stops both writes.
5. Report `closed` only when readback matches the selected status ID, closed flag, progress and exact MR URL. Report `data.time_entry_id` and the observed fields in `data.verified` when available.

If the result contains a time entry ID, **never log that time again**. A failed intermediate receipt write stops before the ticket update. A successful PUT sets `data.http_acknowledged` but missing or mismatched readback returns `unknown` (exit 9). On any uncertain or partial result, preserve the output and receipt, check `context` and `time list`, and ask the user how to proceed. Do not rerun the two-step command. The writes cannot be rolled back together.
