# Screen, API and QA handoff

Select applicable skills only. Resolve direct instructions, project rules and local owners before defaults. Reuse existing paths, templates, language, author conventions and identifiers. For a new author field use verified repository identity per [using-git-branches](../../using-git-branches/SKILL.md) when available. Preserve original authors. Never invent dates, identities, test results or approval.

| Change | Before work | After work |
| --- | --- | --- |
| Screen or shared UI | [screen-design](../../screen-design/SKILL.md) resolves IDs, sections, routes and affected consumers. | Compare final behavior, field mappings, actions and states to the approved baseline. |
| API behavior | [api-design](../../api-design/SKILL.md) resolves operations, requirements, contract and consumers. | Check fields, errors and permissions against implementation and clients, including affected screens. |
| Screen or API behavior in planned work, or behavior with existing test cases | [testcase-design](../../testcase-design/SKILL.md) creates or updates the cases, lists affected TC-IDs, including shared consumers, and the test method of each. | Compare the cases with the final behavior, update approved deltas and reset affected results. Run the validator and list the `UT` and `Playwright` cases still `Chưa viết`. |
| Reported defect or QA run | [qa-bug-report](../../qa-bug-report/SKILL.md) resolves reports and evidence. | Separate developer verification from QA retest. Respect ignored paths and publication scope. |

During brainstorming and planning, follow [design discovery](design-discovery.md), link existing sections and describe deltas. For execution assign one writer per shared document. Derive regression tests from approved expectations and reproduce the reported failure. Check impacted consumers even if the owner file did not change.

During review compare requirement, design, test cases, code and tests at the selected snapshot. Inspect unchanged relevant content. Classify defects separately from documentation drift. After feedback recheck the final state before finishing. Existing test case files that cover the change must be updated or checked with no change before completion. Report affected IDs, sections, changes or reasons for no change, verification and unresolved gaps. Unresolved discrepancies prevent claiming synchronization. A missing document in a project with no documentation requirement does not by itself require creation.

Review, analysis and listing stay read-only. Update existing documents only within authorized scope or applicable project sync rules. Design work alone authorizes no implementation. Creating a local report never publishes a ticket, creates an MR or authorizes Git changes. Reference a verified target in a requested MR or ticket only if recipients can access the material and disclosure is authorized.

**A passing document script is not proof of content.** Scripts check layout, identity, filler and links. Before reporting a document done, read each affected section and compare its statements with the requirement, code and tests, then name what you compared. Resolve or explain every filler warning.

For inline relative links and ATX headings use `python -B <skills>/using-superpowers/scripts/check_doc_links.py ROOT DIRECTORY` with absolute paths from the reviewed snapshot. The script skips network and root-relative URLs, code examples and reference-style links. Check renderer-specific anchors and excluded forms manually. A missing link is evidence to inspect, never a reason to create an empty target.
