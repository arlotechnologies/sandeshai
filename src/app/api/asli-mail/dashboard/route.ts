import { auth, currentUser } from '@clerk/nextjs/server';
import { NextResponse } from 'next/server';
import { DEMO_EMAIL, DEMO_MODE } from '@/src/lib/demo';

export interface AsliMailDashboardData {
  customer: {
    uid: string;
    name: string;
    email: string;
    status: string;
    timezone: string;
  };
  quotas: {
    sendingCreditsUsed: number;
    sendingCreditsLimit: number;
    sendingCreditsUsedPercentage: number;
    listsCount: number;
    maxLists: number;
    listsUsedPercentage: number;
    campaignsCount: number;
    maxCampaigns: number;
    campaignsUsedPercentage: number;
    subscribersCount: number;
    maxSubscribers: number;
    subscribersUsedPercentage: number;
  };
  recentCampaigns: Array<{
    uid: string;
    name: string;
    subject: string;
    status: string;
    deliveredCount: number;
    openRate: number;
    clickRate: number;
    bounceRate: number;
    updatedAt: string;
  }>;
  listGrowth: {
    labels: string[];
    data: number[];
  };
  sendingServers: Array<{
    uid: string;
    name: string;
    type: string;
    status: string;
    quotaUsed: number;
    quotaLimit: number;
  }>;
  automationsCount: number;
  templatesCount: number;
}

export async function GET() {
  try {
    let email = '';
    let name = 'Customer';
    let uid = 'demo-user';

    if (DEMO_MODE) {
      email = DEMO_EMAIL;
      name = 'Demo User';
      uid = 'cust_demo';
    } else {
      const { userId } = await auth();
      if (!userId) {
        return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
      }
      const user = await currentUser();
      email = user?.emailAddresses?.[0]?.emailAddress || '';
      name = user ? `${user.firstName || ''} ${user.lastName || ''}`.trim() || user.username || 'Customer' : 'Customer';
      uid = `cust_${userId.slice(-10)}`;
    }

    const backendBase = (process.env.BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
    const headers: Record<string, string> = email ? { 'X-User-Email': email } : {};

    const [summaryRes, orgsRes] = await Promise.all([
      fetch(`${backendBase}/api/v1/dashboard/summary`, { headers, cache: 'no-store' }).catch(() => null),
      fetch(`${backendBase}/api/v1/organizations`, { headers, cache: 'no-store' }).catch(() => null),
    ]);

    const summary = summaryRes?.ok ? await summaryRes.json() : null;
    const orgs = orgsRes?.ok ? await orgsRes.json() : [];

    let wsId = '';
    if (Array.isArray(orgs) && orgs.length > 0) {
      const wssRes = await fetch(`${backendBase}/api/v1/workspaces?organization_id=${orgs[0].id}`, { headers, cache: 'no-store' }).catch(() => null);
      const wss = wssRes?.ok ? await wssRes.json() : [];
      if (Array.isArray(wss) && wss.length > 0) wsId = wss[0].id;
    }

    const [campsRes, mbRes, autoRes, tmplRes] = wsId
      ? await Promise.all([
          fetch(`${backendBase}/api/v1/campaigns?workspace_id=${wsId}`, { headers, cache: 'no-store' }).catch(() => null),
          fetch(`${backendBase}/api/v1/mailboxes?workspace_id=${wsId}`, { headers, cache: 'no-store' }).catch(() => null),
          fetch(`${backendBase}/api/v1/automations?workspace_id=${wsId}`, { headers, cache: 'no-store' }).catch(() => null),
          fetch(`${backendBase}/api/v1/templates?workspace_id=${wsId}`, { headers, cache: 'no-store' }).catch(() => null),
        ])
      : [null, null, null, null];

    const camps = campsRes?.ok ? await campsRes.json() : [];
    const mailboxes = mbRes?.ok ? await mbRes.json() : [];
    const automations = autoRes?.ok ? await autoRes.json() : [];
    const templates = tmplRes?.ok ? await tmplRes.json() : [];

    const sentUsed = Number(summary?.total_emails_sent || 0);
    const leadsCount = Number(summary?.total_leads || 0);
    const campList = Array.isArray(camps) ? camps : [];
    const mbList = Array.isArray(mailboxes) ? mailboxes : [];
    const autoList = Array.isArray(automations) ? automations : [];
    const tmplList = Array.isArray(templates) ? templates : [];
    const weeklyVol = Array.isArray(summary?.weekly_volume) ? summary.weekly_volume : [];

    const dashboardData: AsliMailDashboardData = {
      customer: { uid, name: summary?.user_first_name || name, email, status: 'active', timezone: 'UTC' },
      quotas: {
        sendingCreditsUsed: sentUsed,
        sendingCreditsLimit: 10000,
        sendingCreditsUsedPercentage: (sentUsed / 10000) * 100,
        listsCount: campList.length > 0 ? Math.max(1, campList.length) : 0,
        maxLists: 50,
        listsUsedPercentage: (Math.min(50, campList.length) / 50) * 100,
        campaignsCount: campList.length,
        maxCampaigns: 100,
        campaignsUsedPercentage: (campList.length / 100) * 100,
        subscribersCount: leadsCount,
        maxSubscribers: 25000,
        subscribersUsedPercentage: (leadsCount / 25000) * 100,
      },
      recentCampaigns: campList.slice(0, 5).map((c: Record<string, unknown>) => {
        const sent = Number(c.sent_count || 0);
        const replies = Number(c.replies_count || 0);
        const bounced = Number(c.bounced_count || 0);
        return {
          uid: String(c.id || ''),
          name: String(c.name || 'Campaign'),
          subject: String(c.description || ''),
          status: String(c.status || 'DRAFT'),
          deliveredCount: sent,
          openRate: sent > 0 ? Math.round((replies / sent) * 100) : 0,
          clickRate: 0,
          bounceRate: sent > 0 ? Math.round((bounced / sent) * 100) : 0,
          updatedAt: String(c.updated_at || new Date().toISOString()),
        };
      }),
      listGrowth: {
        labels: weeklyVol.map((v: { day: string }) => v.day),
        data: weeklyVol.map((v: { sent: number }) => v.sent),
      },
      sendingServers: mbList.map((m: Record<string, unknown>) => ({
        uid: String(m.id || ''),
        name: String(m.display_name || m.email || 'Mailbox'),
        type: String(m.provider || 'SMTP'),
        status: String(m.status || 'CONNECTED').toLowerCase(),
        quotaUsed: Number(m.sent_today || 0),
        quotaLimit: Number(m.daily_limit || 100),
      })),
      automationsCount: autoList.length,
      templatesCount: tmplList.length,
    };

    return NextResponse.json(dashboardData);
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : 'Unknown error';
    console.error('[ASLI Mail API Error]:', error);
    return NextResponse.json(
      { error: 'Sandesh AI services are temporarily unavailable. Please try again.', details: message },
      { status: 500 }
    );
  }
}
