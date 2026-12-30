---
name: testcase-design
description: Use when writing, reviewing or updating test cases (viết test case, kịch bản kiểm thử) for a screen, API or feature, when deciding whether a case belongs in unit tests, Playwright or manual screen testing, or when a code or requirement change affects existing test cases.
---

# Test case design

Keep one durable Markdown test case file per screen or API operation. Test cases state approved behavior. Code that disagrees with them is a defect, never a reason to rewrite the expectation.

**Required** when planned work changes screen or API behavior: create the file if it is missing. For a small change without a plan, update the cases that already exist. Internal refactors, documentation and tooling need no new cases.

1. **Find the source and existing cases.** Read project instructions, then the approved design: [screen-design](../screen-design/SKILL.md) sections B, C, D and F, or [api-design](../api-design/SKILL.md) operations. Without a design use the approved requirement and report the missing design. Reuse the project's test case location and format. Default to `docs/specs/testcases/<SCREEN-ID>.md`, or `<kebab-operation-id>.md` for an API without a screen. Reuse the design's existing ID.
2. **Derive cases.** Select the applicable items in [test viewpoints](references/viewpoints.md), then add business rules, permission combinations, data linkage and failure flows from the design. Group related checks into one executable case with one concrete input and one definitive outcome. Split different inputs into separate cases.
3. **Choose the test method** for every case using the table below.
4. **Write** with the [template](assets/testcase-template.md) in Vietnamese unless the project uses another language. Link each case to its design section in `Ghi chú`. When the source does not state a rule, add the question to `Cần xác nhận` and write the case after it is answered.
5. **Check and report.** For the default format run the commands below with the project ROOT and test case DIRECTORY. Report cases added, changed and retired, unresolved questions, and the [written-test reminder](#remind-about-tests-not-written).

```text
python -B <skills>/testcase-design/scripts/validate_testcases.py ROOT DIRECTORY
python -B <skills>/using-superpowers/scripts/check_doc_links.py ROOT DIRECTORY
```

Discovery and review are read-only. A request for test cases grants no permission to write test code, install tools, record bugs or change Git.

## Choose the test method

Take the first row that can prove the expected result. A project testing skill (for example `fe-testing`) takes precedence.

| `Cách test` | The result can be proven by | Typical cases |
| --- | --- | --- |
| `UT` | A function, component or handler without the running app | Validation, boundaries, calculation, format, data mapping, enable and permission conditions |
| `Playwright` | A real browser with an outcome code can assert | Main flow, navigation, reload and Back, save then reload, API error or timeout, double submit, two tabs |
| `Màn hình` | A person or the real environment | Comparison with Figma, Vietnamese IME, paste from Excel, opening a downloaded file, real external integration |

- Prove each behavior once. With ten validation rules in `UT`, one `Playwright` case confirms that the form shows an error and sends no request.
- A case that needs two methods is two cases, each with its own expected result.

### When the project has no Playwright

Look for a statement in the project instructions, then for `playwright.config.*` or a Playwright dependency.

| Found | Do |
| --- | --- |
| Playwright is set up | Use the `Playwright` method |
| Instructions say the project does not use it | Use `Màn hình` for browser cases. Do not ask again. |
| Neither | Tell your human partner that Playwright is not set up, list the cases that need it, and ask whether the project uses it |

- **They answer no:** add this line to the project instructions file (`AGENTS.md` or `CLAUDE.md`, whichever the project maintains), change those cases to `Màn hình`, and report both edits:
  `- Playwright: dự án không sử dụng. Test case cần trình duyệt ghi là "Màn hình".`
- **They answer yes:** keep the cases as `Playwright` and `Chưa viết`. Propose the setup as separate work. Install nothing without their approval.
- **No answer yet:** keep `Playwright` and `Chưa viết`, and put the question in `Cần xác nhận`.

## Remind about tests not written

`Test tự động` states whether the test exists:

| Value | Meaning |
| --- | --- |
| `Chưa viết` | `UT` or `Playwright` case without a test yet |
| `` `path/to/file.test.ts` `` | The test that proves this case, relative to the project root |
| `—` | `Màn hình` case |

The test names its case, for example `test('LOGIN TC-004: 7 characters shows the length error')`, so the validator can match them. Set the path only after opening that file and checking that the test asserts the expected result: the validator sees the name, not the assertion. End every report that creates, changes or implements test cases with this block, using the validator's `unwritten` and `screen_pending` lists:

```markdown
**Test chưa viết**
- UT: TC-002, TC-005
- Playwright: TC-007
**Chưa test trên màn hình:** TC-009
```

Write `không còn` for an empty line. Work that implements a case is complete when its test is written and passing. If your human partner chooses to postpone one, keep `Chưa viết`, record their reason in `Ghi chú` and keep listing it.

## IDs and results

IDs run `TC-001`, `TC-002` within a file. They are permanent: new cases take the next number, and existing cases keep theirs when rows move.

| `Kết quả` | Evidence |
| --- | --- |
| `Untested` | Not run against the current behavior |
| `Pass` | The case ran and met the expectation. `UT` and `Playwright` need a written test. |
| `Fail` | The case ran on finished code and missed the expectation. A planned RED run is not a `Fail`. Record it with [qa-bug-report](../qa-bug-report/SKILL.md) and put the plain `BUG-NNN` in `Bug`. |
| `Blocked` | It could not run. `Ghi chú` names the missing prerequisite. |
| `Bỏ` | The behavior was removed. The row stays with the reason and its ID is never reused. |

A passing `UT` does not replace a QA retest of a reported bug.

## Update cases when code changes

List affected cases before coding and compare again after the final code and review feedback. For shared code include every consuming screen's file.

| Change | Test cases |
| --- | --- |
| Approved behavior changed | Update the design, then the affected cases. Set their result to `Untested`, and `Test tự động` to `Chưa viết` until the test asserts the new behavior. |
| Behavior added | Add cases with new IDs |
| Behavior removed | Set `Bỏ` with the reason |
| Bug fixed, requirement unchanged | Keep the expectation and set the result to `Untested`. Add a case if none catches the bug. |
| Refactor, same behavior | Keep the content. Rerun linked tests and report "đã kiểm tra, không đổi". |
| Code differs from the approved design | Keep the case and report a defect, or ask when the requirement is unclear |
| Test file moved or renamed | Update its path in `Test tự động` |

Edit only affected rows and keep every other result. Record each content change or result reset in `Lịch sử thay đổi` with the date, IDs, reason and previous result.

Example: the password minimum changes from 8 to 10. Update section C, change the boundary cases TC-004 and TC-005, reset both to `Untested` and `Chưa viết`, and log their previous `Pass`. TC-001 for a successful login keeps its result unless its test data used an 8-character password.
