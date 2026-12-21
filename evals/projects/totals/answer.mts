export type Row = { customer: string; item: string; units: number }

export function totals(rows: readonly Readonly<Row>[]): Row[] {
  const result = new Map<string, Row>()
  for (const row of rows) {
    const key = JSON.stringify([row.customer, row.item])
    const current = result.get(key)
    if (current) current.units += row.units
    else result.set(key, { customer: row.customer, item: row.item, units: row.units })
  }
  return Array.from(result.values())
}
