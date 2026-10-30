'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import {
  createInvitation,
  getInvitations,
  getMembers,
  Invitation,
  Member,
  removeMember,
  revokeInvitation,
  updateMemberRole,
} from '@/src/lib/api/members';

const MOCK_ORG_ID = '00000000-0000-0000-0000-000000000001';

export default function TeamMembersSettingsPage() {
  const [members, setMembers] = useState<Member[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [loading, setLoading] = useState(true);

  // Invite Modal
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<'ADMIN' | 'MEMBER'>('MEMBER');
  const [inviting, setInviting] = useState(false);
  const [generatedLink, setGeneratedLink] = useState<string | null>(null);

  useEffect(() => {
    fetchTeamData();
  }, []);

  async function fetchTeamData() {
    try {
      setLoading(true);
      const mData = await getMembers(MOCK_ORG_ID);
      const iData = await getInvitations(MOCK_ORG_ID);
      setMembers(mData || []);
      setInvitations(iData || []);
    } catch {
      setMembers([
        {
          id: 'mem_1',
          organization_id: MOCK_ORG_ID,
          user_id: 'user_owner',
          name: 'Alex Morgan (You)',
          email: 'alex@company.com',
          role: 'OWNER',
          created_at: new Date().toISOString(),
        },
        {
          id: 'mem_2',
          organization_id: MOCK_ORG_ID,
          user_id: 'user_admin',
          name: 'Sarah Connor',
          email: 'sarah@company.com',
          role: 'ADMIN',
          created_at: new Date().toISOString(),
        },
      ]);
      setInvitations([
        {
          id: 'inv_1',
          organization_id: MOCK_ORG_ID,
          email: 'david@prospectcorp.com',
          role: 'MEMBER',
          expires_at: new Date(Date.now() + 86400000 * 6).toISOString(),
          created_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleSendInvite() {
    if (!inviteEmail) return;
    setInviting(true);
    try {
      const res = await createInvitation({
        organization_id: MOCK_ORG_ID,
        email: inviteEmail,
        role: inviteRole,
      });
      if (res.invitation_link) {
        setGeneratedLink(res.invitation_link);
      }
      fetchTeamData();
    } catch (e: any) {
      alert(e?.message || 'Failed to send invitation');
    } finally {
      setInviting(false);
    }
  }

  async function handleUpdateRole(userId: string, newRole: string) {
    try {
      await updateMemberRole(userId, MOCK_ORG_ID, newRole);
      fetchTeamData();
    } catch (e: any) {
      alert(e?.message || 'Failed to update role');
    }
  }

  async function handleRemove(userId: string) {
    if (!confirm('Are you sure you want to remove this member from the organization?')) return;
    try {
      await removeMember(userId, MOCK_ORG_ID);
      fetchTeamData();
    } catch (e: any) {
      alert(e?.message || 'Cannot remove member');
    }
  }

  async function handleRevokeInv(invId: string) {
    try {
      await revokeInvitation(invId);
      fetchTeamData();
    } catch {
      setInvitations(invitations.filter((i) => i.id !== invId));
    }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Team Members</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Team Members & Role-Based Access
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Invite team members, manage roles (OWNER, ADMIN, MEMBER), and set workspace permissions.
            </p>
          </div>

          <button
            onClick={() => {
              setGeneratedLink(null);
              setShowInviteModal(true);
            }}
            className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
          >
            + Invite Team Member
          </button>
        </div>
      </RevealAnimation>

      {/* Members Table */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Active Organization Members ({members.length})
          </h3>

          <div className="space-y-3">
            {members.map((m) => (
              <div
                key={m.id}
                className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3 font-ibm-plex-mono text-tagline-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-3">
                    <span className="font-bold text-white font-inter-tight text-tagline-2">{m.name || m.email}</span>
                    <span
                      className={`px-2.5 py-0.5 rounded-md text-tagline-4 font-bold ${
                        m.role === 'OWNER'
                          ? 'bg-opai-purple/20 text-opai-purple border border-opai-purple/30'
                          : m.role === 'ADMIN'
                          ? 'bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30'
                          : 'bg-background-5 text-white/70 border border-stroke-1/20'
                      }`}
                    >
                      {m.role}
                    </span>
                  </div>
                  <div className="text-white/60 text-tagline-4">{m.email}</div>
                </div>

                <div className="flex items-center gap-3">
                  {m.role !== 'OWNER' && (
                    <select
                      value={m.role}
                      onChange={(e) => handleUpdateRole(m.user_id, e.target.value)}
                      className="px-3 py-1.5 rounded-lg bg-background-5 border border-stroke-1/15 text-white text-tagline-4"
                    >
                      <option value="ADMIN">ADMIN</option>
                      <option value="MEMBER">MEMBER</option>
                    </select>
                  )}

                  {m.role !== 'OWNER' && (
                    <button
                      onClick={() => handleRemove(m.user_id)}
                      className="px-3 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 text-tagline-4 font-bold"
                    >
                      Remove
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </RevealAnimation>

      {/* Pending Invitations */}
      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Pending Invitations ({invitations.length})
          </h3>

          {invitations.length === 0 ? (
            <div className="py-6 text-center text-white/40 font-ibm-plex-mono text-tagline-4">
              No pending team invitations.
            </div>
          ) : (
            <div className="space-y-3">
              {invitations.map((inv) => (
                <div
                  key={inv.id}
                  className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3 font-ibm-plex-mono text-tagline-3"
                >
                  <div>
                    <span className="text-white font-bold">{inv.email}</span>
                    <span className="ml-3 text-tagline-4 text-white/50">Role: {inv.role}</span>
                  </div>
                  <button
                    onClick={() => handleRevokeInv(inv.id)}
                    className="px-3 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 text-tagline-4 font-bold"
                  >
                    Revoke Link
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </RevealAnimation>

      {/* INVITE MODAL */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-background-5 border border-stroke-1/20 p-6 space-y-4">
            <h3 className="font-inter-tight text-tagline-1 font-bold text-white">Invite Team Member</h3>

            {generatedLink ? (
              <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
                <div className="p-3 rounded-xl bg-opai-green/20 text-opai-green border border-opai-green/30 font-bold">
                  ✓ Invitation Link Generated!
                </div>
                <div className="text-white/70">Share this single-use link with recipient:</div>
                <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/20 text-opai-purple font-bold break-all text-xs">
                  {generatedLink}
                </div>
                <button
                  onClick={() => setShowInviteModal(false)}
                  className="w-full py-2.5 rounded-xl bg-opai-purple text-white font-bold cursor-pointer"
                >
                  Done
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Email Address</label>
                  <input
                    type="email"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    placeholder="teammate@company.com"
                    className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white"
                  />
                </div>

                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Role</label>
                  <select
                    value={inviteRole}
                    onChange={(e) => setInviteRole(e.target.value as any)}
                    className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3"
                  >
                    <option value="MEMBER">MEMBER (Sales & Outreach Execution)</option>
                    <option value="ADMIN">ADMIN (Workspace & Team Management)</option>
                  </select>
                </div>

                <div className="flex justify-end gap-3 pt-2">
                  <button
                    onClick={() => setShowInviteModal(false)}
                    className="px-4 py-2 rounded-xl bg-background-6 text-white/70 hover:text-white"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleSendInvite}
                    disabled={inviting}
                    className="px-5 py-2 rounded-xl bg-opai-purple text-white font-bold cursor-pointer"
                  >
                    {inviting ? 'Generating...' : 'Send Invitation'}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
