import { useSyncExternalStore } from 'react';
type Layout = {
  expandedLibraryContext?: string | null;
  editingProfileId?: string | null;
  panel: 'voice' | null;
  libraryOpen: boolean;
  homeLibraryOpen: boolean;
  libraryTab: 'voices' | 'takes';
  /** Allow the sidebar to fold into an icon rail on its own (default off: always shown). */
  autoCollapseSidebar: boolean;
};
const key = 'voicestudio.workspace-layout';
// Layouts saved before version 2 stored the old fold-by-default values, not a choice.
const LAYOUT_VERSION = 2;
const defaults: Layout = {
  autoCollapseSidebar: false,
  libraryOpen: true,
  homeLibraryOpen: false,
  libraryTab: 'voices',
  panel: null,
};
function read(): Layout {
  try {
    const value = JSON.parse(localStorage.getItem(key) ?? '{}');
    const chosen = value?.layoutVersion === LAYOUT_VERSION;
    return {
      // Voice controls moved to a composer popover; a stored 'settings' pane is dropped.
      panel: value?.panel === 'voice' ? 'voice' : null,
      libraryOpen: chosen && typeof value.libraryOpen === 'boolean' ? value.libraryOpen : true,
      homeLibraryOpen: value?.homeLibraryOpen === true,
      libraryTab: value?.libraryTab === 'takes' ? 'takes' : 'voices',
      autoCollapseSidebar: chosen && value.autoCollapseSidebar === true,
    };
  } catch {
    return defaults;
  }
}
let current = read();
const listeners = new Set<() => void>();
export function setWorkspace(patch: Partial<Layout>) {
  current = { ...current, ...patch };
  try {
    localStorage.setItem(key, JSON.stringify({ ...current, layoutVersion: LAYOUT_VERSION }));
  } catch {
    /* Session layout remains available. */
  }
  listeners.forEach((listener) => listener());
}
export function useWorkspace() {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    () => current,
  );
}
