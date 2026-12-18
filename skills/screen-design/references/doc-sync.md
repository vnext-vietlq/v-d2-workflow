# Synchronization and checks

Compare requirements, implementation, tests and affected designs at the same snapshot. Use the staged index for staged review, the selected commit for revision review and current worktree for local changes. Include unchanged sections affected indirectly. Separate implementation defects, stale documentation and unconfirmed decisions. Keep approved expectations when a defect remains. Patch authorized design deltas after final code and feedback, including links and image status. Never bump dates or version for a no-change check.

For the default format, substitute the installed skills directory, repository ROOT and screen DIRECTORY. Run against the selected snapshot only.

```text
python -B <skills>/screen-design/scripts/validate_screen.py DIRECTORY
python -B <skills>/using-superpowers/scripts/check_doc_links.py ROOT DIRECTORY
```

The first command checks flat Markdown files excluding README, default ID rules, A–G order, template markers, a populated `Route:` field or Route table and unique C.n headings. Missing Figma mention yields a warning. `--structure-only` skips route, Figma and C.n checks. For incompatible formats follow the project's equivalent checks. Review anchors, actual field mappings, UI behavior and image provenance manually. Report checks skipped and why.

| Result | Evidence |
|---|---|
| updated | ID, path, headings changed, final behavior and verification |
| checked-no-change | Sections examined and why descriptions and evidence still apply |
| not-applicable | Consumer search establishing no screen impact |
| pending | Missing evidence, stale design or outstanding authorized work |
| blocked | Identity conflict or unresolved core behavioral discrepancy |

Include image changes versus checks and coverage limits. Missing required designs cannot count as not-applicable. Pending or blocked items prevent a claim of full completion.
