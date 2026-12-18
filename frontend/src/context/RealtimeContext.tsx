import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useAuth } from './AuthContext';

export type ConnectionStatus = 'connecting' | 'connected' | 'reconnecting' | 'disconnected';

export interface RealtimeEvent {
  type: string;
  data?: Record<string, any>;
  ts?: string;
  seq: number;
}

interface RealtimeContextValue {
  status: ConnectionStatus;
  lastEvent: RealtimeEvent | null;
  liveToast: { id: string; title: string; message: string } | null;
  dismissToast: () => void;
}

const RealtimeContext = createContext<RealtimeContextValue | undefined>(undefined);

function buildWsUrl(token: string | null): string {
  const apiBase = import.meta.env.VITE_API_BASE_URL || '/api';
  const path = token ? `/ws?token=${encodeURIComponent(token)}` : '/ws/public';
  if (apiBase.startsWith('http://') || apiBase.startsWith('https://')) {
    const wsBase = apiBase.replace(/^http/, 'ws').replace(/\/$/, '');
    return `${wsBase}${path}`;
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const cleanBase = apiBase.startsWith('/') ? apiBase.replace(/\/$/, '') : `/${apiBase}`;
  return `${proto}//${window.location.host}${cleanBase}${path}`;
}

export const RealtimeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, refreshUser } = useAuth();
  const [status, setStatus] = useState<ConnectionStatus>('connecting');
  const [lastEvent, setLastEvent] = useState<RealtimeEvent | null>(null);
  const [liveToast, setLiveToast] = useState<{ id: string; title: string; message: string } | null>(null);
  const seqRef = useRef(0);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const pingTimerRef = useRef<number | null>(null);
  const attemptRef = useRef(0);

  const dismissToast = useCallback(() => setLiveToast(null), []);

  useEffect(() => {
    let disposed = false;

    const clearTimers = () => {
      if (reconnectTimerRef.current) {
        window.clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (pingTimerRef.current) {
        window.clearInterval(pingTimerRef.current);
        pingTimerRef.current = null;
      }
    };

    const connect = () => {
      if (disposed) return;
      clearTimers();

      const token = localStorage.getItem('annam_ai_token');
      const url = buildWsUrl(user ? token : null);
      setStatus(attemptRef.current > 0 ? 'reconnecting' : 'connecting');

      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (disposed) return;
        attemptRef.current = 0;
        setStatus('connected');
        pingTimerRef.current = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        if (disposed) return;
        try {
          const parsed = JSON.parse(evt.data);
          if (parsed.type === 'pong') return;
          seqRef.current += 1;
          const nextEvent: RealtimeEvent = {
            type: parsed.type,
            data: parsed.data || parsed,
            ts: parsed.ts,
            seq: seqRef.current,
          };
          setLastEvent(nextEvent);

          if (parsed.type === 'notification_created' && parsed.data?.notification) {
            const n = parsed.data.notification;
            setLiveToast({
              id: n.id || String(seqRef.current),
              title: n.title_en || 'Live Update',
              message: n.message_en || '',
            });
            window.setTimeout(() => {
              setLiveToast((prev) => (prev?.id === (n.id || String(seqRef.current)) ? null : prev));
            }, 6000);
          }

          if (parsed.type === 'account_updated' && user) {
            refreshUser();
          }
        } catch {
          // Ignore malformed WS message
        }
      };

      ws.onclose = () => {
        if (disposed) return;
        clearTimers();
        attemptRef.current += 1;
        const delayMs = Math.min(10000, 1000 * Math.pow(2, Math.min(attemptRef.current - 1, 3)));
        setStatus('reconnecting');
        reconnectTimerRef.current = window.setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      disposed = true;
      clearTimers();
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setStatus('disconnected');
    };
  }, [user?.id]);

  return (
    <RealtimeContext.Provider value={{ status, lastEvent, liveToast, dismissToast }}>
      {children}
    </RealtimeContext.Provider>
  );
};

export const useRealtime = () => {
  const ctx = useContext(RealtimeContext);
  if (!ctx) throw new Error('useRealtime must be used within RealtimeProvider');
  return ctx;
};
