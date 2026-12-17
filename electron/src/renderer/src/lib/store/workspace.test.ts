import { afterEach, expect, it, vi } from 'vitest';

const KEY = 'voicestudio.workspace-layout';
async function load(stored?: unknown) {
  vi.resetModules();
  localStorage.clear();
  if (stored) localStorage.setItem(KEY, JSON.stringify(stored));
  const store = await import('./workspace');
  store.setWorkspace({});
  return JSON.parse(localStorage.getItem(KEY)!);
}
afterEach(() => localStorage.clear());

it('shows the full sidebar by default', async () => {
  expect(await load()).toMatchObject({ libraryOpen: true, autoCollapseSidebar: false });
});

it('opens the sidebar once for layouts saved under the old folding default', async () => {
  expect(await load({ libraryOpen: false, autoCollapseSidebar: true })).toMatchObject({
    libraryOpen: true,
    autoCollapseSidebar: false,
  });
});

it('keeps a later choice to fold or close it', async () => {
  expect(
    await load({ layoutVersion: 2, libraryOpen: false, autoCollapseSidebar: true }),
  ).toMatchObject({ libraryOpen: false, autoCollapseSidebar: true });
});
