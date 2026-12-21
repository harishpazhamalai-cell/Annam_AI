import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AnimatePresence,
  MotionConfig,
  animate,
  motion,
  useInView,
  useMotionTemplate,
  useMotionValue,
  useReducedMotion,
  useSpring,
  useTransform,
} from 'framer-motion';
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

const EASE_OUT: [number, number, number, number] = [0.22, 1, 0.36, 1];
const VIEWPORT_ONCE = { once: true, amount: 0.18 } as const;

const heroContainer = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.08, delayChildren: 0.05 },
  },
};

const heroItem = {
  hidden: { opacity: 0, y: 22, rotateX: 16 },
  visible: {
    opacity: 1,
    y: 0,
    rotateX: 0,
    transition: { duration: 0.55, ease: EASE_OUT },
  },
};

const sectionStagger = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.1 },
  },
};

const cardReveal3D = {
  hidden: { opacity: 0, y: 28, rotateX: 14, rotateY: -6, scale: 0.96 },
  visible: {
    opacity: 1,
    y: 0,
    rotateX: 0,
    rotateY: 0,
    scale: 1,
    transition: { duration: 0.6, ease: EASE_OUT },
  },
};

const PIPELINE_STAGES = [
  { label: 'CV Food Classification', detail: 'Category & freshness metadata check' },
  { label: 'Smart NGO Match Engine', detail: '0–100 weighted distance & dietary scoring' },
  { label: 'Protected Dispatch Route', detail: 'Masked donor address until confirmation' },
];

/**
 * Interactive 3D perspective tilt wrapper with spring physics and specular pointer sheen.
 */
const Tilt3DCard: React.FC<{
  children: React.ReactNode;
  className?: string;
  maxTilt?: number;
  glowColor?: string;
  variants?: typeof cardReveal3D;
}> = ({
  children,
  className = '',
  maxTilt = 7,
  glowColor = 'rgba(16, 185, 129, 0.14)',
  variants,
}) => {
  const shouldReduceMotion = useReducedMotion();
  const cardRef = useRef<HTMLDivElement | null>(null);
  const pointerX = useMotionValue(0.5);
  const pointerY = useMotionValue(0.5);

  const springCfg = { stiffness: 220, damping: 22, mass: 0.6 };
  const smoothX = useSpring(pointerX, springCfg);
  const smoothY = useSpring(pointerY, springCfg);

  const rotateX = useTransform(smoothY, [0, 1], [maxTilt, -maxTilt]);
  const rotateY = useTransform(smoothX, [0, 1], [-maxTilt, maxTilt]);
  const sheenX = useTransform(smoothX, [0, 1], ['0%', '100%']);
  const sheenY = useTransform(smoothY, [0, 1], ['0%', '100%']);
  const sheenBg = useMotionTemplate`radial-gradient(circle at ${sheenX} ${sheenY}, ${glowColor}, transparent 65%)`;

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (shouldReduceMotion || !cardRef.current) return;
    const rect = cardRef.current.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;
    pointerX.set(Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width)));
    pointerY.set(Math.min(1, Math.max(0, (e.clientY - rect.top) / rect.height)));
  };

  const handleMouseLeave = () => {
    pointerX.set(0.5);
    pointerY.set(0.5);
  };

  return (
    <motion.div
      ref={cardRef}
      variants={variants}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      style={{
        perspective: 1100,
        transformStyle: 'preserve-3d',
        rotateX: shouldReduceMotion ? 0 : rotateX,
        rotateY: shouldReduceMotion ? 0 : rotateY,
      }}
      whileHover={shouldReduceMotion ? undefined : { y: -6, scale: 1.015 }}
      transition={{ duration: 0.25, ease: EASE_OUT }}
      className={`relative will-change-transform ${className}`}
    >
      {!shouldReduceMotion && (
        <motion.div
          aria-hidden="true"
          style={{ background: sheenBg }}
          className="pointer-events-none absolute inset-0 rounded-[inherit] opacity-0 group-hover:opacity-100 transition-opacity duration-300"
        />
      )}
      {children}
    </motion.div>
  );
};

