import { defineConfig, mergeConfig, type UserConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

const base = defineConfig({
  plugins: [svelte()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
});

async function localConfig(): Promise<UserConfig> {
  try {
    const url = new URL('./vite.config.local.ts', import.meta.url).href;
    const mod = (await import(url)) as { default?: UserConfig };
    return mod.default ?? {};
  } catch {
    return {};
  }
}

export default defineConfig(async () => mergeConfig(base, await localConfig()));
