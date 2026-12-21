'use client';

import { useTheme } from '@/src/context/ThemeContext';
import { useArloAuth } from '@/src/context/ArloAuthContext';
import { usePathname } from 'next/navigation';
import { useState, useRef, useEffect } from 'react';
import Link from 'next/link';
import {
  SearchIcon,
  BellIcon,
  SunIcon,
  MoonIcon,
  SparklesIcon,
  CalendarIcon,
  MessageSquareIcon,
  HeadphonesIcon,
  MailIcon,
  AlertCircleIcon,
  CheckCircleIcon,
} from '@/src/components/shared/icons/untitled-icons';
import {
  getNotifications,
  getUnreadNotificationCount,
  markAllNotificationsRead,
  markNotificationRead,
  NotificationItem,
} from '@/src/lib/api/notifications';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { DEMO_MODE } from '@/src/lib/demo';

const PAGE_TITLES: Record<string, { title: string; subtitle?: string }> = {
  '/dashboard': { title: 'Command Center', subtitle: 'Live outreach KPIs, inbox priorities & AI insights' },
  '/dashboard-archived': { title: 'Command Center', subtitle: 'Live outreach KPIs, inbox priorities & AI insights' },
  '/copilot': { title: 'Sandesh AI Copilot', subtitle: 'Autonomous outreach strategist & command runner' },
  '/leads': { title: 'Prospect Directory', subtitle: 'Manage your leads & AI intent fit scores' },
  '/companies': { title: 'Target Accounts', subtitle: 'Company intelligence & tech stack inferences' },
  '/ai/icp': { title: 'AI ICP Studio', subtitle: 'Define ideal customer buyer personas' },
  '/ai/insights': { title: 'AI Insights', subtitle: 'Fit score distribution & high-intent signals' },
  '/campaigns': { title: 'Outreach Campaigns', subtitle: 'Multi-channel automated campaigns' },
  '/sequences': { title: 'Sequences', subtitle: 'Automated email sequence steps' },
  '/inbox': { title: 'Unified Inbox', subtitle: 'Classified prospect replies & AI drafting' },
  '/crm': { title: 'CRM Pipeline', subtitle: 'Manage deal stages and revenue velocity' },
  '/analytics': { title: 'Analytics & Reporting', subtitle: 'Deliverability & conversion insights' },
  '/automations': { title: 'Automations Engine', subtitle: 'n8n workflows & event-driven triggers' },
  '/domains': { title: 'Sending Domains', subtitle: 'DKIM, SPF, DMARC verification & warmup' },
  '/email-logs': { title: 'Email Logs', subtitle: 'Live delivery events, bounces & opens' },
  '/agent': { title: 'AI Reply Agent', subtitle: 'Autonomous triage & reply policy controls' },
  '/developers': { title: 'Developers & API', subtitle: 'REST API keys, transactional send & webhooks' },
  '/experiments': { title: 'A/B Experiments', subtitle: 'Subject line & email copy variants' },
  '/templates': { title: 'Email Templates', subtitle: 'High-converting copy library' },
  '/settings': { title: 'Settings', subtitle: 'Workspace & outreach configuration' },
  '/platform-admin': { title: 'Platform Admin', subtitle: 'Operator controls, health & readiness' },
  '/onboarding': { title: 'Workspace Setup', subtitle: 'Configure domain & email mailboxes' },
};

function formatTimeAgo(dateStr: string) {
  try {
    const diffMs = Date.now() - new Date(dateStr).getTime();
    const diffMin = Math.floor(diffMs / 60000);
    if (diffMin < 1) return 'Just now';
    if (diffMin < 60) return `${diffMin}m ago`;
    const diffHours = Math.floor(diffMin / 60);
    if (diffHours < 24) return `${diffHours}h ago`;
    const diffDays = Math.floor(diffHours / 24);
    return `${diffDays}d ago`;
  } catch {
    return 'Recently';
  }
}

