// SPDX-License-Identifier: Apache-2.0
// Build profiles: private (default), synthetic fixtures, or released public data.
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';

type Counts = Record<string, number>;
export type Profile = {
  label: string;
  sha256: Record<string, string>;
  pages: number;
  atlas_counts?: Record<string, number>;
  witness_counts: Record<string, [number, number, number]>;
  canonical: { nodes: number; depth: number };
  native: { sections: number; links: number; markers: number; headings: number; heading_sha256: [string, string] };
  deep: { chapters: number; tiers: Counts; fichas: string[]; editorial: string[]; layers: number; structured: number; parts: Counts; units: Counts };
  extension: null | { sha256: string; fichas: string[]; layers: number; structured: number; subdivisions: number; parts: Counts; units: Counts };
};

export const mode = process.env.S73_MODE ?? 'private';
const profiles: Record<string, Profile> = JSON.parse(readFileSync('profiles.json', 'utf8'));
if (!Object.hasOwn(profiles, mode)) throw new Error('S73_MODE must be "private", "synthetic" or "public".');
export const profile = profiles[mode];
export const synthetic = mode === 'synthetic';
export const publicMode = mode === 'public';
const publicInputs = Object.keys(profiles.public.sha256);
const privateInputs = [...Object.keys(profiles.private.sha256), 'S73_DEEP_EXTENSION',
  'S73_P2_WORKTREE', 'S73_P2_COVERAGE', 'S73_PILOT_CLONE', 'S73_PRIVATE_OUT'];
for (const variable of publicMode ? privateInputs : publicInputs) {
  if (Object.hasOwn(process.env, variable)) throw new Error(`${variable} conflicts with the ${mode} profile.`);
}
if (synthetic && process.env.S73_DEEP_EXTENSION) {
  throw new Error('S73_DEEP_EXTENSION is private-only; unset it for the synthetic build.');
}

// Read an input named by an environment variable and require its pinned SHA-256.
export function pinnedBytes(variable: string, digest = profile.sha256[variable]) {
  if (!Object.hasOwn(profile.sha256, variable) && !(mode === 'private' && variable === 'S73_DEEP_EXTENSION')) {
    throw new Error(`${variable} is unavailable in the ${mode} profile.`);
  }
  const path = process.env[variable];
  if (!path) throw new Error(`Set ${variable} to the pinned ${mode} input.`);
  const raw = readFileSync(path);
  if (!digest || createHash('sha256').update(raw).digest('hex') !== digest) {
    throw new Error(`${variable} checksum mismatch for the ${mode} profile.`);
  }
  return raw;
}

export const pinnedJson = (variable: string, digest?: string) =>
  JSON.parse(pinnedBytes(variable, digest).toString('utf8'));
