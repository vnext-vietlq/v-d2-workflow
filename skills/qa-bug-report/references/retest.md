# Retest

Verify that the environment contains the fix. Repeat the original steps with equivalent data, check the expected result and relevant neighboring behavior, and record the date, build, steps, outcome and limitations.

- UI: retest in the target browser or application with after-fix evidence as required by the project. Developer unit tests alone leave browser QA pending.
- API or worker: use authorized integration checks and sanitized responses or job results. Preserve failure paths and permission boundaries.
- If the environment, access or safe data is unavailable, record BLOCKED and identify the missing prerequisite. Never turn partial coverage into PASS.

Keep only the current attempt in the re-test section. On FAIL return to `new` and retain the failure details. When a new fix is verified, archive that failure under a separate level-two history heading and reset the current outcome. Only a dated PASS permits `close`. Report evidence actually observed and tests skipped.
