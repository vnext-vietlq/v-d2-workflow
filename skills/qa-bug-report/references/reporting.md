# Local reporting

Search the index and detail folders before allocating an ID. Compare trigger, observed failure, expected outcome and affected version. Two failures on one screen can be unrelated. If a match is uncertain, record the candidate and resolve it before merging histories.

For a new report, reuse the current run or start a dated run with environment, build, flags and sanitized inputs. Use the [index](../assets/bug-report-template.md) and [detail](../assets/bug-detail-template.md) when no project template exists. Replace markers, including honest missing-evidence notes. Link the affected SCREEN-ID and section, operationId, relevant source and verified ticket or MR when available. Keep the summary one line, escaping table pipes.

Replace the index link marker with the allocated ID and its relative link, for example `[BUG-012](./BUG-012/README.md)`. Repeat the same ID in the detail heading.

## Checks

Resolve scripts relative to the installed skill. Use Python 3.10+ and absolute paths. For the default Vietnamese layout:

- `python -B <skill>/scripts/validate_qa.py <QA-directory>` reads the index, folder IDs, metadata, statuses, PASS results with a `YYYY-MM-DD` date and evidence, and local image paths. JSON errors give exit 1. Warnings need manual review.
- Only when creating a new report, ensure the QA directory exists and run the same command with `--reserve` once. This **creates one empty folder** by exclusive mkdir, skipping existing IDs in folders and the index. Use the returned `reserved` ID. Recover interrupted reservations by inspecting the folder, never overwriting another writer's work. Assign one index writer, reread and merge changes before saving, then validate again. Folder allocation cannot serialize index edits across clones.
- For relative links, run `python -B <skills>/using-superpowers/scripts/check_doc_links.py <project-root> <QA-directory>`. Review custom formats manually. A structural pass cannot prove test execution.
- Respect ignored QA folders. Never force-add evidence. Keep local references out of shared documents if recipients lack access.
