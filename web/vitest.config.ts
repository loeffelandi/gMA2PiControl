import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [svelte()],
  resolve: {
    conditions: ['browser'],
  },
  // The golden fixtures live in ../tests/fixtures and are shared with pytest.
  server: { fs: { allow: ['..'] } },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts'],
    setupFiles: ['./src/test-setup.ts'],
    // The first test that renders the whole App pays the cold import of every page
    // while the other workers compete for the CPU.
    testTimeout: 15000,
  },
});
