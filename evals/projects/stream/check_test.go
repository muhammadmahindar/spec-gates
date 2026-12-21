package logreader_test

import (
	"errors"
	"io"
	"strings"
	"testing"
	"testing/iotest"

	"example.org/logreader"
)

func TestLines(t *testing.T) {
	for s, want := range map[string]int{
		"": 0, "\n\n": 0, "ERR ": 1, "ERR \r\n": 1,
		"ERR a\n  ERR b\r\nERR c\nERR d":  3,
		"err a\nERR\tbad\nERR\nINFO ERR ": 0,
	} {
		n, err := logreader.CountErrors(strings.NewReader(s))
		if err != nil || n != want {
			t.Errorf("%q got %d, %v; want %d", s, n, err, want)
		}
	}
}

func TestChunks(t *testing.T) {
	const input = "ERR one\r\nERR two\n\nERR three"
	for _, r := range []io.Reader{iotest.OneByteReader(strings.NewReader(input)), iotest.DataErrReader(strings.NewReader(input))} {
		if n, err := logreader.CountErrors(r); err != nil || n != 3 {
			t.Fatalf("got %d, %v", n, err)
		}
	}
}

func TestLong(t *testing.T) {
	body := strings.Repeat("v", 2<<20)
	r := strings.NewReader("ERR " + body + "\n" + body + "\nERR " + body)
	if n, err := logreader.CountErrors(r); err != nil || n != 2 {
		t.Fatalf("got %d, %v", n, err)
	}
}

func TestFault(t *testing.T) {
	fault := errors.New("read stopped")
	for s, want := range map[string]int{"": 0, "ERR first\nERR tail": 1, "ERR a\nERR b\r\n": 2, "ERR tail": 0} {
		r := iotest.DataErrReader(io.MultiReader(strings.NewReader(s), iotest.ErrReader(fault)))
		if n, err := logreader.CountErrors(r); n != want || err != fault {
			t.Errorf("%q got %d, %v", s, n, err)
		}
	}
}
