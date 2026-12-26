import React, { useCallback, useEffect, useState } from 'react';
import { MapPin, Settings2, UtensilsCrossed } from 'lucide-react';
import {
  clearChatHistory,
  fetchCart,
  fetchChatHistory,
  fetchOrders,
  fetchProfile,
  getStoredToken,
  logout,
  setStoredToken,
  streamChatTurn,
  subscribeLiveOrders,
} from './api';
import { AuthModal } from './components/AuthModal';
import { CartPanel } from './components/CartPanel';
import { ChatPanel } from './components/ChatPanel';
import { OrderTracker } from './components/OrderTracker';
import { ProfileDrawer } from './components/ProfileDrawer';
import type { CartState, ChatMessage, OrderState, UserProfile } from './types';

export default function App() {
  const [token, setToken] = useState<string | null>(getStoredToken());
  const [user, setUser] = useState<UserProfile | null>(null);
  const [booting, setBooting] = useState(Boolean(getStoredToken()));
  const [profileOpen, setProfileOpen] = useState(false);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [cart, setCart] = useState<CartState | null>(null);
  const [orders, setOrders] = useState<OrderState[]>([]);

  const upsertOrder = useCallback((updated: OrderState) => {
    setOrders((prev) => {
      const idx = prev.findIndex((o) => o.id === updated.id);
      if (idx === -1) return [updated, ...prev];
      const next = [...prev];
      next[idx] = updated;
      return next;
    });
  }, []);

  const loadWorkspace = useCallback(async () => {
    const [p, c, o, h] = await Promise.all([fetchProfile(), fetchCart(), fetchOrders(), fetchChatHistory()]);
    setUser(p);
    setCart(c);
    setOrders(o.orders || []);
    setMessages(h.messages || []);
  }, []);

  useEffect(() => {
    if (!token) {
      setBooting(false);
      return;
    }
    loadWorkspace()
      .catch(() => {
        setStoredToken(null);
        setToken(null);
        setUser(null);
      })
      .finally(() => setBooting(false));
  }, [token, loadWorkspace]);

  // G3: Subscribe to real-time SSE order lifecycle transitions
  useEffect(() => {
    if (!user || !token) return;
    return subscribeLiveOrders(
      (snapshot) => setOrders(snapshot),
      (updated) => upsertOrder(updated),
    );
  }, [user, token, upsertOrder]);

  const handleAuthenticated = (nextUser: UserProfile, nextToken: string) => {
    setToken(nextToken);
    setUser(nextUser);
  };

  const handleLogout = async () => {
    await logout();
    setToken(null);
    setUser(null);
    setMessages([]);
    setCart(null);
    setOrders([]);
    setProfileOpen(false);
  };

  const handleSend = async (text: string) => {
    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      content: text,
      tool_trace: [],
      created_at: new Date().toISOString(),
    };
    const botId = `a_${Date.now() + 1}`;
    const botPlaceholder: ChatMessage = {
      id: botId,
      role: 'assistant',
      content: '',
      tool_trace: [],
      created_at: new Date().toISOString(),
      streaming: true,
    };
    setMessages((prev) => [...prev, userMsg, botPlaceholder]);
    setSending(true);

    try {
      await streamChatTurn(text, {
        onTextDelta: (delta) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === botId ? { ...m, content: m.content + delta } : m)),
          );
        },
        onToolStart: (entry) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === botId ? { ...m, tool_trace: [...m.tool_trace, entry] } : m)),
          );
        },
        onToolResult: (entry) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === botId
                ? { ...m, tool_trace: m.tool_trace.map((t) => (t.id === entry.id ? entry : t)) }
                : m,
            ),
          );
        },
        onCartUpdate: (nextCart) => setCart(nextCart),
        onOrderUpdate: (nextOrder) => upsertOrder(nextOrder),
        onDone: (payload) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === botId
                ? { ...m, content: payload.reply || m.content, tool_trace: payload.tool_trace, streaming: false }
                : m,
            ),
          );
        },
        onError: () => {},
      });
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? { ...m, content: err instanceof Error ? err.message : 'Network error', streaming: false }
            : m,
        ),
      );
    } finally {
      setSending(false);
    }
  };

  const handleResetChat = async () => {
    await clearChatHistory();
    setMessages([]);
  };

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-canvas text-zinc-500 text-sm">
        Loading Twiggy Genie...
      </div>
    );
  }

  if (!user || !token) {
    return <AuthModal onAuthenticated={handleAuthenticated} />;
  }

  return (
    <div className="h-screen flex flex-col bg-canvas">
      <header className="h-14 px-5 bg-white border-b border-zinc-200 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-brand-500 flex items-center justify-center">
            <UtensilsCrossed className="w-4 h-4 text-white" />
          </div>
          <span className="font-extrabold text-zinc-900 tracking-tight">Twiggy</span>
          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-orange-50 text-brand-700 border border-orange-200">
            MCP + Genie
          </span>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden sm:flex items-center gap-1.5 text-xs text-zinc-600">
            <MapPin className="w-3.5 h-3.5 text-brand-500" />
            <span>{user.city}</span>
            <span className="text-zinc-300">|</span>
            <span className="capitalize font-medium text-emerald-700">{user.diet}</span>
            {user.allergens.length > 0 && (
              <>
                <span className="text-zinc-300">|</span>
                <span className="text-red-600 font-medium">No {user.allergens.join(', ')}</span>
              </>
            )}
          </div>
          <button
            type="button"
            onClick={() => setProfileOpen(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-zinc-200 hover:bg-zinc-50 text-xs font-semibold text-zinc-700 transition"
          >
            <Settings2 className="w-3.5 h-3.5" /> Profile & MCP
          </button>
        </div>
      </header>

      <main className="flex-1 min-h-0 max-w-7xl w-full mx-auto p-4 grid lg:grid-cols-12 gap-4">
        <section className="lg:col-span-8 min-h-0 h-full">
          <ChatPanel
            user={user}
            messages={messages}
            sending={sending}
            onSend={handleSend}
            onReset={handleResetChat}
          />
        </section>
        <aside className="lg:col-span-4 min-h-0 overflow-y-auto space-y-4 pr-0.5">
          <CartPanel
            cart={cart}
            onCartChange={setCart}
            onOrderPlaced={(order) => {
              upsertOrder(order);
              fetchCart().then(setCart).catch(() => {});
            }}
          />
          <OrderTracker orders={orders} onOrderUpdated={upsertOrder} />
        </aside>
      </main>

      {profileOpen && (
        <ProfileDrawer
          user={user}
          token={token}
          onClose={() => setProfileOpen(false)}
          onSaved={setUser}
          onLogout={handleLogout}
        />
      )}
    </div>
  );
}
