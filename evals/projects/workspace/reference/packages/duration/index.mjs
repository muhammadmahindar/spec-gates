export function minutesLabel(minutes) {
  return String(minutes) + 'm'
}

export function elapsed(seconds) {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor(seconds / 60) % 60
  const s = seconds % 60
  return [h, String(m).padStart(2, '0'), String(s).padStart(2, '0')].join(':')
}
