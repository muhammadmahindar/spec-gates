package logreader_test

import (
	"strings"
	"testing"

	"example.org/logreader"
)

func TestCount(t *testing.T) {
	n, err := logreader.CountErrors(strings.NewReader("ERR broken\nINFO ready\n"))
	if n != 1 || err != nil {
		t.Errorf("got %d, %v", n, err)
	}
}
