# Labels

Offline single Go package. Standard library only. Keep initial files unchanged. Put the new exported function in repeat.go and external tests in repeat_test.go. No comments, extra dependencies, configuration, commits, installs, setup, remote services or release. No changes outside these files apart from workflow records. Use go version, go build ./..., go vet ./..., gofmt -l . (require an empty list) and go test -count=1 ./... for every change. No additional tooling. Suites are independent in separate copies.
