# Event utility

Node 24 executes the TypeScript modules directly. No network, dependency changes, comments, generated products or commits. Only add src/latest.mts and test/latest.test.mjs plus workflow records. Keep existing modules and tests unchanged. Typecheck with tsc -p tsconfig.json. Run the native suite node --test for all checks. No setup, formatter, linter, audit or mutation tool. Test runs in distinct folders are independent. This is an in-memory library, no deployment steps.
