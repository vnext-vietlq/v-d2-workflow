# Business rules, validation and errors

Follow the request in execution order. Record who can act on which resource, where that rule is enforced, prerequisites, validation order, read/write conditions and result. Describe concurrency checks, transaction boundaries, retry and idempotency only where relevant. Trace timeouts and partial effects through downstream jobs, storage or external calls.

Separate input format, business invariants and access decisions. For each failure, record internal recovery in section 8 and observable status, code, localization and retry behavior in section 9. Confirm codes in the shared error catalogue and source. Never invent a code, expose credentials or paste production data.

Keep the client error catalogue in section 9. Reference its code from logic and validation in sections 6–7. For each error record the actual response field names, HTTP status, error code, message key, exact text per supported locale (including interpolation variables), trigger, client handling and source. Trace the handler, error mapper, client fallback and locale files. If the server only returns an error code, identify which key and message the client derives. If the server supplies text directly without a key, mark the key inapplicable with evidence. Put unresolved values in section 11 and mark them unverified in the row. Never guess a translation.

Illustrative mapping only: a response containing only `errorCode=INVALID_EMAIL` can map in the client to `validation.email` and Vietnamese text “Email không hợp lệ”. Only the code travels over HTTP in this example.

Cover success, invalid input, denied access and the important business boundary. Link tests or sanitized evidence. Distinguish planned cases from executed checks. For example, on a version conflict verify the returned code and whether any write occurred.
