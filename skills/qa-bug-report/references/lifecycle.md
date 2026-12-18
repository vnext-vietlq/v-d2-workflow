# State transitions

| Observation | Đã fix | Đã test |
| --- | --- | --- |
| New or reopened | ☐ Chưa | ☐ Chưa |
| Verified developer change, awaiting QA | ☑ Đã fix | ☐ Chưa |
| Successful QA reproduction check on fixed build | ☑ Đã fix | ☑ Đã test |

Mark a developer fix only with evidence of the actual change and its checks. Record the date, affected files or real revision, MR if known, and remaining risks. Preserve local changes without inventing a commit. Recheck impacted screen/API designs. A fix restoring approved behavior can leave design unchanged.

A blocked check stays pending. For a failed retest record FAIL, reopen both flags when updating, preserve prior evidence and link repeat observations. Do not overwrite a disagreement between index and detail based on timestamp alone. Resolve it using the build and test history. Local changes never imply closing an external issue.
