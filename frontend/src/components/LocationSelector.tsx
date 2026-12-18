import React, { useState } from 'react';
import { LocateFixed } from 'lucide-react';

export const ZONE_PRESETS = [
  { label: 'Chennai — T. Nagar', city: 'Chennai', zone: 'T. Nagar', lat: 13.0418, lon: 80.2341 },
  { label: 'Chennai — Adyar', city: 'Chennai', zone: 'Adyar', lat: 13.0067, lon: 80.2565 },
  { label: 'Chennai — Anna Nagar', city: 'Chennai', zone: 'Anna Nagar', lat: 13.085, lon: 80.2101 },
  { label: 'Chennai — Mylapore', city: 'Chennai', zone: 'Mylapore', lat: 13.0339, lon: 80.2676 },
  { label: 'Chennai — Tambaram', city: 'Chennai', zone: 'Tambaram', lat: 12.9249, lon: 80.1 },
  { label: 'Coimbatore — RS Puram', city: 'Coimbatore', zone: 'RS Puram', lat: 11.0091, lon: 76.9502 },
  { label: 'Bengaluru — Koramangala', city: 'Bengaluru', zone: 'Koramangala', lat: 12.9352, lon: 77.6245 },
];

interface LocationSelectorProps {
  latitude: number;
  longitude: number;
  onChange: (coords: { latitude: number; longitude: number; city?: string; area_zone?: string }) => void;
}

export const LocationSelector: React.FC<LocationSelectorProps> = ({ latitude, longitude, onChange }) => {
  const [geoMsg, setGeoMsg] = useState<{ text: string; isError: boolean } | null>(null);
  const [locating, setLocating] = useState(false);

  const detectGps = () => {
    setGeoMsg(null);
    if (!navigator.geolocation) {
      setGeoMsg({ text: 'Browser geolocation is not supported. Select a zone preset or enter coordinates.', isError: true });
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        onChange({
          latitude: Number(pos.coords.latitude.toFixed(5)),
          longitude: Number(pos.coords.longitude.toFixed(5)),
        });
        setGeoMsg({ text: 'GPS coordinates updated from device location.', isError: false });
      },
      (err) => {
        setLocating(false);
        if (err.code === err.PERMISSION_DENIED) {
          setGeoMsg({
            text: 'Location permission denied. Choose a city/zone preset below or enter coordinates manually.',
            isError: true,
          });
        } else if (err.code === err.TIMEOUT) {
          setGeoMsg({ text: 'Location request timed out. Try again or pick a zone preset.', isError: true });
        } else {
          setGeoMsg({ text: 'Unable to detect device GPS. Choose a zone preset or enter manually.', isError: true });
        }
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-end gap-2">
        <div className="flex-1 min-w-[110px]">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Latitude</label>
          <input
            type="number"
            step="any"
            value={latitude}
            onChange={(e) => onChange({ latitude: Number(e.target.value), longitude })}
            className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm"
          />
        </div>
        <div className="flex-1 min-w-[110px]">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Longitude</label>
          <input
            type="number"
            step="any"
            value={longitude}
            onChange={(e) => onChange({ latitude, longitude: Number(e.target.value) })}
            className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm"
          />
        </div>
        <div className="min-w-[175px]">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Quick Zone Preset</label>
          <select
            defaultValue=""
            onChange={(e) => {
              const found = ZONE_PRESETS.find((z) => z.label === e.target.value);
              if (found) {
                onChange({
                  latitude: found.lat,
                  longitude: found.lon,
                  city: found.city,
                  area_zone: found.zone,
                });
                setGeoMsg({ text: `Coordinates set to ${found.label}.`, isError: false });
              }
            }}
            className="w-full px-2.5 py-2 rounded-xl border border-slate-300 text-xs bg-white"
          >
            <option value="">Pick zone if GPS denied...</option>
            {ZONE_PRESETS.map((z) => (
              <option key={z.label} value={z.label}>
                {z.label}
              </option>
            ))}
          </select>
        </div>
        <button
          type="button"
          onClick={detectGps}
          disabled={locating}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-emerald-300 bg-emerald-50 text-emerald-800 text-xs font-semibold hover:bg-emerald-100 disabled:opacity-60"
        >
          <LocateFixed className="w-4 h-4" />
          {locating ? 'Locating...' : 'Use GPS'}
        </button>
      </div>
      {geoMsg && (
        <p className={`text-[11px] font-medium ${geoMsg.isError ? 'text-amber-800' : 'text-emerald-700'}`}>
          {geoMsg.text}
        </p>
      )}
    </div>
  );
};
