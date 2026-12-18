import React, { useEffect, useRef } from 'react';
import L from 'leaflet';
import { MapPin, Navigation } from 'lucide-react';

export interface MapMarker {
  id: string;
  lat: number;
  lng: number;
  title: string;
  subtitle?: string;
  kind: 'donation' | 'ngo' | 'pickup' | 'destination';
  masked?: boolean;
}

export interface RouteLine {
  waypoints: { lat: number; lng: number }[];
  distance_text?: string;
  duration_text?: string;
  google_maps_url?: string;
}

interface InteractiveMapProps {
  markers: MapMarker[];
  route?: RouteLine | null;
  height?: string;
  center?: [number, number];
}

export const InteractiveMap: React.FC<InteractiveMapProps> = ({
  markers,
  route,
  height = '340px',
  center = [13.0418, 80.2341],
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const hasGoogleKey = Boolean(import.meta.env.VITE_GOOGLE_MAPS_API_KEY);

  useEffect(() => {
    if (!containerRef.current) return;

    if (mapRef.current) {
      mapRef.current.remove();
      mapRef.current = null;
    }

    const firstCoord: [number, number] =
      markers.length > 0 ? [markers[0].lat, markers[0].lng] : center;

    const map = L.map(containerRef.current, {
      center: firstCoord,
      zoom: 12,
      scrollWheelZoom: false,
    });
    mapRef.current = map;

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    const bounds: [number, number][] = [];

    markers.forEach((m) => {
      const color =
        m.kind === 'ngo' || m.kind === 'destination'
          ? '#047857'
          : m.kind === 'pickup'
          ? '#d97706'
          : '#0284c7';

      const circle = L.circleMarker([m.lat, m.lng], {
        radius: m.masked ? 12 : 9,
        fillColor: color,
        color: '#ffffff',
        weight: 2.5,
        opacity: 1,
        fillOpacity: m.masked ? 0.55 : 0.92,
      }).addTo(map);

      circle.bindPopup(
        `<div style="min-width:160px">
          <strong style="color:#064e3b">${m.title}</strong>
          ${m.subtitle ? `<div style="font-size:12px;color:#475569;margin-top:3px">${m.subtitle}</div>` : ''}
          ${m.masked ? '<div style="font-size:11px;color:#b45309;margin-top:4px">Approximate zone (privacy protected)</div>' : ''}
        </div>`
      );
      bounds.push([m.lat, m.lng]);
    });

    if (route && route.waypoints && route.waypoints.length >= 2) {
      const latlngs = route.waypoints.map((w) => [w.lat, w.lng] as [number, number]);
      L.polyline(latlngs, {
        color: '#059669',
        weight: 4,
        dashArray: '8, 6',
      }).addTo(map);
      latlngs.forEach((p) => bounds.push(p));
    }

    if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [36, 36] });
    }

    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, [markers, route]);

  return (
    <div className="rounded-2xl border border-slate-200 overflow-hidden bg-white shadow-soft">
      <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-3 text-slate-600">
          <span className="inline-flex items-center gap-1.5 font-medium text-emerald-900">
            <MapPin className="w-3.5 h-3.5 text-emerald-600" />
            {hasGoogleKey ? 'Google Maps Enabled' : 'Interactive Map (OpenStreetMap Fallback)'}
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-sky-600 inline-block" /> Donations
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-700 inline-block" /> Verified NGOs
          </span>
        </div>
        {route && (
          <div className="flex items-center gap-3">
            <span className="font-semibold text-emerald-800">
              {route.distance_text} • {route.duration_text}
            </span>
            {route.google_maps_url && (
              <a
                href={route.google_maps_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-emerald-700 hover:text-emerald-900 font-medium underline"
              >
                <Navigation className="w-3.5 h-3.5" />
                Google Maps Directions
              </a>
            )}
          </div>
        )}
      </div>
      <div ref={containerRef} style={{ height }} className="w-full bg-slate-100" />
    </div>
  );
};
