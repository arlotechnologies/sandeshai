'use client';

import LogoWhiteSmall from '@/public/images/logo/logo-white-small.svg';
import { useTheme } from '@/src/context/ThemeContext';
import { clearLocalSession, getLocalSession } from '@/src/lib/auth-helpers';
import { DEMO_EMAIL, DEMO_MODE } from '@/src/lib/demo';
import { useClerk, useUser } from '@clerk/nextjs';
import Image from 'next/image';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useState } from 'react';
import {
  BarChartIcon,
  BotIcon,
  UsersIcon,
  BuildingIcon,
  SparklesIcon,
  SendIcon,
  FlaskIcon,
  FileTextIcon,
  LayersIcon,
  InboxIcon,
  BriefcaseIcon,
  TrendingUpIcon,
  PlugIcon,
  SettingsIcon,
  ShieldCheckIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  LogOutIcon,
  CrownIcon,
  SunIcon,
  MoonIcon,
  MoreHorizontalIcon,
} from '@/src/components/shared/icons/untitled-icons';

// 1. Core Primary Features
const PRIMARY_NAV_ITEMS = [
  { label: 'Command Center', href: '/dashboard', icon: BarChartIcon },
  { label: 'Sandesh AI Copilot', href: '/copilot', icon: BotIcon, badge: 'AI' },
  { label: 'Leads', href: '/leads', icon: UsersIcon },
  { label: 'Campaigns', href: '/campaigns', icon: SendIcon },
  { label: 'Unified Inbox', href: '/inbox', icon: InboxIcon, badge: 'AI' },
  { label: 'Sequences', href: '/sequences', icon: LayersIcon },
  { label: 'CRM Pipeline', href: '/crm', icon: BriefcaseIcon },
];

// 2. Secondary Features
const MORE_NAV_ITEMS = [
  { label: 'Companies', href: '/companies', icon: BuildingIcon },
  { label: 'AI & ICP Builder', href: '/ai/icp', icon: SparklesIcon, badge: 'AI' },
  { label: 'A/B Experiments', href: '/experiments', icon: FlaskIcon },
  { label: 'Email Templates', href: '/templates', icon: FileTextIcon },
  { label: 'Analytics', href: '/analytics', icon: TrendingUpIcon },
  { label: 'Automations', href: '/automations', icon: PlugIcon, badge: 'n8n' },
  { label: 'Sending Domains', href: '/domains', icon: ShieldCheckIcon },
  { label: 'Audiences', href: '/audiences', icon: UsersIcon },
  { label: 'Broadcasts', href: '/broadcasts', icon: SendIcon },
  { label: 'Email Logs', href: '/email-logs', icon: InboxIcon },
  { label: 'Engine Pipelines', href: '/pipelines', icon: LayersIcon, badge: 'OPS' },
  { label: 'AI Reply Agent', href: '/agent', icon: BotIcon, badge: 'AI' },
  { label: 'Developers', href: '/developers', icon: FileTextIcon },
  { label: 'Settings', href: '/settings', icon: SettingsIcon },
];

function getAvatarGradient(name: string) {
  const gradients = [
    'from-violet-500 to-purple-600',
    'from-indigo-500 to-blue-600',
    'from-cyan-500 to-teal-600',
    'from-emerald-500 to-green-600',
    'from-rose-500 to-pink-600',
    'from-amber-500 to-orange-500',
  ];
  const idx = (name?.charCodeAt(0) ?? 0) % gradients.length;
  return gradients[idx];
}

