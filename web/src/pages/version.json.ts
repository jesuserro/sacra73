import type { APIRoute } from 'astro';
import { preview, versionBody } from '../preview';

export const GET: APIRoute = () => new Response(versionBody(preview), {
  headers: { 'Content-Type': 'application/json; charset=utf-8' },
});
