import React, { useEffect, useRef, useState } from 'react';
import { Bot, Loader2, RotateCcw, Send, Sparkles, User } from 'lucide-react';
import type { ChatMessage, UserProfile } from '../types';
import { ToolTrace } from './ToolTrace';

interface Props {
  user: UserProfile;
  messages: ChatMessage[];
  sending: boolean;
  onSend: (text: string) => void;
  onReset: () => void;
}

const STARTER_PROMPTS = [
  'Order something spicy under ₹300 in 30 mins',
  'Kuch light aur healthy dinner suggest karo',
  'Show top-rated restaurants near me',
  'Order 10 paneer biryanis for the office',
];

export const ChatPanel: React.FC<Props> = ({ user, messages, sending, onSend, onReset }) => {
  const [input, setInput] = useState('');
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    setInput('');
    onSend(text);
  };

  return (
    <div className="flex flex-col h-full bg-white rounded-2xl border border-zinc-200 overflow-hidden shadow-xs">
      <div className="px-5 py-3.5 border-b border-zinc-100 flex items-center justify-between bg-gradient-to-r from-orange-50/70 to-white">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-brand-500 text-white flex items-center justify-center">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-zinc-900">Genie</h2>
            <p className="text-[11px] text-zinc-500">
              MCP-powered assistant · {user.diet} ·{' '}
              {user.allergens.length ? `no ${user.allergens.join(', ')}` : 'no allergen blocks'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onReset}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-medium text-zinc-500 hover:bg-zinc-100 transition"
          title="New conversation"
        >
          <RotateCcw className="w-3 h-3" /> Reset
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        {messages.length === 0 && (
          <div className="max-w-lg mx-auto text-center py-8 space-y-4">
            <div className="w-14 h-14 rounded-2xl bg-brand-50 text-brand-500 flex items-center justify-center mx-auto">
              <Bot className="w-7 h-7" />
            </div>
            <div>
              <h3 className="text-base font-bold text-zinc-900">Hey {user.name.split(' ')[0]}, what are you craving?</h3>
              <p className="text-xs text-zinc-500 mt-1">
                Every dish goes through code-level diet, allergen, budget & confirmation guardrails over{' '}
                <code className="px-1 py-0.5 rounded bg-zinc-100 text-zinc-700">/mcp</code>.
              </p>
            </div>
            <div className="grid sm:grid-cols-2 gap-2 pt-2">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onSend(prompt)}
                  className="text-left px-3.5 py-2.5 rounded-xl border border-zinc-200 hover:border-brand-500/50 hover:bg-orange-50/40 text-xs text-zinc-700 font-medium transition"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => {
          const isUser = msg.role === 'user';
          return (
            <div key={msg.id} className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}>
              {!isUser && (
                <div className="w-7 h-7 rounded-lg bg-brand-500 text-white flex items-center justify-center shrink-0 mt-0.5">
                  <Sparkles className="w-3.5 h-3.5" />
                </div>
              )}
              <div className={`max-w-[82%] ${isUser ? 'order-first' : ''}`}>
                {!isUser && <ToolTrace trace={msg.tool_trace} />}
                <div
                  className={`rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
                    isUser
                      ? 'bg-zinc-900 text-white rounded-tr-sm'
                      : 'bg-zinc-50 border border-zinc-200 text-zinc-800 rounded-tl-sm'
                  }`}
                >
                  {msg.content || (msg.streaming ? 'Thinking...' : '')}
                  {msg.streaming && <span className="inline-block w-1.5 h-4 ml-1 bg-brand-500 animate-pulse align-middle" />}
                </div>
              </div>
              {isUser && (
                <div className="w-7 h-7 rounded-lg bg-zinc-200 text-zinc-600 flex items-center justify-center shrink-0 mt-0.5">
                  <User className="w-3.5 h-3.5" />
                </div>
              )}
            </div>
          );
        })}
        <div ref={endRef} />
      </div>

      <form onSubmit={submit} className="p-3.5 border-t border-zinc-100 bg-white flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
          placeholder='Try: "make it two", "swap for less spicy", or "yes, confirm order"...'
          className="flex-1 rounded-xl border border-zinc-200 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/30 disabled:bg-zinc-50"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="px-4 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-semibold inline-flex items-center gap-1.5 transition disabled:opacity-50"
        >
          {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
          <span className="hidden sm:inline">Send</span>
        </button>
      </form>
    </div>
  );
};
