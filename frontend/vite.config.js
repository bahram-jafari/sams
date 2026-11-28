import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// In development the Vite proxy keeps a single origin, so the SameSite=Strict refresh cookie works (DR-10).
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': { target: process.env.VITE_API_TARGET || 'http://localhost:8000', changeOrigin: false } } },
  build: { sourcemap: false, chunkSizeWarningLimit: 600 },
});
