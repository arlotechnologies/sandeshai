'use client';
import logoSmall from '@/public/images/logo/logo-white-small.svg';
import MenuCloseButton from '@/src/components/shared/layout/mobile-menu/menu-close-button';
import MobileMenuItem from '@/src/components/shared/layout/mobile-menu/mobile-menu-item';
import { useMobileMenuContext } from '@/src/context/MobileMenuContext';
import { cn } from '@/src/utils/cn';
import Image from 'next/image';
import Link from 'next/link';
import { usePathname } from 'next/navigation';

export interface MobileMenuItem {
  id: string;
  label: string;
  href: string;
}

export interface MobileMenuGroup {
  id: string;
  title: string;
  submenu: MobileMenuItem[];
}

const MobileMenu = ({ menuData }: { menuData: MobileMenuGroup[] }) => {
  const { isOpen, closeMenu } = useMobileMenuContext();
  const pathname = usePathname();

  const isActiveLink = (href: string) =>
    pathname === href || (href !== '#' && pathname.startsWith(href + '/'));

  return (
    <aside
      className={cn(
        'scroll-bar bg-background-13 fixed top-0 right-0 z-9999 h-screen w-full translate-x-full transition-all duration-300 sm:w-1/2 sm:rounded-l-3xl xl:hidden',
        isOpen ? 'translate-x-0 opacity-100' : 'translate-x-full opacity-0'
      )}
    >
      <div className="space-y-4 p-5 sm:p-8 lg:p-9">
        <div className="flex items-center justify-between">
          <Link href="/">
            <span className="sr-only">Home</span>
            <figure className="max-w-[44px]">
              <Image src={logoSmall} alt="Sandesh AI" width={44} height={44} className="block w-full" />
            </figure>
          </Link>
          <MenuCloseButton />
        </div>

        <div className="scroll-bar mt-6 h-[85vh] w-full overflow-x-hidden overflow-y-auto pb-10">
          <ul className="space-y-2">
            {menuData.map((item) => (
              <MobileMenuItem
                key={item.id}
                id={item.id}
                title={item.title}
                hasSubmenu={item.submenu.length > 0}
              >
                {item?.submenu?.map((subItem, idx) => (
                  <li key={subItem.id}>
                    <Link
                      href={subItem.href}
                      onClick={closeMenu}
                      className={cn(
                        'font-inter-tight text-tagline-3 ml-4 block text-left transition-all duration-500 ease-in-out',
                        idx === 0 ? 'py-1.5' : 'py-2.5',
                        isActiveLink(subItem.href)
                          ? 'font-semibold text-white'
                          : 'font-normal text-white/70'
                      )}
                    >
                      {subItem.label}
                    </Link>
                  </li>
                ))}
              </MobileMenuItem>
            ))}
          </ul>

          <div className="mt-8 pt-6 border-t border-white/10 space-y-3">
            <Link
              href="/sign-in"
              onClick={closeMenu}
              className="flex w-full items-center justify-center rounded-xl border border-white/20 bg-white/5 py-3 font-ibm-plex-mono text-tagline-3 font-medium text-white transition-colors hover:bg-white/10"
            >
              Sign In
            </Link>
            <Link
              href="/sign-up"
              onClick={closeMenu}
              className="flex w-full items-center justify-center rounded-xl bg-indigo-600 py-3 font-ibm-plex-mono text-tagline-3 font-bold text-white shadow-lg shadow-indigo-600/30 transition-colors hover:bg-indigo-700"
            >
              Create Account
            </Link>
          </div>
        </div>
      </div>
    </aside>
  );
};

MobileMenu.displayName = 'MobileMenu';
export default MobileMenu;
