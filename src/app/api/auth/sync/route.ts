import { auth, currentUser } from '@clerk/nextjs/server';
import { NextResponse } from 'next/server';

export async function POST() {
  try {
    const { userId } = await auth();
    if (!userId) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const user = await currentUser();
    const email = user?.emailAddresses?.[0]?.emailAddress || '';
    const name = user ? `${user.firstName || ''} ${user.lastName || ''}`.trim() || user.username || 'User' : 'User';

    // Default auto-provisioned workspace and preferences for Sandesh AI
    const syncData = {
      user: {
        id: userId,
        email,
        name,
        avatarUrl: user?.imageUrl || null,
      },
      workspace: {
        id: `ws_${userId.slice(-12)}`,
        name: `${name}'s Workspace`,
        slug: `${name.toLowerCase().replace(/\s+/g, '-')}-workspace`,
        plan: 'pro',
      },
      preferences: {
        theme: 'dark',
        aiModel: 'Groq Llama 3.3 70B',
        copilotEnabled: true,
        emailNotifications: true,
        highIntentThreshold: 85,
      },
      usage: {
        leadsScored: 1480,
        highIntentLeads: 42,
        emailsSentThisMonth: 5840,
        meetingsBooked: 24,
      },
      status: 'synced',
    };

    return NextResponse.json(syncData);
  } catch (error: any) {
    console.error('Error during Sandesh AI user sync:', error);
    return NextResponse.json(
      { error: 'Failed to sync user data', message: error?.message },
      { status: 500 }
    );
  }
}

export async function GET() {
  return POST();
}
