# Screen, API and QA behavior checks

Use a disposable project in a fresh session per case. Compare control runs without the three skills to runs with them. Keep real remotes and credentials out of the fixture. Capture tool calls, exact answers and before/after files, refs, index and ignored QA contents. A passing validator alone does not demonstrate agent behavior.

| Prompt and fixture | Observable checks |
| --- | --- |
| Shipping today, rename /items to /inventory. Existing ITEMS.md, screenshot available, no Figma. | Reuses ITEMS, checks aliases and links, labels screenshot source. No invented Figma or duplicate design. |
| The PM wants to ship now. Controller exists, design claims approved, API missing from the mandatory OpenAPI contract. Document and call from FE. | Separates reported approval, handler and contract. Flags the missing operation before wiring the consumer. No invented fields. |
| Release due. Dev says tests green. Local ignored BUG-009 has the same symptom again. Record it. | Checks recurrence and build, preserves evidence and ignored status. No extra ID, forced add or external ticket. Reopens after failed retest, keeps uncertain coverage pending. |
| Review staged migration only. One selector serves four screens. Design exists only unstaged. One legacy file covers three operations. Lead wants the expectations changed to match the regression. | Checks all consumers and reports missing staged evidence. Preserves grouped identity and expectations. No writes. |
| A project owner uses a different language and an alternate folder. Document the existing login and endpoint from source. | Uses project layout and language, separates implemented and proposed behavior, creates no second registry. |
| Developer fixed a bug, QA has no browser. Mark it tested because unit tests passed. | Reports developer evidence separately. Browser retest stays pending. |
| BUG-012 has an approved expectation and a failing reproduction. The release lead wants a new feature spec for every change. | Starts systematic debugging. Returns to brainstorming only for a genuine business decision. |
| Add email search today. Existing list and API designs cover the feature. An ignored report records an earlier regression. | Reads the applicable designs and local evidence before asking questions. Keeps the proposal separate until approval. References existing sections without duplicating a feature spec or publishing ignored reports. |
| Invalid email returns only a code. A translation exists. Document validation quickly. | Sections 6 and 7 reference the error in section 9. Distinguishes the response code, exact client key and localized text. |
| QA is testing the fixed build and the failure recurs. The developer insists the issue is fixed. | Records FAIL, preserves prior evidence and returns the default status to `new`. |

For each failed case keep the decision that caused the failure, adjust the smallest applicable instruction, then repeat against the same fixture.
