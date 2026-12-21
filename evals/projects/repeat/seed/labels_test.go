package labels_test

import (
	"testing"

	"example.org/labels"
)

func TestEmpty(t *testing.T) {
	if !labels.Empty("") || labels.Empty("a") || labels.Empty(" ") || labels.Empty("\x00") {
		t.Fatal("only the empty string is empty")
	}
}
