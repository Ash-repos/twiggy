import type { CartState, ChatMessage, DietType, OrderPreview, OrderState, ToolTraceEntry, UserProfile } from './types';

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

const TOKEN_KEY = 'twiggy_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string>) || {}),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 15000);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      signal: init.signal ?? controller.signal,
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(body.message || body.detail || `Request failed (${res.status})`);
    }
    return body as T;
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new Error('Request timed out. Make sure the FastAPI backend is running and reachable.');
    }
    throw err;
  } finally {
    window.clearTimeout(timeoutId);
  }
}

export async function signup(payload: {
  email: string;
  password: string;
  name: string;
  address: string;
  city: string;
  diet: DietType;
  allergens: string[];
  default_budget: number;
}): Promise<{ token: string; user: UserProfile }> {
  const data = await apiFetch<{ token: string; user: UserProfile }>('/api/auth/signup', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  setStoredToken(data.token);
  return data;
}

export async function login(email: string, password: string): Promise<{ token: string; user: UserProfile }> {
  const data = await apiFetch<{ token: string; user: UserProfile }>('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
  setStoredToken(data.token);
  return data;
}

export async function logout(): Promise<void> {
  try {
    await apiFetch<{ ok: boolean }>('/api/auth/logout', { method: 'POST' });
  } catch {
    // Clear local session even if token already expired
  } finally {
    setStoredToken(null);
  }
}

export function fetchHealth(): Promise<{
  status: string;
  environment: string;
  database_backend: string;
  restaurants: number;
  gemini_configured: boolean;
  mcp_endpoint: string;
  mcp_url: string;
}> {
  return apiFetch('/health');
}

export function fetchProfile(): Promise<UserProfile> {
  return apiFetch<UserProfile>('/api/profile');
}

export function updateProfile(payload: Partial<UserProfile>): Promise<UserProfile> {
  return apiFetch<UserProfile>('/api/profile', {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function fetchCart(): Promise<CartState> {
  return apiFetch<CartState>('/api/cart');
}

export function updateCartItem(dish_id: string, quantity: number, mode: 'add' | 'set' = 'set'): Promise<{ cart: CartState; message: string }> {
  return apiFetch('/api/cart/items', {
    method: 'POST',
    body: JSON.stringify({ dish_id, quantity, mode }),
  });
}

export function clearCart(): Promise<CartState> {
  return apiFetch<CartState>('/api/cart', { method: 'DELETE' });
}

export function previewOrder(): Promise<OrderPreview> {
  return apiFetch<OrderPreview>('/api/orders/preview', { method: 'POST' });
}

export function placeOrder(confirmation_id: string, confirm_high_value = false): Promise<{ order: OrderState; message: string }> {
  return apiFetch('/api/orders', {
    method: 'POST',
    body: JSON.stringify({ confirmation_id, confirm_high_value }),
  });
}

export function fetchOrders(): Promise<{ orders: OrderState[] }> {
  return apiFetch('/api/orders');
}

export function cancelOrder(orderId: string): Promise<{ order: OrderState; message: string }> {
  return apiFetch(`/api/orders/${orderId}/cancel`, { method: 'POST' });
}

export function fetchChatHistory(): Promise<{ messages: ChatMessage[] }> {
  return apiFetch('/api/chat/history');
}

export function clearChatHistory(): Promise<{ ok: boolean }> {
  return apiFetch('/api/chat/history', { method: 'DELETE' });
}

export function subscribeLiveOrders(
  onSnapshot: (orders: OrderState[]) => void,
  onOrderUpdate: (order: OrderState) => void,
): () => void {
  const token = getStoredToken();
  if (!token) return () => {};

  const controller = new AbortController();
  let stopped = false;
  let retryDelayMs = 1000;
  let retryTimer: number | undefined;

  const connect = async () => {
    if (stopped) return;
    try {
      const res = await fetch(`${API_BASE}/api/orders/stream/live`, {
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: 'text/event-stream',
        },
        signal: controller.signal,
      });
      if (res.status === 401 || res.status === 403) {
        return; // Auth revoked/expired; stop reconnecting
      }
      if (!res.ok || !res.body) {
        throw new Error(`Order stream failed (${res.status})`);
      }

      retryDelayMs = 1000;
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let currentEvent = 'message';

      while (!stopped) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() ?? '';

        for (const line of lines) {
          if (line.startsWith('event:')) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            const raw = line.slice(5).trim();
            if (!raw) continue;
            try {
              const data = JSON.parse(raw);
              if (currentEvent === 'orders_snapshot') onSnapshot(data.orders || []);
              else if (currentEvent === 'order_status' && data.order) onOrderUpdate(data.order);
            } catch {
              // ignore malformed event
            }
          }
        }
      }
    } catch {
      if (stopped) return;
    }

    if (!stopped) {
      retryTimer = window.setTimeout(connect, retryDelayMs);
      retryDelayMs = Math.min(retryDelayMs * 2, 15000);
    }
  };

  void connect();

  return () => {
    stopped = true;
    if (retryTimer !== undefined) window.clearTimeout(retryTimer);
    controller.abort();
  };
}

export interface ChatStreamHandlers {
  onTextDelta: (delta: string) => void;
  onToolStart: (entry: ToolTraceEntry) => void;
  onToolResult: (entry: ToolTraceEntry) => void;
  onCartUpdate: (cart: CartState) => void;
  onOrderUpdate: (order: OrderState) => void;
  onDone: (payload: { reply: string; tool_trace: ToolTraceEntry[] }) => void;
  onError: (msg: string) => void;
}

export async function streamChatTurn(message: string, handlers: ChatStreamHandlers): Promise<void> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE}/api/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: token ? `Bearer ${token}` : '',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify({ message, session_id: 'default' }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Chat stream failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let currentEvent = 'message';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? '';

    for (const line of lines) {
      if (line.startsWith('event:')) {
        currentEvent = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        const raw = line.slice(5).trim();
        if (!raw) continue;
        try {
          const data = JSON.parse(raw);
          if (currentEvent === 'text_delta') handlers.onTextDelta(data.delta || '');
          else if (currentEvent === 'tool_start') handlers.onToolStart({ ...data, pending: true });
          else if (currentEvent === 'tool_result') handlers.onToolResult(data);
          else if (currentEvent === 'cart_update') handlers.onCartUpdate(data);
          else if (currentEvent === 'order_update') handlers.onOrderUpdate(data);
          else if (currentEvent === 'done') handlers.onDone(data);
          else if (currentEvent === 'error') handlers.onError(data.message || 'Unknown stream error');
        } catch {
          // ignore partial JSON
        }
      }
    }
  }
}