const AnimatedNumber: React.FC<{ value: number; suffix?: string }> = ({ value, suffix = '' }) => {
  const ref = useRef<HTMLSpanElement | null>(null);
  const inView = useInView(ref, { once: true, amount: 0.3 });
  const prevValueRef = useRef(0);
  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    if (!inView) return;
    const controls = animate(prevValueRef.current, value, {
      duration: 1.1,
      ease: EASE_OUT,
      onUpdate: (latest) => setDisplayValue(Math.round(latest)),
      onComplete: () => {
        prevValueRef.current = value;
      },
    });
    return () => controls.stop();
  }, [value, inView]);

  return (
    <span ref={ref}>
      {displayValue.toLocaleString()}
      {suffix}
    </span>
  );
};

export const LandingPage: React.FC = () => {
  const { t } = useLanguage();
  const { lastEvent, status } = useRealtime();
  const shouldReduceMotion = useReducedMotion();
  const [impact, setImpact] = useState<ImpactData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [pipelineIndex, setPipelineIndex] = useState(0);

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

  useEffect(() => {
    const timer = window.setInterval(() => {
      setPipelineIndex((prev) => (prev + 1) % PIPELINE_STAGES.length);
    }, 3200);
    return () => window.clearInterval(timer);
  }, []);

  const stats = impact?.stats;
  const chartData = impact?.monthly_impact || [];
  const activeStage = PIPELINE_STAGES[pipelineIndex];

  return (
    <MotionConfig reducedMotion="user">
      <div className="bg-white overflow-x-clip">
        {/* Hero Section */}
        <section className="relative overflow-hidden border-b border-slate-100 bg-gradient-to-b from-emerald-50/75 via-white to-white">
          {/* Subtle 3D spatial perspective grid & ambient depth orbs */}
          <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
            <div
              className="absolute inset-x-0 bottom-0 h-72 opacity-40"
              style={{
                perspective: '800px',
                maskImage: 'linear-gradient(to top, rgba(0,0,0,0.9), transparent)',
                WebkitMaskImage: 'linear-gradient(to top, rgba(0,0,0,0.9), transparent)',
              }}
            >
              <motion.div
                animate={shouldReduceMotion ? undefined : { backgroundPositionY: ['0px', '36px'] }}
                transition={{ duration: 4, repeat: Infinity, ease: 'linear' }}
                style={{
                  transform: 'rotateX(62deg) scale(1.35)',
                  transformOrigin: 'bottom center',
                  backgroundImage:
                    'linear-gradient(to right, rgba(4,120,87,0.12) 1px, transparent 1px), linear-gradient(to bottom, rgba(4,120,87,0.12) 1px, transparent 1px)',
                  backgroundSize: '36px 36px',
                }}
                className="w-full h-full"
              />
            </div>
            <motion.div
              animate={{
                scale: [1, 1.08, 1],
                opacity: [0.35, 0.55, 0.35],
              }}
              transition={{ duration: 9, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute -top-28 -right-24 h-96 w-96 rounded-full bg-emerald-200/40 blur-3xl"
            />
            <motion.div
              animate={{
                scale: [1.05, 0.96, 1.05],
                opacity: [0.22, 0.38, 0.22],
              }}
              transition={{ duration: 11, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute -bottom-32 -left-24 h-80 w-80 rounded-full bg-emerald-100/60 blur-3xl"
            />
          </div>

          <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24 grid lg:grid-cols-12 gap-12 items-center">
            <motion.div
              variants={heroContainer}
              initial="hidden"
              animate="visible"
              style={{ perspective: 1000 }}
              className="lg:col-span-7 space-y-6"
            >
              <motion.div
                variants={heroItem}
                className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-emerald-100/80 text-emerald-900 text-xs font-semibold border border-emerald-200 shadow-sm"
              >
                <Sparkles className="w-3.5 h-3.5 text-emerald-700 animate-pulse" />
                {t('heroBadge')}
              </motion.div>

              <motion.h1
                variants={heroItem}
                className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-slate-950 leading-[1.1]"
              >
                {t('heroTitle')}
              </motion.h1>

              <motion.p
                variants={heroItem}
                className="text-base sm:text-lg text-slate-600 max-w-2xl leading-relaxed"
              >
                {t('heroSubtitle')}
              </motion.p>

              <motion.div variants={heroItem} className="flex flex-wrap items-center gap-3.5 pt-2">
                <motion.div whileHover={{ y: -3, scale: 1.02 }} whileTap={{ scale: 0.98 }}>
                  <Link
                    to="/register?role=donor"
                    className="group inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-emerald-700 text-white font-semibold text-sm hover:bg-emerald-800 shadow-sm hover:shadow-lg transition-all"
                  >
                    <Utensils className="w-4 h-4" />
                    {t('joinDonor')}
                    <ArrowRight className="w-4 h-4 transition-transform duration-200 group-hover:translate-x-1" />
                  </Link>
                </motion.div>
                <motion.div whileHover={{ y: -3, scale: 1.02 }} whileTap={{ scale: 0.98 }}>
                  <Link
                    to="/register?role=ngo"
                    className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white text-emerald-900 font-semibold text-sm border border-emerald-300 hover:bg-emerald-50 hover:border-emerald-400 transition-all shadow-sm hover:shadow-md"
                  >
                    <HeartHandshake className="w-4 h-4 text-emerald-700" />
                    {t('joinNgo')}
                  </Link>
                </motion.div>
                <a
                  href="#how-it-works"
                  className="inline-flex items-center gap-1.5 px-4 py-3 text-sm font-semibold text-slate-600 hover:text-emerald-800 transition-colors"
                >
                  {t('exploreHow')}
                </a>
              </motion.div>

              <motion.div
                variants={heroItem}
                className="pt-4 flex flex-wrap items-center gap-6 text-xs text-slate-500"
              >
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-emerald-700" />
                  FSSAI Hygiene &amp; Timestamp Safeguards
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="w-4 h-4 text-emerald-700" />
                  Privacy-Masked Donor Addresses
                </span>
              </motion.div>
            </motion.div>

            {/* 3D Interactive Hero Telemetry Showcase */}
            <motion.div
              initial={{ opacity: 0, y: 28, rotateY: -12, rotateX: 8, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, rotateY: 0, rotateX: 0, scale: 1 }}
              transition={{ duration: 0.75, delay: 0.15, ease: EASE_OUT }}
              style={{ perspective: 1200 }}
              className="lg:col-span-5"
            >
              <motion.div
                animate={
                  shouldReduceMotion
                    ? undefined
                    : { y: [0, -6, 0], rotateX: [0, 1.2, 0], rotateY: [0, -1.2, 0] }
                }
                transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
                style={{ transformStyle: 'preserve-3d' }}
              >
                <Tilt3DCard
                  maxTilt={7}
                  className="group rounded-3xl border border-slate-200/90 bg-white/95 backdrop-blur p-5 shadow-xl shadow-emerald-950/5 space-y-4"
                >
                  <div
                    style={{ transform: 'translateZ(20px)', transformStyle: 'preserve-3d' }}
                    className="relative rounded-2xl overflow-hidden h-56 bg-slate-100 shadow-sm"
                  >
                    <motion.img
                      initial={{ scale: 1.07 }}
                      animate={{ scale: 1 }}
                      transition={{ duration: 1.1, ease: EASE_OUT }}
                      src="https://images.unsplash.com/photo-1593113598332-cd288d649433?auto=format&fit=crop&w=1000&q=80"
                      alt="Community meal distribution"
                      className="w-full h-full object-cover transition-transform duration-700 ease-out group-hover:scale-105"
                    />
                    <div
                      style={{ transform: 'translateZ(34px)' }}
                      className="absolute top-3 right-3"
                    >
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-950/75 backdrop-blur-md text-white text-[11px] font-semibold border border-white/15 shadow-md">
                        <span className="relative flex h-2 w-2">
                          {status === 'connected' && (
                            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                          )}
                          <span
                            className={`relative inline-flex rounded-full h-2 w-2 ${
                              status === 'connected' ? 'bg-emerald-400' : 'bg-amber-400'
                            }`}
                          />
                        </span>
                        {status === 'connected' ? 'Live Telemetry' : 'Syncing'}
                      </span>
                    </div>
                    <div className="absolute inset-0 bg-gradient-to-t from-emerald-950/80 via-emerald-950/15 to-transparent flex items-end p-4">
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

                  {/* 3D Vertical Roller AI Engine Bar */}
                  <div
                    style={{ transform: 'translateZ(26px)', perspective: 600 }}
                    className="rounded-xl bg-slate-50 border border-slate-200/80 px-3.5 py-2.5 flex items-center justify-between gap-3 shadow-sm"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="w-2 h-2 rounded-full bg-emerald-600 shrink-0 animate-pulse" />
                      <div className="min-w-0 h-9 flex flex-col justify-center overflow-hidden">
                        <AnimatePresence mode="wait">
                          <motion.div
                            key={activeStage.label}
                            initial={{ opacity: 0, y: 10, rotateX: -50 }}
                            animate={{ opacity: 1, y: 0, rotateX: 0 }}
                            exit={{ opacity: 0, y: -10, rotateX: 50 }}
                            transition={{ duration: 0.35, ease: EASE_OUT }}
                            className="truncate"
                          >
                            <p className="text-xs font-bold text-slate-800 truncate">{activeStage.label}</p>
                            <p className="text-[11px] text-slate-500 truncate">{activeStage.detail}</p>
                          </motion.div>
                        </AnimatePresence>
                      </div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      {PIPELINE_STAGES.map((stage, idx) => (
                        <span
                          key={stage.label}
                          className={`h-1.5 rounded-full transition-all duration-300 ${
                            idx === pipelineIndex ? 'w-4 bg-emerald-600' : 'w-1.5 bg-slate-300'
                          }`}
                        />
                      ))}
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

                  <div
                    style={{ transform: 'translateZ(22px)' }}
                    className="grid grid-cols-2 gap-3"
                  >
                    <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-100">
                      <p className="text-xs font-medium text-emerald-800">{t('impactMeals')}</p>
                      <p className="text-2xl font-extrabold text-emerald-950 mt-0.5 tabular-nums">
                        {loading ? '—' : stats ? <AnimatedNumber value={stats.meals_rescued} /> : 'N/A'}
                      </p>
                    </div>
                    <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200">
                      <p className="text-xs font-medium text-slate-600">{t('impactCo2')}</p>
                      <p className="text-2xl font-extrabold text-slate-900 mt-0.5 tabular-nums">
                        {loading ? '—' : stats ? <AnimatedNumber value={stats.co2_prevented_kg} /> : 'N/A'}
                      </p>
                    </div>
                  </div>
                </Tilt3DCard>
              </motion.div>
            </motion.div>
          </div>
        </section>

        {/* Platform Impact Statistics + Chart */}
        <section className="py-16 bg-slate-50 border-b border-slate-200">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8" style={{ perspective: 1200 }}>
            <motion.div
              variants={sectionStagger}
              initial="hidden"
              whileInView="visible"
              viewport={VIEWPORT_ONCE}
              className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-10"
            >
              {[
                {
                  label: t('impactMeals'),
                  raw: stats?.meals_rescued,
                  suffix: '',
                  icon: Utensils,
                },
                {
                  label: t('impactNgos'),
                  raw: stats?.verified_ngos,
                  suffix: '',
                  icon: HeartHandshake,
                },
                {
                  label: t('impactDonors'),
                  raw: stats?.active_donors,
                  suffix: '',
                  icon: Leaf,
                },
                {
                  label: t('impactCo2'),
                  raw: stats?.co2_prevented_kg,
                  suffix: ' kg',
                  icon: TrendingUp,
                },
              ].map((item) => (
                <Tilt3DCard
                  key={item.label}
                  variants={cardReveal3D}
                  maxTilt={8}
                  className="group bg-white rounded-2xl p-5 border border-slate-200 hover:border-emerald-300 shadow-soft transition-colors"
                >
                  <div
                    style={{ transform: 'translateZ(18px)' }}
                    className="flex items-center justify-between"
                  >
                    <span className="text-xs font-medium text-slate-500">{item.label}</span>
                    <div className="w-8 h-8 rounded-lg bg-emerald-50 flex items-center justify-center transition-transform duration-300 group-hover:scale-110">
                      <item.icon className="w-4 h-4 text-emerald-700" />
                    </div>
                  </div>
                  <p
                    style={{ transform: 'translateZ(24px)' }}
                    className="text-2xl sm:text-3xl font-extrabold text-slate-950 mt-2 tabular-nums"
                  >
                    {loading ? (
                      '—'
                    ) : typeof item.raw === 'number' ? (
                      <AnimatedNumber value={item.raw} suffix={item.suffix} />
                    ) : (
                      'N/A'
                    )}
                  </p>
                </Tilt3DCard>
              ))}
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 28, rotateX: 10, scale: 0.97 }}
              whileInView={{ opacity: 1, y: 0, rotateX: 0, scale: 1 }}
              viewport={VIEWPORT_ONCE}
              transition={{ duration: 0.65, ease: EASE_OUT }}
              style={{ transformStyle: 'preserve-3d' }}
            >
              <Tilt3DCard
                maxTilt={3}
                glowColor="rgba(16, 185, 129, 0.09)"
                className="group bg-white rounded-3xl border border-slate-200 p-6 shadow-soft"
              >
                <div
                  style={{ transform: 'translateZ(14px)' }}
                  className="flex flex-wrap items-center justify-between gap-2 mb-4"
                >
                  <div>
                    <h3 className="font-bold text-slate-900">Monthly Food Rescue Impact</h3>
                    <p className="text-xs text-slate-500">
                      Meals rescued and food mass diverted from landfills across partner kitchens
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-600 animate-pulse" />
                    Real-Time Database Telemetry
                  </span>
                </div>
                <div style={{ transform: 'translateZ(10px)' }} className="h-64 w-full">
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
                          isAnimationActive={true}
                          animationDuration={1200}
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  )}
                </div>
              </Tilt3DCard>
            </motion.div>
          </div>
        </section>

        {/* How It Works */}
        <section id="how-it-works" className="py-16 lg:py-20 bg-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8" style={{ perspective: 1200 }}>
            <motion.div
              initial={{ opacity: 0, y: 20, rotateX: 12 }}
              whileInView={{ opacity: 1, y: 0, rotateX: 0 }}
              viewport={VIEWPORT_ONCE}
              transition={{ duration: 0.55, ease: EASE_OUT }}
              className="text-center max-w-2xl mx-auto mb-12"
            >
              <h2 className="text-3xl font-extrabold text-slate-950">{t('howItWorksTitle')}</h2>
              <p className="text-slate-600 mt-2 text-sm sm:text-base">{t('howItWorksSub')}</p>
            </motion.div>

            <div className="relative">
              <motion.div
                initial={{ scaleX: 0 }}
                whileInView={{ scaleX: 1 }}
                viewport={VIEWPORT_ONCE}
                transition={{ duration: 0.9, delay: 0.15, ease: EASE_OUT }}
                style={{ originX: 0 }}
                className="hidden lg:block absolute top-11 left-[12%] right-[12%] h-0.5 bg-gradient-to-r from-emerald-200 via-emerald-400 to-emerald-200 pointer-events-none"
                aria-hidden="true"
              />

              <motion.div
                variants={sectionStagger}
                initial="hidden"
                whileInView="visible"
                viewport={VIEWPORT_ONCE}
                className="relative grid sm:grid-cols-2 lg:grid-cols-4 gap-6"
              >
                {[
                  { num: '01', title: t('step1Title'), desc: t('step1Desc'), icon: Camera },
                  { num: '02', title: t('step2Title'), desc: t('step2Desc'), icon: Brain },
                  { num: '03', title: t('step3Title'), desc: t('step3Desc'), icon: Truck },
                  { num: '04', title: t('step4Title'), desc: t('step4Desc'), icon: CheckCircle2 },
                ].map((step) => (
                  <Tilt3DCard
                    key={step.title}
                    variants={cardReveal3D}
                    maxTilt={8}
                    className="group rounded-2xl border border-slate-200 p-6 bg-slate-50/85 hover:bg-white hover:border-emerald-300 hover:shadow-soft transition-colors"
                  >
                    <div
                      style={{ transform: 'translateZ(26px)' }}
                      className="flex items-center justify-between mb-4"
                    >
                      <div className="w-11 h-11 rounded-xl bg-emerald-700 text-white flex items-center justify-center shadow-sm transition-transform duration-300 group-hover:scale-110">
                        <step.icon className="w-5 h-5" />
                      </div>
                      <span className="text-xs font-bold tracking-wider text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-1 rounded-full">
                        {step.num}
                      </span>
                    </div>
                    <h3
                      style={{ transform: 'translateZ(18px)' }}
                      className="font-bold text-slate-900 text-base"
                    >
                      {step.title}
                    </h3>
                    <p
                      style={{ transform: 'translateZ(12px)' }}
                      className="text-sm text-slate-600 mt-2 leading-relaxed"
                    >
                      {step.desc}
                    </p>
                  </Tilt3DCard>
                ))}
              </motion.div>
            </div>
          </div>
        </section>

        {/* AI Technology Section */}
        <section className="relative overflow-hidden py-16 bg-emerald-950 text-white">
          <div className="pointer-events-none absolute inset-0" aria-hidden="true">
            <motion.div
              animate={{ opacity: [0.15, 0.28, 0.15], scale: [1, 1.06, 1] }}
              transition={{ duration: 10, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute -top-24 left-1/3 h-72 w-72 rounded-full bg-emerald-500/20 blur-3xl"
            />
          </div>

          <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8" style={{ perspective: 1200 }}>
            <motion.div
              initial={{ opacity: 0, y: 20, rotateX: 12 }}
              whileInView={{ opacity: 1, y: 0, rotateX: 0 }}
              viewport={VIEWPORT_ONCE}
              transition={{ duration: 0.55, ease: EASE_OUT }}
              className="max-w-2xl mb-10"
            >
              <span className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
                AI Architecture &amp; Safety Guardrails
              </span>
              <h2 className="text-3xl font-extrabold mt-2">{t('aiTechTitle')}</h2>
            </motion.div>

            <motion.div
              variants={sectionStagger}
              initial="hidden"
              whileInView="visible"
              viewport={VIEWPORT_ONCE}
              className="grid md:grid-cols-3 gap-6"
            >
              {[
                { title: t('aiCvTitle'), desc: t('aiCvDesc'), icon: Camera },
                { title: t('aiMatchTitle'), desc: t('aiMatchDesc'), icon: Brain },
                { title: t('aiDemandTitle'), desc: t('aiDemandDesc'), icon: TrendingUp },
              ].map((card) => (
                <Tilt3DCard
                  key={card.title}
                  variants={cardReveal3D}
                  maxTilt={8}
                  glowColor="rgba(52, 211, 153, 0.18)"
                  className="group rounded-2xl bg-emerald-900/50 hover:bg-emerald-900/75 border border-emerald-800 hover:border-emerald-500/60 p-6 transition-colors"
                >
                  <div
                    style={{ transform: 'translateZ(26px)' }}
                    className="w-11 h-11 rounded-xl bg-emerald-800/70 border border-emerald-700/60 flex items-center justify-center mb-4 transition-transform duration-300 group-hover:scale-110"
                  >
                    <card.icon className="w-5 h-5 text-emerald-300" />
                  </div>
                  <h3 style={{ transform: 'translateZ(18px)' }} className="font-bold text-lg">
                    {card.title}
                  </h3>
                  <p
                    style={{ transform: 'translateZ(12px)' }}
                    className="text-sm text-emerald-100/80 mt-2 leading-relaxed"
                  >
                    {card.desc}
                  </p>
                </Tilt3DCard>
              ))}
            </motion.div>
          </div>
        </section>

        {/* Sample Testimonials */}
        <section className="py-16 bg-slate-50 border-t border-slate-200">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8" style={{ perspective: 1200 }}>
            <motion.div
              initial={{ opacity: 0, y: 20, rotateX: 12 }}
              whileInView={{ opacity: 1, y: 0, rotateX: 0 }}
              viewport={VIEWPORT_ONCE}
              transition={{ duration: 0.55, ease: EASE_OUT }}
              className="text-center max-w-2xl mx-auto mb-10"
            >
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-950">{t('testimonialsTitle')}</h2>
              <p className="text-xs text-slate-500 mt-1.5">{t('testimonialsDisclaimer')}</p>
            </motion.div>

            <motion.div
              variants={sectionStagger}
              initial="hidden"
              whileInView="visible"
              viewport={VIEWPORT_ONCE}
              className="grid md:grid-cols-3 gap-6"
            >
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
                <Tilt3DCard
                  key={item.author}
                  variants={cardReveal3D}
                  maxTilt={6}
                  className="group bg-white rounded-2xl p-6 border border-slate-200 hover:border-emerald-200 shadow-soft transition-colors"
                >
                  <span
                    style={{ transform: 'translateZ(18px)' }}
                    className="inline-block text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded bg-slate-100 text-slate-600 mb-3"
                  >
                    {item.tag}
                  </span>
                  <p style={{ transform: 'translateZ(14px)' }} className="text-sm text-slate-700 leading-relaxed">
                    "{item.quote}"
                  </p>
                  <p style={{ transform: 'translateZ(16px)' }} className="text-xs font-semibold text-emerald-800 mt-4">
                    {item.author}
                  </p>
                </Tilt3DCard>
              ))}
            </motion.div>
          </div>
        </section>

        {/* Footer */}
        <motion.footer
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={VIEWPORT_ONCE}
          transition={{ duration: 0.45 }}
          className="bg-white border-t border-slate-200 py-10"
        >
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
        </motion.footer>
      </div>
    </MotionConfig>
  );
};
