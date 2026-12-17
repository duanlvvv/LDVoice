import { existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

/** The default folder LDVoice shared with the other apps built from this source. */
function sharedDataDir(env: NodeJS.ProcessEnv, platform: NodeJS.Platform): string {
  if (platform === 'darwin') return join(homedir(), 'Library', 'Application Support', 'OmniVoice');
  if (platform === 'win32') return join(env.APPDATA ?? '', 'OmniVoice');
  return join(homedir(), '.omnivoice');
}

/**
 * Give LDVoice a data folder of its own. One backend may use a folder at a time,
 * so sharing it kept LDVoice from starting its backend beside the other app's.
 * A location the user or an older install chose is kept. The backend copies the
 * shared folder on its first start; the multi-GB engines stay where they are.
 */
export function ownStorageEnv(
  userData: string,
  env: NodeJS.ProcessEnv,
  platform = process.platform,
  exists: (path: string) => boolean = existsSync,
): NodeJS.ProcessEnv {
  if (env.OMNIVOICE_DATA_DIR?.trim()) return {};
  const shared = sharedDataDir(env, platform);
  const engines = join(shared, 'engines');
  return {
    OMNIVOICE_DATA_DIR: join(userData, 'data'),
    ...(exists(shared) ? { OMNIVOICE_SEED_DATA_DIR: shared } : {}),
    ...(!env.OMNIVOICE_ENGINES_DIR?.trim() && exists(engines)
      ? { OMNIVOICE_ENGINES_DIR: engines }
      : {}),
  };
}
