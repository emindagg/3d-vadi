import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.resolve(__dirname, 'data');

function simDataAssetsPlugin() {
  return {
    name: 'sim-data-assets',
    configureServer(server) {
      server.middlewares.use('/data', (req, res, next) => {
        const cleanPath = (req.url || '/').split('?')[0].replace(/^\/+/, '');
        const target = path.resolve(DATA_DIR, cleanPath);
        if (!target.startsWith(DATA_DIR) || !fs.existsSync(target) || fs.statSync(target).isDirectory()) {
          next();
          return;
        }
        const ext = path.extname(target).toLowerCase();
        const mime =
          ext === '.json'
            ? 'application/json; charset=utf-8'
            : ext === '.vdem'
              ? 'application/octet-stream'
              : 'application/octet-stream';
        res.setHeader('Content-Type', mime);
        res.setHeader('Cache-Control', 'no-cache');
        fs.createReadStream(target).pipe(res);
      });
    },
    writeBundle(options) {
      const outDir = options.dir ? path.resolve(options.dir) : path.resolve(__dirname, 'dist');
      const targetDir = path.join(outDir, 'data');
      if (!fs.existsSync(DATA_DIR)) return;
      fs.mkdirSync(targetDir, { recursive: true });
      for (const entry of fs.readdirSync(DATA_DIR)) {
        const src = path.join(DATA_DIR, entry);
        const dst = path.join(targetDir, entry);
        if (fs.statSync(src).isFile()) {
          fs.copyFileSync(src, dst);
        }
      }
    },
  };
}

export default defineConfig({
  base: './',
  plugins: [simDataAssetsPlugin()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor-three': ['three'],
        },
      },
    },
  },
});
