import React, { useState } from 'react';
import { Plus, X } from 'lucide-react';
import { ALLERGEN_OPTIONS } from '../types';

interface Props {
  value: string[];
  onChange: (allergens: string[]) => void;
  label?: string;
}

export const AllergenInput: React.FC<Props> = ({
  value,
  onChange,
  label = 'Restricted Allergens (hard-blocked in code)',
}) => {
  const [draft, setDraft] = useState('');

  const addEntries = (raw: string) => {
    const parts = raw
      .split(',')
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    if (!parts.length) return;
    const next = [...value];
    for (const p of parts) {
      if (!next.includes(p)) next.push(p);
    }
    onChange(next);
    setDraft('');
  };

  const remove = (item: string) => {
    onChange(value.filter((x) => x !== item));
  };

  const togglePreset = (item: string) => {
    if (value.includes(item)) remove(item);
    else onChange([...value, item]);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      addEntries(draft);
    } else if (e.key === 'Backspace' && !draft && value.length > 0) {
      remove(value[value.length - 1]);
    }
  };

  return (
    <div className="space-y-2">
      <label className="text-xs font-medium text-zinc-600">{label}</label>

      <div className="flex gap-2">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Type an allergy (e.g. peanuts, cashew, milk) and press Enter"
          className="flex-1 rounded-xl border border-zinc-200 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500/30"
        />
        <button
          type="button"
          onClick={() => addEntries(draft)}
          disabled={!draft.trim()}
          className="px-3 py-2 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-white text-xs font-semibold inline-flex items-center gap-1 transition disabled:opacity-40"
        >
          <Plus className="w-3.5 h-3.5" /> Add
        </button>
      </div>

      {value.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {value.map((a) => (
            <span
              key={a}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-red-50 text-red-700 border border-red-200"
            >
              {a.replace(/_/g, ' ')}
              <button
                type="button"
                onClick={() => remove(a)}
                className="hover:text-red-900"
                aria-label={`Remove ${a}`}
              >
                <X className="w-3 h-3" />
              </button>
            </span>
          ))}
        </div>
      ) : (
        <p className="text-[11px] text-zinc-400">No allergies added yet.</p>
      )}

      <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
        <span className="text-[10px] text-zinc-400 mr-0.5">Quick add:</span>
        {ALLERGEN_OPTIONS.filter((a) => !value.includes(a)).map((a) => (
          <button
            type="button"
            key={a}
            onClick={() => togglePreset(a)}
            className="px-2 py-0.5 rounded-full text-[11px] font-medium border border-zinc-200 bg-zinc-50 text-zinc-600 hover:border-brand-500/50 hover:text-brand-700 transition"
          >
            + {a.replace(/_/g, ' ')}
          </button>
        ))}
      </div>
    </div>
  );
};
