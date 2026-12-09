/**
 * Return dashboard data only when it belongs to the active session.
 */
export function getActiveDashboardResult(token, result) {
  return token && result?.token === token ? result : null;
}