export default function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const { user } = useUser();
  const { signOut } = useClerk();
  const [collapsed, setCollapsed] = useState(false);
  const [moreOpen, setMoreOpen] = useState(() => {
    return MORE_NAV_ITEMS.some(
      (item) => pathname === item.href || (item.href !== '/dashboard' && pathname.startsWith(item.href))
    );
  });

  const handleLogout = async () => {
    clearLocalSession();
    if (DEMO_MODE) {
      router.push('/');
      return;
    }
    await signOut({ redirectUrl: '/' });
  };

  const localSession = getLocalSession();
  const isLight = theme === 'light';
  const userName = user
    ? `${user.firstName || ''} ${user.lastName || ''}`.trim() || user.username || 'Sandesh User'
    : localSession?.name || (DEMO_MODE ? 'Demo User' : 'Sandesh User');
  const userEmail =
    user?.primaryEmailAddress?.emailAddress || localSession?.email || (DEMO_MODE ? DEMO_EMAIL : 'user@sandesh.ai');
  const avatarGradient = getAvatarGradient(userName);
  const initials = userName.split(' ').map((w: string) => w[0]).join('').slice(0, 2).toUpperCase() || 'SA';

  return (
    <aside
      className={`border-r transition-all duration-300 z-40 select-none flex flex-col ${
        collapsed ? 'w-20' : 'w-64'
      } ${
        isLight
          ? 'bg-white border-slate-200 text-slate-900 shadow-xs'
          : 'bg-[#090b10] border-white/10 text-white'
      }`}
      style={{ height: '100vh', overflow: 'hidden' }}
    >
      {/* TOP: Brand Header */}
      <div className={`flex-shrink-0 p-4 flex items-center justify-between border-b ${isLight ? 'border-slate-200' : 'border-white/10'}`}>
        <Link href="/dashboard" className="flex items-center gap-3 overflow-hidden">
          <div className={`p-1.5 rounded-xl shrink-0 ${isLight ? 'bg-indigo-600' : 'bg-opai-purple'}`}>
            <Image src={LogoWhiteSmall} alt="Sandesh AI" width={22} height={22} />
          </div>
          {!collapsed && (
            <div className="flex flex-col">
              <span className={`font-instrument-serif text-xl font-semibold leading-none ${isLight ? 'text-slate-900' : 'text-white'}`}>
                Sandesh AI
              </span>
              <span className={`font-ibm-plex-mono text-[9px] tracking-wider uppercase mt-0.5 ${isLight ? 'text-indigo-600 font-medium' : 'text-opai-cyan'}`}>
                Turn outreach into opportunity
              </span>
            </div>
          )}
        </Link>

        <div className="flex items-center gap-1">
          {!collapsed && (
            <button
              type="button"
              onClick={toggleTheme}
              className={`p-1.5 rounded-lg transition-colors cursor-pointer ${
                isLight
                  ? 'text-slate-500 hover:text-slate-900 hover:bg-slate-100'
                  : 'text-white/60 hover:text-white hover:bg-white/10'
              }`}
              title={`Switch to ${isLight ? 'Dark' : 'Light'} Mode`}
            >
              {isLight ? <MoonIcon className="size-4" /> : <SunIcon className="size-4 text-amber-300" />}
            </button>
          )}
          <button
            type="button"
            onClick={() => setCollapsed(!collapsed)}
            className={`p-1.5 rounded-lg transition-colors cursor-pointer text-xs font-ibm-plex-mono ${
              isLight
                ? 'text-slate-500 hover:text-slate-900 hover:bg-slate-100'
                : 'text-white/50 hover:text-white hover:bg-white/10'
            }`}
            title="Toggle Sidebar"
          >
            {collapsed ? '➔' : '⬅'}
          </button>
        </div>
      </div>

      {/* WORKSPACE BADGE */}
      {!collapsed && (
        <div className={`flex-shrink-0 mx-3 my-2 p-2.5 rounded-xl border flex items-center justify-between ${
          isLight ? 'bg-slate-50 border-slate-200/90' : 'bg-[#121620] border-white/10'
        }`}>
          <div className="flex items-center gap-2 overflow-hidden">
            <span className="size-2 rounded-full bg-emerald-500 shrink-0 animate-pulse" />
            <span className={`font-inter-tight text-tagline-3 font-medium truncate ${isLight ? 'text-slate-800' : 'text-white/90'}`}>
              Sandesh AI Workspace
            </span>
          </div>
          <span className={`font-ibm-plex-mono text-[10px] px-2 py-0.5 rounded font-semibold ${
            isLight
              ? 'bg-indigo-50 text-indigo-700 border border-indigo-200'
              : 'bg-opai-purple/20 text-opai-purple border border-opai-purple/30'
          }`}>
            PRO
          </span>
        </div>
      )}

      {/* SCROLLABLE NAV AREA */}
      <div className="sidebar-scroll flex-1 overflow-y-auto" style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}>
        <style>{`.sidebar-scroll::-webkit-scrollbar { display: none; }`}</style>

        {/* Primary Navigation */}
        <nav className="px-2 py-1 space-y-0.5">
          {PRIMARY_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href || (item.href !== '/dashboard' && pathname.startsWith(item.href));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`group relative flex items-center justify-between px-3 py-2.5 rounded-xl font-inter-tight text-tagline-3 transition-all duration-200 ${
                  isActive
                    ? isLight
                      ? 'bg-indigo-600 text-white shadow-md shadow-indigo-200'
                      : 'bg-opai-purple/25 text-white border border-opai-purple/40 shadow-md shadow-opai-purple/10'
                    : isLight
                    ? 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                    : 'text-white/60 hover:text-white hover:bg-white/5'
                }`}
                title={collapsed ? item.label : undefined}
              >
                {isActive && !collapsed && (
                  <span className="absolute left-0 top-1/2 -translate-y-1/2 w-1 h-5 rounded-r-full bg-white/60" />
                )}
                <div className="flex items-center gap-3">
                  <Icon className={`size-4.5 shrink-0 ${
                    isActive
                      ? 'text-white'
                      : isLight ? 'text-slate-500 group-hover:text-slate-700' : 'text-white/50 group-hover:text-white/80'
                  }`} />
                  {!collapsed && <span className="font-medium">{item.label}</span>}
                </div>
                {!collapsed && item.badge && (
                  <span className={`font-ibm-plex-mono text-[9px] px-1.5 py-0.5 rounded-md font-bold ${
                    isActive
                      ? 'bg-white/20 text-white'
                      : isLight
                      ? 'bg-indigo-100 text-indigo-700'
                      : 'bg-white/10 text-white/60'
                  }`}>
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}

          {/* More Features */}
          {!collapsed ? (
            <div className="pt-1">
              <button
                type="button"
                onClick={() => setMoreOpen(!moreOpen)}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl font-inter-tight text-tagline-3 font-medium transition-all cursor-pointer ${
                  moreOpen
                    ? isLight ? 'bg-slate-100 text-slate-900' : 'bg-white/5 text-white'
                    : isLight ? 'text-slate-500 hover:bg-slate-100 hover:text-slate-900' : 'text-white/50 hover:bg-white/5 hover:text-white'
                }`}
              >
                <div className="flex items-center gap-3">
                  <MoreHorizontalIcon className={`size-4.5 ${isLight ? 'text-slate-500' : 'text-white/50'}`} />
                  <span>More Features</span>
                </div>
                {moreOpen
                  ? <ChevronUpIcon className={`size-4 ${isLight ? 'text-slate-400' : 'text-white/40'}`} />
                  : <ChevronDownIcon className={`size-4 ${isLight ? 'text-slate-400' : 'text-white/40'}`} />
                }
              </button>

              {/* Inline expanded secondary nav */}
              {moreOpen && (
                <div className={`mt-1 ml-3 pl-3 border-l space-y-0.5 ${isLight ? 'border-slate-200' : 'border-white/10'}`}>
                  {MORE_NAV_ITEMS.map((item) => {
                    const Icon = item.icon;
                    const isActive = pathname === item.href || pathname.startsWith(item.href);
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        className={`flex items-center justify-between px-3 py-2 rounded-lg font-inter-tight text-tagline-3 transition-all ${
                          isActive
                            ? isLight
                              ? 'bg-indigo-50 text-indigo-700 font-semibold border border-indigo-200/80'
                              : 'bg-opai-purple/20 text-opai-purple font-medium'
                            : isLight
                            ? 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                            : 'text-white/60 hover:text-white hover:bg-white/5'
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <Icon className={`size-4 ${
                            isActive
                              ? isLight ? 'text-indigo-600' : 'text-opai-purple'
                              : isLight ? 'text-slate-400' : 'text-white/40'
                          }`} />
                          <span className="text-[12px]">{item.label}</span>
                        </div>
                        {item.badge && (
                          <span className={`font-ibm-plex-mono text-[9px] px-1.5 py-0.5 rounded font-semibold ${
                            isLight ? 'bg-slate-100 text-slate-600' : 'bg-white/10 text-white/60'
                          }`}>
                            {item.badge}
                          </span>
                        )}
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setMoreOpen(!moreOpen)}
              className={`w-full flex items-center justify-center p-2.5 rounded-xl transition-all cursor-pointer ${
                isLight ? 'text-slate-600 hover:bg-slate-100' : 'text-white/60 hover:bg-white/5'
              }`}
              title="More Features"
            >
              <MoreHorizontalIcon className="size-5" />
            </button>
          )}
        </nav>
      </div>

      {/* BOTTOM: Upgrade CTA + Real User Profile */}
      <div className={`flex-shrink-0 p-3 border-t space-y-3 ${isLight ? 'border-slate-200' : 'border-white/10'}`}>

        {/* Upgrade Plan CTA Card */}
        {!collapsed && (
          <div className={`p-4 rounded-2xl border relative overflow-hidden transition-all ${
            isLight
              ? 'bg-linear-to-br from-indigo-600 via-indigo-700 to-purple-700 border-indigo-500/30'
              : 'bg-linear-to-br from-[#1e1540] via-[#16112e] to-[#121620] border-opai-purple/40'
          }`}>
            <div className="absolute -top-4 -right-4 size-20 rounded-full bg-white/10 blur-2xl pointer-events-none" />

            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <div className="p-1 rounded-lg bg-white/20">
                  <CrownIcon className="size-3.5 text-amber-300" />
                </div>
                <span className="font-inter-tight text-xs font-semibold text-white uppercase tracking-wider">
                  Pro Workspace
                </span>
              </div>
              <span className="font-ibm-plex-mono text-[9px] font-bold px-1.5 py-0.5 rounded-md bg-amber-300 text-indigo-950">
                ⚡ PRO
              </span>
            </div>

            <p className="font-inter-tight text-[11px] leading-snug text-white/80 mb-3">
              Unlimited AI scoring, email verification & Sandesh AI Copilot.
            </p>

            <Link
              href="/pricing"
              className="w-full flex items-center justify-center gap-1.5 py-2 rounded-xl font-ibm-plex-mono text-[11px] font-bold bg-white text-indigo-950 hover:bg-slate-100 transition-all cursor-pointer shadow-md hover:shadow-lg"
            >
              Upgrade Plan ⚡
            </Link>
          </div>
        )}

        {/* Premium User Profile Card */}
        {!collapsed ? (
          <div className={`p-3 rounded-2xl border flex items-center justify-between transition-all ${
            isLight ? 'bg-slate-50 border-slate-200/90' : 'bg-[#0f1117] border-white/10'
          }`}>
            <div className="flex items-center gap-2.5 overflow-hidden">
              {user?.imageUrl ? (
                <img
                  src={user.imageUrl}
                  alt={userName}
                  className="size-9 rounded-full object-cover border border-white/20 shrink-0"
                />
              ) : (
                <div className={`relative size-9 shrink-0`}>
                  <div className={`absolute inset-0 rounded-full bg-linear-to-tr ${avatarGradient} opacity-20 blur-sm`} />
                  <div className={`relative size-9 rounded-full bg-linear-to-tr ${avatarGradient} flex items-center justify-center font-bold text-xs text-white shadow-md ring-2 ${isLight ? 'ring-white' : 'ring-[#090b10]'}`}>
                    {initials}
                  </div>
                </div>
              )}
              <div className="flex flex-col overflow-hidden">
                <span className={`font-inter-tight text-tagline-3 font-semibold truncate ${isLight ? 'text-slate-900' : 'text-white'}`}>
                  {userName}
                </span>
                <span className={`font-ibm-plex-mono text-[10px] truncate ${isLight ? 'text-slate-500' : 'text-white/40'}`}>
                  {userEmail}
                </span>
              </div>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              className={`p-2 rounded-xl transition-all cursor-pointer shrink-0 ${
                isLight
                  ? 'text-slate-400 hover:text-rose-600 hover:bg-rose-50 border border-slate-200 hover:border-rose-200'
                  : 'text-white/30 hover:text-rose-400 hover:bg-rose-500/10 border border-white/10 hover:border-rose-500/20'
              }`}
              title="Sign Out to Landing Page"
            >
              <LogOutIcon className="size-4" />
            </button>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            {user?.imageUrl ? (
              <img
                src={user.imageUrl}
                alt={userName}
                className="size-9 rounded-full object-cover border border-white/20 shrink-0 cursor-pointer"
              />
            ) : (
              <div className={`relative size-9 shrink-0 cursor-pointer`}>
                <div className={`absolute inset-0 rounded-full bg-linear-to-tr ${avatarGradient} opacity-20 blur-sm`} />
                <div className={`relative size-9 rounded-full bg-linear-to-tr ${avatarGradient} flex items-center justify-center font-bold text-xs text-white shadow-md ring-2 ${isLight ? 'ring-white' : 'ring-[#090b10]'}`}>
                  {initials}
                </div>
              </div>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className={`w-full flex items-center justify-center py-2 rounded-xl transition-all cursor-pointer ${
                isLight ? 'text-rose-500 hover:bg-rose-50' : 'text-rose-400 hover:bg-rose-500/10'
              }`}
              title="Sign Out"
            >
              <LogOutIcon className="size-4.5" />
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}
