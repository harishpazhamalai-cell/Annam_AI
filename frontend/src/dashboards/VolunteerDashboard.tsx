import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, Navigation, PackageCheck, Truck } from 'lucide-react';
import { InteractiveMap, MapMarker } from '../components/InteractiveMap';
import { StatusBadge } from '../components/StatusBadge';
import { useLanguage } from '../context/LanguageContext';
import { useRealtime } from '../context/RealtimeContext';
import { api } from '../services/api';

const NEXT_STATUS: Record<string, { next: string; label: string } | null> = {
  assigned: { next: 'picked_up', label: 'Confirm Pickup' },
  picked_up: { next: 'delivered', label: 'Confirm Delivery' },
  delivered: { next: 'completed', label: 'Mark Completed' },
  completed: null,
};

export const VolunteerDashboard: React.FC = () => {
  const { t } = useLanguage();
  const { lastEvent } = useRealtime();
  const [data, setData] = useState<any>(null);
  const [selectedTask, setSelectedTask] = useState<any>(null);
  const [tempInput, setTempInput] = useState<string>('');
  const [servedInput, setServedInput] = useState<string>('');
  const [banner, setBanner] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setErrorMsg('');
    try {
      const res = await api.get('/volunteers/dashboard');
      setData(res.data);
      const active = (res.data.my_tasks || []).find((x: any) => x.status !== 'completed') || res.data.my_tasks?.[0];
      setSelectedTask((prev: any) => {
        if (!prev) return active || null;
        return (res.data.my_tasks || []).find((x: any) => x.id === prev.id) || active || null;
      });
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load volunteer tasks.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (lastEvent && ['task_updated', 'donation_updated', 'account_updated'].includes(lastEvent.type)) {
      loadData();
    }
  }, [lastEvent?.seq, loadData]);

  const claimTask = async (taskId: string) => {
    setBanner('');
    try {
      await api.post(`/volunteers/tasks/${taskId}/claim`);
      setBanner('Pickup task claimed! Exact addresses and route are now unlocked.');
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Could not claim task.');
    }
  };

  const advanceStatus = async (task: any, nextStatus: string) => {
    setBanner('');
    try {
      await api.patch(`/volunteers/tasks/${task.id}/status`, {
        status: nextStatus,
        temperature_at_pickup_c: tempInput ? Number(tempInput) : undefined,
        beneficiaries_served: servedInput ? Number(servedInput) : undefined,
      });
      setBanner(`Task updated to ${nextStatus.replace('_', ' ')}.`);
      setTempInput('');
      setServedInput('');
      loadData();
    } catch (err: any) {
      setBanner(err.response?.data?.detail || 'Status update failed.');
    }
  };

  const profile = data?.profile;
  const availableTasks = data?.available_tasks || [];
  const myTasks = data?.my_tasks || [];

  const routeMarkers: MapMarker[] = selectedTask
    ? [
        {
          id: 'pickup',
          lat: selectedTask.pickup_lat,
          lng: selectedTask.pickup_lon,
          title: `Pickup: ${selectedTask.donor_name}`,
          subtitle: selectedTask.pickup_address,
          kind: 'pickup',
        },
        {
          id: 'dest',
          lat: selectedTask.dest_lat,
          lng: selectedTask.dest_lon,
          title: `Dropoff: ${selectedTask.ngo_name}`,
          subtitle: selectedTask.destination_address,
          kind: 'destination',
        },
      ]
    : [];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-950">{t('volunteerDashboard')}</h1>
          <p className="text-sm text-slate-500">
            Vehicle: {profile?.vehicle_type?.replace('_', ' ') || 'Volunteer'} • Completed Deliveries:{' '}
            {profile?.completed_deliveries || 0}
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

      {banner && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-900 text-sm font-medium">
          {banner}
        </div>
      )}

      {loading ? (
        <div className="h-64 rounded-3xl bg-slate-100 animate-pulse" />
      ) : (
        <>
          {selectedTask && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-bold text-lg text-slate-950 flex items-center gap-2">
                  <Navigation className="w-5 h-5 text-emerald-700" />
                  Active Delivery Route: {selectedTask.food_name}
                </h2>
                <StatusBadge status={selectedTask.status} />
              </div>
              <InteractiveMap markers={routeMarkers} route={selectedTask.route} height="340px" />
            </div>
          )}

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-4">
              <h2 className="font-bold text-lg text-slate-950 flex items-center gap-2">
                <Truck className="w-5 h-5 text-emerald-700" />
                Available Pickup Tasks
              </h2>
              {availableTasks.length === 0 ? (
                <p className="text-sm text-slate-500">All confirmed pickups are currently assigned.</p>
              ) : (
                <div className="space-y-3">
                  {availableTasks.map((task: any) => (
                    <div key={task.id} className="p-4 rounded-2xl border border-slate-200 space-y-2">
                      <div className="flex items-center justify-between">
                        <p className="font-bold text-sm text-slate-900">{task.food_name}</p>
                        <StatusBadge status={task.status} />
                      </div>
                      <p className="text-xs text-slate-600">
                        {task.quantity} {task.quantity_unit} • From {task.donor_name} &rarr; {task.ngo_name}
                      </p>
                      <p className="text-xs text-slate-500">{task.pickup_address}</p>
                      <button
                        type="button"
                        onClick={() => claimTask(task.id)}
                        className="px-4 py-1.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold"
                      >
                        {t('claimTask')}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="bg-white rounded-3xl border border-slate-200 p-6 shadow-soft space-y-4">
              <h2 className="font-bold text-lg text-slate-950 flex items-center gap-2">
                <PackageCheck className="w-5 h-5 text-emerald-700" />
                Assigned Deliveries &amp; Task History
              </h2>
              {myTasks.length === 0 ? (
                <p className="text-sm text-slate-500">No tasks assigned to you yet.</p>
              ) : (
                <div className="space-y-4">
                  {myTasks.map((task: any) => {
                    const action = NEXT_STATUS[task.status];
                    return (
                      <div
                        key={task.id}
                        onClick={() => setSelectedTask(task)}
                        className={`p-4 rounded-2xl border cursor-pointer transition-all space-y-2.5 ${
                          selectedTask?.id === task.id
                            ? 'border-emerald-600 bg-emerald-50/40'
                            : 'border-slate-200 hover:border-slate-300'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="font-bold text-sm text-slate-950">{task.food_name}</p>
                          <StatusBadge status={task.status} />
                        </div>
                        <p className="text-xs text-slate-700">
                          <strong>Pickup:</strong> {task.pickup_address}
                        </p>
                        <p className="text-xs text-slate-700">
                          <strong>Destination:</strong> {task.ngo_name} — {task.destination_address}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          Route: {task.route?.distance_text} ({task.route?.duration_text}) • Flow: Pending &rarr; Assigned &rarr; Picked Up &rarr; Delivered &rarr; Completed
                        </p>

                        {action && (
                          <div className="pt-2 border-t border-slate-200/70 flex flex-wrap items-center gap-2">
                            {task.status === 'assigned' && (
                              <input
                                type="number"
                                step="0.5"
                                placeholder="Pickup temp °C"
                                value={tempInput}
                                onClick={(e) => e.stopPropagation()}
                                onChange={(e) => setTempInput(e.target.value)}
                                className="w-32 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
                              />
                            )}
                            {task.status === 'picked_up' && (
                              <input
                                type="number"
                                placeholder="Beneficiaries served"
                                value={servedInput}
                                onClick={(e) => e.stopPropagation()}
                                onChange={(e) => setServedInput(e.target.value)}
                                className="w-36 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
                              />
                            )}
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                advanceStatus(task, action.next);
                              }}
                              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold"
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              {action.label}
                            </button>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
