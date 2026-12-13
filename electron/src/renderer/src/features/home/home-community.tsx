import { Link } from '@tanstack/react-router';
import { UserRoundIcon } from 'lucide-react';
import { brandIcon } from '@/lib/brand';
import { AUTHOR } from '@shared/utils/contactLinks';

// LDVoice: the author's card in place of the upstream donate/Discord/sponsors row.
export function HomeCommunity() {
  return (
    <div className="home-community">
      <Link to="/settings/support" className="home-community-support">
        <img src={brandIcon} alt="" width={72} height={72} loading="lazy" />
        <span>LDVoice · {AUTHOR.name}</span>
      </Link>
      <div className="home-community-contacts">
        <Link to="/settings/support" className="home-community-contact inline-flex items-center gap-1.5">
          <UserRoundIcon aria-hidden="true" data-slot="contact-icon" className="size-4 shrink-0" />
          Tác giả
        </Link>
      </div>
    </div>
  );
}
