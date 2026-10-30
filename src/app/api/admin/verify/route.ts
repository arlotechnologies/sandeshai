import { auth, currentUser } from '@clerk/nextjs/server';
import { NextResponse } from 'next/server';

// Designated administrator accounts or environment-defined admin emails
const DESIGNATED_ADMIN_EMAILS = (process.env.PLATFORM_ADMIN_EMAILS || 'admin@sandesh.ai,operator@sandesh.ai,durga@sandesh.ai').split(',').map(e => e.trim().toLowerCase());

export async function GET() {
  try {
    const { userId } = await auth();
    if (!userId) {
      return NextResponse.json(
        { authorized: false, error: 'Authentication required' },
        { status: 401 }
      );
    }

    const user = await currentUser();
    const email = user?.emailAddresses?.[0]?.emailAddress?.toLowerCase() || '';
    const isMetadataAdmin = (user?.publicMetadata?.role as string) === 'admin' || (user?.publicMetadata?.is_admin as boolean) === true;
    const isDesignatedEmail = DESIGNATED_ADMIN_EMAILS.includes(email);

    // Strict server-side authorization
    const isAuthorized = isMetadataAdmin || isDesignatedEmail;

    if (!isAuthorized) {
      console.warn(`[Security Alert] Unauthorized access attempt to private admin by user ${userId} (${email})`);
      return NextResponse.json(
        { authorized: false, error: 'Forbidden: Platform Administrator privileges required.' },
        { status: 403 }
      );
    }

    return NextResponse.json({
      authorized: true,
      admin: {
        userId,
        email,
        name: `${user?.firstName || ''} ${user?.lastName || ''}`.trim() || 'Platform Administrator',
        role: 'platform_admin',
        verifiedAt: new Date().toISOString(),
      },
    });
  } catch (error: any) {
    console.error('[Admin Verify Error]:', error);
    return NextResponse.json(
      { authorized: false, error: 'Internal authorization error' },
      { status: 500 }
    );
  }
}
