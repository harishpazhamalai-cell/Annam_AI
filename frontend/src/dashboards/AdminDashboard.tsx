import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Download, ShieldAlert, ShieldCheck, Users } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { SafetyBadge, StatusBadge } from '../components/StatusBadge';
import { useLanguage } from '../context/LanguageContext';
import { useRealtime } from '../context/RealtimeContext';
import { api } from '../services/api';

export const AdminDashboard: React.FC = () => {
  const { t } = useLanguage();
  const { lastEvent } = useRealtime();
  const [data, setData] = useState<any>(null);
  const [tab, setTab] = useState<'users' | 'donations' | 'analytics' | 'audit'>('users');
  const [banner, setBanner] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setErrorMsg('');
    try {
      const res = await api.get('/admin/overview');
      setData(res.data);
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load admin overview.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (
      lastEvent &&
      ['donation_updated', 'task_updated', 'account_updated', 'report_created'].includes(lastEvent.type)
    ) {
      loadData();
    }
  }, [lastEvent?.seq, loadData]);

  const decideUser = async (userId: string, status: 'approved' | 'rejected' | 'suspended') => {
    try {
      await api.patch(`/admin/users/${userId}/verification`, {
        status,
        notes: `Updated by administrator to ${status}.`,
      });
      setBanner(`Account updated to '${status}'.`);
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Could not update user status.');
    }
  };

  const toggleSafetyFlag = async (donationId: string, currentlyCompliant: boolean) => {
    try {
      await api.patch(`/admin/donations/${donationId}/flag?flag_unsafe=${currentlyCompliant}`);
      setBanner(currentlyCompliant ? 'Donation flagged as unsafe.' : 'Donation safety clearance restored.');
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Could not update safety status.');
    }
  };

  const exportCsv = async () => {
    const res = await api.get('/admin/export/csv', { responseType: 'blob' });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', 'annam_ai_donations_report.csv');
    document.body.appendChild(link);
    link.click();
    link.remove();
  };

  const kpis = data?.kpis || {};

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-950">{t('adminDashboard')}</h1>
          <p className="text-sm text-slate-500">
            Platform governance, NGO/donor/volunteer verification, FSSAI monitoring &amp; analytics
          </p>
        </div>
        <button
          type="button"
          onClick={exportCsv}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs sm:text-sm font-semibold"
        >
          <Download className="w-4 h-4" />
          {t('exportCsv')}
        </button>
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-sm font-medium flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {errorMsg}
        </div>
      )}

      {banner && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm font-medium">
          {banner}
        </div>
      )}

      {/* KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
        {[
          { label: 'Total Users', value: loading ? '—' : kpis.total_users ?? 0 },
          {
            label: 'Donors / NGOs / Vols',
            value: loading ? '—' : `${kpis.total_donors ?? 0} / ${kpis.total_ngos ?? 0} / ${kpis.total_volunteers ?? 0}`,
          },
          { label: 'Total Donations', value: loading ? '—' : kpis.total_donations ?? 0 },
          {
            label: 'Completed / Active Tasks',
            value: loading ? '—' : `${kpis.completed_distributions ?? 0} / ${kpis.active_collection_tasks ?? 0}`,
          },
          { label: 'Pending Approvals', value: loading ? '—' : kpis.pending_approvals ?? 0 },
        ].map((k) => (
          <div key={k.label} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <p className="text-xs font-medium text-slate-500">{k.label}</p>
            <p className="text-xl sm:text-2xl font-extrabold text-slate-950 mt-1">{k.value}</p>
          </div>
        ))}
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {(
          [
            { id: 'users', label: 'User & NGO Approvals' },
            { id: 'donations', label: 'Donations & Safety Monitor' },
            { id: 'analytics', label: 'Impact Analytics' },
            { id: 'audit', label: 'Audit Logs & Reports' },
          ] as const
        ).map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold ${
              tab === item.id ? 'bg-emerald-700 text-white' : 'bg-white border border-slate-200 text-slate-700'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="h-64 rounded-3xl bg-slate-100 animate-pulse" />
      ) : (
        <>
          {tab === 'users' && (
            <div className="bg-white rounded-3xl border border-slate-200 overflow-hidden shadow-soft">
              <div className="px-6 py-4 border-b border-slate-200 flex items-center gap-2">
                <Users className="w-5 h-5 text-emerald-700" />
                <h2 className="font-bold text-slate-950">Account Verification &amp; Fraud Governance</h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs sm:text-sm">
                  <thead className="bg-slate-50 text-slate-600">
                    <tr>
                      <th className="px-5 py-3">Name &amp; Email</th>
                      <th className="px-5 py-3">Role</th>
                      <th className="px-5 py-3">City</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(data?.users || []).map((u: any) => (
                      <tr key={u.id} className="hover:bg-slate-50/70">
                        <td className="px-5 py-3.5">
                          <p className="font-semibold text-slate-900">{u.full_name}</p>
                          <p className="text-xs text-slate-500">{u.email}</p>
                        </td>
                        <td className="px-5 py-3.5 uppercase font-semibold text-xs text-emerald-800">{u.role}</td>
                        <td className="px-5 py-3.5 text-slate-600">{u.city}</td>
                        <td className="px-5 py-3.5">
                          <StatusBadge status={u.is_suspended ? 'suspended' : u.verification_status} />
                        </td>
                        <td className="px-5 py-3.5 text-right space-x-1.5 whitespace-nowrap">
                          {u.role !== 'admin' && (
                            <>
                              {u.verification_status !== 'approved' && (
                                <button
                                  type="button"
                                  onClick={() => decideUser(u.id, 'approved')}
                                  className="px-2.5 py-1 rounded-lg bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800"
                                >
                                  {t('approve')}
                                </button>
                              )}
                              {u.verification_status === 'pending' && (
                                <button
                                  type="button"
                                  onClick={() => decideUser(u.id, 'rejected')}
                                  className="px-2.5 py-1 rounded-lg border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-50"
                                >
                                  {t('reject')}
                                </button>
                              )}
                              {!u.is_suspended ? (
                                <button
                                  type="button"
                                  onClick={() => decideUser(u.id, 'suspended')}
                                  className="px-2.5 py-1 rounded-lg bg-rose-50 text-rose-800 border border-rose-200 text-xs font-semibold"
                                >
                                  {t('suspend')}
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() => decideUser(u.id, 'approved')}
                                  className="px-2.5 py-1 rounded-lg bg-slate-800 text-white text-xs font-semibold"
                                >
                                  Restore
                                </button>
                              )}
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {tab === 'donations' && (
            <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-3">
              <h2 className="font-bold text-lg text-slate-950">All Platform Donations &amp; FSSAI Safety Flags</h2>
              <div className="divide-y divide-slate-100">
                {(data?.donations || []).map((d: any) => (
                  <div key={d.id} className="py-3.5 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-sm text-slate-900">
                        {d.food_name} <span className="text-slate-500 font-normal">by {d.donor_name}</span>
                      </p>
                      <p className="text-xs text-slate-500">
                        Remaining: {d.remaining_quantity ?? d.quantity} / {d.quantity} {d.quantity_unit} • {d.area_zone},{' '}
                        {d.city} • Assigned NGO: {d.assigned_ngo_name || 'Unassigned'}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <SafetyBadge compliant={d.fssai_compliant} />
                      <StatusBadge status={d.status} />
                      <button
                        type="button"
                        onClick={() => toggleSafetyFlag(d.id, d.fssai_compliant)}
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold border ${
                          d.fssai_compliant
                            ? 'border-rose-200 text-rose-700 hover:bg-rose-50'
                            : 'border-emerald-200 text-emerald-700 hover:bg-emerald-50'
                        }`}
                      >
                        {d.fssai_compliant ? <ShieldAlert className="w-3.5 h-3.5" /> : <ShieldCheck className="w-3.5 h-3.5" />}
                        {d.fssai_compliant ? 'Flag Unsafe' : 'Mark Safe'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === 'analytics' && (
            <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-4">
              <h2 className="font-bold text-lg text-slate-950">Monthly Rescue &amp; CO₂ Impact</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.impact_series || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" fontSize={12} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="meals_rescued" name="Meals Rescued" fill="#047857" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="co2_prevented_kg" name="CO₂ Prevented (kg)" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {tab === 'audit' && (
            <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-3">
              <h2 className="font-bold text-lg text-slate-950">Platform Activity &amp; Compliance Audit Trail</h2>
              <div className="divide-y divide-slate-100 text-xs">
                {(data?.audit_logs || []).map((a: any) => (
                  <div key={a.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono font-semibold text-emerald-800">{a.action}</span>
                      <span className="text-slate-600 ml-2">
                        ({a.actor_role}) on {a.entity_type}:{a.entity_id}
                      </span>
                    </div>
                    <span className="text-slate-400">{new Date(a.created_at).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
