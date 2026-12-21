package logreader

import "strings"

func IsError(line string) bool {
	return strings.HasPrefix(line, "ERR ")
}
