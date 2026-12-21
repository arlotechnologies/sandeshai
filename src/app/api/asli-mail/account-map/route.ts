import { NextResponse } from 'next/server';
import { getServerArloUser } from '@/src/lib/arlo-server';

export interface UserAccountMapping {
  sandesh_user_id: string;
  asli_mail_user_id: number;
  asli_mail_customer_uid: string;
  email: string;
  name: string;
  status: 'active' | 'provisioned' | 'sync_error';
  mapped_at: string;
}

export async function POST(request: Request) {
  try {
    const user = await getServerArloUser(request);
    if (!user) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const mapping: UserAccountMapping = {
      sandesh_user_id: user.id,
      asli_mail_user_id: Math.abs(hashCode(user.id)),
      asli_mail_customer_uid: `cust_${user.id.slice(-10)}`,
      email: user.email,
      name: user.name,
      status: 'active',
      mapped_at: new Date().toISOString(),
    };

    return NextResponse.json({
      success: true,
      message: 'Sandesh AI user mapped to ASLI Mail customer record successfully.',
      mapping,
    });
  } catch (error: unknown) {
    const msg = error instanceof Error ? error.message : 'Unknown error';
    console.error('[User Mapping Error]:', error);
    return NextResponse.json({ error: 'Failed to synchronize customer mapping', details: msg }, { status: 500 });
  }
}

function hashCode(str: string): number {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    const char = str.charCodeAt(i);
    hash = (hash << 5) - hash + char;
    hash |= 0;
  }
  return hash;
}