export default function Topbar() {
  const pathname = usePathname();
  const { theme, toggleTheme } = useTheme();
  const { user, signOut } = useArloAuth();
  const [accountOpen, setAccountOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const notifRef = useRef<HTMLDivElement>(null);
  const isLight = theme === 'light';

  // Determine active page title
  const matchedKey = Object.keys(PAGE_TITLES).find(
    (key) => pathname === key || (key !== '/dashboard' && pathname.startsWith(key))
  );
  const pageInfo = matchedKey ? PAGE_TITLES[matchedKey] : { title: 'Dashboard', subtitle: 'Sandesh AI Engine' };

  // Load real notifications
  const loadNotifications = async () => {
    try {
      const workspaceId = await resolveActiveWorkspaceId();
      if (!workspaceId) return;
      const [notifs, unreadRes] = await Promise.all([
        getNotifications(workspaceId, false, 20).catch(() => []),
        getUnreadNotificationCount(workspaceId).catch(() => ({ unread_count: 0 })),
      ]);
      setNotifications(notifs || []);
      setUnreadCount(unreadRes?.unread_count || 0);
    } catch {
      setNotifications([]);
      setUnreadCount(0);
    }
  };

  useEffect(() => {
    loadNotifications();
    const interval = setInterval(loadNotifications, 30000);
    return () => clearInterval(interval);
  }, []);

  // Close notifications popover on click outside
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (notifRef.current && !notifRef.current.contains(event.target as Node)) {
        setNotificationsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const markAllRead = async () => {
    try {
      const workspaceId = await resolveActiveWorkspaceId();
      if (!workspaceId) return;
      await markAllNotificationsRead(workspaceId);
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch (e) {
      console.error('Failed to mark notifications read:', e);
    }
  };

  const markSingleRead = async (id: string) => {
    try {
      const workspaceId = await resolveActiveWorkspaceId();
      if (!workspaceId) return;
      await markNotificationRead(id, workspaceId);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch (e) {
      console.error('Failed to mark notification read:', e);
    }
  };

  return (
    <header
      className={`flex h-16 shrink-0 items-center justify-between border-b px-6 lg:px-8 transition-colors duration-200 ${isLight
        ? 'bg-white border-slate-200/90 text-slate-900 shadow-xs'
        : 'bg-[#090b10] border-white/10 text-white'
        }`}
    >
      {/* Left: Page Title */}
      <div className="flex flex-col">
        <h1 className={`font-inter-tight text-tagline-1 font-semibold leading-tight ${isLight ? 'text-slate-900' : 'text-white'}`}>
          {pageInfo.title}
        </h1>
        {pageInfo.subtitle && (
          <span className={`font-ibm-plex-mono text-[11px] mt-0.5 ${isLight ? 'text-slate-500 font-medium' : 'text-white/40'}`}>
            {pageInfo.subtitle}
          </span>
        )}
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-2.5">
        {/* Search Bar */}
        <div className="relative">
          {searchOpen ? (
            <div className={`flex items-center gap-2 rounded-xl border px-3 py-2 transition-all duration-300 shadow-sm ${isLight
              ? 'bg-slate-50 border-indigo-300 text-slate-900 ring-2 ring-indigo-500/20'
              : 'bg-background-5 border-purple-500/40 text-white ring-2 ring-purple-500/20'
              }`}>
              <SearchIcon className={`size-4 ${isLight ? 'text-indigo-600' : 'text-purple-400'}`} />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search prospects, companies…"
                className={`bg-transparent font-inter-tight text-tagline-3 w-48 md:w-56 focus:outline-none ${isLight ? 'text-slate-900 placeholder:text-slate-400' : 'text-white placeholder:text-white/40'
                  }`}
                autoFocus
                onBlur={() => {
                  if (!searchQuery) setSearchOpen(false);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Escape') {
                    setSearchQuery('');
                    setSearchOpen(false);
                  }
                }}
              />
              <kbd className={`font-ibm-plex-mono text-[10px] px-1.5 py-0.5 rounded font-semibold ${isLight ? 'bg-slate-200 text-slate-600' : 'bg-background-3 text-white/40'
                }`}>
                ESC
              </kbd>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => window.dispatchEvent(new CustomEvent('open-command-palette'))}
              className={`flex items-center gap-2 rounded-xl border px-3 py-2 transition-all cursor-pointer shadow-xs ${isLight
                ? 'bg-slate-50 border-slate-200 text-slate-500 hover:text-slate-900 hover:border-slate-300 hover:bg-slate-100'
                : 'bg-background-5 border-white/10 text-white/50 hover:text-white hover:border-white/20'
                }`}
            >
              <SearchIcon className="size-4" />
              <span className="font-inter-tight text-tagline-3 hidden md:inline">Search…</span>
              <kbd className={`font-ibm-plex-mono text-[10px] px-1.5 py-0.5 rounded hidden md:inline font-semibold ${isLight ? 'bg-slate-200/80 text-slate-700' : 'bg-background-3 text-white/40'
                }`}>
                ⌘K
              </kbd>
            </button>
          )}
        </div>

        {/* Theme Toggle */}
        <button
          type="button"
          onClick={toggleTheme}
          className={`flex items-center gap-1.5 px-3 py-2 rounded-xl border font-ibm-plex-mono text-tagline-4 font-semibold transition-all cursor-pointer shadow-xs ${isLight
            ? 'bg-slate-100 text-slate-800 border-slate-200 hover:bg-slate-200'
            : 'bg-white/10 text-white border-white/15 hover:bg-white/20'
            }`}
          title={`Switch to ${isLight ? 'Dark Obsidian' : 'Bright Light'} Theme`}
        >
          {isLight ? (
            <>
              <SunIcon className="size-4 text-amber-500" />
              <span className="hidden sm:inline">Light</span>
            </>
          ) : (
            <>
              <MoonIcon className="size-4 text-indigo-400" />
              <span className="hidden sm:inline">Dark</span>
            </>
          )}
        </button>

        {/* Notifications Bell & Popover */}
        <div className="relative" ref={notifRef}>
          <button
            type="button"
            onClick={() => setNotificationsOpen(!notificationsOpen)}
            className={`relative p-2.5 rounded-xl border transition-all cursor-pointer shadow-xs ${isLight
              ? 'bg-slate-50 border-slate-200 text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              : 'bg-background-5 border-white/10 text-white/60 hover:text-white hover:bg-white/5'
              }`}
            title="Notifications"
          >
            <BellIcon className="size-4.5" />
            {unreadCount > 0 && (
              <span className="absolute top-1.5 right-1.5 size-2.5 rounded-full bg-rose-500 ring-2 ring-white dark:ring-[#090b10] animate-pulse" />
            )}
          </button>

          {/* Notifications Dropdown Popover */}
          {notificationsOpen && (
            <div className={`absolute right-0 mt-3 w-80 md:w-96 rounded-2xl border p-4 shadow-2xl z-50 ${isLight
              ? 'bg-white border-slate-200 text-slate-900'
              : 'bg-[#121620] border-white/15 text-white'
              }`}>
              <div className={`flex items-center justify-between border-b pb-3 mb-3 ${isLight ? 'border-slate-100' : 'border-white/10'}`}>
                <div className="flex items-center gap-2">
                  <h4 className="font-inter-tight text-tagline-2 font-semibold">Notifications</h4>
                  {unreadCount > 0 && (
                    <span className="font-ibm-plex-mono text-[10px] px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-500 font-bold">
                      {unreadCount} new
                    </span>
                  )}
                </div>
                {unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={markAllRead}
                    className={`font-ibm-plex-mono text-[11px] hover:underline cursor-pointer ${isLight ? 'text-indigo-600' : 'text-indigo-400'
                      }`}
                  >
                    Mark all read
                  </button>
                )}
              </div>

              <div className="space-y-2.5 max-h-72 overflow-y-auto">
                {notifications.length === 0 ? (
                  <div className="py-8 text-center space-y-1">
                    <p className={`font-inter-tight text-tagline-3 ${isLight ? 'text-slate-500' : 'text-white/40'}`}>
                      No new notifications
                    </p>
                    <p className={`font-ibm-plex-mono text-[10px] ${isLight ? 'text-slate-400' : 'text-white/30'}`}>
                      Event-driven alerts will appear here
                    </p>
                  </div>
                ) : (
                  notifications.map((n) => (
                    <div
                      key={n.id}
                      onClick={() => !n.is_read && markSingleRead(n.id)}
                      className={`p-3 rounded-xl border transition-all flex gap-3 cursor-pointer ${isLight
                        ? !n.is_read
                          ? 'bg-indigo-50/50 border-indigo-100'
                          : 'bg-slate-50 border-slate-100'
                        : !n.is_read
                          ? 'bg-indigo-900/20 border-indigo-500/30'
                          : 'bg-white/[0.02] border-white/5'
                        }`}
                    >
                      <div className="shrink-0 mt-0.5">
                        {n.type === 'INTERESTED_REPLY' || n.type === 'reply' ? (
                          <MessageSquareIcon className="size-4 text-cyan-500" />
                        ) : n.type === 'MEETING_REQUESTED' || n.type === 'meeting' ? (
                          <CalendarIcon className="size-4 text-emerald-500" />
                        ) : n.type === 'LEAD_IMPORTED' ? (
                          <CheckCircleIcon className="size-4 text-emerald-400" />
                        ) : n.type === 'WORKFLOW_ERROR' || n.type === 'MAILBOX_SYNC_FAILED' ? (
                          <AlertCircleIcon className="size-4 text-rose-400" />
                        ) : (
                          <SparklesIcon className="size-4 text-purple-500" />
                        )}
                      </div>
                      <div className="flex-1 space-y-0.5">
                        <div className="flex items-center justify-between">
                          <span className="font-inter-tight text-tagline-3 font-semibold">{n.title}</span>
                          <span className={`font-ibm-plex-mono text-[10px] ${isLight ? 'text-slate-400' : 'text-white/40'}`}>
                            {formatTimeAgo(n.created_at)}
                          </span>
                        </div>
                        <p className={`font-inter-tight text-tagline-4 leading-snug ${isLight ? 'text-slate-600' : 'text-white/60'}`}>
                          {n.message}
                        </p>
                      </div>
                    </div>
                  ))
                )}
              </div>

              <div className={`pt-3 border-t text-center ${isLight ? 'border-slate-100' : 'border-white/10'}`}>
                <Link
                  href="/inbox"
                  onClick={() => setNotificationsOpen(false)}
                  className={`font-ibm-plex-mono text-tagline-4 hover:underline ${isLight ? 'text-indigo-600 font-medium' : 'text-indigo-400'
                    }`}
                >
                  View Unified Inbox →
                </Link>
              </div>
            </div>
          )}
        </div>

        {/* Separator */}
        <div className={`h-8 w-px ${isLight ? 'bg-slate-200' : 'bg-white/10'}`} />

        {/* Support Link */}
        <Link
          href="/contact"
          className={`flex items-center gap-1.5 px-3 py-2 rounded-xl font-inter-tight text-tagline-3 font-medium transition-all cursor-pointer border ${isLight
            ? 'text-slate-600 border-slate-200 hover:text-emerald-600 hover:border-emerald-200 hover:bg-emerald-50/60'
            : 'text-white/60 border-white/10 hover:text-white hover:border-white/20 hover:bg-white/5'
            }`}
          title="Support"
        >
          <HeadphonesIcon className="size-4" />
          <span className="hidden sm:inline">Support</span>
        </Link>

        {/* User Avatar / Demo Badge */}
        <div className="flex items-center pl-1">
          {DEMO_MODE ? (
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full font-ibm-plex-mono text-[11px] font-semibold border ${isLight
                ? 'bg-indigo-50 text-indigo-700 border-indigo-200'
                : 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30'
                }`}
              title="Local Demo Mode Active"
            >
              <span className="size-1.5 rounded-full bg-emerald-500" />
              DEMO
            </span>
          ) : (
            <div className="relative">
              <button
                type="button"
                onClick={() => setAccountOpen((v) => !v)}
                className="flex size-8 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white border border-indigo-400/40 cursor-pointer"
                title={user?.email || 'Account'}
              >
                {(user?.name || user?.email || 'U').slice(0, 2).toUpperCase()}
              </button>
              {accountOpen && (
                <div className={`absolute right-0 mt-2 w-56 rounded-xl border p-2 shadow-xl z-50 text-xs font-ibm-plex-mono ${
                  isLight ? 'bg-white border-slate-200 text-slate-800' : 'bg-[#121620] border-white/15 text-white'
                }`}>
                  <div className="px-2 py-1.5 border-b border-white/10 mb-1">
                    <div className="font-semibold truncate">{user?.name || 'User'}</div>
                    <div className="opacity-60 truncate">{user?.email || ''}</div>
                  </div>
                  <Link href="/settings/security" onClick={() => setAccountOpen(false)} className="block px-2 py-1.5 rounded-lg hover:bg-white/10">Security & 2FA</Link>
                  <Link href="/settings" onClick={() => setAccountOpen(false)} className="block px-2 py-1.5 rounded-lg hover:bg-white/10">Settings</Link>
                  <button type="button" onClick={() => signOut('/')} className="w-full text-left px-2 py-1.5 rounded-lg text-rose-400 hover:bg-rose-500/10 cursor-pointer">
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
