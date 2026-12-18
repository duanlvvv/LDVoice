// @vitest-environment node
import { mkdir, mkdtemp, realpath, rm, stat, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, expect, it } from 'vitest';
import { purgeResetScopes, scanResetScopes } from './reset-data';
import { createUninstallPlan, scanUninstallTargets } from './uninstall-data';

let root: string;
let own: string;
let shared: string;
let models: string;
const present = (path: string) =>
  stat(path).then(
    () => true,
    () => false,
  );

beforeEach(async () => {
  root = await realpath(await mkdtemp(join(tmpdir(), 'ldvoice-removal-')));
  own = join(root, 'Roaming', 'LDVoice');
  shared = join(root, 'Roaming', 'OmniVoice');
  models = join(root, 'Local', 'OmniVoice', 'hf_cache');
  for (const data of [join(own, 'data'), shared]) {
    await mkdir(join(data, 'voices'), { recursive: true });
    await writeFile(join(data, 'omnivoice.db'), 'db');
  }
  await mkdir(join(own, 'runtime'));
  await mkdir(join(models, 'models--a--b'), { recursive: true });
});
afterEach(() => rm(root, { recursive: true, force: true }));

it('removes the app folder with its data and never the shared folder or models', async () => {
  const targets = await scanUninstallTargets({
    data: join(own, 'data'),
    environment: own,
    logs: null,
    userEnvironment: join(root, 'none'),
    models,
  });
  const plan = await createUninstallPlan(targets, false, join(root, 'home'));
  expect(plan.refused).toEqual([]);
  expect(plan.paths).toEqual([own]);
});

it('clears its own content only', async () => {
  const report = await purgeResetScopes(
    { data: join(own, 'data'), models, logs: null, temp: join(root, 'tmp') },
    ['content'],
    join(root, 'home'),
  );
  expect(report.refused).toEqual([]);
  expect(await present(join(own, 'data', 'omnivoice.db'))).toBe(false);
  expect(await present(join(shared, 'omnivoice.db'))).toBe(true);
});

it('clears the logs without the data folder they are kept in', async () => {
  const data = join(own, 'data');
  await writeFile(join(data, 'omnivoice.log'), 'log');
  // The backend keeps crash_log.txt in its data folder, so both roles name one folder.
  const roots = { data, models, logs: data, temp: join(root, 'tmp') };
  const scanned = (await scanResetScopes(roots)).find((scope) => scope.key === 'logs');
  expect(scanned?.paths).toEqual([join(data, 'omnivoice.log')]);
  const report = await purgeResetScopes(roots, ['logs'], join(root, 'home'));
  expect(report.refused).toEqual([]);
  expect(await present(join(data, 'omnivoice.log'))).toBe(false);
  expect(await present(join(data, 'omnivoice.db'))).toBe(true);
  expect(await present(join(data, 'voices'))).toBe(true);
});
