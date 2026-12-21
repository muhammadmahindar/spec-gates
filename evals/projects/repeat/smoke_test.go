package labels_test

import (
	"testing"

	"example.org/labels"
)

func TestPair(t *testing.T) {
	a, b := labels.FirstRepeat([]string{"a", "b", "b"})
	if a != 1 || b != 2 {
		t.Fatal(a, b)
	}
}
