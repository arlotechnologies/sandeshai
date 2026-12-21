import { NextRequest, NextResponse } from 'next/server';
import { DEMO_MODE } from '@/src/lib/demo';

const PUBLIC_PREFIXES = [
  '/',
  '/pricing',
  '/about',
  '/contact',
  '/features',
  '/services',
  '/team',
  '/blog',
  '/case-study',
  '/privacy',
  '/terms',
  '/acceptable-use',
  '/anti-spam',
  '/sign-in',
  '/sign-up',
  '/login',
  '/signup',
  '/forgot-password',
  '/auth/callback',
  '/invite/accept',
  '/api/v1/public',
  '/api/auth/',
  '/api/asli-mail',
  '/api/admin/verify',
];

function isPublicPath(pathname: string): boolean {
  if (pathname === '/') return true;
  return PUBLIC_PREFIXES.some((prefix) => prefix !== '/' && pathname.startsWith(prefix));
}

export default function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const hasSessionCookie = Boolean(
    request.cookies.get('arlo_access_token')?.value ||
      request.cookies.get('arlo_refresh_token')?.value ||
      request.cookies.get('nexsas_token')?.value
  );

  // If already signed in and visiting auth pages, send directly to dashboard
  if (
    hasSessionCookie &&
    (pathname.startsWith('/sign-in') ||
      pathname.startsWith('/sign-up') ||
      pathname.startsWith('/login') ||
      pathname.startsWith('/signup'))
  ) {
    return NextResponse.redirect(new URL('/dashboard', request.url));
  }

  // Protect non-public routes (skipped only in local non-production demo mode)
  if (!DEMO_MODE && !isPublicPath(pathname) && !hasSessionCookie) {
    const signInUrl = new URL('/sign-in', request.url);
    signInUrl.searchParams.set('redirect', pathname);
    return NextResponse.redirect(signInUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    '/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)',
    '/(api|trpc)(.*)',
  ],
};
