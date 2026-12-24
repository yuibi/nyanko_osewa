import { defineConfig } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';

export default defineConfig({
  plugins: [viteSingleFile()],
  server: {
    port: 5173,
    host: true,
  },
  build: {
    outDir: 'docs',
    assetsInlineLimit: 100000000,
    cssCodeSplit: false,
  },
});
