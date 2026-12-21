import { auth, currentUser } from '@clerk/nextjs/server';
import { NextResponse } from 'next/server';
import { DEMO_EMAIL, DEMO_MODE } from '@/src/lib/demo';

export async function POST() {
  try {
    let userId = 'demo-user';
    let email = DEMO_EMAIL;
    let name = 'Demo User';
    let avatarUrl: string | null = null;

    if (!DEMO_MODE) {
      const session = await auth();
      if (!session.userId) {
        return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
      }
      userId = session.userId;
      const user = await currentUser();
      email = user?.emailAddresses?.[0]?.emailAddress || '';
      name = user ? `${user.firstName || ''} ${user.lastName || ''}`.trim() || user.username || 'User' : 'User';
      avatarUrl = user?.imageUrl || null;
    }

    const backendBase = (process.env.BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
    const headers: Record<string, string> = email ? { 'X-User-Email': email } : {};

    let organizationId: string | null = null;
    let workspaceId: string | null = null;
    let workspaceName = `${name}'s Workspace`;
    let summary: Record<string, unknown> | null = null;

    try {
      const orgsRes = await fetch(`${backendBase}/api/v1/organizations`, { headers, cache: 'no-store' });
      if (orgsRes.ok) {
        const orgs = await orgsRes.json();
        if (Array.isArray(orgs) && orgs.length > 0) {
          organizationId = orgs[0].id;
          const wssRes = await fetch(`${backendBase}/api/v1/workspaces?organization_id=${orgs[0].id}`, { headers, cache: 'no-store' });
          if (wssRes.ok) {
            const wss = await wssRes.json();
            if (Array.isArray(wss) && wss.length > 0) {
              workspaceId = wss[0].id;
              workspaceName = wss[0].name || workspaceName;
            }
          }
        }
      }
      const sumRes = await fetch(`${backendBase}/api/v1/dashboard/summary${workspaceId ? `?workspace_id=${workspaceId}` : ''}`, { headers, cache: 'no-store' });
      if (sumRes.ok) {
        summary = await sumRes.json();
      }
    } catch {
      // Backend sync optional when unavailable
    }

    return NextResponse.json({
      user: { id: userId, email, name, avatarUrl, organizationId, workspaceId },
      workspace: {
        id: workspaceId,
        name: workspaceName,
        slug: workspaceName.toLowerCase().replace(/\s+/g, '-'),
      },
      preferences: {
        theme: 'dark',
        aiModel: 'Groq Cloud AI',
        copilotEnabled: true,
        emailNotifications: true,
        highIntentThreshold: 85,
      },
      usage: {
        leadsScored: Number(summary?.qualified_leads || 0),
        highIntentLeads: Number(summary?.interested_prospects || 0),
        emailsSentThisMonth: Number(summary?.total_emails_sent || 0),
        meetingsBooked: Number(summary?.meetings_requested || 0),
      },
      status: 'synced',
    });
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : 'Unknown error';
    console.error('Error during Sandesh AI user sync:', error);
    return NextResponse.json(
      { error: 'Failed to sync user data', message },
      { status: 500 }
    );
  }
}

export async function GET() {
  return POST();
}
