// LDVoice: the upstream Support page (donations, sponsors, Discord, Pro) is
// replaced by the author's own page. The VoiceStudio credit and AGPL-3.0 notice
// stay, as the licence requires.
import { ScaleIcon, UserRoundIcon } from 'lucide-react';
import { ExternalLink } from '@/components/external-link';
import { appVersion } from '@/components/bridge';
import authorLogo from '../../../../../public/author-logo.webp';
import { AUTHOR } from '@shared/utils/contactLinks';

export function SupportSettings() {
  const version = appVersion();
  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 py-4">
      <div className="flex items-center justify-center rounded-xl bg-[#096a61] px-8 py-6">
        <img src={authorLogo} alt={AUTHOR.name} className="h-24 w-auto object-contain" />
      </div>
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">LDVoice{version ? ` ${version}` : ''}</h2>
        <p className="text-sm text-muted-foreground">
          Studio giọng nói AI chạy ngay trên máy tính của bạn: đọc văn bản, nhân bản giọng,
          lồng tiếng, phụ đề. Dữ liệu và giọng nói được giữ trong máy và mạng cục bộ.
        </p>
        <ul className="space-y-2 text-sm">
          <li className="flex items-center gap-2">
            <UserRoundIcon aria-hidden="true" className="size-4 text-primary" />
            Tác giả: <strong>{AUTHOR.name}</strong>
          </li>
        </ul>
      </section>
      <section className="space-y-1 border-t border-border pt-4 text-xs text-muted-foreground">
        <p className="flex items-center gap-2">
          <ScaleIcon aria-hidden="true" className="size-3.5" />
          Giấy phép GNU AGPL-3.0. Không có bảo hành.
        </p>
        <p>
          LDVoice dựa trên mã nguồn mở VoiceStudio © Palash Deb và cộng đồng (
          <ExternalLink href="https://github.com/debpalash/VoiceStudio" variant="ghost" showIcon={false} className="h-auto px-0 text-xs">
            github.com/debpalash/VoiceStudio
          </ExternalLink>
          ). Các model AI có giấy phép riêng (model OmniVoice: CC BY-NC, phi thương mại).
        </p>
      </section>
    </div>
  );
}
