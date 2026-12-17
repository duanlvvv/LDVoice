// @vitest-environment node
import { join } from 'node:path';
import { expect, it } from 'vitest';
import { ownStorageEnv } from './own-storage';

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
