import React from 'react';
import { ShieldAlert, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

const STATUS_STYLES: Record<string, string> = {
  available: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  requested: 'bg-amber-50 text-amber-700 border-amber-200',
  accepted: 'bg-sky-50 text-sky-700 border-sky-200',
  assigned: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  picked_up: 'bg-violet-50 text-violet-700 border-violet-200',
  delivered: 'bg-teal-50 text-teal-700 border-teal-200',
  completed: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  cancelled: 'bg-slate-100 text-slate-600 border-slate-200',
  expired: 'bg-rose-50 text-rose-700 border-rose-200',
  flagged_unsafe: 'bg-rose-100 text-rose-800 border-rose-300',
  pending: 'bg-amber-50 text-amber-700 border-amber-200',
  approved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  rejected: 'bg-rose-50 text-rose-700 border-rose-200',
  suspended: 'bg-rose-100 text-rose-800 border-rose-300',
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const { t } = useLanguage();
  const labelMap: Record<string, string> = {
    available: t('statusAvailable'),
    requested: t('statusRequested'),
    accepted: t('statusAccepted'),
    assigned: t('statusAssigned'),
    picked_up: t('statusPickedUp'),
    delivered: t('statusDelivered'),
    completed: t('statusCompleted'),
    cancelled: t('statusCancelled'),
    expired: t('statusExpired'),
    flagged_unsafe: t('statusFlaggedUnsafe'),
  };
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {labelMap[status] || status.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
    </span>
  );
};

export const SafetyBadge: React.FC<{ compliant?: boolean }> = ({ compliant }) => {
  if (compliant) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-50 text-emerald-800 border border-emerald-200">
        <ShieldCheck className="w-3.5 h-3.5" />
        FSSAI Compliant
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-rose-50 text-rose-800 border border-rose-200">
      <ShieldAlert className="w-3.5 h-3.5" />
      Safety Flagged
    </span>
  );
};
