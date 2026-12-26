import React, { useEffect, useState } from 'react';
import { Check, Copy, LogOut, X } from 'lucide-react';
import { API_BASE, fetchHealth, updateProfile } from '../api';
import { CITIES, DIET_OPTIONS, type DietType, type UserProfile } from '../types';
import { AllergenInput } from './AllergenInput';

interface Props {
  user: UserProfile;
  token: string;
  onClose: () => void;
  onSaved: (user: UserProfile) => void;
  onLogout: () => void;
}

export const ProfileDrawer: React.FC<Props> = ({ user, token, onClose, onSaved, onLogout }) => {
  const [name, setName] = useState(user.name);
  const [city, setCity] = useState(user.city);
  const [address, setAddress] = useState(user.address);
  const [diet, setDiet] = useState<DietType>(user.diet);
  const [allergens, setAllergens] = useState<string[]>(user.allergens);
  const [budget, setBudget] = useState(user.default_budget);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [mcpEndpoint, setMcpEndpoint] = useState(
    API_BASE ? `${API_BASE}/mcp` : `${window.location.origin}/mcp`,
  );

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        if (h.mcp_url && h.mcp_url.startsWith('http')) setMcpEndpoint(h.mcp_url);
      })
      .catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await updateProfile({ name, city, address, diet, allergens, default_budget: budget });
      onSaved(updated);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  const copyToken = async () => {
    await navigator.clipboard.writeText(token);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex justify-end">
      <div className="w-full max-w-md bg-white h-full shadow-2xl flex flex-col">
        <div className="px-6 py-4 border-b border-zinc-200 flex items-center justify-between">
          <div>
            <h2 className="font-bold text-zinc-900">Profile & MCP Access</h2>
            <p className="text-xs text-zinc-500">{user.email}</p>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-zinc-100">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="flex-1 overflow-y-auto p-6 space-y-5">
          <div>
            <label className="text-xs font-medium text-zinc-600">Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-medium text-zinc-600">City</label>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm bg-white"
              >
                {CITIES.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-zinc-600">Default Budget (₹)</label>
              <input
                type="number"
                min={50}
                value={budget}
                onChange={(e) => setBudget(Number(e.target.value))}
                className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label className="text-xs font-medium text-zinc-600">Delivery Address</label>
            <input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-200 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="text-xs font-medium text-zinc-600">Diet (enforced in code)</label>
            <div className="grid grid-cols-2 gap-2 mt-1.5">
              {DIET_OPTIONS.map((d) => (
                <button
                  type="button"
                  key={d.value}
                  onClick={() => setDiet(d.value)}
                  className={`py-2 rounded-xl text-xs font-semibold border transition ${
                    diet === d.value
                      ? 'bg-brand-500 text-white border-brand-500'
                      : 'bg-zinc-50 text-zinc-600 border-zinc-200'
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          <AllergenInput value={allergens} onChange={setAllergens} label="Restricted Allergens" />

          <div className="rounded-2xl bg-zinc-900 text-zinc-100 p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-orange-400">Connect External MCP Client</span>
              <button
                type="button"
                onClick={copyToken}
                className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-md bg-zinc-800 hover:bg-zinc-700"
              >
                {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                {copied ? 'Copied' : 'Copy token'}
              </button>
            </div>
            <p className="text-[11px] text-zinc-400 break-all">Endpoint: {mcpEndpoint}</p>
            <pre className="text-[10px] bg-zinc-950 rounded-lg p-2.5 overflow-x-auto text-zinc-300">{`{
  "mcpServers": {
    "twiggy": {
      "url": "${mcpEndpoint}",
      "headers": {
        "Authorization": "Bearer ${token.slice(0, 14)}..."
      }
    }
  }
}`}</pre>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="w-full py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-semibold transition"
          >
            {saving ? 'Saving...' : 'Save Preferences'}
          </button>
        </form>

        <div className="p-4 border-t border-zinc-200">
          <button
            type="button"
            onClick={onLogout}
            className="w-full py-2 rounded-xl border border-zinc-200 hover:bg-red-50 hover:text-red-600 text-zinc-600 text-xs font-semibold inline-flex items-center justify-center gap-2 transition"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </div>
    </div>
  );
};
