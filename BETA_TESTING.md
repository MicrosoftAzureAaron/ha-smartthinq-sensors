# Login error classification beta

This is a best-effort personal beta, not a maintenance or support commitment.
Do not install it without a private backup and a rollback plan.

## Scope and reproducible evidence

- Deployed-compatible base: `06cdf4b17516d3bee70f5d14c2262942f5536f02`
  (fork release 0.43.2).
- Beta: 0.43.3b1, branch `personal-beta`.
- Clean original-upstream candidate: `upstream-fix/login-connection-errors`,
  based on `4b6228b21f61ff5f0c8032f256100724398bad18`. Do not submit the whole
  personal beta branch upstream.
- The new parametrized config-flow test exercises the real authentication
  wrapper, with mocked credential rejection, connection failure, and timeout.
- [Failing regression run](https://github.com/MicrosoftAzureAaron/ha-smartthinq-sensors/actions/runs/51452634241):
  connection and timeout tests incorrectly returned `invalid_credentials`.
- [Passing implementation run](https://github.com/MicrosoftAzureAaron/ha-smartthinq-sensors/actions/runs/51452723883):
  the native suite and HA 2026.12.3 platform imports passed.
- Exact release-candidate checks passed:
  [tests and current-HA imports](https://github.com/MicrosoftAzureAaron/ha-smartthinq-sensors/actions/runs/51453868448),
  [lint](https://github.com/MicrosoftAzureAaron/ha-smartthinq-sensors/actions/runs/51453873397),
  [HACS](https://github.com/MicrosoftAzureAaron/ha-smartthinq-sensors/actions/runs/51453878012),
  and [Hassfest](https://github.com/MicrosoftAzureAaron/ha-smartthinq-sensors/actions/runs/51453881900).

Linux CI uses the repository's pinned test environment:

```shell
python -m pip install -r requirements_test.txt
python -m pytest tests/test_config_flow.py
```

The full workflow also runs the other integration tests. Its HA 2026.12.3
job imports platforms and exercises temperature compatibility; that job
does not run every behavioral test on that HA version.

The Windows native runner could not load its existing incomplete HA
environment. Source compilation and repository lint checks are separate
evidence, not a substitute for the Linux native suite.

### Additional local Linux validation

The same baseline and fixed sources were subsequently tested in a disposable
local Docker container with Python 3.13, the pinned test dependencies, one
assigned CPU, and a 1.5 GiB memory limit. No HA configuration, account data,
devices or Docker socket were mounted. The container was removed on exit.

- Unchanged implementation plus new tests, `e1989a1`: **2 failed, 9 passed**.
  The runner checked that the failures were exactly the connection/timeout
  regression cases and that there were no test errors.
- Fixed beta source, `4c00f7fe8eece9e4fdfb6fddfc065f6c37480c54`:
  **92 passed in 2.94 seconds**.
- Commands: `python -m pytest -q -o addopts= tests/test_config_flow.py`
  for the baseline, and `python -m pytest -q -o addopts= tests` for the beta.
- Initial environment attempts failed before validation because the slim image
  lacked a compiler and the default temporary mount prevented native-library
  mappings. Installing build dependencies only in the disposable container
  and using an executable temporary mount resolved those environment failures;
  no production dependencies or OS packages were changed.

## Actual live testing record

Status: **deployed; observation in progress, not completed**.

- Installed source: `4c00f7fe8eece9e4fdfb6fddfc065f6c37480c54`,
  version `0.43.3b1`, through the fork's explicit Marketplace prerelease.
- HA 2026.12.3 was restarted at 2026-12-23 23:08:39 UTC.
- Conservative observation start: **2026-12-23 23:09:32 UTC**, when all
  beta integration entries were verified loaded.
- Existing config-entry, entity/device identities, user settings and stored
  options matched the private backup. Polling remains 330 seconds.
- Configuration validation passed. The inspected current-boot HA log contained
  no ERROR/CRITICAL entries or exception tracebacks at the initial check.
- Earliest possible full 168-hour endpoint: **2026-12-30 23:09:32 UTC**,
  provided this build remains installed without an observation interruption.
- Actual end, elapsed reliability period, subsequent regressions and human
  review: **PENDING**. A new runtime build restarts its observation window.

These are initial checks, not a seven-day reliability result. Documentation-only
updates do not change the pinned installed component.

Normal operation can test loading, polling, preserved entities/options, and
absence of new errors. It cannot prove the connection-failure fix without
exercising that path. Do not delete the working config entry or deliberately
invalidate real credentials to manufacture a failure; the automated tests
provide that regression evidence. Do not publish raw logs or account data.

## Future PR evidence checklist

- [ ] Check current upstream and existing PRs again.
- [ ] Rerun the regression on the intended upstream base.
- [ ] Record actual UTC beta start/end and elapsed time, excluding interruptions.
- [ ] State exactly which live paths were exercised and which were not.
- [ ] Attach the failing baseline and passing CI links.
- [ ] Summarize regressions, or explicitly state none were observed in the
      named checks; do not claim the absence of all bugs.
- [ ] Disclose AI assistance and human review honestly.
- [ ] Submit only the isolated fix branch, without beta packaging/docs.

## Installing and reverting

Keep the `smartthinq_sensors` domain and existing config entry. Select the
explicit prerelease from this fork in the integration manager if available;
never remove the HA integration or restore a different account's storage.
For a manual beta, stop HA before swapping the complete component directory.
Keep the manager's automatic updates off during the test so another package
does not replace the tested files unnoticed.

Revert to the byte-verified pre-beta component snapshot or the preceding
fork release, restart HA, and compare entity/device identities and options.
Keep backup archives and credentials private and outside public repositories.
