import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': { target: process.env.RIBOREG_API_TARGET ?? 'http://127.0.0.1:8000', changeOrigin: false } } },
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [{
            name: 'molstar-vendor',
            test: /[\\/]molstar[\\/]/,
            minSize: 20_000,
            maxSize: 900_000,
            priority: 20,
          }],
        },
      },
    },
  },
  test: { environment: 'node' },
});
