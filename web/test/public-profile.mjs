// SPDX-License-Identifier: Apache-2.0
// Invalid inputs must fail; a rejected build must not emit the home page.
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
const directory = mkdtempSync(join(tmpdir(), 's73-profile-'));
const bad = join(directory, 'bad');
writeFileSync(bad, '{}');
const output = join(directory, 'site');
const profiles = JSON.parse((await import('node:fs')).readFileSync('profiles.json', 'utf8'));
const clean = { ...process.env, S73_MODE: 'public', ASTRO_TELEMETRY_DISABLED: '1' };
const publicInputs = Object.keys(profiles.public.sha256);
const privateInputs = [...Object.keys(profiles.private.sha256), 'S73_DEEP_EXTENSION'];
for (const key of publicInputs) assert.ok(clean[key], key);
for (const key of privateInputs) delete clean[key];
function fails(env, expected) {
  // Exercise the profile module imported by every site build.
  const result = spawnSync(process.execPath,
    ['--experimental-strip-types', '--input-type=module', '-e',
      'const { pinnedBytes, profile } = await import("./src/profile.ts"); for (const key of Object.keys(profile.sha256)) pinnedBytes(key);'],
    { env, encoding: 'utf8' });
  assert.notEqual(result.status, 0);
  assert.ok(result.stderr.includes(expected), expected);
  assert.ok(!existsSync(output));
}
try {
  for (const key of publicInputs) {
    fails({ ...clean, [key]: bad }, `${key} checksum mismatch`);
    const missing = { ...clean };
    delete missing[key];
    fails(missing, `Set ${key}`);
  }
  for (const key of privateInputs) fails({ ...clean, [key]: bad }, `${key} conflicts`);
  for (const mode of ['synthetic', 'private']) {
    for (const key of publicInputs) {
      const env = { ...clean, S73_MODE: mode };
      for (const input of publicInputs) delete env[input];
      fails({ ...env, [key]: bad }, `${key} conflicts`);
    }
  }
  for (const key of ['S73_PUBLIC_WEBC', 'S73_PUBLIC_OBSERVATORY', 'S73_PUBLIC_CHARACTERS', 'S73_PUBLIC_EVENTS', 'S73_PUBLIC_PLACES', 'S73_PUBLIC_GEOGRAPHY', 'S73_PUBLIC_OPENBIBLE', 'S73_PUBLIC_POBLACIONES', 'S73_PUBLIC_CHRONOLOGY', 'S73_PUBLIC_RELATIONS', ...publicInputs.filter(key => key.includes('CONNECTIONS'))]) {
    const result = spawnSync('npm', ['run', 'build', '--', '--outDir', output], {
      env: { ...clean, [key]: bad }, encoding: 'utf8',
    });
    assert.notEqual(result.status, 0);
    assert.ok((result.stdout + result.stderr).includes(`${key} checksum mismatch`), key);
    assert.ok(!existsSync(join(output, 'index.html')));
  }
  console.log('Public input pins, missing inputs, private/synthetic conflicts and actual rejected builds (WEBC, observatory, connections, characters, events, places, geography, OpenBible, chronology, relations) verified.');
} finally {
  rmSync(directory, { recursive: true, force: true });
}
