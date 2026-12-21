import { totals, type Row } from './totals.mts'

export function report(rows: readonly Readonly<Row>[]) {
  return totals(rows).map(({ customer, item, units }) => [customer, item, units])
}
