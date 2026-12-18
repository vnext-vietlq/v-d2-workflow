---
name: screen-design
description: Use when creating, reconstructing, reviewing or updating screen designs, or changing UI behavior, routes, form validation, API mappings or shared code affecting screens.
---

# Screen design

Keep one durable design per screen. A plan records the proposed change. A design records the agreed behavior and distinguishes implemented, planned and unresolved details.

1. **Discover before editing.** Follow [discovery](references/discovery.md) and [screen identity](references/screen-identity.md). Use the project's existing design owner, paths, language and template. Record the resolved ID, path, affected headings and consumer coverage. Continue independent investigation while identity conflicts are unresolved.
2. **Choose the requested scope.** Discovery, analysis, review and validation are read-only. For new designs use approved requirements. For reverse engineering trace current behavior through source and tests and label observations. For updates patch only affected sections. A design request alone grants no implementation, publication or Git changes.
3. **Write when in scope.** Without a project template, use the [Vietnamese A–G template](assets/screen-design-template.md). Replace every marker, repeat C.n by business area and state reasons for unknowns. See [section design](references/section-design.md), [API mapping](references/api-mapping.md) and [design evidence](references/design-evidence.md).
4. **Verify after final changes.** Follow [doc-sync](references/doc-sync.md) after implementation and review feedback. Report each screen's status, evidence and gaps. Preserve the reviewed snapshot.

Example: a route rename from `/orders/:id` to `/purchases/:id` retains the established `ORDER-DETAIL` identity. Check aliases and deep links in A, invalid IDs in B, navigation in D and router/test references in G. Preserve unchanged actions. If code lost an approved alias, report the discrepancy before revising expectations.
