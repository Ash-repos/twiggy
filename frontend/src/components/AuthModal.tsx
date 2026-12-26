import React, { useState } from 'react';
import { ShieldCheck, Sparkles, UtensilsCrossed } from 'lucide-react';
import { login, signup } from '../api';
import { CITIES, DIET_OPTIONS, type DietType, type UserProfile } from '../types';
import { AllergenInput } from './AllergenInput';

interface Props {
  onAuthenticated: (user: UserProfile, token: string) => void;
}

export const AuthModal: React.FC<Props> = ({ onAuthenticated }) => {
  const [mode, setMode] = useState<'login' | 'signup'>('signup');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [city, setCity] = useState('Bengaluru');
  const [address, setAddress] = useState('');
  const [diet, setDiet] = useState<DietType>('veg');
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState(500);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res =
        mode === 'login'
          ? await login(email, password)
          : await signup({ email, password, name, address, city, diet, allergens, default_budget: budget });
      onAuthenticated(res.user, res.token);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-orange-50 via-canvas to-amber-50 flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid md:grid-cols-5 bg-white rounded-3xl shadow-xl border border-orange-100 overflow-hidden">
        <div className="md:col-span-2 bg-zinc-900 text-white p-8 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-500/20 text-brand-500 text-xs font-semibold mb-6">
              <Sparkles className="w-3.5 h-3.5" /> MCP-Native Food Ordering
            </div>
            <div className="flex items-center gap-2.5 mb-4">
              <div className="w-10 h-10 rounded-xl bg-brand-500 flex items-center justify-center">
                <UtensilsCrossed className="w-5 h-5 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-extrabold tracking-tight">Twiggy</h1>
                <p className="text-xs text-zinc-400">Powered by Genie + /mcp</p>
              </div>
            </div>
            <p className="text-zinc-300 text-sm leading-relaxed mt-4">
              Order naturally in English or Hinglish across 120 restaurants and 3,000 dishes in 6 Indian cities — backed
              by code-level safety guardrails.
            </p>
          </div>
          <div className="space-y-3 mt-8 text-xs text-zinc-300">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
              Hard-enforced allergen & diet blocks
            </div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
              Single-use confirmation ID & ₹2,000 gate
            </div>
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
              Live SSE tracking + remote Streamable HTTP MCP
            </div>
          </div>
        </div>

        <div className="md:col-span-3 p-8">
          <div className="flex items-center gap-2 bg-zinc-100 p-1 rounded-xl w-fit mb-6">
            <button
              type="button"
              onClick={() => setMode('signup')}
              className={`px-4 py-1.5 rounded-lg text-sm font-medium transition ${
                mode === 'signup' ? 'bg-white shadow text-zinc-900' : 'text-zinc-500'
              }`}
            >
              Sign up
            </button>
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`px-4 py-1.5 rounded-lg text-sm font-medium transition ${
                mode === 'login' ? 'bg-white shadow text-zinc-900' : 'text-zinc-500'
              }`}
            >
              Log in
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'signup' && (
              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium text-zinc-600">Name</label>
                  <input
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Aarav Sharma"
                    className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/30"
                  />
                </div>
                <div>
                  <label className="text-xs font-medium text-zinc-600">City</label>
                  <select
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/30"
                  >
                    {CITIES.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            <div className="grid sm:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium text-zinc-600">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/30"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-zinc-600">Password</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••"
                  className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/30"
                />
              </div>
            </div>

            {mode === 'signup' && (
              <>
                <div className="grid sm:grid-cols-3 gap-3">
                  <div className="sm:col-span-2">
                    <label className="text-xs font-medium text-zinc-600">Delivery Address</label>
                    <input
                      required
                      minLength={3}
                      value={address}
                      onChange={(e) => setAddress(e.target.value)}
                      placeholder="12th Main, Indiranagar"
                      className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/30"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-medium text-zinc-600">Budget (₹)</label>
                    <input
                      type="number"
                      min={50}
                      value={budget}
                      onChange={(e) => setBudget(Number(e.target.value))}
                      className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/30"
                    />
                  </div>
                </div>

                <div>
                  <label className="text-xs font-medium text-zinc-600">Diet</label>
                  <div className="grid grid-cols-4 gap-2 mt-1">
                    {DIET_OPTIONS.map((d) => (
                      <button
                        type="button"
                        key={d.value}
                        onClick={() => setDiet(d.value)}
                        className={`py-1.5 rounded-xl text-xs font-semibold border transition ${
                          diet === d.value
                            ? 'bg-brand-500 text-white border-brand-500'
                            : 'bg-zinc-50 text-zinc-600 border-zinc-200 hover:border-brand-500/40'
                        }`}
                      >
                        {d.label}
                      </button>
                    ))}
                  </div>
                </div>

                <AllergenInput value={allergens} onChange={setAllergens} />
              </>
            )}

            {error && <div className="rounded-xl bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">{error}</div>}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-semibold transition disabled:opacity-60"
            >
              {loading ? 'Please wait...' : mode === 'signup' ? 'Create Twiggy Account' : 'Sign In'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
