# Discovery

Read applicable AGENTS.md / CLAUDE.md and scoped instructions, then project design rules such as `fe-project-conventions/references/detail-design.md`. Use those rules for identity, shared component ownership, templates and completion checks. Reuse existing project locations. Default to `docs/specs/screens/<SCREEN-ID>.md` only when no convention exists.

Find designs by business name, route, aliases, localized labels, navigation and source entrypoints. Inspect filesystem including untracked and ignored files for collisions before writing. Compare Git index/tree inventories for case-only duplicates. For review, separately identify what exists at the selected revision. Report a missing tracked baseline even if an ignored local copy exists.

Trace shared component imports, providers, form schemas, API consumers and indirect routes. Record affected screens and unresolved consumers. Read requirements, current designs, open decisions and relevant plans. Keep one writer per screen, with separate tasks returning heading-specific changes for sequential application.
