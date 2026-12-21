'use client';

import Sidebar from '@/src/components/app/sidebar/sidebar';
import Topbar from '@/src/components/app/topbar/topbar';
import CommandPalette from '@/src/components/app/command-palette/command-palette';
import { ArloAuthProvider, useArloAuth } from '@/src/context/ArloAuthContext';
import { ThemeProvider, useTheme } from '@/src/context/ThemeContext';
import { ToastProvider } from '@/src/context/ToastContext';
import { DEMO_MODE } from '@/src/lib/demo';
import { useRouter } from 'next/navigation';
import { ReactNode, useEffect } from 'react';

function AppLayoutContent({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { isLoaded, isSignedIn } = useArloAuth();
  const { theme } = useTheme();

  useEffect(() => {
    if (!DEMO_MODE && isLoaded && !isSignedIn) {
      router.replace('/sign-in');
    }
  }, [isLoaded, isSignedIn, router]);

  const isLight = theme === 'light';

  if (!isLoaded || (!DEMO_MODE && !isSignedIn)) {
    return (
      <div className={`flex h-screen w-screen items-center justify-center ${isLight ? 'bg-slate-50' : 'bg-[#090b10]'}`}>
        <div className="flex flex-col items-center gap-4">
          <div className="size-10 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
          <span className={`font-ibm-plex-mono text-tagline-3 ${isLight ? 'text-slate-500' : 'text-white/50'}`}>
            Loading Sandesh AI workspace…
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className={`flex h-screen overflow-hidden transition-colors duration-200 ${
      isLight ? 'bg-slate-50 text-slate-900' : 'bg-[#090b10] text-white'
    }`}>
      <Sidebar />
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        <Topbar />
        <main className={`flex-1 overflow-y-auto overflow-x-hidden p-6 lg:p-8 ${isLight ? 'bg-slate-50' : 'bg-[#090b10]'}`} data-lenis-prevent>
          {children}
        </main>
      </div>
    </div>
  );
}

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <ToastProvider>
        <CommandPalette />
        <AppLayoutContent>{children}</AppLayoutContent>
      </ToastProvider>
    </ThemeProvider>
  );
}
