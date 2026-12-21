package labels_test

import (
	"fmt"
	"slices"
	"testing"

	"example.org/labels"
)

func expectPair(t *testing.T, input []string, first, second int) {
	t.Helper()
	original := slices.Clone(input)
	a, b := labels.FirstRepeat(input)
	if a != first || b != second || !slices.Equal(input, original) {
		t.Fatalf("got %d,%d expected %d,%d", a, b, first, second)
	}
}

func TestMissing(t *testing.T) {
	expectPair(t, nil, -1, -1)
	expectPair(t, []string{""}, -1, -1)
	expectPair(t, []string{"a", "A", "a ", ""}, -1, -1)
}

func TestEarliest(t *testing.T) {
	expectPair(t, []string{"a", "b", "c", "b", "a"}, 1, 3)
	expectPair(t, []string{"q", "q", "q"}, 0, 1)
}

func TestExact(t *testing.T) {
	expectPair(t, []string{"", "\x00", ""}, 0, 2)
	expectPair(t, []string{"\xff", "\xfe", "\xff"}, 0, 2)
	expectPair(t, []string{"é", "e\u0301", "é"}, 0, 2)
}

func TestLarge(t *testing.T) {
	input := make([]string, 50001)
	for i := range input {
		input[i] = fmt.Sprint(i)
	}
	input[50000] = input[1547]
	expectPair(t, input, 1547, 50000)
}
