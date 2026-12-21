package logreader_test

import (
	"testing"

	"example.org/logreader"
)

func TestIsError(t *testing.T) {
	for line, want := range map[string]bool{
		"ERR ":     true,
		"ERR a":    true,
		"err a":    false,
		"ERR":      false,
		" ER R":    false,
		" ERR a":   false,
		"INFO":     false,
		"ERR\tbad": false,
		"":         false,
	} {
		if got := logreader.IsError(line); got != want {
			t.Errorf("IsError(%q) = %v; want %v", line, got, want)
		}
	}
}
