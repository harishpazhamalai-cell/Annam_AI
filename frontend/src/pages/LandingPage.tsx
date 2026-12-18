import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  ArrowRight,
  Brain,
  Camera,
  CheckCircle2,
  HeartHandshake,
  Leaf,
  MapPin,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Truck,
  Utensils,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useLanguage } from '../context/LanguageContext';
import { useRealtime } from '../context/RealtimeContext';
import { api } from '../services/api';

interface ImpactData {
  stats: {
    meals_rescued: number;
    verified_ngos: number;
    active_donors: number;
    active_volunteers: number;
    co2_prevented_kg: number;
    active_listings: number;
  };
  monthly_impact: { period: string; meals_rescued: number; kg_saved: number; co2_prevented_kg: number }[];
}

export const LandingPage: React.FC = () => {
  const { t } = useLanguage();
  const { lastEvent } = useRealtime();
  const [impact, setImpact] = useState<ImpactData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadImpact = useCallback(async () => {
    setError('');
    try {
      const res = await api.get('/public/impact');
      setImpact(res.data);
    } catch {
      setError('Unable to reach live impact telemetry. Please ensure the API server is running.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadImpact();
  }, [loadImpact]);

  useEffect(() => {
    if (lastEvent?.type === 'impact_updated' || lastEvent?.type === 'donation_updated') {
      loadImpact();
    }
  }, [lastEvent?.seq, loadImpact]);

  const stats = impact?.stats;
  const chartData = impact?.monthly_impact || [];

  return (
    <div className="bg-white">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-100 bg-gradient-to-b from-emerald-50/70 via-white to-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24 grid lg:grid-cols-12 gap-12 items-center">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45 }}
            className="lg:col-span-7 space-y-6"
          >
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-emerald-100/80 text-emerald-900 text-xs font-semibold border border-emerald-200">
              <Sparkles className="w-3.5 h-3.5 text-emerald-700" />
              {t('heroBadge')}
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-slate-950 leading-[1.1]">
              {t('heroTitle')}
            </h1>

            <p className="text-base sm:text-lg text-slate-600 max-w-2xl leading-relaxed">
              {t('heroSubtitle')}
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <Link
                to="/register?role=donor"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-emerald-700 text-white font-semibold text-sm hover:bg-emerald-800 shadow-sm transition-all"
              >
                <Utensils className="w-4 h-4" />
                {t('joinDonor')}
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to="/register?role=ngo"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white text-emerald-900 font-semibold text-sm border border-emerald-300 hover:bg-emerald-50 transition-all"
              >
                <HeartHandshake className="w-4 h-4 text-emerald-700" />
                {t('joinNgo')}
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center gap-1.5 px-4 py-3 text-sm font-semibold text-slate-600 hover:text-emerald-800"
              >
                {t('exploreHow')}
              </a>
            </div>

            <div className="pt-4 flex flex-wrap items-center gap-6 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-emerald-700" />
                FSSAI Hygiene &amp; Timestamp Safeguards
              </span>
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="w-4 h-4 text-emerald-700" />
                Privacy-Masked Donor Addresses
              </span>
            </div>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.5, delay: 0.1 }}
            className="lg:col-span-5"
          >
            <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-soft space-y-4">
              <div className="relative rounded-2xl overflow-hidden h-56 bg-slate-100">
                <img
                  src="https://images.unsplash.com/photo-1593113598332-cd288d649433?auto=format&fit=crop&w=1000&q=80"
                  alt="Community meal distribution"
                  className="w-full h-full object-cover"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-emerald-950/75 via-transparent to-transparent flex items-end p-4">
                  <div className="text-white">
                    <span className="text-[11px] uppercase tracking-wider font-semibold text-emerald-200">
                      Live Redistribution Network
                    </span>
                    <p className="font-bold text-base">
                      {loading
                        ? 'Loading live donation feed...'
                        : stats
                        ? `${stats.active_listings} Active Safe Donations Ready for Pickup`
                        : 'Live telemetry unavailable'}
                    </p>
                  </div>
                </div>
              </div>

              {error && (
                <div className="p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5">
                    <AlertCircle className="w-4 h-4 shrink-0" />
                    {error}
                  </span>
                  <button
                    type="button"
                    onClick={loadImpact}
                    className="inline-flex items-center gap-1 font-semibold underline shrink-0"
                  >
                    <RefreshCw className="w-3 h-3" /> Retry
                  </button>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-100">
                  <p className="text-xs font-medium text-emerald-800">{t('impactMeals')}</p>
                  <p className="text-2xl font-extrabold text-emerald-950 mt-0.5">
                    {loading ? '—' : stats ? stats.meals_rescued.toLocaleString() : 'N/A'}
                  </p>
                </div>
                <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200">
                  <p className="text-xs font-medium text-slate-600">{t('impactCo2')}</p>
                  <p className="text-2xl font-extrabold text-slate-900 mt-0.5">
                    {loading ? '—' : stats ? stats.co2_prevented_kg.toLocaleString() : 'N/A'}
                  </p>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Platform Impact Statistics + Chart */}
      <section className="py-16 bg-slate-50 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-10">
            {[
              {
                label: t('impactMeals'),
                value: loading ? '—' : stats ? stats.meals_rescued.toLocaleString() : 'N/A',
                icon: Utensils,
              },
              {
                label: t('impactNgos'),
                value: loading ? '—' : stats ? stats.verified_ngos : 'N/A',
                icon: HeartHandshake,
              },
              {
                label: t('impactDonors'),
                value: loading ? '—' : stats ? stats.active_donors : 'N/A',
                icon: Leaf,
              },
              {
                label: t('impactCo2'),
                value: loading ? '—' : stats ? `${stats.co2_prevented_kg.toLocaleString()} kg` : 'N/A',
                icon: TrendingUp,
              },
            ].map((item) => (
              <div key={item.label} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-soft">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-500">{item.label}</span>
                  <item.icon className="w-4 h-4 text-emerald-700" />
                </div>
                <p className="text-2xl sm:text-3xl font-extrabold text-slate-950 mt-2">{item.value}</p>
              </div>
            ))}
          </div>

          <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
              <div>
                <h3 className="font-bold text-slate-900">Monthly Food Rescue Impact</h3>
                <p className="text-xs text-slate-500">
                  Meals rescued and food mass diverted from landfills across partner kitchens
                </p>
              </div>
              <span className="text-xs font-semibold px-3 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                Real-Time Database Telemetry
              </span>
            </div>
            <div className="h-64 w-full">
              {loading ? (
                <div className="h-full rounded-2xl bg-slate-100 animate-pulse flex items-center justify-center text-xs text-slate-500">
                  Loading live impact chart...
                </div>
              ) : chartData.length === 0 ? (
                <div className="h-full rounded-2xl bg-slate-50 border border-slate-200 flex items-center justify-center text-xs text-slate-500">
                  No impact series records available yet.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData}>
                    <defs>
                      <linearGradient id="emeraldFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#059669" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#059669" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="period" stroke="#64748b" fontSize={12} />
                    <YAxis stroke="#64748b" fontSize={12} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="meals_rescued"
                      name="Meals Rescued"
                      stroke="#047857"
                      strokeWidth={2.5}
                      fillOpacity={1}
                      fill="url(#emeraldFill)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-16 lg:py-20 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-3xl font-extrabold text-slate-950">{t('howItWorksTitle')}</h2>
            <p className="text-slate-600 mt-2 text-sm sm:text-base">{t('howItWorksSub')}</p>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {[
              { title: t('step1Title'), desc: t('step1Desc'), icon: Camera },
              { title: t('step2Title'), desc: t('step2Desc'), icon: Brain },
              { title: t('step3Title'), desc: t('step3Desc'), icon: Truck },
              { title: t('step4Title'), desc: t('step4Desc'), icon: CheckCircle2 },
            ].map((step) => (
              <div
                key={step.title}
                className="rounded-2xl border border-slate-200 p-6 bg-slate-50/60 hover:bg-white hover:shadow-soft transition-all"
              >
                <div className="w-11 h-11 rounded-xl bg-emerald-700 text-white flex items-center justify-center mb-4">
                  <step.icon className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">{step.title}</h3>
                <p className="text-sm text-slate-600 mt-2 leading-relaxed">{step.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* AI Technology Section */}
      <section className="py-16 bg-emerald-950 text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl mb-10">
            <span className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
              AI Architecture &amp; Safety Guardrails
            </span>
            <h2 className="text-3xl font-extrabold mt-2">{t('aiTechTitle')}</h2>
          </div>

          <div className="grid md:grid-cols-3 gap-6">
            {[
              { title: t('aiCvTitle'), desc: t('aiCvDesc'), icon: Camera },
              { title: t('aiMatchTitle'), desc: t('aiMatchDesc'), icon: Brain },
              { title: t('aiDemandTitle'), desc: t('aiDemandDesc'), icon: TrendingUp },
            ].map((card) => (
              <div key={card.title} className="rounded-2xl bg-emerald-900/50 border border-emerald-800 p-6">
                <card.icon className="w-6 h-6 text-emerald-300 mb-3" />
                <h3 className="font-bold text-lg">{card.title}</h3>
                <p className="text-sm text-emerald-100/80 mt-2 leading-relaxed">{card.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Sample Testimonials */}
      <section className="py-16 bg-slate-50 border-t border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-950">{t('testimonialsTitle')}</h2>
            <p className="text-xs text-slate-500 mt-1.5">{t('testimonialsDisclaimer')}</p>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {[
              {
                quote:
                  'Before closing our banquet buffet at 10 PM, Annam AI matches surplus trays with verified shelters within 15 minutes.',
                author: 'Sample Donor — Grand Annam Hotel, T. Nagar',
                tag: 'Sample Pilot Story',
              },
              {
                quote:
                  'Having transparent match scores, allergen tags, and preparation timestamps helps our kitchen team serve 220 residents safely.',
                author: 'Sample NGO — Karuna Community Shelter, Mylapore',
                tag: 'Sample Pilot Story',
              },
              {
                quote:
                  'The volunteer dashboard unlocks exact pickup locations only after confirmation and guides us with pickup-to-shelter routes.',
                author: 'Sample Volunteer — Priya N., Cold-Chain Van',
                tag: 'Sample Pilot Story',
              },
            ].map((item) => (
              <div key={item.author} className="bg-white rounded-2xl p-6 border border-slate-200 shadow-soft">
                <span className="inline-block text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded bg-slate-100 text-slate-600 mb-3">
                  {item.tag}
                </span>
                <p className="text-sm text-slate-700 leading-relaxed">"{item.quote}"</p>
                <p className="text-xs font-semibold text-emerald-800 mt-4">{item.author}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-white border-t border-slate-200 py-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-2 font-bold text-emerald-950">
              <Leaf className="w-5 h-5 text-emerald-700" />
              Annam AI
            </div>
            <p className="text-xs text-slate-500 mt-1 max-w-md">
              Built for safe, transparent surplus food redistribution aligned with Indian FSSAI food donation compliance.
            </p>
          </div>
          <div className="text-xs text-slate-500 space-y-1">
            <p>Contact: Founder Harish • harishpazhamalai@gmail.com • Chennai &amp; Pan-India Pilot</p>
            <p>Privacy &amp; Terms: Private addresses masked until assignment confirmation.</p>
          </div>
        </div>
      </footer>
    </div>
  );
};
