import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useSearchParams } from 'react-router-dom';
import { UserPlus } from 'lucide-react';
import { LocationSelector } from '../components/LocationSelector';
import { useAuth } from '../context/AuthContext';

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const initialRole = (params.get('role') as 'donor' | 'ngo' | 'volunteer') || 'donor';

  const [role, setRole] = useState<'donor' | 'ngo' | 'volunteer'>(initialRole);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [phone, setPhone] = useState('');
  const [organizationName, setOrganizationName] = useState('');
  const [donorType, setDonorType] = useState('restaurant');
  const [regNumber, setRegNumber] = useState('');
  const [beneficiaryCount, setBeneficiaryCount] = useState(80);
  const [vehicleType, setVehicleType] = useState('two_wheeler');
  const [city, setCity] = useState('Chennai');
  const [address, setAddress] = useState('');
  const [latitude, setLatitude] = useState(13.0827);
  const [longitude, setLongitude] = useState(80.2707);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await register({
        full_name: fullName,
        email,
        password,
        phone,
        role,
        organization_name: organizationName || fullName,
        donor_type: donorType,
        registration_number: regNumber,
        beneficiary_count: Number(beneficiaryCount),
        vehicle_type: vehicleType,
        city,
        address,
        latitude: Number(latitude),
        longitude: Number(longitude),
      });
      navigate(`/dashboard/${user.role}`);
    } catch (err: any) {
      if (!err.response) {
        setError('Cannot reach the backend server (port 8000). Please start the FastAPI server and try again.');
      } else {
        setError(err.response?.data?.detail || 'Registration failed.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center px-4 py-10 bg-slate-50">
      <div className="w-full max-w-2xl bg-white rounded-3xl border border-slate-200 p-7 shadow-soft space-y-6">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-950">Join Annam AI</h1>
          <p className="text-xs text-slate-500 mt-1">
            Register as a Food Donor, Verified NGO Receiver, or Collection Volunteer.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-2.5">
          {(
            [
              { id: 'donor', label: 'Food Donor', sub: 'Hotel / Restaurant / Bakery' },
              { id: 'ngo', label: 'NGO / Shelter', sub: 'Requires Admin Approval' },
              { id: 'volunteer', label: 'Volunteer', sub: 'Pickup & Delivery' },
            ] as const
          ).map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => setRole(r.id)}
              className={`p-3 rounded-2xl border text-left transition-all ${
                role === r.id
                  ? 'border-emerald-700 bg-emerald-50 ring-1 ring-emerald-700'
                  : 'border-slate-200 hover:border-slate-300'
              }`}
            >
              <p className="font-bold text-xs sm:text-sm text-slate-900">{r.label}</p>
              <p className="text-[11px] text-slate-500 mt-0.5">{r.sub}</p>
            </button>
          ))}
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs font-medium">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
            <input
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
            <input
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+91 98400 00000"
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
            />
          </div>

          {role === 'donor' && (
            <>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Business / Organization Name</label>
                <input
                  value={organizationName}
                  onChange={(e) => setOrganizationName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Donor Category</label>
                <select
                  value={donorType}
                  onChange={(e) => setDonorType(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
                >
                  <option value="restaurant">Restaurant</option>
                  <option value="hotel">Hotel</option>
                  <option value="bakery">Bakery</option>
                  <option value="event_organizer">Event Organizer</option>
                  <option value="individual">Individual Donor</option>
                </select>
              </div>
            </>
          )}

          {role === 'ngo' && (
            <>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">NGO / Shelter Name</label>
                <input
                  required
                  value={organizationName}
                  onChange={(e) => setOrganizationName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Registration Number &amp; Beneficiaries</label>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    value={regNumber}
                    onChange={(e) => setRegNumber(e.target.value)}
                    placeholder="TN/NGO/..."
                    className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm"
                  />
                  <input
                    type="number"
                    min={1}
                    value={beneficiaryCount}
                    onChange={(e) => setBeneficiaryCount(Number(e.target.value))}
                    className="w-full px-3 py-2.5 rounded-xl border border-slate-300 text-sm"
                  />
                </div>
              </div>
            </>
          )}

          {role === 'volunteer' && (
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Vehicle Type</label>
              <select
                value={vehicleType}
                onChange={(e) => setVehicleType(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm bg-white"
              >
                <option value="two_wheeler">Two-Wheeler (Insulated Bag)</option>
                <option value="hatchback">Car / Hatchback</option>
                <option value="refrigerated_van">Refrigerated Van</option>
                <option value="mini_truck">Utility Mini-Truck</option>
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">City</label>
            <input
              required
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Operating / Pickup Address</label>
            <input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 text-sm"
            />
          </div>

          <div className="sm:col-span-2">
            <LocationSelector
              latitude={latitude}
              longitude={longitude}
              onChange={({ latitude: lat, longitude: lon, city: c }) => {
                setLatitude(lat);
                setLongitude(lon);
                if (c) setCity(c);
              }}
            />
          </div>

          <div className="sm:col-span-2 pt-2">
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white font-semibold text-sm flex items-center justify-center gap-2 transition-colors disabled:opacity-60"
            >
              <UserPlus className="w-4 h-4" />
              {submitting ? 'Creating Account...' : 'Create Account'}
            </button>
          </div>
        </form>

        <p className="text-center text-xs text-slate-500">
          Already registered?{' '}
          <Link to="/login" className="text-emerald-700 font-semibold hover:underline">
            Sign in here
          </Link>
        </p>
      </div>
    </div>
  );
};
