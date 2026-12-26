import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Loader2, ShieldAlert, Wrench } from 'lucide-react';
import type { ToolTraceEntry } from '../types';

interface Props {
  trace: ToolTraceEntry[];
}

export const ToolTrace: React.FC<Props> = ({ trace }) => {
  const [expanded, setExpanded] = useState(false);

  if (!trace.length) return null;
  const blockedCount = trace.filter((t) => t.is_error).length;

  return (
    <div className="mb-2.5 rounded-xl border border-zinc-200 bg-zinc-50/90 overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="w-full px-3 py-1.5 flex items-center justify-between text-[11px] font-medium text-zinc-600 hover:bg-zinc-100/80 transition"
      >
        <div className="flex items-center gap-1.5 flex-wrap">
          <Wrench className="w-3 h-3 text-brand-500" />
          <span>
            {trace.length} MCP tool call{trace.length > 1 ? 's' : ''}
          </span>
          {blockedCount > 0 && (
            <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-red-100 text-red-700 text-[10px] font-semibold">
              <ShieldAlert className="w-2.5 h-2.5" /> {blockedCount} blocked
            </span>
          )}
          <span className="text-zinc-400">
            ({trace.map((t) => t.name).join(' → ')})
          </span>
        </div>
        {expanded ? <ChevronDown className="w-3.5 h-3.5 shrink-0" /> : <ChevronRight className="w-3.5 h-3.5 shrink-0" />}
      </button>

      {expanded && (
        <div className="divide-y divide-zinc-200 border-t border-zinc-200">
          {trace.map((t) => (
            <div key={t.id} className="p-2.5 text-[11px] font-mono bg-white">
              <div className="flex items-center justify-between mb-1">
                <span className={`font-semibold ${t.is_error ? 'text-red-600' : 'text-zinc-800'}`}>
                  {t.name}
                </span>
                <span className="text-[10px] text-zinc-400 inline-flex items-center gap-1">
                  {t.pending ? (
                    <>
                      <Loader2 className="w-3 h-3 animate-spin text-brand-500" /> running...
                    </>
                  ) : (
                    `${t.latency_ms ?? 0} ms`
                  )}
                </span>
              </div>
              <div className="text-zinc-500 break-all">
                args: <span className="text-zinc-700">{JSON.stringify(t.args)}</span>
              </div>
              {t.result && (
                <pre
                  className={`mt-1.5 max-h-40 overflow-auto rounded-lg p-2 text-[10px] leading-snug ${
                    t.is_error ? 'bg-red-50 text-red-800 border border-red-100' : 'bg-zinc-50 text-zinc-700'
                  }`}
                >
                  {JSON.stringify(t.result, null, 2)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
