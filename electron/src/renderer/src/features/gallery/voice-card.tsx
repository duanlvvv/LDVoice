import type { ReactNode } from 'react';
import { StarIcon } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Button } from '@/components/ui/button';
import { ProfileAvatar } from '@/components/profile-avatar';

function VietnamFlag() {
  return (
    <span
      aria-hidden="true"
      className="flex size-9 shrink-0 items-center justify-center rounded-full bg-background/60 ring-1 ring-foreground/15"
    >
      <svg viewBox="0 0 30 20" className="w-5 rounded-[2px]">
        <path fill="#da251d" d="M0 0h30v20H0z" />
        <path
          fill="#ff0"
          d="m15 4 1.35 4.15h4.36l-3.53 2.56 1.35 4.15L15 12.3l-3.53 2.56 1.35-4.15-3.53-2.56h4.36z"
        />
      </svg>
    </span>
  );
}

/** One library voice: who it is, what it sounds like, then a single row of actions. */
export function VoiceCard({
  name,
  language,
  description,
  badge,
  credit,
  favorite,
  favoriteLabel,
  onFavorite,
  preview,
  busy,
  disabled,
  onUse,
  menu,
}: {
  name: string;
  language?: string;
  description?: string;
  badge?: ReactNode;
  credit?: ReactNode;
  favorite: boolean;
  favoriteLabel: string;
  onFavorite(): void;
  preview: ReactNode;
  busy: boolean;
  disabled: boolean;
  onUse(): void;
  menu: ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <article className="studio-panel flex h-full flex-col gap-3 p-4">
      <div className="flex items-center gap-3">
        {language === 'Vietnamese' ? (
          <VietnamFlag />
        ) : (
          <ProfileAvatar name={name} className="size-9" />
        )}
        <Button
          variant="ghost"
          size="icon-xs"
          aria-label={favoriteLabel + ': ' + name}
          aria-pressed={favorite}
          onClick={onFavorite}
        >
          <StarIcon className={favorite ? 'fill-primary text-primary' : ''} />
        </Button>
        <h2 className="min-w-0 flex-1 truncate text-sm font-semibold" title={name}>
          {name}
        </h2>
        {badge}
      </div>
      <div className="flex-1 space-y-1">
        {description && (
          <p
            className="line-clamp-3 text-xs leading-5 text-muted-foreground first-letter:uppercase"
            title={description}
          >
            {description}
          </p>
        )}
        {credit}
      </div>
      <div className="flex items-center justify-between gap-2">
        {preview}
        <Button size="sm" variant="secondary" disabled={disabled} onClick={onUse}>
          {t(busy ? 'gallery.saving' : 'gallery.use_voice')}
        </Button>
        {menu}
      </div>
    </article>
  );
}
