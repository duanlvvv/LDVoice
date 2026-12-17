import { useEffect, useMemo, useRef, useState, useSyncExternalStore, type MouseEvent } from 'react';
import { keepPreviousData, useInfiniteQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from '@tanstack/react-router';
import { useTranslation } from 'react-i18next';
import {
  Grid2X2Icon,
  ListFilterIcon,
  RotateCcwIcon,
  SearchIcon,
  SlidersHorizontalIcon,
  StarIcon,
  TagIcon,
} from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { focusSidebarControl, SecondarySidebar } from '@/components/workspace-sidebar';
import { runRendererTask } from '@/lib/global-error-recovery';
import { AudioPreviewButton } from '@/components/audio-preview-button';
import { VirtualGrid } from '@/components/virtual-list';
import { PipelineFailure } from '@/components/pipeline-failure';
import { apiJson, apiPath, describeError } from '@/lib/api/client';
import { queryKeys } from '@/lib/query';
import { patchCloneSettings } from '@/lib/store/clone-settings';
import { selectCloneProfile } from '@/lib/store/reference';
import { getBridge } from '@/components/bridge';
import { STORAGE, readDraft } from '@/features/design/design-draft';
import { instructToVdStates, mergeDescribedAttrs } from '@shared/utils/voiceInstruct';
import type { CommunityItem, CommunityPage } from '@shared/api/community-types';
import type { Profile } from '@/lib/api/types';
import type { Mode } from '@/features/longform/longform-session';
import { placeLongformVoice } from './place-voice';
import { VoiceDestinations } from './voice-destinations';
import { VoiceCard } from './voice-card';
import { FilterGroup, FilterRow, type FilterOption } from './gallery-filters';
import { VOICE_CATEGORIES, viCategory, viInstruct, viLanguage, viRegion } from '@/lib/vi-labels';
export const communityKey = (item: CommunityItem) =>
  'community:' + (item._source_repo || item.source || 'default') + ':' + item.id;

const ALL = '*';
// Navigation and the filter pane share the window, so cards get columns later than it widens.
const COLUMN_QUERIES = ['(min-width: 64rem)', '(min-width: 100rem)'];
function galleryColumns() {
  if (typeof window.matchMedia !== 'function') return 1;
  return window.matchMedia(COLUMN_QUERIES[1]!).matches
    ? 3
    : window.matchMedia(COLUMN_QUERIES[0]!).matches
      ? 2
      : 1;
}
function subscribeColumns(notify: () => void) {
  if (typeof window.matchMedia !== 'function') return () => {};
  const queries = COLUMN_QUERIES.map((query) => window.matchMedia(query));
  queries.forEach((query) => query.addEventListener('change', notify));
  return () => queries.forEach((query) => query.removeEventListener('change', notify));
}

/**
 * One card per voice: the same voice can arrive from two catalogue sources or
 * across overlapping pages, and listing it twice reads as two different voices.
 */
export function uniqueCommunityItems(items: readonly CommunityItem[]): CommunityItem[] {
  const seen = new Set<string>();
  return items.filter((item) => {
    const keys = [
      communityKey(item),
      `${item.type}:${item.name.trim().toLocaleLowerCase()}:${(item.instruct || item.audio?.ref_text || '').trim()}`,
    ];
    if (keys.some((key) => seen.has(key))) return false;
    for (const key of keys) seen.add(key);
    return true;
  });
}

const FACET_FILTERS = [
  ['region', 'clone.cat_AccentDialect', viRegion],
  ['gender', 'clone.cat_Gender', viInstruct],
  ['age', 'clone.cat_Age', viInstruct],
  ['pitch', 'clone.cat_Pitch', viInstruct],
] as const;

/** The values a facet really has in these voices, so no option leads to an empty list. */
export function facetOptions(
  items: readonly CommunityItem[],
  facet: string,
  label: (value: string) => string,
): FilterOption[] {
  const counts = new Map<string, number>();
  for (const item of items) {
    const value = item.facets?.[facet];
    if (typeof value === 'string' && value) counts.set(value, (counts.get(value) ?? 0) + 1);
  }
  return [...counts].map(([value, count]) => ({ value, label: label(value), count }));
}

/** The same search the Archetypes list offers: name, description, author or language. */
export function matchesCommunitySearch(item: CommunityItem, query: string): boolean {
  const needle = query.trim().toLocaleLowerCase();
  if (!needle) return true;
  return [
    item.name,
    item.instruct,
    item.description,
    item.audio?.ref_text,
    item.author,
    item.language,
  ]
    .filter((value): value is string => typeof value === 'string')
    .some((value) => value.toLocaleLowerCase().includes(needle));
}
const NEW_FOR_MS = 30 * 24 * 60 * 60 * 1000;
const GITHUB_HANDLE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/;

/** Joined the gallery in the last 30 days (``added_at`` is a validated ISO date). */
export function isNewItem(item: CommunityItem, now = Date.now()): boolean {
  if (typeof item.added_at !== 'string') return false;
  const added = Date.parse(item.added_at + 'T00:00:00Z');
  return Number.isFinite(added) && added <= now && now - added < NEW_FOR_MS;
}

/** Profile URL for a community author who credited themselves by GitHub handle. */
export function authorProfileUrl(author?: unknown): string | null {
  // Remote data: an older backend may still pass a non-string through.
  if (typeof author !== 'string' || !GITHUB_HANDLE.test(author)) return null;
  if (['voicestudio', 'ldvoice'].includes(author.toLowerCase())) return null;
  return 'https://github.com/' + author;
}

function openAuthor(event: MouseEvent<HTMLAnchorElement>) {
  const bridge = getBridge();
  if (!bridge) return;
  event.preventDefault();
  const href = event.currentTarget.href;
  runRendererTask('Open gallery author profile', () => bridge.files.openExternal(href));
}
export function CommunityView({
  favorites,
  toggleFavorite,
}: {
  favorites: string[];
  toggleFavorite(id: string): void;
}) {
  const { t } = useTranslation();
  const client = useQueryClient();
  const navigate = useNavigate();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLElement>(null);
  const [previewKey, setPreviewKey] = useState<string | null>(null);
  const [playingKey, setPlayingKey] = useState<string | null>(null);
  const pinnedKeys = useMemo(
    () => [...new Set([playingKey, previewKey].filter((key): key is string => key !== null))],
    [playingKey, previewKey],
  );
  const columns = useSyncExternalStore(subscribeColumns, galleryColumns, () => 1);
  const active = useRef(false);
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const [pack, setPack] = useState(ALL);
  const [language, setLanguage] = useState(ALL);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [picked, setPicked] = useState<Record<string, string>>({});
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const searchInput = useRef<HTMLInputElement>(null);
  const catalogue = useInfiniteQuery({
    queryKey: ['community-gallery', pack, language],
    initialPageParam: 0,
    queryFn: ({ pageParam, signal }) => {
      const params = new URLSearchParams({ offset: String(pageParam), limit: '500' });
      if (pack !== ALL) params.set('pack', pack);
      if (language !== ALL) params.set('lang', language);
      return apiJson<CommunityPage>('/community/items?' + params, { signal });
    },
    getNextPageParam: (page) =>
      page.items.length && page.offset + page.items.length < page.total
        ? page.offset + page.items.length
        : undefined,
    placeholderData: keepPreviousData,
    staleTime: 300000,
  });
  const facets = catalogue.data?.pages[0];
  const packs = facets?.packs || [];
  const languages = facets?.languages || [];
  const design = async (item: CommunityItem) => {
    try {
      localStorage.setItem(
        STORAGE,
        JSON.stringify({
          ...readDraft(),
          attrs: mergeDescribedAttrs(instructToVdStates(item.instruct || '')),
        }),
      );
      patchCloneSettings({
        language: item.language || 'Auto',
        selectedProfileId: null,
      });
      await navigate({ to: '/design' });
    } catch (cause) {
      setError(describeError(cause));
    }
  };
  const use = async (item: CommunityItem, target?: Mode) => {
    if (active.current) return;
    active.current = true;
    setBusy(communityKey(item));
    setError(null);
    try {
      const result = await apiJson<{ profile_id: string }>(
        '/community/items/' +
          encodeURIComponent(item.id) +
          '/use?' +
          new URLSearchParams({ name: item.name }),
        { method: 'POST' },
      );
      const profiles = await apiJson<Profile[]>('/profiles');
      client.setQueryData(queryKeys.profiles, profiles);
      if (!mounted.current) return;
      const profile = profiles.find((value) => value.id === result.profile_id);
      if (!profile) throw new Error('Profile missing');
      if (target) {
        placeLongformVoice(profile, target);
        await navigate({
          to: target === 'stories' ? '/stories' : '/audiobook',
        });
      } else if (item.type === 'preset') {
        let attrs = instructToVdStates(item.instruct || '');
        try {
          attrs = JSON.parse(profile.vd_states || '{}');
        } catch {
          /* legacy preset */
        }
        localStorage.setItem(
          STORAGE,
          JSON.stringify({
            ...readDraft(),
            attrs: mergeDescribedAttrs(attrs),
            seed: profile.seed ?? readDraft().seed,
          }),
        );
        patchCloneSettings({
          language: profile.language || 'Auto',
          selectedProfileId: null,
        });
        await navigate({ to: '/design' });
      } else {
        selectCloneProfile(profile);
        await navigate({ to: '/clone' });
      }
    } catch (cause) {
      if (mounted.current) setError(t('gallery.use_failed', { message: describeError(cause) }));
    } finally {
      active.current = false;
      if (mounted.current) setBusy(null);
    }
  };
  const loaded = useMemo(
    () => uniqueCommunityItems(catalogue.data?.pages.flatMap((page) => page.items) || []),
    [catalogue.data?.pages],
  );
  const groups = useMemo(
    () =>
      FACET_FILTERS.map(([key, label, display]) => ({
        key,
        label,
        options: facetOptions(loaded, key, display),
      })).filter((group) => group.options.length > 1),
    [loaded],
  );
  const categories = useMemo(
    () => VOICE_CATEGORIES.filter((id) => loaded.some((item) => item.use_case === id)),
    [loaded],
  );
  const items = useMemo(
    () =>
      loaded.filter(
        (item) =>
          (!category || item.use_case === category) &&
          (!favoritesOnly || favorites.includes(communityKey(item))) &&
          Object.entries(picked).every(([key, value]) => item.facets?.[key] === value) &&
          matchesCommunitySearch(item, search),
      ),
    [loaded, category, favoritesOnly, favorites, picked, search],
  );
  const filtered =
    Boolean(search.trim() || category || favoritesOnly || Object.keys(picked).length) ||
    pack !== ALL ||
    language !== ALL;
  const pick = (key: string, value: string) =>
    setPicked((current) => {
      const next = { ...current };
      if (next[key] === value) delete next[key];
      else next[key] = value;
      return next;
    });
  const reset = () => {
    setSearch('');
    setCategory('');
    setPicked({});
    setFavoritesOnly(false);
    setPack(ALL);
    setLanguage(ALL);
    focusSidebarControl(searchInput.current);
  };
  return (
    <div className="flex min-h-0 flex-1 @max-[40rem]:flex-col">
      <SecondarySidebar
        title={t('nav.gallery')}
        icon={ListFilterIcon}
        variant="navigation"
        className="space-y-1"
      >
        <div className="relative mb-2">
          <SearchIcon
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            className="h-9 pl-8"
            ref={searchInput}
            aria-label={t('common.search')}
            placeholder={t('common.search')}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
        <FilterRow active={!category} onClick={() => setCategory('')}>
          <Grid2X2Icon />
          {t('gallery.all')}
        </FilterRow>
        {categories.map((id) => (
          <FilterRow key={id} active={category === id} onClick={() => setCategory(id)}>
            <TagIcon />
            {viCategory(id)}
          </FilterRow>
        ))}
        <FilterRow active={favoritesOnly} onClick={() => setFavoritesOnly((value) => !value)}>
          <StarIcon />
          {t('gallery.favorites')}
        </FilterRow>
        <div className="mt-3 flex items-center gap-2 border-t border-border/45 px-2 pt-3 text-[11px] font-semibold tracking-wide text-muted-foreground uppercase">
          <SlidersHorizontalIcon className="size-3.5" />
          {t('gallery.filters')}
        </div>
        {groups.map(({ key, label, options }) => (
          <FilterGroup
            key={key}
            label={t(label)}
            options={options}
            value={picked[key]}
            onChange={(value) => pick(key, value)}
          />
        ))}
        {packs.length > 0 && (
          <FilterGroup
            label={t('gallery.community_packs')}
            options={packs.map(({ id, name, count }) => ({ value: id, label: name, count }))}
            value={pack}
            onChange={(value) => setPack((current) => (current === value ? ALL : value))}
          />
        )}
        {languages.length > 1 && (
          <FilterGroup
            label={t('gallery.community_language')}
            options={languages.map((value) => ({ value, label: viLanguage(value) }))}
            value={language}
            onChange={(value) => setLanguage((current) => (current === value ? ALL : value))}
          />
        )}
        <Button
          className="mt-2 h-9 w-full justify-start gap-2.5 rounded-lg px-2.5 font-normal text-muted-foreground"
          variant="ghost"
          disabled={!filtered}
          onClick={reset}
        >
          <RotateCcwIcon />
          {t('gallery.reset')}
        </Button>
      </SecondarySidebar>
      <section ref={scrollRef} className="min-h-0 min-w-0 flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-6xl space-y-5">
          <p className="text-sm leading-6 text-muted-foreground">
            {t('gallery.community_explainer')}
          </p>
          {(error || catalogue.isError) && (
            <PipelineFailure
              fallback={error || describeError(catalogue.error)}
              action={
                catalogue.isError ? (
                  <Button variant="ghost" size="xs" onClick={() => void catalogue.refetch()}>
                    {t('common.retry')}
                  </Button>
                ) : undefined
              }
              onDismiss={error ? () => setError(null) : undefined}
            />
          )}
          {catalogue.isPending && <p role="status">{t('common.loading')}</p>}
          {!catalogue.isPending && !items.length && (
            <p className="py-12 text-center text-sm text-muted-foreground">
              {t(
                favoritesOnly && !favorites.length
                  ? 'gallery.empty_favorites'
                  : filtered
                    ? 'gallery.no_matches'
                    : 'gallery.community_empty',
              )}
            </p>
          )}
          <VirtualGrid
            aria-label={t('gallery.zone_community')}
            items={items}
            scrollRef={scrollRef}
            getKey={communityKey}
            columnCount={columns}
            pinnedKeys={pinnedKeys}
            renderCard={(item) => (
              <VoiceCard
                name={item.name}
                language={item.language}
                description={
                  item.instruct
                    ? viInstruct(item.instruct)
                    : item.description || item.audio?.ref_text
                }
                badge={
                  isNewItem(item) && <Badge variant="secondary">{t('gallery.community_new')}</Badge>
                }
                credit={<CreditLine item={item} />}
                favorite={favorites.includes(communityKey(item))}
                favoriteLabel={t('gallery.favorites')}
                onFavorite={() => toggleFavorite(communityKey(item))}
                preview={
                  <AudioPreviewButton
                    onInteract={() => setPreviewKey(communityKey(item))}
                    onPlaying={() => setPlayingKey(communityKey(item))}
                    src={apiPath('/community/items/' + encodeURIComponent(item.id) + '/preview')}
                    fallbackSrc={
                      item.type === 'preset'
                        ? apiPath(
                            '/community/items/' +
                              encodeURIComponent(item.id) +
                              '/preview?local=true',
                          )
                        : undefined
                    }
                    source={communityKey(item)}
                  />
                }
                busy={busy === communityKey(item)}
                disabled={Boolean(busy)}
                onUse={() => void use(item)}
                menu={
                  <VoiceDestinations
                    disabled={Boolean(busy)}
                    onChoose={(target) => void use(item, target)}
                    onDesign={
                      item.type === 'preset' && item.instruct ? () => void design(item) : undefined
                    }
                  />
                }
              />
            )}
          />
          {catalogue.hasNextPage && (
            <Button
              variant="outline"
              disabled={catalogue.isFetchingNextPage}
              onClick={() => void catalogue.fetchNextPage()}
            >
              {t('gallery.load_more')}
            </Button>
          )}
        </div>
      </section>
    </div>
  );
}

function CreditLine({ item }: { item: CommunityItem }) {
  const { t } = useTranslation();
  const profile = authorProfileUrl(item.author);
  const rest = [item.license, viLanguage(item.language)].filter(Boolean).join(' · ');
  return (
    <p className="text-xs text-muted-foreground">
      {profile ? (
        <a
          href={profile}
          target="_blank"
          rel="noopener noreferrer"
          onClick={openAuthor}
          aria-label={t('gallery.community_author_profile', { author: item.author })}
          className="text-primary underline-offset-2 hover:underline"
        >
          {item.author}
        </a>
      ) : (
        item.author
      )}
      {item.author && rest ? ' · ' : ''}
      {rest}
    </p>
  );
}
