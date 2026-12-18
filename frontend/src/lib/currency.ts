/** Format compact currency values using Indian Rupee notation by default. */
export function formatCompactINR(value: number): string {
  const abs = Math.abs(value)
  const sign = value < 0 ? '-' : ''
  if (abs >= 10_000_000) {
    return `${sign}₹${(abs / 10_000_000).toFixed(2).replace(/\.00$/, '')} Cr`
  }
  if (abs >= 100_000) {
    return `${sign}₹${(abs / 100_000).toFixed(1).replace(/\.0$/, '')}L`
  }
  if (abs >= 1_000) {
    return `${sign}₹${Math.round(abs / 1_000)}k`
  }
  return `${sign}₹${Math.round(abs).toLocaleString('en-IN')}`
}
