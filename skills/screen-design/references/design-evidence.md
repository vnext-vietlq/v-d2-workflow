# Design evidence

For genuine Figma exports preserve the frame/node, supplied provenance, mode, state and locale. Reuse project image locations, defaulting to `docs/specs/images/`. Embed only existing files through relative links with descriptive captions. Check rendered previews when available.

Identify application screenshots, design boards and mockups by actual origin. Missing or inaccessible Figma can be recorded explicitly while verified logic is documented. Never substitute a generated image for evidence. Avoid exposing private data. Keep QA captures with their bug reports and follow [qa-bug-report](../../qa-bug-report/SKILL.md) for requested defect tracking.

When UI changes, record whether evidence is current, stale or unavailable. Preserve historical evidence. Do not overwrite a design to match a regression.
