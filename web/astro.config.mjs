import { defineConfig } from 'astro/config';

// Only these entrypoints participate in the public build. Private route modules
// (including their build-time input reads) are never loaded.
const publicMode = process.env.S73_MODE === 'public';
const publicRoutes = {
  '/': './src/pages/index.astro',
  '/read/': './src/pages/read/index.astro',
  '/read/[edition]/[book]': './src/pages/read/[edition]/[book].astro',
  '/privacidad/': './src/privacy-page.astro',
  '/deep/': './src/pages/deep/index.astro',
  '/deep/torres/': './src/public-torres-index-page.astro',
  '/atlas/similitud-textual/[edition].json': './src/text-similarity-data.ts',
  '/atlas/similitud-textual/': './src/text-similarity-page.astro',
  '/atlas/similitud/': './src/similarity-page.astro',
  '/atlas/lugares/[id]/': './src/atlas-place-page.astro',
  '/atlas/lugares/': './src/places-page.astro',
  '/atlas/acontecimientos/[id]/': './src/atlas-event-page.astro',
  '/atlas/acontecimientos/': './src/events-page.astro',
  '/atlas/personajes/[id]/': './src/atlas-person-page.astro',
  '/atlas/personajes/': './src/characters-page.astro',
  '/atlas/conexiones/': './src/connections-page.astro',
  '/atlas/grafo/': './src/graph-page.astro',
  '/atlas/huellas-lexicas/': './src/lexical-page.astro',
  '/atlas/': './src/atlas-page.astro',
  '/search/[edition]/[kind].json': './src/pages/search/[edition]/[kind].json.ts',
  '/version.json': './src/pages/version.json.ts',
  '/home-search.js': './src/public-search.ts',
  '/continuity.js': './src/public-continuity.ts',
};

export default defineConfig({
  output: 'static',
  server: { host: '127.0.0.1' },
  build: { format: 'directory' },
  ...(publicMode ? {
    srcDir: './src/public-site',
    publicDir: './src/public-site/assets',
    integrations: [{
      name: 's73-public-routes',
      hooks: { 'astro:config:setup': ({ injectRoute }) => {
        for (const [pattern, entrypoint] of Object.entries(publicRoutes)) {
          injectRoute({ pattern, entrypoint });
        }
      } },
    }],
  } : {}),
});
