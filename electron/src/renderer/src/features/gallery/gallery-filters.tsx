import type { ReactNode } from 'react';
import { ChevronRightIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';

/** A full-width row in the library filter pane. */
export function FilterRow({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick(): void;
  children: ReactNode;
}) {
  return (
    <Button
      className="h-9 w-full justify-start gap-2.5 rounded-lg px-2.5 font-normal [&_svg]:text-muted-foreground"
      variant={active ? 'secondary' : 'ghost'}
      aria-pressed={active}
      onClick={onClick}
    >
      {children}
    </Button>
  );
}

export type FilterOption = { value: string; label: string; count?: number };

/** A folding group of single-choice options; the chosen one stays visible in its heading. */
export function FilterGroup({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly FilterOption[];
  value?: string;
  onChange(value: string): void;
}) {
  const chosen = options.find((option) => option.value === value);
  return (
    <details className="group rounded-lg border border-border/45 bg-background/25 px-2.5 py-2 text-xs transition-colors open:bg-background/40">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 font-medium">
        <ChevronRightIcon className="size-3.5 shrink-0 text-muted-foreground transition-transform group-open:rotate-90" />
        <span className="truncate">
          {label}
          {chosen ? ': ' + chosen.label : ''}
        </span>
      </summary>
      <div className="mt-2 flex flex-wrap gap-1">
        {options.map((option) => (
          <Button
            key={option.value}
            size="xs"
            variant={value === option.value ? 'secondary' : 'ghost'}
            aria-pressed={value === option.value}
            onClick={() => onChange(option.value)}
          >
            <span className="truncate">{option.label}</span>
            {option.count !== undefined && (
              <span className="text-muted-foreground tabular-nums">{option.count}</span>
            )}
          </Button>
        ))}
      </div>
    </details>
  );
}
