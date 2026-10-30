import AuthLeftPanel from '@/src/components/auth/auth-left-panel';
import Image from 'next/image';
import LogoWhiteSmall from '@/public/images/logo/logo-white-small.svg';
import Link from 'next/link';
import { ReactNode } from 'react';

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen flex">

      {/* ── Left Panel — Aurora (sticky full height) ─────────── */}
      <div className="hidden lg:block w-[48%] xl:w-[50%] flex-shrink-0 sticky top-0 h-screen">
        <AuthLeftPanel />
      </div>

      {/* ── Right Panel — White background ─────────────────────── */}
      <div className="flex-1 min-w-0 flex flex-col min-h-screen bg-white overflow-y-auto">

        {/* Mobile top nav (visible only on small screens where left panel is hidden) */}
        <header className="flex lg:hidden items-center justify-between px-6 py-4 flex-shrink-0 border-b border-gray-100">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center group-hover:bg-indigo-100 transition-all">
              <Image src={LogoWhiteSmall} alt="Sandesh AI" width={20} height={20} className="invert" />
            </div>
            <span className="font-bold text-gray-800 text-sm tracking-tight group-hover:text-indigo-600 transition-colors">
              Sandesh AI
            </span>
          </Link>

          <Link
            href="/"
            className="flex items-center gap-1.5 text-xs font-mono text-gray-400 hover:text-gray-700 transition-colors"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M19 12H5M12 19l-7-7 7-7" />
            </svg>
            Back to site
          </Link>
        </header>

        {/* Clerk form — centred, no max-width squeezing */}
        <div className="flex-1 flex items-center justify-center px-6 sm:px-12 md:px-16 py-12">
          <div className="w-full max-w-[440px]">
            {children}
          </div>
        </div>
      </div>
    </div>
  );
}
