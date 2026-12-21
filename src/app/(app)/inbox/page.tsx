'use client';

import { Suspense, useState, useEffect } from 'react';
import { useSearchParams } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { ListSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';
import {
  getInboxMessages,
  getPriorityMessages,
  getInboxStats,
  toggleMessageRead,
  toggleMessageStar,
  toggleMessageArchive,
  sendInboxReply,
  SyncedMessage,
  InboxStats,
} from '@/src/lib/api/inbox';
import { getMailboxes, syncMailbox, Mailbox } from '@/src/lib/api/mailboxes';
import {
  MailIcon,
  SendIcon,
  StarIcon,
  ArchiveIcon,
  SparklesIcon,
  RefreshCwIcon,
  SearchIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  ZapIcon,
  BotIcon,
} from '@/src/components/shared/icons/untitled-icons';

type FilterType = 'all' | 'priority' | 'unread' | 'positive' | 'negative' | 'starred' | 'sent' | 'archived';

function InboxPageContent() {
  const searchParams = useSearchParams();
  const threadParam = searchParams.get('thread');
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');
  const [messages, setMessages] = useState<SyncedMessage[]>([]);
  const [selectedMessage, setSelectedMessage] = useState<SyncedMessage | null>(null);
  const [stats, setStats] = useState<InboxStats | null>(null);
  const [mailboxes, setMailboxes] = useState<Mailbox[]>([]);
  const [activeFilter, setActiveFilter] = useState<FilterType>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  // Reply state
  const [replyText, setReplyText] = useState('');
  const [sendingReply, setSendingReply] = useState(false);
  const [replySuccess, setReplySuccess] = useState(false);

  const loadInbox = async (filter: FilterType = activeFilter, search: string = searchQuery) => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      if (wsId && wsId !== workspaceId) setWorkspaceId(wsId);
      if (!wsId) {
        setMessages([]);
        setStats(null);
        setMailboxes([]);
        return;
      }

      const [statsData, mbData] = await Promise.all([
        getInboxStats(wsId).catch(() => null),
        getMailboxes(wsId).catch(() => []),
      ]);
      setStats(statsData);
      setMailboxes(mbData);

      let msgs: SyncedMessage[] = [];
      if (filter === 'priority') {
        msgs = await getPriorityMessages(wsId);
      } else {
        msgs = await getInboxMessages(wsId, filter, undefined, search);
      }

      setMessages(msgs);
      if (msgs.length > 0) {
        setSelectedMessage((prev) => {
          if (threadParam) {
            const byThread = msgs.find((m) => m.id === threadParam || m.thread_id === threadParam);
            if (byThread) return byThread;
          }
          if (!prev) return msgs[0];
          const found = msgs.find((m) => m.id === prev.id);
          return found || msgs[0];
        });
      } else {
        setSelectedMessage(null);
      }
    } catch (err) {
      console.error('Error loading inbox messages:', err);
      toast.error('Failed to load inbox', 'Could not fetch workspace messages.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInbox(activeFilter, searchQuery);
  }, [activeFilter]);

  const handleSyncAll = async () => {
    if (syncing) return;
    try {
      setSyncing(true);
      setSyncMessage(null);
      if (mailboxes.length === 0) {
        setSyncMessage('No mailboxes connected. Add a mailbox in Settings to sync.');
        return;
      }
      for (const mb of mailboxes) {
        await syncMailbox(mb.id);
      }
      setSyncMessage('Mailbox sync completed.');
      await loadInbox(activeFilter, searchQuery);
    } catch (err) {
      setSyncMessage('Sync completed with warnings.');
    } finally {
      setSyncing(false);
    }
  };

  const handleToggleRead = async (msg: SyncedMessage) => {
    if (!workspaceId) return;
    const prevRead = msg.is_read;
    const nextRead = !prevRead;
    setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, is_read: nextRead } : m)));
    if (selectedMessage?.id === msg.id) {
      setSelectedMessage((prev) => (prev ? { ...prev, is_read: nextRead } : null));
    }
    try {
      await toggleMessageRead(msg.id, nextRead, workspaceId);
    } catch {
      setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, is_read: prevRead } : m)));
      toast.error('Update failed', 'Could not change read status.');
    }
  };

  const handleToggleStar = async (msg: SyncedMessage) => {
    if (!workspaceId) return;
    const prevStarred = msg.is_starred;
    const nextStarred = !prevStarred;
    setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, is_starred: nextStarred } : m)));
    if (selectedMessage?.id === msg.id) {
      setSelectedMessage((prev) => (prev ? { ...prev, is_starred: nextStarred } : null));
    }
    try {
      await toggleMessageStar(msg.id, nextStarred, workspaceId);
    } catch {
      setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, is_starred: prevStarred } : m)));
      toast.error('Update failed', 'Could not change star status.');
    }
  };

  const handleToggleArchive = async (msg: SyncedMessage) => {
    if (!workspaceId) return;
    const prevMsgs = messages;
    const nextArchive = !msg.is_archived;
    setMessages((prev) => prev.filter((m) => m.id !== msg.id));
    if (selectedMessage?.id === msg.id) {
      setSelectedMessage(null);
    }
    try {
      await toggleMessageArchive(msg.id, nextArchive, workspaceId);
    } catch {
      setMessages(prevMsgs);
      toast.error('Update failed', 'Could not archive message.');
    }
  };

  const handleSendReply = async () => {
    if (!selectedMessage || !replyText.trim() || sendingReply || !workspaceId) return;
    try {
      setSendingReply(true);
      setReplySuccess(false);
      await sendInboxReply(selectedMessage.id, workspaceId, replyText.trim());
      setReplySuccess(true);
      setReplyText('');
      toast.success('Reply sent', 'Your response was queued for delivery.');
      setTimeout(() => setReplySuccess(false), 4000);
      await loadInbox(activeFilter, searchQuery);
    } catch (err: unknown) {
      toast.error('Failed to send reply', err instanceof Error ? err.message : String(err));
    } finally {
      setSendingReply(false);
    }
  };

  const handleInsertRecommendedResponse = () => {
    if (selectedMessage?.analysis?.recommended_response) {
      setReplyText(selectedMessage.analysis.recommended_response);
    }
  };

  const filters: { id: FilterType; label: string; count?: number }[] = [
    { id: 'all', label: 'All Inbound', count: stats?.total_messages },
    { id: 'priority', label: 'Priority Inbox', count: stats?.priority_count },
    { id: 'unread', label: 'Unread', count: stats?.unread_count },
    { id: 'positive', label: 'Positive Replies', count: stats?.positive_replies },
    { id: 'negative', label: 'Negative / Objections' },
    { id: 'starred', label: 'Starred' },
    { id: 'sent', label: 'Sent' },
    { id: 'archived', label: 'Archived' },
  ];

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* ── HEADER ─────────────────────────────────────────────────────── */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              Unified Inbox & AI Priority
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              {stats?.total_messages || 0} synchronized messages • {stats?.unread_count || 0} unread • {stats?.priority_count || 0} priority items
            </p>
          </div>

          <div className="flex items-center gap-3">
            {syncMessage && (
              <span className="font-ibm-plex-mono text-[11px] text-opai-cyan">
                {syncMessage}
              </span>
            )}
            <button
              type="button"
              onClick={handleSyncAll}
              disabled={syncing}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 disabled:opacity-50 cursor-pointer"
            >
              <RefreshCwIcon className={`size-3.5 ${syncing ? 'animate-spin' : ''}`} />
              <span>{syncing ? 'Syncing Mailboxes...' : 'Sync Mailboxes'}</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* ── MAIN INBOX CONTAINER ───────────────────────────────────────── */}
      <RevealAnimation delay={0.05} instant>
        <div
          className="flex flex-col lg:flex-row rounded-3xl border border-stroke-1/10 bg-background-5 overflow-hidden shadow-2xl"
          style={{ height: 'calc(100vh - 230px)', minHeight: '620px' }}
        >
          {/* ─ LEFT PANEL: THREAD LIST & FILTERS (380px) ─ */}
          <div className="w-full lg:w-[400px] border-r border-stroke-1/10 flex flex-col shrink-0 bg-background-5">
            {/* Search Input */}
            <div className="p-3 border-b border-stroke-1/10">
              <div className="relative">
                <SearchIcon className="size-4 absolute left-3 top-1/2 -translate-y-1/2 text-white/40" />
                <input
                  type="text"
                  placeholder="Search sender, subject, or content..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && loadInbox(activeFilter, searchQuery)}
                  className="w-full pl-9 pr-3 py-2 rounded-xl bg-white/[0.03] border border-white/10 text-white placeholder-white/40 font-inter-tight text-tagline-3 focus:outline-none focus:border-opai-purple/50 transition-all"
                />
              </div>
            </div>

            {/* Filter Tabs */}
            <div className="flex items-center gap-1.5 p-2.5 border-b border-stroke-1/10 overflow-x-auto no-scrollbar">
              {filters.map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setActiveFilter(f.id)}
                  className={`px-3 py-1.5 rounded-xl font-ibm-plex-mono text-[11px] whitespace-nowrap transition-all cursor-pointer flex items-center gap-1.5 ${
                    activeFilter === f.id
                      ? 'bg-opai-purple text-white font-semibold shadow-xs'
                      : 'bg-white/[0.02] text-white/60 hover:text-white hover:bg-white/[0.06]'
                  }`}
                >
                  <span>{f.label}</span>
                  {typeof f.count === 'number' && f.count > 0 && (
                    <span className="size-4 rounded-full bg-white/20 text-[9px] flex items-center justify-center font-bold">
                      {f.count}
                    </span>
                  )}
                </button>
              ))}
            </div>

            {/* Messages Scrollable List */}
            <div className="flex-1 overflow-y-auto divide-y divide-white/5">
              {loading ? (
                <div className="p-4">
                  <ListSkeleton count={5} />
                </div>
              ) : messages.length === 0 ? (
                <div className="p-8 text-center">
                  <p className="font-instrument-serif text-xl text-white font-normal mb-1">
                    No messages found
                  </p>
                  <p className="font-inter-tight text-tagline-4 text-white/50">
                    No emails match the current filter. Synchronize your connected mailboxes to fetch new messages.
                  </p>
                </div>
              ) : (
                messages.map((msg) => {
                  const isSelected = selectedMessage?.id === msg.id;
                  const priority = msg.analysis?.priority || 'NORMAL';
                  const isMeeting = msg.analysis?.meeting_requested;
                  const isPositive = msg.analysis?.sentiment === 'POSITIVE';

                  return (
                    <div
                      key={msg.id}
                      onClick={() => {
                        setSelectedMessage(msg);
                        if (!msg.is_read) handleToggleRead(msg);
                      }}
                      className={`p-4 cursor-pointer transition-all flex flex-col gap-1.5 ${
                        isSelected
                          ? 'bg-opai-purple/10 border-l-4 border-l-opai-purple'
                          : msg.is_read
                          ? 'bg-transparent hover:bg-white/[0.02]'
                          : 'bg-white/[0.04] hover:bg-white/[0.06]'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 overflow-hidden">
                          {!msg.is_read && (
                            <span className="size-2 rounded-full bg-opai-green shrink-0 animate-pulse" />
                          )}
                          <span className={`font-inter-tight text-tagline-3 truncate ${msg.is_read ? 'text-white/80' : 'text-white font-semibold'}`}>
                            {msg.from_name || msg.from_email}
                          </span>
                        </div>
                        <span className="font-ibm-plex-mono text-[10px] text-white/40 shrink-0">
                          {msg.message_date ? new Date(msg.message_date).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}
                        </span>
                      </div>

                      <div className="flex items-center gap-2">
                        <span className={`font-inter-tight text-tagline-3 truncate ${msg.is_read ? 'text-white/70' : 'text-white font-medium'}`}>
                          {msg.subject}
                        </span>
                      </div>

                      <p className="font-inter-tight text-tagline-4 text-white/40 line-clamp-1">
                        {msg.analysis?.short_summary || msg.snippet || msg.body_text}
                      </p>

                      <div className="flex items-center justify-between gap-2 pt-1">
                        <span
                          className={`font-ibm-plex-mono text-[9px] uppercase font-bold px-2 py-0.5 rounded ${
                            isMeeting
                              ? 'bg-opai-lemon/15 text-opai-lemon border border-opai-lemon/30'
                              : isPositive
                              ? 'bg-opai-green/15 text-opai-green border border-opai-green/30'
                              : 'bg-white/5 text-white/60 border border-white/10'
                          }`}
                        >
                          {priority.replace('_', ' ')}
                        </span>

                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleToggleStar(msg);
                            }}
                            className={`p-1 rounded hover:bg-white/10 ${msg.is_starred ? 'text-opai-lemon' : 'text-white/30'}`}
                          >
                            <StarIcon className="size-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleToggleArchive(msg);
                            }}
                            className="p-1 rounded text-white/30 hover:text-white hover:bg-white/10"
                          >
                            <ArchiveIcon className="size-3.5" />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {/* ─ RIGHT PANEL: MESSAGE DETAIL & AI COPILOT REPLY (Flex-1) ─ */}
          <div className="flex-1 flex flex-col bg-background-5 overflow-hidden">
            {!selectedMessage ? (
              <div className="flex-1 flex items-center justify-center p-8">
                <EmptyState
                  icon={<MailIcon className="size-6" />}
                  title="Select an Email"
                  description="Select any conversation from the list to inspect AI sentiment, buying signals, and send intelligent replies."
                />
              </div>
            ) : (
              <div className="flex-1 flex flex-col overflow-y-auto">
                {/* Message Header */}
                <div className="p-6 border-b border-stroke-1/10 space-y-4">
                  <div className="flex items-start justify-between gap-4">
                    <div className="space-y-1">
                      <h2 className="font-instrument-serif text-2xl text-white font-normal">
                        {selectedMessage.subject}
                      </h2>
                      <div className="flex flex-wrap items-center gap-2 text-tagline-4 font-inter-tight text-white/60">
                        <span>From: <strong className="text-white">{selectedMessage.from_name || selectedMessage.from_email}</strong> &lt;{selectedMessage.from_email}&gt;</span>
                        <span>•</span>
                        <span>{selectedMessage.message_date ? new Date(selectedMessage.message_date).toLocaleString() : ''}</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => handleToggleStar(selectedMessage)}
                        className={`p-2 rounded-xl border border-white/10 ${selectedMessage.is_starred ? 'bg-opai-lemon/10 text-opai-lemon' : 'bg-white/5 text-white/60'}`}
                      >
                        <StarIcon className="size-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleToggleArchive(selectedMessage)}
                        className="p-2 rounded-xl border border-white/10 bg-white/5 text-white/60 hover:text-white"
                      >
                        <ArchiveIcon className="size-4" />
                      </button>
                    </div>
                  </div>

                  {/* AI Intelligence Summary Card */}
                  {selectedMessage.analysis && (
                    <div className="p-4 rounded-2xl border border-opai-purple/30 bg-opai-purple/5 space-y-3">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <SparklesIcon className="size-4 text-opai-purple" />
                          <span className="font-ibm-plex-mono text-tagline-4 text-white font-semibold">
                            AI Email Intelligence
                          </span>
                        </div>
                        <span className="font-ibm-plex-mono text-[10px] text-opai-cyan font-bold px-2 py-0.5 rounded bg-opai-cyan/10 border border-opai-cyan/20">
                          {selectedMessage.analysis.intent} • {selectedMessage.analysis.sentiment}
                        </span>
                      </div>

                      <p className="font-inter-tight text-tagline-3 text-white/80">
                        {selectedMessage.analysis.short_summary}
                      </p>

                      {selectedMessage.analysis.requested_action && (
                        <div className="flex items-start gap-2 pt-2 border-t border-white/5">
                          <span className="font-ibm-plex-mono text-[10px] text-white/50 uppercase shrink-0 pt-0.5">
                            Action Requested:
                          </span>
                          <span className="font-inter-tight text-tagline-4 text-opai-green font-medium">
                            {selectedMessage.analysis.requested_action}
                          </span>
                        </div>
                      )}

                      {selectedMessage.analysis.recommended_response && (
                        <div className="pt-2 border-t border-white/5 flex items-center justify-between gap-3">
                          <span className="font-inter-tight text-tagline-4 text-white/60 italic truncate">
                            AI Proposed: "{selectedMessage.analysis.recommended_response}"
                          </span>
                          <button
                            type="button"
                            onClick={handleInsertRecommendedResponse}
                            className="px-3 py-1 rounded-lg bg-opai-purple/20 text-opai-purple hover:bg-opai-purple/30 font-ibm-plex-mono text-[11px] font-semibold transition-all shrink-0 cursor-pointer"
                          >
                            Use AI Response
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>

                {/* Message Body Content */}
                <div className="p-6 flex-1 space-y-4 font-inter-tight text-tagline-3 text-white/90 leading-relaxed whitespace-pre-wrap">
                  {selectedMessage.body_text || selectedMessage.snippet || '(Empty email body)'}
                </div>

                {/* Reply Composer Form */}
                <div className="p-6 border-t border-stroke-1/10 bg-background-5/90 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-inter-tight text-tagline-3 font-semibold text-white">
                      Reply to {selectedMessage.from_name || selectedMessage.from_email}
                    </span>
                    {replySuccess && (
                      <span className="flex items-center gap-1 font-ibm-plex-mono text-[11px] text-opai-green">
                        <CheckCircleIcon className="size-3.5" />
                        <span>Reply dispatched successfully</span>
                      </span>
                    )}
                  </div>

                  <textarea
                    rows={3}
                    placeholder="Write your email response or click 'Use AI Response' above..."
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    className="w-full p-3.5 rounded-2xl bg-white/[0.03] border border-white/10 text-white placeholder-white/40 font-inter-tight text-tagline-3 focus:outline-none focus:border-opai-purple transition-all resize-none"
                  />

                  <div className="flex items-center justify-between gap-3">
                    <span className="font-ibm-plex-mono text-[11px] text-white/40">
                      Dispatched via verified workspace mailbox
                    </span>
                    <button
                      type="button"
                      onClick={handleSendReply}
                      disabled={sendingReply || !replyText.trim()}
                      className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 disabled:opacity-50 cursor-pointer"
                    >
                      <SendIcon className="size-3.5" />
                      <span>{sendingReply ? 'Sending...' : 'Send Reply'}</span>
                    </button>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}

export default function InboxPage() {
  return (
    <Suspense fallback={<div className="p-8 text-white/50 font-ibm-plex-mono text-sm">Loading inbox...</div>}>
      <InboxPageContent />
    </Suspense>
  );
}
