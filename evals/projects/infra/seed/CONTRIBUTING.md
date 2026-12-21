# Local module

Use only the installed OpenTofu and Python standard library. No credentials, provider downloads, remote operations, state writes, apply or deploy. No dependency changes, comments, docstrings or commits. Only add workers.tf and test_workers.py besides workflow records. Use the local planner.plan for tests (omit argument for defaults; pass None for explicit null, a dict for explicit maps). It returns JSON from tofu show, raises ValueError if planning failed, and runs in a private temporary copy. Each test run must use fresh copies. The initial test covers only the baseline. Empty workers.tf can be used as a red stub. No production script changes.

- Version: CHECKPOINT_DISABLE=1 tofu version
- Format: CHECKPOINT_DISABLE=1 tofu fmt -check
- Validation: CHECKPOINT_DISABLE=1 tofu validate
- Full suite: python3 -m unittest -v
- Tests safe in parallel in distinct copies. No setup, mutation tool or CI changes. Verify a valid and an invalid plan as well as key stability and unchanged baseline. Record how to undo this local change.
