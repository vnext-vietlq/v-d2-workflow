---
name: api-design
description: Use when drafting, reconstructing, updating or reviewing API designs (thiết kế API), or when endpoints, request or response fields, permissions, validation, errors or business rules change.
---

# API design

Maintain one business design for each operation in the project's own format. Distinguish intended behavior, machine contract and observed implementation throughout.

## Choose the scope

- **Discover, compare, review:** inspect only. Return discrepancies with file, heading, evidence, affected consumers and unresolved questions. Review the same snapshot as the change.
- **Create, reverse, update:** resolve identity first. Reconstruct from code only when requested. Write only the requested documents. A design request grants no authority to change code, regenerate clients, publish or commit.
- **Sync after implementation:** compare the final behavior and contract again after feedback. Update affected designs within scope. If implementation violates the approved requirement, report a defect and keep the requirement intact.
- **Validate:** run applicable checks below. Report limits and evidence even on success.

## Work through the operation

1. Read project instructions, local contract skill (e.g. `be-api-contract`), documentation index and template. Follow [discovery and synchronization](references/discovery.md). Respect existing paths, language and grouped or legacy designs. For new layouts default to `docs/specs/apis/<tag>/<kebab-operation-id>.md`.
2. Record method, path, operationId and evidence for status. Follow [contract comparison](references/contract-mapping.md). List callers including generated clients, workers and screen sections. Check affected screens with [screen-design](../screen-design/SKILL.md).
3. Use the project template, otherwise [endpoint template](assets/api-design-template.md) and, only if needed, [index template](assets/api-index-template.md). Replace every placeholder. Use confirmed author and dates, preserve original provenance. Mark missing facts and their impact in section 11.
4. Trace [business logic and failures](references/business-logic.md) through permission checks, data effects, response and observable tests. Link common rules rather than copying schemas.
5. Validate and report per operation. Example: a renamed response field affects a list screen and export job. Trace both callers, identify whether the old field remains supported and record the test for each. Passing server tests alone leaves consumer compatibility open.

## Verification

Resolve scripts relative to the installed skills directory. These read-only checks use Python 3.10+.

```text
python -B <skills>/api-design/scripts/validate_api.py DIRECTORY [--contract PATH]
python -B <skills>/using-superpowers/scripts/check_doc_links.py ROOT DIRECTORY
```

Use the first check on default-format directories. It checks numbered headings, operation identities and populated message columns in section 9 error tables. Manually verify exact message keys and localized text against sources. Exit 1 signals errors. Inspect warnings for missing coverage, legacy files and designs outside the contract. With no contract, skip the option and report that comparison was unavailable. Use project tools and manual checks for other formats, schema semantics and links to code.

Report `updated`, `checked-no-change`, `not-applicable` (no API impact), `pending` or `blocked` per affected design, with paths, sections, unresolved differences, checks actually run and missing evidence. A stale affected design or unresolved core contract conflict prevents claiming full synchronization.
