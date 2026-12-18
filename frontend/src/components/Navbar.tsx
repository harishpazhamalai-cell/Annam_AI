import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell, CheckCheck, Globe, Leaf, LogOut, Menu, Radio, User as UserIcon, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { useRealtime } from '../context/RealtimeContext';
import { api } from '../services/api';

interface NotificationItem {
  id: string;
  title_en: string;
  title_ta: string;
  message_en: string;
  message_ta: string;
  is_read: boolean;
  created_at: string;
}

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const { lang, setLang, t } = useLanguage();
  const { status: wsStatus, lastEvent, liveToast, dismissToast } = useRealtime();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = async () => {
    if (!user) return;
    try {
      const res = await api.get('/notifications');
      setNotifications(res.data.notifications || []);
      setUnreadCount(res.data.unread_count || 0);
    } catch {
      // Handled gracefully
    }
  };

  useEffect(() => {
    if (user) {
      loadNotifications();
    } else {
      setNotifications([]);
      setUnreadCount(0);
    }
  }, [user]);

  useEffect(() => {
    if (user && lastEvent?.type === 'notification_created') {
      loadNotifications();
    }
  }, [lastEvent?.seq, user]);

  const markAllRead = async () => {
    await api.post('/notifications/read-all');
    loadNotifications();
  };

  const dashboardPath = user ? `/dashboard/${user.role}` : '/login';

  const statusConfig = {
    connected: { label: 'Live', dot: 'bg-emerald-500 animate-pulse', pill: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
    connecting: { label: 'Connecting', dot: 'bg-amber-400 animate-pulse', pill: 'bg-amber-50 text-amber-800 border-amber-200' },
    reconnecting: { label: 'Reconnecting', dot: 'bg-amber-500 animate-pulse', pill: 'bg-amber-50 text-amber-800 border-amber-200' },
    disconnected: { label: 'Offline', dot: 'bg-rose-500', pill: 'bg-rose-50 text-rose-800 border-rose-200' },
  }[wsStatus];

  return (
    <>
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-emerald-700 text-white flex items-center justify-center shadow-sm group-hover:bg-emerald-800 transition-colors">
              <Leaf className="w-5 h-5" />
            </div>
            <div>
              <span className="font-bold text-lg tracking-tight text-emerald-950 block leading-none">
                {t('brandName')}
              </span>
              <span className="text-[11px] font-medium text-emerald-700">{t('brandTagline')}</span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600">
            <Link to="/" className="hover:text-emerald-700 transition-colors">
              {t('navHome')}
            </Link>
            <a href="/#how-it-works" className="hover:text-emerald-700 transition-colors">
              {t('navHowItWorks')}
            </a>
            {user && (
              <>
                <Link to={dashboardPath} className="text-emerald-700 font-semibold hover:text-emerald-800">
                  {t('navDashboard')}
                </Link>
                <Link to="/profile" className="hover:text-emerald-700 transition-colors">
                  {t('navProfile')}
                </Link>
              </>
            )}
          </nav>

          <div className="flex items-center gap-2">
            {/* Real-Time Connection Indicator */}
            <span
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] font-semibold ${statusConfig.pill}`}
              title={`Real-time WebSocket status: ${statusConfig.label}`}
            >
              <span className={`w-2 h-2 rounded-full ${statusConfig.dot}`} />
              <Radio className="w-3 h-3" />
              {statusConfig.label}
            </span>

            {/* English / Tamil Switcher */}
            <button
              type="button"
              onClick={() => setLang(lang === 'en' ? 'ta' : 'en')}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-emerald-50 hover:border-emerald-200 text-xs font-semibold text-slate-700 transition-colors"
              title="Switch Language (English / தமிழ்)"
            >
              <Globe className="w-3.5 h-3.5 text-emerald-700" />
              {lang === 'en' ? 'தமிழ்' : 'English'}
            </button>

            {user ? (
              <>
                {/* Notifications */}
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => {
                      setNotifOpen(!notifOpen);
                      if (!notifOpen) loadNotifications();
                    }}
                    className="relative p-2 rounded-lg border border-slate-200 hover:bg-slate-50 text-slate-700"
                    aria-label="Notifications"
                  >
                    <Bell className="w-4 h-4" />
                    {unreadCount > 0 && (
                      <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-emerald-600 text-white text-[10px] font-bold flex items-center justify-center">
                        {unreadCount > 9 ? '9+' : unreadCount}
                      </span>
                    )}
                  </button>

                  {notifOpen && (
                    <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white rounded-2xl shadow-xl border border-slate-200 overflow-hidden z-50">
                      <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                        <span className="font-semibold text-sm text-slate-900">{t('notificationsTitle')}</span>
                        {unreadCount > 0 && (
                          <button
                            type="button"
                            onClick={markAllRead}
                            className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:text-emerald-900"
                          >
                            <CheckCheck className="w-3.5 h-3.5" />
                            {t('markAllRead')}
                          </button>
                        )}
                      </div>
                      <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                        {notifications.length === 0 ? (
                          <p className="p-4 text-sm text-slate-500 text-center">{t('noNotifications')}</p>
                        ) : (
                          notifications.map((n) => (
                            <div
                              key={n.id}
                              className={`p-3.5 text-sm ${n.is_read ? 'bg-white' : 'bg-emerald-50/50'}`}
                            >
                              <p className="font-semibold text-slate-900 text-xs">
                                {lang === 'ta' ? n.title_ta : n.title_en}
                              </p>
                              <p className="text-xs text-slate-600 mt-0.5">
                                {lang === 'ta' ? n.message_ta : n.message_en}
                              </p>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  )}
                </div>

                <Link
                  to="/profile"
                  className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-900 text-xs font-semibold border border-emerald-200"
                >
                  <UserIcon className="w-3.5 h-3.5" />
                  {user.full_name.split(' ')[0]} ({user.role.toUpperCase()})
                </Link>

                <button
                  type="button"
                  onClick={() => {
                    logout();
                    navigate('/');
                  }}
                  className="hidden md:inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-600 hover:text-rose-700 hover:bg-rose-50 transition-colors"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  {t('navLogout')}
                </button>
              </>
            ) : (
              <div className="hidden md:flex items-center gap-2">
                <Link
                  to="/login"
                  className="px-3.5 py-2 rounded-xl text-sm font-semibold text-slate-700 hover:text-emerald-800"
                >
                  {t('navLogin')}
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 rounded-xl text-sm font-semibold bg-emerald-700 text-white hover:bg-emerald-800 shadow-sm transition-colors"
                >
                  {t('navRegister')}
                </Link>
              </div>
            )}

            <button
              type="button"
              className="md:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
              onClick={() => setMobileOpen(!mobileOpen)}
            >
              {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="md:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-2 text-sm">
            <Link to="/" onClick={() => setMobileOpen(false)} className="block py-1.5 font-medium text-slate-700">
              {t('navHome')}
            </Link>
            {user ? (
              <>
                <Link
                  to={dashboardPath}
                  onClick={() => setMobileOpen(false)}
                  className="block py-1.5 font-semibold text-emerald-700"
                >
                  {t('navDashboard')}
                </Link>
                <Link
                  to="/profile"
                  onClick={() => setMobileOpen(false)}
                  className="block py-1.5 font-medium text-slate-700"
                >
                  {t('navProfile')}
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setMobileOpen(false);
                    navigate('/');
                  }}
                  className="block w-full text-left py-1.5 font-medium text-rose-700"
                >
                  {t('navLogout')}
                </button>
              </>
            ) : (
              <>
                <Link to="/login" onClick={() => setMobileOpen(false)} className="block py-1.5 font-medium">
                  {t('navLogin')}
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMobileOpen(false)}
                  className="block py-2 text-center rounded-xl bg-emerald-700 text-white font-semibold"
                >
                  {t('navRegister')}
                </Link>
              </>
            )}
          </div>
        )}
      </header>

      {/* Live WebSocket Toast */}
      {liveToast && (
        <div className="fixed bottom-4 right-4 z-50 max-w-sm bg-emerald-950 text-white rounded-2xl p-4 shadow-2xl border border-emerald-700 flex items-start gap-3">
          <Bell className="w-5 h-5 text-emerald-300 shrink-0 mt-0.5" />
          <div className="flex-1 text-xs">
            <p className="font-bold text-emerald-100">{liveToast.title}</p>
            <p className="text-emerald-200/90 mt-0.5">{liveToast.message}</p>
          </div>
          <button type="button" onClick={dismissToast} className="text-emerald-300 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
    </>
  );
};
