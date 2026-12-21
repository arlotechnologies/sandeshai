'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import {
  AudienceContact,
  AudienceItem,
  bulkUpsertAudienceContacts,
  createAudience,
  deleteAudience,
  deleteAudienceContact,
  listAudienceContacts,
  listAudiences,
  updateAudienceContact,
  upsertAudienceContact,
} from '@/src/lib/api/emailPlatform';

export default function AudiencesPage() {
  const [workspaceId, setWorkspaceId] = useState('');
  const [audiences, setAudiences] = useState<AudienceItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [contacts, setContacts] = useState<AudienceContact[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  // Create audience form
  const [newAudName, setNewAudName] = useState('');
  const [newAudDesc, setNewAudDesc] = useState('');

  // Add contact form
  const [cEmail, setCEmail] = useState('');
  const [cFirst, setCFirst] = useState('');
  const [cLast, setCLast] = useState('');
  const [bulkText, setBulkText] = useState('');

  async function loadAudiences(ws?: string) {
    try {
      const wsId = ws || workspaceId || (await resolveActiveWorkspaceId());
      if (!wsId) return;
      if (wsId !== workspaceId) setWorkspaceId(wsId);
      const list = await listAudiences(wsId);
      setAudiences(list);
      if (list.length > 0 && (!selectedId || !list.some((a) => a.id === selectedId))) {
        setSelectedId(list[0].id);
      } else if (list.length === 0) {
        setSelectedId('');
        setContacts([]);
      }
      setError('');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load audiences');
    } finally {
      setLoading(false);
    }
  }

  async function loadContacts(audId: string, ws: string, q?: string) {
    if (!audId || !ws) return;
    try {
      setContacts(await listAudienceContacts(audId, ws, q));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load contacts');
    }
  }

  useEffect(() => {
    loadAudiences();
  }, []);

  useEffect(() => {
    if (selectedId && workspaceId) {
      loadContacts(selectedId, workspaceId, search);
    }
  }, [selectedId, workspaceId, search]);

  async function handleCreateAudience(e: React.FormEvent) {
    e.preventDefault();
    if (!newAudName.trim() || !workspaceId) return;
    try {
      const created = await createAudience({
        workspace_id: workspaceId,
        name: newAudName.trim(),
        description: newAudDesc.trim() || undefined,
      });
      setNewAudName('');
      setNewAudDesc('');
      setSelectedId(created.id);
      setNotice(`Created audience "${created.name}".`);
      await loadAudiences(workspaceId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not create audience');
    }
  }

  async function handleDeleteAudience(id: string) {
    if (!workspaceId) return;
    try {
      await deleteAudience(id, workspaceId);
      setNotice('Audience deleted.');
      if (selectedId === id) setSelectedId('');
      await loadAudiences(workspaceId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not delete audience');
    }
  }

  async function handleAddContact(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId || !workspaceId || !cEmail.trim()) return;
    try {
      await upsertAudienceContact(selectedId, workspaceId, {
        email: cEmail.trim(),
        first_name: cFirst.trim() || undefined,
        last_name: cLast.trim() || undefined,
      });
      setCEmail('');
      setCFirst('');
      setCLast('');
      setNotice('Contact saved.');
      await Promise.all([loadContacts(selectedId, workspaceId, search), loadAudiences(workspaceId)]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not add contact');
    }
  }

  async function handleBulkImport() {
    if (!selectedId || !workspaceId || !bulkText.trim()) return;
    const rows = bulkText
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const [email, first_name, last_name] = line.split(',').map((s) => s.trim());
        return { email, first_name: first_name || undefined, last_name: last_name || undefined };
      });
    try {
      const res = await bulkUpsertAudienceContacts(selectedId, workspaceId, rows);
      setBulkText('');
      setNotice(`Imported ${res.created} new, updated ${res.updated}, skipped ${res.invalid} invalid.`);
      await Promise.all([loadContacts(selectedId, workspaceId, search), loadAudiences(workspaceId)]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Bulk import failed');
    }
  }

  async function handleToggleUnsub(c: AudienceContact) {
    if (!selectedId || !workspaceId) return;
    try {
      await updateAudienceContact(selectedId, c.id, workspaceId, { unsubscribed: !c.unsubscribed });
      await Promise.all([loadContacts(selectedId, workspaceId, search), loadAudiences(workspaceId)]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not update contact');
    }
  }

  async function handleDeleteContact(contactId: string) {
    if (!selectedId || !workspaceId) return;
    try {
      await deleteAudienceContact(selectedId, contactId, workspaceId);
      await Promise.all([loadContacts(selectedId, workspaceId, search), loadAudiences(workspaceId)]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not delete contact');
    }
  }

  const activeAudience = audiences.find((a) => a.id === selectedId);

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      <RevealAnimation delay={0.04} instant>
        <div className="border-b border-stroke-1/10 pb-6">
          <h2 className="font-instrument-serif text-3xl text-white font-normal">Audiences & Contacts</h2>
          <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
            Resend-style contact lists for Broadcasts and API automation. Manage subscribers, properties, and opt-outs.
          </p>
        </div>
      </RevealAnimation>

      {error && <div className="p-3 rounded-xl bg-red-500/15 border border-red-500/30 text-red-300 font-ibm-plex-mono text-tagline-4">{error}</div>}
      {notice && <div className="p-3 rounded-xl bg-opai-green/15 border border-opai-green/30 text-opai-green font-ibm-plex-mono text-tagline-4">{notice}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Audiences list + create */}
        <div className="space-y-4">
          <form onSubmit={handleCreateAudience} className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3">
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white">New Audience</h3>
            <input
              value={newAudName}
              onChange={(e) => setNewAudName(e.target.value)}
              placeholder="e.g. Newsletter Subscribers"
              required
              className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4"
            />
            <input
              value={newAudDesc}
              onChange={(e) => setNewAudDesc(e.target.value)}
              placeholder="Description (optional)"
              className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4"
            />
            <button type="submit" className="w-full py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-4 font-bold cursor-pointer hover:opacity-90">
              + Create Audience
            </button>
          </form>

          <div className="p-4 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-2">
            <h3 className="font-inter-tight text-tagline-3 font-bold text-white px-2 pb-1">Your Audiences</h3>
            {loading ? (
              <div className="py-6 text-center text-white/40 font-ibm-plex-mono text-tagline-4">Loading...</div>
            ) : audiences.length === 0 ? (
              <div className="py-6 text-center text-white/40 font-ibm-plex-mono text-tagline-4">No audiences yet.</div>
            ) : (
              audiences.map((a) => (
                <div
                  key={a.id}
                  onClick={() => setSelectedId(a.id)}
                  className={`p-3 rounded-xl border cursor-pointer transition-all ${
                    selectedId === a.id
                      ? 'bg-opai-purple/15 border-opai-purple/40'
                      : 'bg-background-6 border-stroke-1/10 hover:border-stroke-1/25'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-inter-tight text-tagline-3 font-semibold text-white truncate">{a.name}</div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteAudience(a.id);
                      }}
                      className="text-red-400/70 hover:text-red-300 font-ibm-plex-mono text-xs cursor-pointer"
                    >
                      Delete
                    </button>
                  </div>
                  <div className="font-ibm-plex-mono text-tagline-4 text-white/50 mt-1">
                    {a.contact_count} contacts · {a.unsubscribed_count} unsubscribed
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right: Contacts manager */}
        <div className="lg:col-span-2 space-y-4">
          {!activeAudience ? (
            <div className="p-12 rounded-2xl bg-background-5 border border-dashed border-stroke-1/20 text-center text-white/40 font-ibm-plex-mono text-tagline-4">
              Select or create an audience to manage contacts.
            </div>
          ) : (
            <>
              <form onSubmit={handleAddContact} className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-inter-tight text-tagline-2 font-bold text-white">{activeAudience.name}</h3>
                  <span className="font-ibm-plex-mono text-tagline-4 text-white/50">{activeAudience.id}</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-4 gap-2">
                  <input
                    value={cEmail}
                    onChange={(e) => setCEmail(e.target.value)}
                    placeholder="email@example.com"
                    required
                    className="sm:col-span-2 px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4"
                  />
                  <input
                    value={cFirst}
                    onChange={(e) => setCFirst(e.target.value)}
                    placeholder="First name"
                    className="px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4"
                  />
                  <input
                    value={cLast}
                    onChange={(e) => setCLast(e.target.value)}
                    placeholder="Last name"
                    className="px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4"
                  />
                </div>
                <button type="submit" className="px-4 py-2 rounded-xl bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-ibm-plex-mono text-tagline-4 font-bold cursor-pointer">
                  + Add / Upsert Contact
                </button>
              </form>

              <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3">
                <h4 className="font-inter-tight text-tagline-3 font-bold text-white">Bulk Import CSV Lines</h4>
                <textarea
                  rows={3}
                  value={bulkText}
                  onChange={(e) => setBulkText(e.target.value)}
                  placeholder="alice@acme.com,Alice,Chen&#10;bob@acme.com,Bob,Patel"
                  className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4"
                />
                <button type="button" onClick={handleBulkImport} className="px-4 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4 font-semibold cursor-pointer hover:border-opai-purple">
                  Import Contacts
                </button>
              </div>

              <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3">
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search contacts..."
                  className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4"
                />
                <div className="overflow-x-auto font-ibm-plex-mono text-tagline-4">
                  <table className="w-full text-left">
                    <thead className="text-white/40">
                      <tr>
                        <th className="py-2 pr-3">Email</th>
                        <th className="pr-3">Name</th>
                        <th className="pr-3">Status</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {contacts.length === 0 ? (
                        <tr><td colSpan={4} className="py-8 text-center text-white/40">No contacts found.</td></tr>
                      ) : (
                        contacts.map((c) => (
                          <tr key={c.id} className="border-t border-stroke-1/10">
                            <td className="py-2 pr-3 text-white">{c.email}</td>
                            <td className="pr-3 text-white/70">{`${c.first_name || ''} ${c.last_name || ''}`.trim() || '—'}</td>
                            <td className="pr-3">
                              <span className={`px-2 py-0.5 rounded border text-xs ${c.unsubscribed ? 'text-red-300 border-red-500/30 bg-red-500/10' : 'text-opai-green border-opai-green/30 bg-opai-green/10'}`}>
                                {c.unsubscribed ? 'UNSUBSCRIBED' : 'SUBSCRIBED'}
                              </span>
                            </td>
                            <td className="space-x-2">
                              <button type="button" onClick={() => handleToggleUnsub(c)} className="text-opai-cyan hover:underline cursor-pointer">
                                {c.unsubscribed ? 'Resubscribe' : 'Unsubscribe'}
                              </button>
                              <button type="button" onClick={() => handleDeleteContact(c.id)} className="text-red-400 hover:underline cursor-pointer">
                                Remove
                              </button>
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
