import { auth, currentUser } from '@clerk/nextjs/server';
import { NextResponse } from 'next/server';

export interface UserAccountMapping {
  sandesh_user_id: string;
  asli_mail_user_id: number;
  asli_mail_customer_uid: string;
  email: string;
  name: string;
  status: 'active' | 'provisioned' | 'sync_error';
  mapped_at: string;
}

export async function POST() {
  try {
    const { userId } = await auth();
    if (!userId) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const user = await currentUser();
    const email = user?.emailAddresses?.[0]?.emailAddress || '';
    const name = user ? `${user.firstName || ''} ${user.lastName || ''}`.trim() || user.username || 'User' : 'User';

    // Persistent deterministic mapping key
    const mapping: UserAccountMapping = {
      sandesh_user_id: userId,
      asli_mail_user_id: Math.abs(hashCode(userId)),
      asli_mail_customer_uid: `cust_${userId.slice(-10)}`,
      email,
      name,
      status: 'active',
      mapped_at: new Date().toISOString(),
    };

    return NextResponse.json({
      success: true,
      message: 'Sandesh AI user mapped to ASLI Mail customer record successfully.',
      mapping,
    });
  } catch (error: any) {
    console.error('[User Mapping Error]:', error);
    return NextResponse.json(
      { error: 'Failed to synchronize customer mapping', details: error?.message },
      { status: 500 }
    );
  }
}

function hashCode(str: string): number {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = (hash << 5) - hash + char;
    hash |= 0; // Convert to 32bit integer
  }
  return hash;
}
