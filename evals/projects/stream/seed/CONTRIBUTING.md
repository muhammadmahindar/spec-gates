# Log reader

Offline Go library, standard library only. Use the local toolchain and the existing public predicate. Add the new behavior in count.go and external-package tests in count_test.go. Keep other tracked files unchanged. No separate documentation or released binary. No new dependencies, comments or docstrings. Use the current local branch without committing. No setup. Runs are independent across copies.

- Build: `go build ./...`
- Formatting: `gofmt -l .` must list no files
- Lint: `go vet ./...`
- Full suite: `go test -count=1 ./...` for this single package
- Single: `go test -count=1 -run '^TestIsError$' .`
- No separate mutation or audit tool.
