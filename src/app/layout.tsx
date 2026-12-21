import SmoothScrollProvider from '@/src/components/animation/smooth-scroll';
import { ArloAuthProvider } from '@/src/context/ArloAuthContext';
import { fontVariables } from '@/src/utils/font';
import { ReactNode, Suspense } from 'react';
import './globals.css';

export default function RootLayout({
  children,
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${fontVariables} antialiased bg-background-5 text-white/90 selection:bg-opai-purple/30 selection:text-white`}>
        <ArloAuthProvider>
          <Suspense>
            <SmoothScrollProvider>
              {children}
            </SmoothScrollProvider>
          </Suspense>
        </ArloAuthProvider>
      </body>
    </html>
  );
}
