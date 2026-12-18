import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { KeyRound, Leaf, LogIn } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';

const DEMO_ACCOUNTS = [
  { label: 'Donor (Hotel)', email: 'donor@annamai.org', role: 'donor' },
  { label: 'NGO (Approved)', email: 'ngo@annamai.org', role: 'ngo' },
  { label: 'NGO (Pending)', email: 'pending.ngo@annamai.org', role: 'ngo' },
  { label: 'Volunteer', email: 'volunteer@annamai.org', role: 'volunteer' },
  { label: 'Admin (Harish)', email: 'harish@annamai.org', role: 'admin' },
];

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Forgot password state
  const [forgotOpen, setForgotOpen] = useState(false);
  const [resetEmail, setResetEmail] = useState('');
  const [devToken, setDevToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [resetMsg, setResetMsg] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await login(email, password);
      navigate(`/dashboard/${user.role}`);
    } catch (err: any) {
      if (!err.response) {
        setError('Cannot reach the backend server (port 8000). Please start the FastAPI server and try again.');
      } else {
        setError(err.response?.data?.detail || 'Sign in failed. Please check your credentials.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const quickFill = (demoEmail: string, demoRole: string) => {
    setEmail(demoEmail);
    setPassword(demoRole === 'admin' ? '' : 'Password@123');
    setError('');
  };

  const handleRequestReset = async () => {
    setResetMsg('');
    try {
      const res = await api.post('/auth/forgot-password', { email: resetEmail });
      setResetMsg(res.data.message);
      if (res.data.dev_reset_token) {
        setDevToken(res.data.dev_reset_token);
      }
    } catch (err: any) {
      setResetMsg(err.response?.data?.detail || 'Could not generate reset token.');
    }
  };

  const handleConfirmReset = async () => {
    try {
      const res = await api.post('/auth/reset-password', { token: devToken, new_password: newPassword });
      setResetMsg(res.data.message);
      setForgotOpen(false);
    } catch (err: any) {
      setResetMsg(err.response?.data?.detail || 'Reset failed.');
    }
  };

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center px-4 py-12 bg-slate-50">
      <div className="w-full max-w-md bg-white rounded-3xl border border-slate-200 p-7 shadow-soft space-y-6">
        <div className="text-center">
          <div className="w-11 h-11 rounded-2xl bg-emerald-700 text-white flex items-center justify-center mx-auto mb-3">
            <Leaf className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-extrabold text-slate-950">Sign in to Annam AI</h1>
          <p className="text-xs text-slate-500 mt-1">Role-based access for Donors, NGOs, Volunteers & Admins</p>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@organization.org"
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-emerald-600 focus:border-emerald-600 outline-none"
            />
          </div>
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="block text-xs font-semibold text-slate-700">Password</label>
              <button
                type="button"
                onClick={() => setForgotOpen(!forgotOpen)}
                className="text-xs font-medium text-emerald-700 hover:underline"
              >
                Forgot password?
              </button>
            </div>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-emerald-600 focus:border-emerald-600 outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-3 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-semibold text-sm flex items-center justify-center gap-2 transition-colors disabled:opacity-60"
          >
            <LogIn className="w-4 h-4" />
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        {forgotOpen && (
          <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-3 text-xs">
            <div className="flex items-center gap-1.5 font-semibold text-slate-900">
              <KeyRound className="w-4 h-4 text-emerald-700" />
              Password Reset Workflow
            </div>
            <input
              type="email"
              value={resetEmail}
              onChange={(e) => setResetEmail(e.target.value)}
              placeholder="Enter registered email"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
            />
            <button
              type="button"
              onClick={handleRequestReset}
              className="px-3 py-1.5 rounded-lg bg-emerald-700 text-white font-semibold"
            >
              Generate Reset Token
            </button>
            {devToken && (
              <div className="space-y-2 pt-2 border-t border-slate-200">
                <p className="text-[11px] text-slate-600 break-all">
                  Dev Reset Token: <span className="font-mono text-emerald-800">{devToken.slice(0, 28)}...</span>
                </p>
                <input
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="New password (min 6 chars)"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white"
                />
                <button
                  type="button"
                  onClick={handleConfirmReset}
                  className="px-3 py-1.5 rounded-lg bg-slate-900 text-white font-semibold"
                >
                  Confirm New Password
                </button>
              </div>
            )}
            {resetMsg && <p className="text-emerald-800 font-medium">{resetMsg}</p>}
          </div>
        )}

        {/* Quick Demo Accounts */}
        <div className="pt-4 border-t border-slate-200">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
            Development Demo Accounts (Password@123)
          </p>
          <div className="flex flex-wrap gap-1.5">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => quickFill(acc.email, acc.role)}
                className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-emerald-50 hover:border-emerald-300 text-[11px] font-medium text-slate-700 transition-colors"
              >
                {acc.label}
              </button>
            ))}
          </div>
        </div>

        <p className="text-center text-xs text-slate-500">
          New to Annam AI?{' '}
          <Link to="/register" className="text-emerald-700 font-semibold hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
};
