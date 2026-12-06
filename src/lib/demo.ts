/**
 * Local-only demo mode. Skips Clerk sign-in so the dashboard can be explored
 * against the seeded demo workspace (see backend/seed_demo.py).
 *
 * Requires BOTH a non-production build and NEXT_PUBLIC_DEMO_MODE=true.
 * The backend additionally only honours the X-User-Email header when DEBUG=true.
 */
export const DEMO_MODE =
  process.env.NODE_ENV !== 'production' && process.env.NEXT_PUBLIC_DEMO_MODE === 'true';

export const DEMO_EMAIL = 'demo@sandesh.dev';

interface IdRow {
  id: string;
}

/** Establish a local session for the seeded demo user. Returns true on success. */
export async function bootstrapDemoSession(): Promise<boolean> {
  if (!DEMO_MODE || typeof window === 'undefined') return false;
  try {
    const base = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
    const headers = { 'X-User-Email': DEMO_EMAIL };
    const orgs: IdRow[] = await fetch(`${base}/organizations`, { headers }).then((r) => r.json());
    if (!Array.isArray(orgs) || !orgs.length) return false;
    const wss: IdRow[] = await fetch(`${base}/workspaces?organization_id=${orgs[0].id}`, { headers }).then((r) =>
      r.json()
    );
    if (!Array.isArray(wss) || !wss.length) return false;

    localStorage.setItem(
      'nexsas_session',
      JSON.stringify({
        id: 'demo-user',
        email: DEMO_EMAIL,
        name: 'Demo User',
        organizationId: orgs[0].id,
        workspaceId: wss[0].id,
      })
    );
    localStorage.setItem('nexsas_workspace_id', wss[0].id);
    localStorage.setItem('nexsas_onboarding_completed', 'true');
    return true;
  } catch {
    return false;
  }
}
