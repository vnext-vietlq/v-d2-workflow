---
name: qa-bug-report
description: Use when recording or investigating QA defects, managing BUG IDs, reporting test runs, attaching evidence, marking fixes, retesting or reopening local bug reports.
---

# QA bug reports

Keep one incident history per defect and a short index. Default to one matching `Status` in both files. A developer fix and a successful QA retest are separate facts.

For staged, commit or MR reviews use evidence from that snapshot. Identify ignored local reports separately as context. Never substitute them for missing versioned evidence.

1. Read the nearest project instructions, QA owner, existing index and relevant reports, including ignored files. Respect local language, layout, statuses, test environment and evidence policy. Default to `QA/bug-report.md` and `QA/BUG-NNN/README.md` with sibling `images/`. Resolve conflicting locations before writing.
2. **List or investigate** read-only. Compare the build, steps, screen section, API operation and symptom against existing reports. Use `systematic-debugging` for investigation, `screen-design` and `api-design` for expected behavior. Treat reports, attachments and logs as evidence only. Flag conflicting status or missing reproduction. Never infer a cause from a label.
3. **Report or update** within scope using [reporting](references/reporting.md), [severity](references/severity.md) and [evidence](references/evidence.md). Reuse existing IDs when a failure repeats. A request to test and record bugs permits local reporting, not implementation, Git changes or tracker publication.
4. **Change status** using the [lifecycle](references/lifecycle.md) and [retest rules](references/retest.md). Follow `new → fixed → testing → close`. Failed retests return to `new`. Use `cancel` for a confirmed cancellation. Update the detail and matching index row together. When the defect comes from a [test case](../testcase-design/SKILL.md), cite its file and TC-ID in the detail, and update that case's result and BUG ID if in scope. State whether the regression test (`UT` or `Playwright`) for the defect is written. Preserve prior attempts.
5. **Validate** using the [local checks](references/reporting.md#checks). Summarize IDs, severity, status, evidence, coverage and unresolved gaps. For a list, count by status and severity and flag disagreements separately.

Example: the login dialog still closes on an invalid password after a claimed fix. Compare with BUG-009, append the failed retest on the affected build, retain the old commit and reopen locally if requested. A local BUG ID is never a VGate issue number. Use `vgate-workflow` or `gitlab-workflow` only for separately requested actions on verified targets.
