import { BookOpenIcon, BugIcon, CpuIcon, WrenchIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { UpdatePill } from './app-shell/update-pill';
import { ISSUES_URL } from '@shared/utils/contactLinks';
import type { BackendStatus } from '../../../preload/index.d';
import { appVersion, platformFamily } from './bridge';
import { ExternalLink } from './external-link';
import { ReleaseNotesDialog } from './release-notes-dialog';

const REPO = 'https://github.com/debpalash/VoiceStudio';
const INSTALL_GUIDES = {
  mac: `${REPO}/blob/main/docs/install/macos.md`,
  windows: `${REPO}/blob/main/docs/install/windows.md`,
  linux: `${REPO}/blob/main/docs/install/linux.md`,
} as const;
const TROUBLESHOOTING = `${REPO}/blob/main/docs/install/troubleshooting.md`;

/** Installed version, release channel and release notes. */
export function SetupVersion({ showUpdate = false }: { showUpdate?: boolean }) {
  const { t } = useTranslation();
  const version = appVersion();
  if (!version) return null;
  const beta = /-beta\.\d+$/.test(version);
  return (
    <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
      <span className="tabular-nums" data-testid="setup-version">
        {t('app.version', { version })}
      </span>
      {beta && (
        <span className="rounded-full border border-primary/30 bg-primary/10 px-1.5 py-px text-[10px] font-medium text-primary">
          {t('update.channel_beta')}
        </span>
      )}
      <ReleaseNotesDialog
        version={version}
        className="app-no-drag h-auto px-0 text-xs text-muted-foreground hover:text-foreground"
      >
        {t('update.whats_new')}
      </ReleaseNotesDialog>
      {showUpdate && <UpdatePill setup />}
    </span>
  );
}

/**
 * Setup help is available before anything goes wrong. A
 * failure swaps the plain issue link for its prefilled report (`report`), so
 * no destination is offered twice.
 */
export function SetupHelpLinks({ leading, report }: { leading?: ReactNode; report?: ReactNode }) {
  const { t } = useTranslation();
  return (
    <nav
      aria-label={t('setup.help_label')}
      data-testid="setup-help-links"
      className="setup-help-links flex flex-wrap items-center justify-center gap-1"
    >
      {leading}
      <ExternalLink href={INSTALL_GUIDES[platformFamily()]} variant="ghost" showIcon={false}>
        <BookOpenIcon className="size-3.5" aria-hidden="true" />
        {t('setup.help_install')}
      </ExternalLink>
      <ExternalLink href={TROUBLESHOOTING} variant="ghost" showIcon={false}>
        <WrenchIcon className="size-3.5" aria-hidden="true" />
        {t('setup.help_troubleshooting')}
      </ExternalLink>
      {report ?? (
        <ExternalLink href={ISSUES_URL} variant="ghost" showIcon={false}>
          <BugIcon className="size-3.5" aria-hidden="true" />
          {t('setup.help_report')}
        </ExternalLink>
      )}
    </nav>
  );
}


// LDVoice: no Discord/Pro/Cloud links on the setup screens.
export function SetupHeaderLinks() {
  return null;
}

export function SetupCommunityFooter() {
  return null;
}

/** Below the free-space line: voice models need room beyond the runtime. */
export const MODEL_HEADROOM_GIB = 8;

/** Which PyTorch build the install will download, shown before the multi-GB download starts. */
export function SetupHardware({ hardware }: { hardware: BackendStatus['setupHardware'] }) {
  const { t } = useTranslation();
  if (!hardware) return null;
  const { build, gpu, reason } = hardware;
  const text =
    build === 'metal'
      ? gpu
        ? t('setup.hardware_metal', { gpu })
        : t('setup.hardware_metal_unnamed')
      : build === 'cuda'
        ? gpu
          ? t('setup.hardware_cuda', { gpu })
          : t('setup.hardware_cuda_unnamed')
        : build === 'rocm'
          ? t('setup.hardware_rocm')
          : reason === 'windows_arm'
            ? t('setup.hardware_cpu_windows_arm')
            : reason === 'explicit'
              ? t('setup.hardware_cpu_explicit')
              : t('setup.hardware_cpu_no_nvidia');
  return (
    <p
      data-testid="setup-hardware"
      className="mt-1 flex items-center gap-1.5 text-xs text-muted-foreground"
    >
      <CpuIcon className="size-3.5 shrink-0" aria-hidden="true" />
      <span className="min-w-0 break-words" title={text}>
        {text}
      </span>
    </p>
  );
}
