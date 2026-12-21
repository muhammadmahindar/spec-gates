package logreader

import "io"

func CountErrors(r io.Reader) (int, error) {
	var buf [8192]byte
	var prefix [len("ERR ")]byte
	used, count := 0, 0
	for {
		n, err := r.Read(buf[:])
		for _, b := range buf[:n] {
			if b == '\n' {
				if IsError(string(prefix[:used])) {
					count++
				}
				used = 0
			} else if used < len(prefix) {
				prefix[used] = b
				used++
			}
		}
		if err == io.EOF {
			if used != 0 && IsError(string(prefix[:used])) {
				count++
			}
			return count, nil
		}
		if err != nil {
			return count, err
		}
	}
}
