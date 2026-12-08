import { access, readFile, readdir } from 'node:fs/promises';
import { join } from 'node:path';

const dist = 'dist';
for (const file of ['index.html', 'ramein.svg', 'manifest.webmanifest']) {
  await access(join(dist, file));
}

const html = await readFile(join(dist, 'index.html'), 'utf8');
if (!html.includes('/assets/') || !html.includes('RAMEIN')) {
  throw new Error('Production index.html is missing the Vite asset bundle or RAMEIN metadata.');
}

const assets = await readdir(join(dist, 'assets'));
if (!assets.some((file) => file.endsWith('.js')) || !assets.some((file) => file.endsWith('.css'))) {
  throw new Error('Production build must contain at least one JavaScript and CSS asset.');
}

console.log('Cloudflare build verified: SPA entrypoint, manifest, brand asset, JS and CSS bundles are present.');
