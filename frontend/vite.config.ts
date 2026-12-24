import { svelte } from '@sveltejs/vite-plugin-svelte';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';

// changeOrigin stays false: the backend checks Origin against the Host header.
const proxy = {
  target: process.env.VITE_API_PROXY ?? 'http://127.0.0.1:8000',
  changeOrigin: false,
};

export default defineConfig({
  plugins: [svelte(), tailwindcss()],
  server: { proxy: { '/api': proxy, '/health': proxy } },
  // The CSP allows neither data: fonts nor inline scripts.
  build: { assetsInlineLimit: 0, modulePreload: { polyfill: false } },
  test: { environment: 'node', include: ['src/**/*.test.ts'] },
});
