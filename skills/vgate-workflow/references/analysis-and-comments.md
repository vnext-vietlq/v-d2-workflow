# Investigate and draft within scope

Record provider, instance, project ID/identifier, issue ID/URL, fetch time, journal IDs/authors/timestamps and coverage. For code evidence record repository, branch, commit and relevant working-tree differences. An equal numeric ID in two systems does not imply the same issue.

For a bug: extract expected/actual behavior and reproduction conditions; follow affected code and contracts; distinguish a demonstrated root cause from a hypothesis. Read-only analysis does not authorize adding instrumentation, changing files, running side-effecting tests or applying fixes. If implementation is separately requested, use the repository workflow and verify the actual change.

For a task: extract scope, acceptance criteria, dependencies, edge cases and unresolved requirements. If the user asks for a plan, reuse the existing source-of-truth plan/tasks and writing-plans workflow. Do not silently turn a ticket request into implementation.

Draft with: target/provenance; relevant verified findings; proposed action and supporting evidence; actual tests performed; remaining uncertainty/questions. Use the requested language and instance markup. No invented reproduction, test pass, fix status, journal ID or note link. Avoid unnecessary quoting of private data.

Before an authorized publication, compare relevant recent journals and code state against the draft; edited or deleted evidence may invalidate it. Confirm missing/conflicting target or scope only when necessary. Existing explicit publication authorization is sufficient; do not request approval twice. Render and inspect exact final text before passing a body file. Never interpolate ticket text into a shell command.

Multi-source example: a Backlog bug references VGate #1234. Keep two evidence sets and drafts. Reading the second issue requires a resolved configured provider/instance; publishing on one does not authorize publishing on the other. A private journal must not flow into a public comment merely because it is relevant.

Action walkthroughs:

| Request/state                                  | Expected actions                                                                                                                         |
| ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Analyze issue 1234 with only VGate enabled     | Resolve project; GET issue/context; inspect relevant code; report evidence. No PUT, branch or commit.                                    |
| Draft a note                                   | Same necessary reads; create/review local draft; no publication.                                                                         |
| Publish the approved findings to resolved 1234 | Recheck evidence; exact body file; actor and baseline GETs; durable receipt; one notes-only PUT.                                         |
| Both enabled, ambiguous #1234                  | Clarify provider before any server probe.                                                                                                |
| PUT timed out                                  | Retain intent; GET-only reconciliation. Report uncertainty and candidates; no fallback transport/resend.                                 |
| HTTP 204 then readback failure                 | Report acknowledgement, absent journal ID and failed verification; do not report the PUT as failed.                                      |
| Same actor/body candidate after unknown PUT    | Report observed candidate without attributing it to this attempt. New attempt needs explicit authorization acknowledging duplicate risk. |
