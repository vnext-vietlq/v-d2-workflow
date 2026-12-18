# Compare approved design, contract and implementation

For each operation record the requirement, machine definition and actual handler/test evidence side by side. A documented proposal may be absent from OpenAPI. An operation in OpenAPI can still have no handler. Confirm status independently.

- Compare method, path parameters, security, request location, required vs nullable, defaults, type, limits, enum, pagination, response media type, status and error bodies.
- Resolve schemas with project tools. Check omitted fields, explicit null, empty values and compatibility of generated clients. Inspect callers for caches, validation, display, localization and fallback behavior.
- For drift, identify the outdated layer using the approved requirement. Keep uncertain decisions open. Never retrofit a design to silence a failing check.
- The helper reads JSON paths or a limited indentation-based YAML subset with direct block mappings and scalar operation IDs. Inline YAML, aliases, external references, escaped keys and nested schemas require independent verification. It does not fetch references. Grouped IDs are inventoried without claiming route matches.
- Compare the changed contract with the project's validation or generation results only when such operations are authorized. Report any skipped checks.
