import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_SRC_DIR = path.resolve(__dirname, 'data');

const MIME_BY_EXT = {
  '.json': 'application/json; charset=utf-8',
  '.bin': 'application/octet-stream',
  '.vdem': 'application/octet-stream',
};

/**
 * Serves `web/data/*` during `vite dev` / `vite preview` and copies it verbatim
 * into `web/dist/data/` during `vite build` so the static bundle runs 100% offline.
 */
function simDataAssetsPlugin() {
  return {
    name: 'sim-data-assets',
    configureServer(server) {
      server.middlewares.use('/data', (req, res, next) => {
        const rel = decodeURIComponent((req.url || '').split('?')[0]).replace(/^\/+/, '');
        const target = path.resolve(DATA_SRC_DIR, rel);
        if (!target.startsWith(DATA_SRC_DIR) || !fs.existsSync(target) || fs.statSync(target).isDirectory()) {
          return next();
        }
        const ext = path.extname(target).toLowerCase();
        res.setHeader('Content-Type', MIME_BY_EXT[ext] || 'application/octet-stream');
        res.setHeader('Cache-Control', 'no-cache');
        fs.createReadStream(target).pipe(res);
      });
    },
    writeBundle(options) {
      if (!fs.existsSync(DATA_SRC_DIR)) return;
      const outDir = options.dir || path.resolve(__dirname, 'dist');
      const destDir = path.join(outDir, 'data');
      fs.mkdirSync(destDir, { recursive: true });
      for (const entry of fs.readdirSync(DATA_SRC_DIR, { withFileTypes: true })) {
        if (entry.isFile()) {
          fs.copyFileSync(
            path.join(DATA_SRC_DIR, entry.name),
            path.join(destDir, entry.name)
          );
        }
      }
    },
  };
}

export default defineConfig({
  root: __dirname,
  base: './',
  plugins: [simDataAssetsPlugin()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    target: 'es2022',
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-three': ['three'],
        },
      },
    },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: false,
  },
});
