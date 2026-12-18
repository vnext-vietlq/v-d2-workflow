# State transitions

Use one lowercase `Status` value. Preserve the bug ID, original evidence and dated change history.

| From | To | Required observation |
| --- | --- | --- |
| Initial report | `new` | Reproduction details or explicit investigation gap |
| `new` | `fixed` | Developer change verified, awaiting QA |
| `fixed` | `testing` | QA started on a build containing the change |
| `testing` | `close` | Dated PASS with evidence for the original failure |
| `testing` | `new` | Record FAIL and the observed regression |
| `new` | `cancel` | Confirmed cancellation with reason, e.g. verified duplicate and its canonical BUG ID |

Mark a developer fix only with evidence of the actual change and its checks. Record the date, affected files or real revision, MR if known, and remaining risks. Preserve local changes without inventing a commit. Recheck impacted screen/API designs. A fix restoring approved behavior can leave design unchanged.

A blocked check retains its current status. Confirm a recurrence on the affected build before reopening a closed report as `new`. Keep previous attempts in the history when a new fix cycle starts. Resolve disagreements between index and detail using the build and test history. Local changes never imply closing an external issue.

For an existing project using `Đã fix` and `Đã test`, keep its two columns until migration is requested. Both unchecked represent a new or reopened report. Only the first checked means a fix awaits QA or testing is underway. Both checked require a dated PASS. Never infer cancellation from checkboxes. Record the distinction in history and avoid mixing formats in a single report.
