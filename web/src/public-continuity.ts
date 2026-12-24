// SPDX-License-Identifier: Apache-2.0
import { readFileSync } from 'node:fs';
import type { APIRoute } from 'astro';

export const GET: APIRoute = () => new Response(readFileSync('public/continuity.js'), {
  headers: { 'Content-Type': 'text/javascript; charset=utf-8' },
});
