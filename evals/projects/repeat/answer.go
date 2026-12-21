package labels

func FirstRepeat(labels []string) (int, int) {
	seen := make(map[string]int)
	for i, s := range labels {
		if first, ok := seen[s]; ok {
			return first, i
		}
		seen[s] = i
	}
	return -1, -1
}
