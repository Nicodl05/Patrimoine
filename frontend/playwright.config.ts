import { defineConfig, devices } from '@playwright/test';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { STATE } from './e2e/paths';

const PORT = 8765;
const REAL_PORT = 8766;

// Always throwaway databases: the run never touches any other data.
const dataDir = mkdtempSync(join(tmpdir(), 'foyer-e2e-'));
const realDataDir = mkdtempSync(join(tmpdir(), 'foyer-e2e-real-'));
const staticDir = process.env.FOYER_STATIC_DIR ?? fileURLToPath(new URL('./dist', import.meta.url));

function server(port: number, demo: '0' | '1', dir: string, before = '') {
  return {
    command: `${before}cd ../backend && exec uv run uvicorn foyer.main:app --host 127.0.0.1 --port ${port} --no-access-log`,
    url: `http://127.0.0.1:${port}/health`,
    reuseExistingServer: false,
    env: { FOYER_DEMO: demo, FOYER_DATA_DIR: dir, FOYER_STATIC_DIR: staticDir },
    timeout: 120_000,
    gracefulShutdown: { signal: 'SIGTERM' as const, timeout: 10_000 },
  };
}

export default defineConfig({
  testDir: './e2e',
  forbidOnly: Boolean(process.env.CI),
  reporter: 'list',
  // One database for the whole run.
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${PORT}`, locale: 'fr-FR' },
  projects: [
    { name: 'setup', testMatch: /auth\.setup\.ts/ },
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], storageState: STATE },
      dependencies: ['setup'],
      testIgnore: /real\.spec\.ts/,
    },
    {
      name: 'real',
      testMatch: /real\.spec\.ts/,
      use: { ...devices['Desktop Chrome'], baseURL: `http://127.0.0.1:${REAL_PORT}` },
    },
  ],
  // Started in order: the first one builds what both serve.
  webServer: [server(PORT, '1', dataDir, 'npm run build && '), server(REAL_PORT, '0', realDataDir)],
});
