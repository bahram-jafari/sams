import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';

import { useAuth } from '../auth/AuthContext';
import { usePolling } from '../hooks/useApi';
import { NAV, ROLE_LABEL } from '../lib/roles';
import { cx } from './ui';

function Bell() {
  const { data } = usePolling(['notifications', 'unread'], '/notifications/unread-count/', 60);   // FR-NOTIF-008, 60 s
  const unread = data?.unread ?? 0;
  const navigate = useNavigate();
  return (
    <button type="button" onClick={() => navigate('/notifications')} className="relative min-h-[2.75rem] min-w-[2.75rem] rounded-md text-white hover:bg-white/10"
      aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}>
      <svg aria-hidden viewBox="0 0 24 24" className="mx-auto h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        <path d="M6 9a6 6 0 1 1 12 0c0 6 2 7 2 7H4s2-1 2-7" /><path d="M10 20a2 2 0 0 0 4 0" />
      </svg>
      {unread > 0 && <span className="absolute right-0.5 top-0.5 min-w-[1.25rem] rounded-full bg-saffron-50 px-1 text-xs font-bold text-saffron-800">{unread > 99 ? '99+' : unread}</span>}
    </button>
  );
}

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const nav = NAV[user.role];
  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-4 focus:py-2">Skip to content</a>
      <header className="sticky top-0 z-30 flex items-center gap-2 bg-lapis-900 px-3 text-white">
        <button type="button" className="min-h-[2.75rem] min-w-[2.75rem] rounded-md hover:bg-white/10 md:hidden" aria-label="Menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
          <span aria-hidden className="text-2xl leading-none">☰</span>
        </button>
        <span className="font-display text-xl font-semibold tracking-wide">SAMS</span>
        <span className="hidden text-sm text-lapis-100 sm:inline">Student Academic Management System</span>
        <div className="ml-auto flex items-center gap-1">
          <Bell />
          <button type="button" onClick={() => document.getElementById('profile-link')?.click()} className="hidden min-h-[2.75rem] rounded-md px-3 text-right text-sm hover:bg-white/10 sm:block">
            <span className="block font-semibold leading-tight">{user.first_name} {user.last_name}</span>
            <span className="block text-xs text-lapis-100">{ROLE_LABEL[user.role]}</span>
          </button>
          <button type="button" onClick={logout} className="min-h-[2.75rem] rounded-md px-3 text-sm font-semibold hover:bg-white/10">Sign out</button>
        </div>
      </header>
      <div className="md:flex">
        <nav aria-label="Main" className={cx('border-r border-line bg-white md:sticky md:top-[2.75rem] md:block md:h-[calc(100vh-2.75rem)] md:w-56 md:shrink-0', open ? 'block' : 'hidden')}>
          <ul className="space-y-0.5 p-2">
            {nav.map((item) => (
              <li key={item.to}>
                <NavLink to={item.to} onClick={() => setOpen(false)}
                  className={({ isActive }) => cx('flex min-h-[2.75rem] items-center rounded-md px-3 text-sm font-medium', isActive ? 'bg-lapis-50 font-semibold text-lapis-800' : 'text-ink hover:bg-paper')}>
                  {item.label}
                </NavLink>
              </li>
            ))}
            <li><NavLink id="profile-link" to="/profile" onClick={() => setOpen(false)}
              className={({ isActive }) => cx('flex min-h-[2.75rem] items-center rounded-md px-3 text-sm font-medium', isActive ? 'bg-lapis-50 font-semibold text-lapis-800' : 'text-ink hover:bg-paper')}>Profile</NavLink></li>
          </ul>
        </nav>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:px-8"><Outlet /></main>
      </div>
    </div>
  );
}
