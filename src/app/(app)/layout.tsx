'use client';

import Sidebar from '@/src/components/app/sidebar/sidebar';
import Topbar from '@/src/components/app/topbar/topbar';
import { ThemeProvider, useTheme } from '@/src/context/ThemeContext';
import { useAuth, useUser } from '@clerk/nextjs';
import { useRouter } from 'next/navigation';
import { ReactNode, useEffect, useState } from 'react';

function AppLayoutContent({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { isLoaded, isSignedIn } = useAuth();
  const { user } = useUser();
  const { theme } = useTheme();
  const [isSynced, setIsSynced] = useState(false);

  useEffect(() => {
    if (isLoaded) {
      if (!isSignedIn) {
        router.replace('/sign-in');
      } else {
        // Trigger auto-sync for workspace and user preferences
        fetch('/api/auth/sync', { method: 'POST' })
          .then(() => setIsSynced(true))
          .catch(() => setIsSynced(true));
      }
    }
  }, [isLoaded, isSignedIn, user, router]);

  const isLight = theme === 'light';

  if (!isLoaded || (!isSignedIn && !isSynced)) {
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
      {/* Sidebar — fixed, never scrolls */}
      <Sidebar />

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        {/* Topbar — fixed at top */}
        <Topbar />

        {/* Page Content — only this scrolls */}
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
      <AppLayoutContent>{children}</AppLayoutContent>
    </ThemeProvider>
  );
}
