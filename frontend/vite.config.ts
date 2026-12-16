/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

// Em desenvolvimento, o proxy do Vite faz o papel do nginx de produção:
// /orquestrador/* → VITE_ORQUESTRADOR_PROXY (mesma origem, sem CORS).
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const destino = env.VITE_ORQUESTRADOR_PROXY ?? 'http://localhost:18000';

  return {
    plugins: [react()],
    server: {
      proxy: {
        '/orquestrador': {
          target: destino,
          changeOrigin: true,
          rewrite: (caminho) => caminho.replace(/^\/orquestrador/, ''),
        },
      },
    },
    build: {
      sourcemap: false,
    },
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: ['./tests/setup.ts'],
      include: ['tests/**/*.test.{ts,tsx}'],
      css: { modules: { classNameStrategy: 'non-scoped' } },
      environmentOptions: { jsdom: { url: 'http://localhost:3000/' } },
    },
  };
});
