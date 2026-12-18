import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  Brain,
  Camera,
  Check,
  Edit3,
  History,
  Plus,
  Search,
  ShieldAlert,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { LocationSelector } from '../components/LocationSelector';
import { SafetyBadge, StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { useRealtime } from '../context/RealtimeContext';
import { api, getUploadUrl } from '../services/api';

const toLocalInput = (date: Date) => {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

export const DonorDashboard: React.FC = () => {
  const { profile } = useAuth();
  const { t } = useLanguage();
  const { lastEvent } = useRealtime();

  const [donations, setDonations] = useState<any[]>([]);
  const [requests, setRequests] = useState<any[]>([]);
  const [aiHistory, setAiHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [matchModal, setMatchModal] = useState<{ donation: any; matches: any[] } | null>(null);
  const [banner, setBanner] = useState('');

  // Search & filter
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  // Form fields
  const now = new Date();
  const [foodName, setFoodName] = useState('');
  const [foodCategory, setFoodCategory] = useState('cooked_meals');
  const [foodType, setFoodType] = useState('veg');
  const [quantity, setQuantity] = useState(50);
  const [quantityUnit, setQuantityUnit] = useState('meals');
  const [preparedAt, setPreparedAt] = useState(toLocalInput(new Date(now.getTime() - 45 * 60000)));
  const [collectionDeadline, setCollectionDeadline] = useState(toLocalInput(new Date(now.getTime() + 4 * 3600000)));
  const [storageRequirement, setStorageRequirement] = useState('hot_hold_60c');
  const [storageTemp, setStorageTemp] = useState<string>('63');
  const [allergensText, setAllergensText] = useState('dairy');
  const [hygieneConfirmed, setHygieneConfirmed] = useState(true);
  const [isLabeled, setIsLabeled] = useState(true);
  const [pickupAddress, setPickupAddress] = useState(profile?.address || '');
  const [areaZone, setAreaZone] = useState(profile?.area_zone || 'T. Nagar');
  const [city, setCity] = useState(profile?.city || 'Chennai');
  const [latitude, setLatitude] = useState(profile?.latitude || 13.0418);
  const [longitude, setLongitude] = useState(profile?.longitude || 80.2341);
  const [instructions, setInstructions] = useState('');
  const [imageUrl, setImageUrl] = useState('');
  const [aiScan, setAiScan] = useState<any>(null);
  const [scanning, setScanning] = useState(false);

  const loadData = useCallback(async () => {
    setErrorMsg('');
    try {
      const params = new URLSearchParams({ mine: 'true' });
      if (searchQuery.trim()) params.set('search', searchQuery.trim());
      if (statusFilter) params.set('status', statusFilter);

      const [dRes, rRes, hRes] = await Promise.all([
        api.get(`/donations?${params.toString()}`),
        api.get('/donations/requests/incoming'),
        api.get('/ai/history?prediction_type=food_classification&limit=5'),
      ]);
      setDonations(dRes.data.donations || []);
      setRequests(rRes.data.requests || []);
      setAiHistory(hRes.data.history || []);
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load donor dashboard data.');
    } finally {
      setLoading(false);
    }
  }, [searchQuery, statusFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (
      lastEvent &&
      ['donation_updated', 'request_updated', 'task_updated', 'notification_created'].includes(lastEvent.type)
    ) {
      loadData();
    }
  }, [lastEvent?.seq, loadData]);

  const handleImageUploadAndScan = async (file: File) => {
    setScanning(true);
    setBanner('');
    try {
      const uploadForm = new FormData();
      uploadForm.append('file', file);
      const upRes = await api.post('/donations/upload-image', uploadForm);
      setImageUrl(upRes.data.url);

      const aiForm = new FormData();
      aiForm.append('file', file);
      aiForm.append('hint_text', foodName);
      const aiRes = await api.post('/ai/classify-image', aiForm);
      setAiScan(aiRes.data);
      if (aiRes.data.suggested_category) setFoodCategory(aiRes.data.suggested_category);
      if (aiRes.data.recommended_storage) setStorageRequirement(aiRes.data.recommended_storage);
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Image upload or AI scan failed.');
    } finally {
      setScanning(false);
    }
  };

  const resetForm = () => {
    setEditingId(null);
    setFoodName('');
    setFoodCategory('cooked_meals');
    setFoodType('veg');
    setQuantity(50);
    setQuantityUnit('meals');
    setStorageRequirement('hot_hold_60c');
    setStorageTemp('63');
    setInstructions('');
    setImageUrl('');
    setAiScan(null);
  };

  const openEdit = (d: any) => {
    setEditingId(d.id);
    setFoodName(d.food_name);
    setFoodCategory(d.food_category);
    setFoodType(d.food_type);
    setQuantity(d.quantity);
    setQuantityUnit(d.quantity_unit);
    setCollectionDeadline(toLocalInput(new Date(d.collection_deadline)));
    setStorageRequirement(d.storage_requirement);
    setStorageTemp(d.storage_temperature_c != null ? String(d.storage_temperature_c) : '');
    setPickupAddress(d.pickup_address);
    setAreaZone(d.area_zone || 'T. Nagar');
    setInstructions(d.additional_instructions || '');
    setShowForm(true);
  };

  const handleSubmitDonation = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner('');
    const allergens = allergensText
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      if (editingId) {
        await api.put(`/donations/${editingId}`, {
          food_name: foodName,
          food_category: foodCategory,
          food_type: foodType,
          quantity: Number(quantity),
          quantity_unit: quantityUnit,
          collection_deadline: new Date(collectionDeadline).toISOString(),
          storage_requirement: storageRequirement,
          storage_temperature_c: storageTemp ? Number(storageTemp) : null,
          allergens,
          pickup_address: pickupAddress,
          area_zone: areaZone,
          additional_instructions: instructions,
        });
        setBanner('Donation updated successfully.');
      } else {
        const res = await api.post('/donations', {
          food_name: foodName,
          food_category: foodCategory,
          food_type: foodType,
          quantity: Number(quantity),
          quantity_unit: quantityUnit,
          prepared_at: new Date(preparedAt).toISOString(),
          collection_deadline: new Date(collectionDeadline).toISOString(),
          storage_requirement: storageRequirement,
          storage_temperature_c: storageTemp ? Number(storageTemp) : null,
          allergens,
          is_properly_labeled: isLabeled,
          hygiene_confirmed: hygieneConfirmed,
          pickup_address: pickupAddress,
          area_zone: areaZone,
          city,
          latitude: Number(latitude),
          longitude: Number(longitude),
          additional_instructions: instructions,
          image_url: imageUrl || null,
          ai_classification: aiScan,
        });
        const matchCount = res.data.matches?.length || 0;
        setBanner(`Donation published! AI generated ${matchCount} NGO match recommendations.`);
      }
      setShowForm(false);
      resetForm();
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Could not save donation.');
    }
  };

  const handleCancelDonation = async (id: string) => {
    try {
      await api.post(`/donations/${id}/cancel`);
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Cancel failed.');
    }
  };

  const handleViewMatches = async (d: any) => {
    try {
      const res = await api.get(`/ai/match/${d.id}`);
      setMatchModal({ donation: d, matches: res.data.matches || [] });
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Could not load AI matches.');
    }
  };

  const handleRequestDecision = async (reqId: string, action: 'accept' | 'reject') => {
    try {
      await api.post(`/donations/requests/${reqId}/decide`, { action });
      setBanner(`Request ${action}ed.`);
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || `Could not ${action} request.`);
    }
  };

  const totalCount = donations.length;
  const pendingCount = donations.filter((d) => ['available', 'requested'].includes(d.status)).length;
  const acceptedCount = donations.filter((d) => ['accepted', 'assigned', 'picked_up', 'delivered'].includes(d.status)).length;
  const completedCount = donations.filter((d) => d.status === 'completed').length;
  const totalQty = donations.reduce((acc, d) => acc + Number(d.quantity || 0), 0);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-950">{t('donorDashboard')}</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            {profile?.organization_name || 'Partner Food Donor'} • {profile?.city || 'Chennai'}
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            resetForm();
            setShowForm(!showForm);
          }}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-semibold text-sm shadow-sm"
        >
          <Plus className="w-4 h-4" />
          {t('createDonation')}
        </button>
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-rose-900 text-sm font-medium flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {errorMsg}
        </div>
      )}

      {banner && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm font-medium flex items-center justify-between">
          <span>{banner}</span>
          <button type="button" onClick={() => setBanner('')}>
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          { label: t('totalDonations'), value: totalCount },
          { label: t('pendingDonations'), value: pendingCount },
          { label: t('acceptedDonations'), value: acceptedCount },
          { label: t('completedDonations'), value: completedCount },
          { label: t('foodQuantityDonated'), value: `${totalQty.toFixed(0)} units` },
        ].map((k) => (
          <div key={k.label} className="bg-white rounded-2xl p-4 border border-slate-200 shadow-soft">
            <p className="text-xs font-medium text-slate-500">{k.label}</p>
            <p className="text-2xl font-extrabold text-slate-950 mt-1">{k.value}</p>
          </div>
        ))}
      </div>

      {/* Donation Form */}
      {showForm && (
        <form
          onSubmit={handleSubmitDonation}
          className="bg-white rounded-3xl border border-emerald-200 p-6 shadow-soft space-y-5"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-slate-950">
              {editingId ? 'Edit Donation Listing' : t('createDonation')}
            </h2>
            <button type="button" onClick={() => setShowForm(false)} className="text-slate-400 hover:text-slate-700">
              <X className="w-5 h-5" />
            </button>
          </div>

          {!editingId && (
            <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-semibold text-sm text-slate-900 flex items-center gap-1.5">
                    <Camera className="w-4 h-4 text-emerald-700" />
                    AI Food Image Scanner
                  </p>
                  <p className="text-xs text-slate-500">
                    Upload a photo of the surplus food to classify category and suggest storage rules.
                  </p>
                </div>
                <label className="cursor-pointer inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800">
                  <Sparkles className="w-3.5 h-3.5" />
                  {scanning ? 'Analyzing...' : t('analyzeWithAi')}
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) handleImageUploadAndScan(f);
                    }}
                  />
                </label>
              </div>

              {aiScan && (
                <div className="p-3.5 rounded-xl bg-white border border-emerald-200 space-y-2 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-emerald-900">
                      Detected Category: {aiScan.category_label_en} ({Math.round(aiScan.confidence * 100)}% confidence)
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono text-[11px]">
                      {aiScan.model_mode}
                    </span>
                  </div>
                  {aiScan.fallback_notice && (
                    <p className="text-amber-800 bg-amber-50 p-2 rounded-lg border border-amber-200">
                      {aiScan.fallback_notice}
                    </p>
                  )}
                  <p className="text-rose-800 bg-rose-50 p-2 rounded-lg border border-rose-200 flex items-start gap-1.5">
                    <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>{aiScan.food_safety_disclaimer}</span>
                  </p>
                </div>
              )}
            </div>
          )}

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('foodName')}</label>
              <input
                required
                value={foodName}
                onChange={(e) => setFoodName(e.target.value)}
                placeholder="e.g., Vegetable Biryani & Sambar Trays"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('foodCategory')}</label>
              <select
                value={foodCategory}
                onChange={(e) => setFoodCategory(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
              >
                <option value="cooked_meals">Cooked Meals</option>
                <option value="bakery_pastries">Bakery &amp; Pastries</option>
                <option value="fresh_produce">Fresh Produce</option>
                <option value="dairy_beverages">Dairy &amp; Beverages</option>
                <option value="packaged_dry_goods">Packaged &amp; Dry Goods</option>
                <option value="snacks_sweets">Snacks &amp; Sweets</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('foodType')}</label>
              <select
                value={foodType}
                onChange={(e) => setFoodType(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
              >
                <option value="veg">Vegetarian</option>
                <option value="non_veg">Non-Vegetarian</option>
                <option value="vegan">Vegan</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('quantity')}</label>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  min={1}
                  required
                  value={quantity}
                  onChange={(e) => setQuantity(Number(e.target.value))}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm"
                />
                <select
                  value={quantityUnit}
                  onChange={(e) => setQuantityUnit(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
                >
                  <option value="meals">meals</option>
                  <option value="kg">kg</option>
                  <option value="packets">packets</option>
                  <option value="boxes">boxes</option>
                  <option value="liters">liters</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('storageReq')}</label>
              <select
                value={storageRequirement}
                onChange={(e) => setStorageRequirement(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
              >
                <option value="hot_hold_60c">Hot Hold (≥60°C)</option>
                <option value="refrigerated_4c">Refrigerated (≤4°C)</option>
                <option value="frozen_minus18c">Frozen (≤-18°C)</option>
                <option value="ambient">Ambient / Room Temp</option>
              </select>
            </div>
            {!editingId && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">{t('preparedAt')}</label>
                <input
                  type="datetime-local"
                  required
                  value={preparedAt}
                  onChange={(e) => setPreparedAt(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
                />
              </div>
            )}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('collectionDeadline')}</label>
              <input
                type="datetime-local"
                required
                value={collectionDeadline}
                onChange={(e) => setCollectionDeadline(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('storageTemp')}</label>
              <input
                type="number"
                step="0.5"
                value={storageTemp}
                onChange={(e) => setStorageTemp(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Allergens (comma-separated)</label>
              <input
                value={allergensText}
                onChange={(e) => setAllergensText(e.target.value)}
                placeholder="dairy, nuts, gluten"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div className="lg:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('pickupAddress')}</label>
              <input
                required
                value={pickupAddress}
                onChange={(e) => setPickupAddress(e.target.value)}
                placeholder="Exact street address (masked until NGO confirmed)"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('areaZone')}</label>
              <input
                value={areaZone}
                onChange={(e) => setAreaZone(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('city')}</label>
              <input
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div className="sm:col-span-2">
              <LocationSelector
                latitude={latitude}
                longitude={longitude}
                onChange={({ latitude: lat, longitude: lon, city: c, area_zone: z }) => {
                  setLatitude(lat);
                  setLongitude(lon);
                  if (c) setCity(c);
                  if (z) setAreaZone(z);
                }}
              />
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <label className="block text-xs font-semibold text-slate-700 mb-1">{t('instructions')}</label>
              <input
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
                placeholder="Gate number, container handling notes, contact person"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
              />
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-emerald-50/70 border border-emerald-200 space-y-2 text-xs text-emerald-950">
            <label className="flex items-center gap-2 font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={hygieneConfirmed}
                onChange={(e) => setHygieneConfirmed(e.target.checked)}
                className="rounded text-emerald-700"
              />
              Human Food-Safety Verification: I confirm food was prepared &amp; stored hygienically under FSSAI guidelines.
            </label>
            <label className="flex items-center gap-2 font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={isLabeled}
                onChange={(e) => setIsLabeled(e.target.checked)}
                className="rounded text-emerald-700"
              />
              Food Labeling Confirmed: Containers are labeled with preparation time, dietary type, and allergens.
            </label>
          </div>

          <div className="flex justify-end gap-3">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="px-4 py-2.5 rounded-xl border border-slate-300 text-sm font-semibold text-slate-700"
            >
              {t('cancel')}
            </button>
            <button
              type="submit"
              className="px-6 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-semibold"
            >
              {editingId ? 'Save Changes' : t('submitDonation')}
            </button>
          </div>
        </form>
      )}

      {/* Incoming NGO Requests */}
      <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-4">
        <h2 className="font-bold text-lg text-slate-950">Incoming NGO Donation Requests</h2>
        {requests.length === 0 ? (
          <p className="text-sm text-slate-500">No incoming NGO requests yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {requests.map((r) => (
              <div key={r.id} className="py-3.5 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <p className="font-semibold text-sm text-slate-900">
                    {r.ngo_name} — <span className="text-emerald-800">{r.food_name}</span>
                  </p>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Requested: {r.requested_quantity} {r.quantity_unit} • {r.notes || 'Ready for pickup'}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={r.status} />
                  {r.status === 'pending' && (
                    <>
                      <button
                        type="button"
                        onClick={() => handleRequestDecision(r.id, 'accept')}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800"
                      >
                        <Check className="w-3.5 h-3.5" />
                        {t('accept')}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleRequestDecision(r.id, 'reject')}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-50 text-rose-700 border border-rose-200 text-xs font-semibold hover:bg-rose-100"
                      >
                        <X className="w-3.5 h-3.5" />
                        {t('reject')}
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Donation History + Search & Filter */}
      <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-bold text-lg text-slate-950">Your Food Donations &amp; AI Match Recommendations</h2>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search food or zone..."
                className="pl-8 pr-3 py-1.5 rounded-xl border border-slate-300 text-xs w-48"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-1.5 rounded-xl border border-slate-300 text-xs bg-white"
            >
              <option value="">All Statuses</option>
              <option value="available">Available</option>
              <option value="requested">Requested</option>
              <option value="accepted">Accepted</option>
              <option value="completed">Completed</option>
              <option value="flagged_unsafe">Flagged Unsafe</option>
            </select>
          </div>
        </div>

        {loading ? (
          <div className="grid md:grid-cols-2 gap-4">
            {[1, 2].map((i) => (
              <div key={i} className="h-32 rounded-2xl bg-slate-100 animate-pulse" />
            ))}
          </div>
        ) : donations.length === 0 ? (
          <p className="text-sm text-slate-500">No donations match your filter.</p>
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {donations.map((d) => (
              <div key={d.id} className="rounded-2xl border border-slate-200 p-4 flex flex-col justify-between gap-4">
                <div className="flex gap-3.5">
                  {d.image_url && (
                    <img
                      src={getUploadUrl(d.image_url)}
                      alt={d.food_name}
                      className="w-20 h-20 rounded-xl object-cover shrink-0 bg-slate-100"
                    />
                  )}
                  <div className="space-y-1 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <h3 className="font-bold text-slate-950 text-sm">{d.food_name}</h3>
                      <StatusBadge status={d.status} />
                    </div>
                    <p className="text-xs text-slate-600">
                      Remaining: <strong>{d.remaining_quantity ?? d.quantity}</strong> / {d.quantity} {d.quantity_unit} •{' '}
                      {d.food_category.replace(/_/g, ' ')} • {d.food_type.toUpperCase()}
                    </p>
                    <p className="text-xs text-slate-500">
                      Deadline: {new Date(d.collection_deadline).toLocaleString()} • {d.area_zone}
                    </p>
                    <div className="pt-1 flex flex-wrap items-center gap-2">
                      <SafetyBadge compliant={d.fssai_compliant} />
                      {d.assigned_ngo_name && (
                        <span className="text-xs font-medium text-sky-800 bg-sky-50 px-2 py-0.5 rounded-full">
                          NGO: {d.assigned_ngo_name}
                        </span>
                      )}
                    </div>
                    {d.safety_flags?.length > 0 && (
                      <p className="text-[11px] text-rose-700 mt-1">{d.safety_flags[0]}</p>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-end gap-2 pt-2 border-t border-slate-100">
                  {d.fssai_compliant && ['available', 'requested'].includes(d.status) && (
                    <button
                      type="button"
                      onClick={() => handleViewMatches(d)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 text-xs font-semibold hover:bg-emerald-100"
                    >
                      <Brain className="w-3.5 h-3.5" />
                      AI NGO Matches
                    </button>
                  )}
                  {['available', 'requested', 'flagged_unsafe'].includes(d.status) && (
                    <>
                      <button
                        type="button"
                        onClick={() => openEdit(d)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => handleCancelDonation(d.id)}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-50"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        Cancel
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Persisted AI Classification History */}
      {aiHistory.length > 0 && (
        <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-3">
          <h2 className="font-bold text-base text-slate-950 flex items-center gap-2">
            <History className="w-4 h-4 text-emerald-700" />
            Recent AI Image Classification History (Persisted in DB)
          </h2>
          <div className="divide-y divide-slate-100 text-xs">
            {aiHistory.map((h) => (
              <div key={h.id} className="py-2 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-semibold text-slate-900">{h.filename || 'Uploaded Photo'}</span>
                  <span className="text-slate-500 ml-2">
                    &rarr; {h.suggested_category} ({Math.round((h.confidence || 0) * 100)}% confidence)
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 rounded bg-slate-100 font-mono text-[11px]">{h.model_mode}</span>
                  <span className="text-slate-400">{new Date(h.created_at).toLocaleString()}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* AI Match Modal */}
      {matchModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-2xl w-full p-6 shadow-2xl space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="font-bold text-lg text-slate-950 flex items-center gap-2">
                  <Brain className="w-5 h-5 text-emerald-700" />
                  AI Smart NGO Recommendations
                </h3>
                <p className="text-xs text-slate-500">
                  For: {matchModal.donation.food_name} (Requires NGO &amp; Donor confirmation — never auto-assigned)
                </p>
              </div>
              <button type="button" onClick={() => setMatchModal(null)}>
                <X className="w-5 h-5 text-slate-500" />
              </button>
            </div>
            {matchModal.matches.length === 0 ? (
              <p className="text-sm text-slate-600">No eligible approved NGOs matched for this item right now.</p>
            ) : (
              <div className="space-y-3">
                {matchModal.matches.map((m) => (
                  <div key={m.ngo_id} className="p-4 rounded-2xl border border-slate-200 bg-slate-50/70 space-y-2">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-bold text-slate-900">{m.ngo_name}</p>
                        <p className="text-xs text-slate-500">
                          {m.distance_km} km away • {m.beneficiary_count} beneficiaries • Suggested qty: {m.requested_quantity}
                        </p>
                      </div>
                      <span className="px-3 py-1 rounded-full bg-emerald-700 text-white font-bold text-sm">
                        {m.match_score}/100
                      </span>
                    </div>
                    <p className="text-xs text-slate-700">{m.explanation}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
