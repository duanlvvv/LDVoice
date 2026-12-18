// @vitest-environment node
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { expect, it } from 'vitest';
import { ownEnvFile, ownStorageEnv } from './own-storage';

const env = { APPDATA: 'roaming' };
const shared = join('roaming', 'OmniVoice');

it('uses its own folder, seeded from the shared one, and shares installed engines', () => {
  expect(ownStorageEnv('own', env, 'win32', () => true)).toEqual({
    OMNIVOICE_DATA_DIR: join('own', 'data'),
    OMNIVOICE_SEED_DATA_DIR: shared,
    OMNIVOICE_ENGINES_DIR: join(shared, 'engines'),
  });
});

it('starts empty when no other app has data', () => {
  expect(ownStorageEnv('own', env, 'win32', () => false)).toEqual({
    OMNIVOICE_DATA_DIR: join('own', 'data'),
  });
});

it('keeps a location chosen by the user', () => {
  expect(ownStorageEnv('own', { ...env, OMNIVOICE_DATA_DIR: 'D' }, 'win32', () => true)).toEqual({});
});

it('starts its settings from the shared file once, then keeps its own', () => {
  const root = mkdtempSync(join(tmpdir(), 'own-env-'));
  try {
    const shared = join(root, 'shared');
    writeFileSync(shared, 'A=1\n');
    const own = ownEnvFile(join(root, 'app'), shared);
    expect(readFileSync(own, 'utf8')).toBe('A=1\n');
    writeFileSync(own, 'A=2\n');
    expect(ownEnvFile(join(root, 'app'), shared)).toBe(own);
    expect(readFileSync(own, 'utf8')).toBe('A=2\n');
    expect(readFileSync(shared, 'utf8')).toBe('A=1\n');
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
});
