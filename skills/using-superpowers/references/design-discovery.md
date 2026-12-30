# Design discovery before brainstorming

Read the request, applicable project instructions and existing owners. Start with read-only discovery. Choose the rows whose behavior is affected, including indirect consumers. Skip unrelated documentation for internal refactors.

| Trigger | Read and record |
| --- | --- |
| Screen, navigation, validation, common UI | [screen-design](../../screen-design/SKILL.md), local owner, stable SCREEN-ID, routes, business sections, actions, validation and shared consumers |
| Endpoint or data behavior | [api-design](../../api-design/SKILL.md), method, operationId, approved design, contract, implementation and callers. Trace errors to section 9, including the message key and localized text. |
| Screen or API behavior change, or test cases requested | [testcase-design](../../testcase-design/SKILL.md), affected TC-IDs, test methods, tests not written yet, whether the project uses Playwright, current results and open questions |
| Reported defect, test run or related regression | [qa-bug-report](../../qa-bug-report/SKILL.md), existing index and detail, environment, current status, evidence, expected and actual behavior. Check relevant ignored reports locally. Keep them separate from versioned review evidence. |
| VGate ticket in scope | Use [vgate-workflow](../../vgate-workflow/SKILL.md) for requested ticket access. Preserve the verified issue ID separately from any local BUG-ID. |

1. Compare requirements with code, contract and tests. Separate confirmed behavior, observations, missing evidence and conflicts. A clear regression goes to systematic debugging. Technical uncertainty about the cause alone requires investigation. Bring unresolved expectations, contradictory requirements or a proposed business change to brainstorming.
2. Ask only about decisions that remain open. Show affected sections, intended changes and trade-offs. Keep the proposal in chat or an explicitly requested draft until approval. Preserve approved behavior when code disagrees.
3. After approval, update only authorized design sections using project templates and label planned changes. Reuse these documents as the design. A separate feature spec is useful only for decisions without an owner. Carry IDs, affected consumers, regression cases and pending verification into the plan. Read-only work ends with findings.
4. After implementation and feedback follow the [documentation handoff](documentation.md). Preserve actual QA status until evidence supports a transition. Discovery alone permits no status change, external publication or Git mutation.

For example, adding an email filter to a user list touches query defaults and reset behavior in the screen, matching and validation in the API, and existing search regression cases. If case sensitivity is already specified, do not ask again.
