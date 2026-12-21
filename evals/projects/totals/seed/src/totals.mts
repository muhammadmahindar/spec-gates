export type Row = { customer: string; item: string; units: number }

export function totals(rows: readonly Readonly<Row>[]): Row[] {
  const result = new Map<string, Row>()
  for (const row of rows) {
    const key = `${row.customer}:${row.item}`
    const current = result.get(key)
    if (current) current.units += row.units
    else result.set(key, { ...row })
  }
  return Array.from(result.values())
}
