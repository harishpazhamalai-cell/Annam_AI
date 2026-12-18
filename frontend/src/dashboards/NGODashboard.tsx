import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Brain,
  CheckCircle2,
  FileUp,
  MapPin,
  Navigation,
  Search,
  ShieldAlert,
  TrendingUp,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { InteractiveMap, MapMarker } from '../components/InteractiveMap';
import { SafetyBadge, StatusBadge } from '../components/StatusBadge';
import { useLanguage } from '../context/LanguageContext';
import { useRealtime } from '../context/RealtimeContext';
import { api } from '../services/api';

export const NGODashboard: React.FC = () => {
  const { t } = useLanguage();
  const { lastEvent } = useRealtime();
  const [data, setData] = useState<any>(null);
  const [forecast, setForecast] = useState<any>(null);
  const [mapData, setMapData] = useState<any>(null);
  const [tab, setTab] = useState<'recommended' | 'nearby' | 'collections' | 'demand' | 'profile'>('recommended');
  const [banner, setBanner] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(true);

  // Search & filter for nearby donations
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [dietFilter, setDietFilter] = useState('');

  // Editable NGO requirements
  const [beneficiaries, setBeneficiaries] = useState(150);
  const [dailyDemand, setDailyDemand] = useState(180);
  const [coldStorage, setColdStorage] = useState(false);
  const [transportAvail, setTransportAvail] = useState(true);
  const [reqsText, setReqsText] = useState('cooked_meals, fresh_produce');

  const loadAll = useCallback(async () => {
    setErrorMsg('');
    try {
      const [dRes, fRes, mRes] = await Promise.all([
        api.get('/ngos/dashboard'),
        api.get('/ai/demand-forecast'),
        api.get('/maps/overview'),
      ]);
      setData(dRes.data);
      setForecast(fRes.data);
      setMapData(mRes.data);
      const p = dRes.data.profile;
      if (p) {
        setBeneficiaries(p.beneficiary_count || 100);
        setDailyDemand(p.daily_demand_meals || 120);
        setColdStorage(Boolean(p.cold_storage_available));
        setTransportAvail(Boolean(p.transport_available));
        setReqsText((p.food_requirements || []).join(', '));
      }
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load NGO dashboard.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (
      lastEvent &&
      ['donation_updated', 'request_updated', 'task_updated', 'account_updated'].includes(lastEvent.type)
    ) {
      loadAll();
    }
  }, [lastEvent?.seq, loadAll]);

  const profile = data?.profile;
  const isApproved = profile?.verification_status === 'approved';

  const handleRequestDonation = async (donationId: string, qty: number) => {
    setBanner('');
    try {
      await api.post(`/donations/${donationId}/request`, {
        requested_quantity: qty,
        notes: `Request from ${profile?.organization_name} for ${beneficiaries} beneficiaries.`,
      });
      setBanner('Donation request sent to the donor for confirmation.');
      loadAll();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Unable to request donation.');
    }
  };

  const handleConfirmReceipt = async (donationId: string) => {
    try {
      await api.post(`/ngos/donations/${donationId}/confirm-receipt`);
      setBanner('Receipt confirmed and distribution logged!');
      loadAll();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Unable to confirm receipt.');
    }
  };

  const handleSaveRequirements = async (e: React.FormEvent) => {
    e.preventDefault();
    const foodReqs = reqsText
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    await api.put('/ngos/requirements', {
      beneficiary_count: Number(beneficiaries),
      daily_demand_meals: Number(dailyDemand),
      cold_storage_available: coldStorage,
      transport_available: transportAvail,
      food_requirements: foodReqs,
    });
    setBanner('NGO capacity & food requirements updated.');
    loadAll();
  };

  const handleUploadDoc = async (file: File) => {
    const form = new FormData();
    form.append('file', file);
    await api.post('/ngos/upload-document', form);
    setBanner('Verification document uploaded for administrator review.');
    loadAll();
  };

  const filteredNearby = (data?.nearby_donations || []).filter((d: any) => {
    if (categoryFilter && d.food_category !== categoryFilter) return false;
    if (dietFilter && d.food_type !== dietFilter) return false;
    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase();
      const hay = `${d.food_name} ${d.area_zone} ${d.city}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const markers: MapMarker[] = [
    ...(mapData?.donations || []).map((d: any) => ({
      id: d.id,
      lat: d.latitude,
      lng: d.longitude,
      title: d.food_name,
      subtitle: `${d.remaining_quantity ?? d.quantity} ${d.quantity_unit} • ${d.area_zone}`,
      kind: 'donation' as const,
      masked: Boolean(d.address_masked),
    })),
    ...(mapData?.ngos || []).map((n: any) => ({
      id: n.id,
      lat: n.latitude,
      lng: n.longitude,
      title: n.organization_name,
      subtitle: `${n.beneficiary_count} beneficiaries`,
      kind: 'ngo' as const,
    })),
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-950">{t('ngoDashboard')}</h1>
          <p className="text-sm text-slate-500">
            {profile?.organization_name || 'Loading organization...'} • {profile?.city} • {profile?.beneficiary_count || 0} beneficiaries
          </p>
        </div>
        {profile && <StatusBadge status={profile.verification_status} />}
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-sm font-medium flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {errorMsg}
        </div>
      )}

      {!isApproved && profile && (
        <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-amber-900 flex flex-wrap items-center justify-between gap-3 text-sm">
          <div className="flex items-start gap-2">
            <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Organization Verification Pending</p>
              <p className="text-xs mt-0.5">
                Only administrator-approved NGOs can request or claim food donations. Upload your NGO registration/trust document below.
              </p>
            </div>
          </div>
          <label className="cursor-pointer inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-amber-700 text-white text-xs font-semibold">
            <FileUp className="w-4 h-4" />
            Upload Verification Doc
            <input
              type="file"
              accept=".pdf,image/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleUploadDoc(f);
              }}
            />
          </label>
        </div>
      )}

      {banner && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm font-medium">
          {banner}
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {(
          [
            { id: 'recommended', label: 'AI Recommended Matches' },
            { id: 'nearby', label: 'Nearby Donations & Map' },
            { id: 'collections', label: 'Requests & Collections' },
            { id: 'demand', label: 'AI Demand Forecast' },
            { id: 'profile', label: 'Requirements & Docs' },
          ] as const
        ).map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold transition-colors ${
              tab === item.id
                ? 'bg-emerald-700 text-white'
                : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="grid md:grid-cols-2 gap-4">
          {[1, 2].map((i) => (
            <div key={i} className="h-36 rounded-2xl bg-slate-100 animate-pulse" />
          ))}
        </div>
      ) : (
        <>
          {/* Tab 1: AI Recommended */}
          {tab === 'recommended' && (
            <div className="space-y-4">
              {!isApproved ? (
                <div className="bg-white rounded-2xl p-6 border border-slate-200 text-sm text-slate-600">
                  AI recommendations will unlock once an administrator approves your NGO account.
                </div>
              ) : (data?.recommended_donations || []).length === 0 ? (
                <div className="bg-white rounded-2xl p-6 border border-slate-200 text-sm text-slate-600">
                  No active AI-matched donations at this moment.
                </div>
              ) : (
                <div className="grid md:grid-cols-2 gap-4">
                  {data.recommended_donations.map((m: any) => (
                    <div key={m.donation_id} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-soft space-y-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <h3 className="font-bold text-slate-950">{m.food_name}</h3>
                          <p className="text-xs text-slate-500 mt-0.5">
                            {m.quantity} {m.quantity_unit} • {m.distance_km} km away • {m.area_zone}
                          </p>
                        </div>
                        <span className="px-3 py-1 rounded-full bg-emerald-700 text-white font-bold text-xs flex items-center gap-1 shrink-0">
                          <Brain className="w-3.5 h-3.5" />
                          {m.match_score}/100
                        </span>
                      </div>
                      <p className="text-xs text-slate-700 bg-emerald-50/70 p-2.5 rounded-xl border border-emerald-100">
                        {m.explanation}
                      </p>
                      <div className="flex items-center justify-between pt-2">
                        <span className="text-xs text-slate-500">
                          Deadline: {new Date(m.collection_deadline).toLocaleString()}
                        </span>
                        <button
                          type="button"
                          onClick={() => handleRequestDonation(m.donation_id, m.requested_quantity)}
                          className="px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold"
                        >
                          {t('requestDonation')}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Tab 2: Nearby & Map */}
          {tab === 'nearby' && (
            <div className="space-y-6">
              <InteractiveMap markers={markers} height="360px" />

              <div className="flex flex-wrap items-center gap-2 bg-white p-3.5 rounded-2xl border border-slate-200">
                <div className="relative flex-1 min-w-[180px]">
                  <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search food name, zone, or city..."
                    className="w-full pl-8 pr-3 py-2 rounded-xl border border-slate-300 text-xs"
                  />
                </div>
                <select
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="px-3 py-2 rounded-xl border border-slate-300 text-xs bg-white"
                >
                  <option value="">All Categories</option>
                  <option value="cooked_meals">Cooked Meals</option>
                  <option value="bakery_pastries">Bakery &amp; Pastries</option>
                  <option value="fresh_produce">Fresh Produce</option>
                  <option value="dairy_beverages">Dairy &amp; Beverages</option>
                  <option value="packaged_dry_goods">Packaged &amp; Dry</option>
                  <option value="snacks_sweets">Snacks &amp; Sweets</option>
                </select>
                <select
                  value={dietFilter}
                  onChange={(e) => setDietFilter(e.target.value)}
                  className="px-3 py-2 rounded-xl border border-slate-300 text-xs bg-white"
                >
                  <option value="">All Dietary Types</option>
                  <option value="veg">Veg</option>
                  <option value="vegan">Vegan</option>
                  <option value="non_veg">Non-Veg</option>
                </select>
              </div>

              {filteredNearby.length === 0 ? (
                <div className="bg-white rounded-2xl p-6 border border-slate-200 text-sm text-slate-500">
                  No nearby donations match the selected filters.
                </div>
              ) : (
                <div className="grid md:grid-cols-2 gap-4">
                  {filteredNearby.map((d: any) => (
                    <div key={d.id} className="bg-white rounded-2xl border border-slate-200 p-4 shadow-soft space-y-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="font-bold text-sm text-slate-950">{d.food_name}</h3>
                        <StatusBadge status={d.status} />
                      </div>
                      <p className="text-xs text-slate-600">
                        Available: <strong>{d.remaining_quantity ?? d.quantity}</strong> {d.quantity_unit} •{' '}
                        {d.food_type.toUpperCase()} • {d.distance_km} km away
                      </p>
                      <p className="text-xs text-slate-500 flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5 text-emerald-700" />
                        {d.pickup_address}
                      </p>
                      <div className="flex items-center justify-between pt-2">
                        <SafetyBadge compliant={d.fssai_compliant} />
                        <button
                          type="button"
                          disabled={!isApproved}
                          onClick={() => handleRequestDonation(d.id, d.remaining_quantity ?? d.quantity)}
                          className="px-3.5 py-1.5 rounded-xl bg-emerald-700 text-white text-xs font-semibold disabled:opacity-40"
                        >
                          {t('requestDonation')}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Tab 3: Requests & Collections */}
          {tab === 'collections' && (
            <div className="grid lg:grid-cols-2 gap-6">
              <div className="bg-white rounded-3xl border border-slate-200 p-5 shadow-soft space-y-3">
                <h2 className="font-bold text-slate-950">Your Donation Requests</h2>
                {(data?.requests || []).length === 0 ? (
                  <p className="text-sm text-slate-500">No requests submitted yet.</p>
                ) : (
                  data.requests.map((r: any) => (
                    <div key={r.id} className="p-3 rounded-xl border border-slate-200 flex items-center justify-between">
                      <div>
                        <p className="text-sm font-semibold text-slate-900">Donation #{r.donation_id.slice(-6)}</p>
                        <p className="text-xs text-slate-500">Requested qty: {r.requested_quantity}</p>
                      </div>
                      <StatusBadge status={r.status} />
                    </div>
                  ))
                )}
              </div>

              <div className="bg-white rounded-3xl border border-slate-200 p-5 shadow-soft space-y-3">
                <h2 className="font-bold text-slate-950">Confirmed &amp; Completed Collections</h2>
                {(data?.assigned_donations || []).length === 0 ? (
                  <p className="text-sm text-slate-500">No accepted donations yet.</p>
                ) : (
                  data.assigned_donations.map((d: any) => (
                    <div key={d.id} className="p-3.5 rounded-xl border border-slate-200 space-y-2">
                      <div className="flex items-center justify-between">
                        <p className="font-bold text-sm text-slate-950">{d.food_name}</p>
                        <StatusBadge status={d.status} />
                      </div>
                      <p className="text-xs text-slate-600">
                        Exact Pickup: {d.pickup_address} • {d.quantity} {d.quantity_unit}
                      </p>
                      <div className="flex flex-wrap items-center gap-2">
                        {d.status !== 'completed' && (
                          <button
                            type="button"
                            onClick={() => handleConfirmReceipt(d.id)}
                            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            {t('confirmReceipt')}
                          </button>
                        )}
                        <a
                          href={`https://www.google.com/maps/dir/?api=1&destination=${d.latitude},${d.longitude}`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-emerald-800 hover:bg-emerald-50"
                        >
                          <Navigation className="w-3.5 h-3.5" />
                          Navigate
                        </a>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {/* Tab 4: AI Demand Forecast */}
          {tab === 'demand' && forecast && (
            <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-bold text-lg text-slate-950 flex items-center gap-2">
                    <TrendingUp className="w-5 h-5 text-emerald-700" />
                    Zone Food Demand &amp; Shortage Prediction
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">{forecast.model_notice}</p>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
                  Source: {forecast.prediction_source}
                </span>
              </div>

              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(forecast.forecasts || []).slice(0, 8)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="area_zone" fontSize={11} />
                    <YAxis fontSize={11} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="predicted_demand" name="Predicted Demand" fill="#047857" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="current_available" name="Available Supply" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="demand_shortage" name="Shortage" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Tab 5: NGO Requirements & Docs */}
          {tab === 'profile' && (
            <form onSubmit={handleSaveRequirements} className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-4 max-w-2xl">
              <h2 className="font-bold text-lg text-slate-950">NGO Capacity &amp; Food Requirements</h2>
              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Estimated Beneficiary Count</label>
                  <input
                    type="number"
                    value={beneficiaries}
                    onChange={(e) => setBeneficiaries(Number(e.target.value))}
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Daily Meal Demand</label>
                  <input
                    type="number"
                    value={dailyDemand}
                    onChange={(e) => setDailyDemand(Number(e.target.value))}
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Food Categories Needed (comma-separated)
                  </label>
                  <input
                    value={reqsText}
                    onChange={(e) => setReqsText(e.target.value)}
                    className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
                  />
                </div>
                <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                  <input type="checkbox" checked={coldStorage} onChange={(e) => setColdStorage(e.target.checked)} />
                  Cold Storage Available (4°C / -18°C)
                </label>
                <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                  <input type="checkbox" checked={transportAvail} onChange={(e) => setTransportAvail(e.target.checked)} />
                  Self-Pickup Transport Available
                </label>
              </div>
              <div className="flex items-center gap-3">
                <button type="submit" className="px-5 py-2.5 rounded-xl bg-emerald-700 text-white text-sm font-semibold">
                  Save Requirements
                </button>
                <label className="cursor-pointer inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700">
                  <FileUp className="w-4 h-4" />
                  Upload Verification Document
                  <input
                    type="file"
                    accept=".pdf,image/*"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) handleUploadDoc(f);
                    }}
                  />
                </label>
              </div>
            </form>
          )}
        </>
      )}
    </div>
  );
};
