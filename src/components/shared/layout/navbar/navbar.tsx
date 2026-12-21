'use client';

import LogoWhiteSmall from '@/public/images/logo/logo-white-small.svg';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { DefaultLinkButton } from '@/src/components/shared/ui/button/default-link-button';
import { PrimaryLinkButton } from '@/src/components/shared/ui/button/primary-link-button';
import { MobileMenuProvider, useMobileMenuContext } from '@/src/context/MobileMenuContext';
import { mobileMenuData } from '@/src/data/mobile-meu';
import { useNavbarScroll } from '@/src/hooks/useScrollHeader';
import { useArloAuth } from '@/src/context/ArloAuthContext';
import { cn } from '@/src/utils/cn';
import Image from 'next/image';
import Link from 'next/link';
import MobileMenu from '../mobile-menu/mobile-menu';

const GUEST_NAV_ITEMS = [
  { label: 'Home', href: '/' },
  { label: 'Features', href: '/services' },
  { label: 'Pricing', href: '/pricing' },
  { label: 'About', href: '/about' },
  { label: 'Contact', href: '/contact' },
];

const AUTH_NAV_ITEMS = [
  { label: 'Dashboard', href: '/dashboard' },
  { label: 'Leads', href: '/leads' },
  { label: 'Campaigns', href: '/campaigns' },
  { label: 'Inbox', href: '/inbox' },
  { label: 'CRM', href: '/crm' },
  { label: 'Automations', href: '/automations' },
  { label: 'Analytics', href: '/analytics' },
  { label: 'Copilot', href: '/copilot' },
  { label: 'Settings', href: '/settings' },
];

const NavbarInner = () => {
  const { toggleMenu } = useMobileMenuContext();
  const { isScrolled } = useNavbarScroll(150);
  const { isSignedIn, user, signOut } = useArloAuth();

  return (
    <header
      className={cn(
        'fixed left-1/2 z-50 mx-auto w-full max-w-[350px] -translate-x-1/2 transition-all duration-500 md:max-w-[640px] lg:max-w-[860px] xl:max-w-[1100px] 2xl:max-w-[1320px]',
        isScrolled ? 'top-2' : 'top-6'
      )}
    >
      <RevealAnimation direction="up" offset={100} delay={0.1} instant>
        <nav
          className="bg-background-2/15 border-stroke-3/18 fixed left-1/2 z-50 mx-auto flex w-full max-w-[350px] -translate-x-1/2 items-center justify-between rounded-2xl border py-1.5 pr-5 pl-2 backdrop-blur-[80px] md:max-w-[640px] lg:max-w-[860px] lg:gap-8 lg:py-2 lg:pr-3 lg:pl-3 xl:max-w-[1100px] xl:py-1.5 2xl:max-w-[1320px]"
          data-opai-animate
          data-opai-animate-delay="0.8"
          data-direction="top"
        >
          {/* Brand Logo & Name */}
          <Link href="/" className="flex items-center gap-2.5 group" aria-label="Sandesh AI home">
            <figure className="size-9 rounded-xl bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center group-hover:bg-indigo-600/30 transition-all">
              <Image
                src={LogoWhiteSmall}
                alt="Sandesh AI"
                width={22}
                height={22}
                priority
              />
            </figure>
            <span className="font-instrument-serif text-xl font-bold tracking-tight text-white group-hover:text-indigo-300 transition-colors">
              Sandesh AI
            </span>
          </Link>

          {/* Guest Navigation */}
          {!isSignedIn ? (
            <>
              <ul className="relative hidden items-center gap-6 lg:flex">
                {GUEST_NAV_ITEMS.map(({ label, href }) => (
                  <li key={label} className="nav-link-item group/nav-item relative py-2">
                    <div className="pointer-events-none absolute inset-0">
                      <div className="nav-item-line absolute top-0 left-1/2 h-[0.9px] w-0 -translate-x-1/2 rounded-full bg-radial-[circle,#FFFFFF_0%,#7C8EA52E_100%] opacity-100 transition-all duration-500 ease-out group-hover/nav-item:w-16" />
                    </div>
                    <Link href={href} className="nav-link relative z-5 flex items-center gap-1.5">
                      <span className="nav-item-text text-tagline-3 font-ibm-plex-mono text-white/70 transition-colors duration-300 group-hover/nav-item:text-white">
                        {label}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>

              <div className="hidden lg:flex items-center gap-3">
                <Link
                  href="/sign-in"
                  className="text-tagline-3 font-ibm-plex-mono text-white/80 hover:text-white transition-colors cursor-pointer px-3 py-1.5"
                >
                  Login
                </Link>
                <DefaultLinkButton href="/sign-up" className="w-fit cursor-pointer">
                  Get Started
                </DefaultLinkButton>
              </div>
            </>
          ) : (
            <>
              <ul className="relative hidden items-center gap-4 lg:flex lg:gap-5">
                {AUTH_NAV_ITEMS.map(({ label, href }) => (
                  <li key={label} className="nav-link-item group/nav-item relative py-2">
                    <div className="pointer-events-none absolute inset-0">
                      <div className="nav-item-line absolute top-0 left-1/2 h-[0.9px] w-0 -translate-x-1/2 rounded-full bg-radial-[circle,#FFFFFF_0%,#7C8EA52E_100%] opacity-100 transition-all duration-500 ease-out group-hover/nav-item:w-14" />
                    </div>
                    <Link href={href} className="nav-link relative z-5 flex items-center">
                      <span className="nav-item-text text-xs font-ibm-plex-mono text-white/75 transition-colors duration-300 group-hover/nav-item:text-white">
                        {label}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>

              <div className="hidden lg:flex items-center gap-3">
                <Link
                  href="/dashboard"
                  className="text-xs font-ibm-plex-mono text-white/90 hover:text-white transition-colors px-3 py-1.5 rounded-xl border border-indigo-500/30 bg-indigo-600/20 hover:bg-indigo-600/30 backdrop-blur-md"
                >
                  Launch App ➔
                </Link>
                <button
                  type="button"
                  onClick={() => signOut('/')}
                  title={`Sign out (${user?.email || ''})`}
                  className="size-8 rounded-full bg-indigo-600 text-white text-xs font-bold border border-white/20 cursor-pointer"
                >
                  {(user?.name || user?.email || 'U').slice(0, 2).toUpperCase()}
                </button>
              </div>
            </>
          )}

          {/* Mobile menu hamburger */}
          <button
            type="button"
            onClick={toggleMenu}
            className="flex cursor-pointer flex-col items-end justify-center space-y-2 lg:hidden"
            aria-label="Toggle menu"
          >
            <span className="sr-only">Toggle menu</span>
            <span className="bg-background-7 block h-px w-9" />
            <span className="bg-background-7 block h-px w-6" />
          </button>
        </nav>
      </RevealAnimation>
    </header>
  );
};

const Navbar = () => {
  return (
    <MobileMenuProvider>
      <NavbarInner />
      <MobileMenu menuData={mobileMenuData} />
    </MobileMenuProvider>
  );
};

Navbar.displayName = 'Navbar';
export default Navbar;
