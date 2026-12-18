import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';

export type UserRole = 'donor' | 'ngo' | 'volunteer' | 'admin';

export interface User {
  id: string;
  full_name: string;
  email: string;
  phone: string;
  role: UserRole;
  verification_status: 'pending' | 'approved' | 'rejected' | 'suspended';
  is_suspended?: boolean;
  city: string;
  preferred_language: 'en' | 'ta';
}

interface AuthContextValue {
  user: User | null;
  profile: Record<string, any> | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (payload: Record<string, any>) => Promise<User>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<Record<string, any> | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem('annam_ai_token');
    if (!token) {
      setUser(null);
      setProfile(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get('/auth/me');
      setUser(res.data.user);
      setProfile(res.data.profile || null);
    } catch {
      localStorage.removeItem('annam_ai_token');
      setUser(null);
      setProfile(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string): Promise<User> => {
    const res = await api.post('/auth/login', { email, password });
    localStorage.setItem('annam_ai_token', res.data.access_token);
    setUser(res.data.user);
    setProfile(res.data.profile || null);
    return res.data.user;
  };

  const register = async (payload: Record<string, any>): Promise<User> => {
    const res = await api.post('/auth/register', payload);
    localStorage.setItem('annam_ai_token', res.data.access_token);
    setUser(res.data.user);
    setProfile(res.data.profile || null);
    return res.data.user;
  };

  const logout = () => {
    localStorage.removeItem('annam_ai_token');
    setUser(null);
    setProfile(null);
  };

  return (
    <AuthContext.Provider value={{ user, profile, loading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
};
