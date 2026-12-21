import { NextResponse } from 'next/server';
import { getServerArloUser } from '@/src/lib/arlo-server';
import { DEMO_MODE } from '@/src/lib/demo';

// Fail closed when PLATFORM_ADMIN_EMAILS is unset in production
const DESIGNATED_ADMIN_EMAILS = (process.env.PLATFORM_ADMIN_EMAILS || '')
  .split(',')
  .map((e) => e.trim().toLowerCase())
  .filter(Boolean);

export async function GET(request: Request) {
  try {
    const user = await getServerArloUser(request);
    if (!user) {
      return NextResponse.json({ authorized: false, error: 'Authentication required' }, { status: 401 });
    }

    if (DEMO_MODE) {
      return NextResponse.json({
        authorized: true,
        admin: {
          userId: user.id,
          email: user.email,
          name: 'Demo Operator',
          role: 'platform_admin',
          verifiedAt: new Date().toISOString(),
        },
      });
    }

    const email = user.email.toLowerCase();
    const isDesignatedEmail = DESIGNATED_ADMIN_EMAILS.length > 0 && DESIGNATED_ADMIN_EMAILS.includes(email);

    if (!isDesignatedEmail) {
      console.warn(`[Security Alert] Unauthorized access attempt to private admin by user ${user.id} (${email})`);
      return NextResponse.json(
        { authorized: false, error: 'Forbidden: Platform Administrator privileges required.' },
        { status: 403 }
      );
    }

    return NextResponse.json({
      authorized: true,
      admin: {
        userId: user.id,
        email,
        name: user.name || 'Platform Administrator',
        role: 'platform_admin',
        verifiedAt: new Date().toISOString(),
      },
    });
  } catch (error: unknown) {
    console.error('[Admin Verify Error]:', error);
    return NextResponse.json({ authorized: false, error: 'Internal authorization error' }, { status: 500 });
  }
}
