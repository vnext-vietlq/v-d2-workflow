# Business rules, validation and errors

Follow the request in execution order. Record who can act on which resource, where that rule is enforced, prerequisites, validation order, read/write conditions and result. Describe concurrency checks, transaction boundaries, retry and idempotency only where relevant. Trace timeouts and partial effects through downstream jobs, storage or external calls.

Separate input format, business invariants and access decisions. For each failure, record internal recovery in section 8 and observable status, code, localization and retry behavior in section 9. Confirm codes in the shared error catalogue and source. Never invent a code, expose credentials or paste production data.

Cover success, invalid input, denied access and the important business boundary. Link tests or sanitized evidence. Distinguish planned cases from executed checks. For example, on a version conflict verify the returned code and whether any write occurred.
