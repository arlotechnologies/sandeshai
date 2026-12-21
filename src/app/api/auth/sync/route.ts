import { NextResponse } from 'next/server';
import { getServerArloUser } from '@/src/lib/arlo-server';

export async function POST(request: Request) {
  try {
    const user = await getServerArloUser(request);
    if (!user) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
    }

    const backendBase = (process.env.BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
    const headers: Record<string, string> = {};
    if (user.accessToken) {
      headers['Authorization'] = `Bearer ${user.accessToken}`;
    }
    if (user.email) {
      headers['X-User-Email'] = user.email;
    }

    let organizationId: string | null = null;
    let workspaceId: string | null = null;
    let workspaceName = `${user.name}'s Workspace`;
    let summary: Record<string, unknown> | null = null;

    try {
      const syncRes = await fetch(`${backendBase}/api/v1/auth/arlo/sync`, {
        method: 'POST',
        headers,
        cache: 'no-store',
      });
      if (syncRes.ok) {
        const synced = await syncRes.json();
        organizationId = synced.organization_id || null;
        workspaceId = synced.workspace_id || null;
        workspaceName = synced.workspace_name || workspaceName;
      }
      const sumRes = await fetch(
        `${backendBase}/api/v1/dashboard/summary${workspaceId ? `?workspace_id=${workspaceId}` : ''}`,
        { headers, cache: 'no-store' }
      );
      if (sumRes.ok) {
        summary = await sumRes.json();
      }
    } catch {
      // Backend sync optional when unavailable
    }

    return NextResponse.json({
      user: {
        id: user.id,
        email: user.email,
        name: user.name,
        emailVerified: user.emailVerified,
        provider: user.provider,
        organizationId,
        workspaceId,
      },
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
    return NextResponse.json({ error: 'Failed to sync user data', message }, { status: 500 });
  }
}

export async function GET(request: Request) {
  return POST(request);
}
