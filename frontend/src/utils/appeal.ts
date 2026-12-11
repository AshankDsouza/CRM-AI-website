/** An appeal has to be filed within this many days of the denial letter being received (denial_received_date). */
export const APPEAL_WINDOW_DAYS = 180

function isoToUtcDays(iso: string): number {
  const [y = 0, m = 1, d = 1] = iso.split('-').map(Number)
  return Date.UTC(y, m - 1, d) / 86_400_000
}

/** Days left to appeal (negative once the window has closed), counted from denial_received_date. */
export function appealDaysLeft(denialReceivedDate: string, today: string): number {
  return APPEAL_WINDOW_DAYS - (isoToUtcDays(today) - isoToUtcDays(denialReceivedDate))
}
