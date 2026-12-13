import { appVersion } from '@/components/bridge';
import { HomeCommunity } from './home-community';
import {
  PROFILE_CLICKS_TO_UNLOCK,
  clickedProfiles,
  heroHiddenFor,
  hideHeroFor,
} from './home-hero-egg';
import { HomeChristmas, PixelSnow, currentHomeSeason } from './home-season';
import { ReleaseNotesDialog } from '@/components/release-notes-dialog';
import { useState } from 'react';
import { EyeOffIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Button } from '@/components/ui/button';
import { brandArtwork } from '@/lib/brand';

export function HomeAbout() {
  const { t } = useTranslation();
  const version = appVersion();
  const season = currentHomeSeason();
  const [heroHidden, setHeroHidden] = useState(() => heroHiddenFor(version));
  const [profileClicks] = useState(() => clickedProfiles().length);
  return (
    <section className="mt-8 border-t border-border pt-4" aria-labelledby="home-about">
      {heroHidden ? (
        <h2 id="home-about" className="sr-only">
          {t('homeUi.title')}
        </h2>
      ) : (
        <div
          className="home-heading relative isolate overflow-hidden"
          data-season={season ?? undefined}
        >
          {season && <PixelSnow />}
          <img
            src={brandArtwork}
            alt=""
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 right-0 -z-10 h-full w-1/2 object-cover object-right opacity-25 [mask-image:linear-gradient(90deg,transparent,black)]"
          />
          <div className="home-heading-row">
            <div className="home-heading-copy">
              <h2
                id="home-about"
                className="flex flex-wrap items-center gap-x-3 gap-y-2 text-3xl font-semibold tracking-[-0.035em]"
              >
                {t('homeUi.title')}
              </h2>
              <p className="mt-3 max-w-[80ch] text-sm leading-relaxed text-foreground/65">
                {t('homeUi.subtitle')}
              </p>
              <div className="home-hero-meta">
                {version && (
                  <ReleaseNotesDialog version={version} className="home-whats-new">
                    <span className="tabular-nums">{t('app.version', { version })}</span>
                    <span aria-hidden="true">·</span>
                    {t('update.whats_new')}
                  </ReleaseNotesDialog>
                )}
                {version && profileClicks >= PROFILE_CLICKS_TO_UNLOCK && (
                  <Button
                    variant="ghost"
                    size="xs"
                    className="home-hero-hide"
                    title={t('homeUi.hideThanks')}
                    onClick={() => {
                      hideHeroFor(version);
                      setHeroHidden(true);
                    }}
                  >
                    <EyeOffIcon aria-hidden="true" />
                    {t('homeUi.hideUntilUpdate')}
                  </Button>
                )}
                {season === 'christmas' && <HomeChristmas />}
              </div>
            </div>
          </div>
          <HomeCommunity />
        </div>
      )}
    </section>
  );
}
