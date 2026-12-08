import { access, readFile, readdir } from 'node:fs/promises';
import { join } from 'node:path';

const dist = 'dist';
const requiredFiles = ['index.html', 'ramein.svg', 'manifest.webmanifest'];

for (const file of requiredFiles) {
  await access(join(dist, file));
}

const html = await readFile(join(dist, 'index.html'), 'utf8');
if (!html.includes('/assets/') || !html.includes('RAMEIN')) {
  throw new Error('Production index.html is missing the Vite asset bundle or RAMEIN metadata.');
}

const assets = await readdir(join(dist, 'assets'));
if (!assets.some((file) => /\\.js$/.test(file)) || !assets.some((file) => /\\.css$/.test(file))) {
  throw new Error('Production build must contain at least one JavaScript and CSS asset.');
}

console.log('Cloudflare build verified: SPA entrypoint, manifest, brand asset, JS and CSS bundles are present.');
