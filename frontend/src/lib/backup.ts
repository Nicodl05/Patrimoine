/** State of the automatic backup, as served by GET /api/backup/status. */
export interface BackupStatus {
  enabled: boolean;
  reason: null | 'no_passphrase' | 'passphrase_too_short' | 'demo' | 'folder_not_writable';
  last_success_at: string | null;
  last_error: string | null;
  retention_days: number;
}

const STALE_AFTER_MS = 48 * 60 * 60 * 1000;

/** True when the last successful backup is more than 48 hours old. */
export function isStale(lastSuccessAt: string | null, now = Date.now()): boolean {
  return lastSuccessAt !== null && now - Date.parse(lastSuccessAt) > STALE_AFTER_MS;
}
