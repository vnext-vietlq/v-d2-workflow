# Domain review routing

Review changed behavior and relevant consumers. The domain rules live in the project's own owner skills, not here: open only the owners the change touches, and do not copy their checklists or apply a stack the project did not select.

- **Frontend changes:** the project's frontend owner skills (for example `fe-*` skills such as `fe-project-conventions`, `fe-testing`, `fe-security-gate`, `fe-quality-gate`), chosen by what the diff touches: query/mutation, form, i18n, store, router, UI, tests.
- **Backend changes:** the project's backend owner skills (for example `be-*` skills such as an API-contract, data, auth, jobs, storage or quality-gate skill), chosen the same way.
- **Project rules:** the project's instructions (`AGENTS.md`, `CLAUDE.md` or equivalent), in particular its data, security and money rules. When the diff touches permission checks, money and rounding, migrations or revisions, job cancel/retry, secrets in logs or responses, API contract changes, or untrusted document content, read the owner skill for it and compare against those rules.
- **Screens:** behavior on a screen, and common code with screen consumers, also requires the project's design owner when it has one (see `v-d2-workflow:using-superpowers`). Read its baseline at the reviewed code snapshot and compare business sections, API mappings, actions, frontend validation and design status against requirements. Technical owners do not replace that consistency check.

If the project has no owner skill for a touched area, say so in the coverage section and review against the project's instructions and the requirements alone.

## Review procedure (run in order before any verdict)

1. Read this file and the owner skills for what the change touches. Do not review from the diff alone.
2. Mechanical scan of the diff against the selected owners' rules. Do not invent house-style rules that no owner skill or project instruction states.
3. Duplicate-code pass (required, not optional):
   - List every new component, hook, constant, long class string, type, helper and message key in the diff.
   - Search for the same thing in shared code, in sibling modules or screens, inside the same change, and in logic copied by hand.
   - Search by name and by a distinctive string or expression, then open the existing file before saying it already exists.
   - Classify each hit: verbatim copy, near duplicate (same structure, small differences), or similar-looking but intentionally different. Do not report the third kind as a defect; state the difference.
   - Report file and line in the diff, the existing code to reuse (path and line), and whether to reuse it or extend the shared code. List the places searched that had no match.
4. For a screen or module ported from legacy code, check wording, error mapping, empty, error and loading states, and what closing does.
5. Verify every claim about a test, lint rule or CI result by finding the file or the result. If it cannot be found, write "not verified" and keep it out of a comment that will be posted.
6. Then check simplification and efficiency. Give one verdict and post one comment with a checked / not-checked list; do not post findings in pieces.

Follow requirements and contracts before personal preferences. Trace inputs, transformations, rendering and failure paths through the applicable owner. Check accessibility and user interaction, state lifetime, asynchronous races, routing and API boundaries when the change touches them. Existing owner rules remain the source of truth.
