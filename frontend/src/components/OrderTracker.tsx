import React, { useState } from 'react';
import { CheckCircle2, Package, XCircle } from 'lucide-react';
import { cancelOrder } from '../api';
import type { OrderState } from '../types';

const STEPS = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED'] as const;
const CANCELLABLE = new Set(['PLACED', 'ACCEPTED', 'PREPARING']);

interface Props {
  orders: OrderState[];
  onOrderUpdated: (order: OrderState) => void;
}

export const OrderTracker: React.FC<Props> = ({ orders, onOrderUpdated }) => {
  const [busyId, setBusyId] = useState<string | null>(null);

  if (!orders.length) return null;

  const handleCancel = async (orderId: string) => {
    setBusyId(orderId);
    try {
      const res = await cancelOrder(orderId);
      onOrderUpdated(res.order);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between px-1">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
          Live Orders ({orders.length})
        </span>
        <span className="inline-flex items-center gap-1 text-[10px] text-emerald-600 font-medium">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" /> SSE live
        </span>
      </div>

      {orders.slice(0, 4).map((order) => {
        const isCancelled = order.status === 'CANCELLED';
        const activeIdx = STEPS.indexOf(order.status as (typeof STEPS)[number]);
        return (
          <div key={order.id} className="bg-white rounded-2xl border border-zinc-200 p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-1.5">
                  <Package className="w-3.5 h-3.5 text-brand-500" />
                  <span className="text-xs font-bold text-zinc-900">{order.restaurant_name}</span>
                </div>
                <p className="text-[10px] font-mono text-zinc-400 mt-0.5">
                  {order.id} · ₹{order.total_amount} · ETA {order.eta_minutes}m
                </p>
              </div>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                  isCancelled
                    ? 'bg-red-50 text-red-700'
                    : order.status === 'DELIVERED'
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-orange-50 text-brand-700'
                }`}
              >
                {order.status.replace(/_/g, ' ')}
              </span>
            </div>

            {!isCancelled ? (
              <div className="grid grid-cols-5 gap-1">
                {STEPS.map((step, i) => (
                  <div key={step} className="space-y-1">
                    <div
                      className={`h-1.5 rounded-full transition-all duration-500 ${
                        i <= activeIdx ? 'bg-brand-500' : 'bg-zinc-200'
                      }`}
                    />
                    <div className="text-[8px] text-zinc-500 truncate text-center">
                      {step === 'OUT_FOR_DELIVERY' ? 'OTW' : step.slice(0, 6)}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="flex items-center gap-1.5 text-[11px] text-red-600">
                <XCircle className="w-3.5 h-3.5" /> Order cancelled
              </div>
            )}

            {order.status === 'DELIVERED' && (
              <div className="flex items-center gap-1.5 text-[11px] text-emerald-700 font-medium">
                <CheckCircle2 className="w-3.5 h-3.5" /> Delivered! Enjoy your meal.
              </div>
            )}

            {CANCELLABLE.has(order.status) && (
              <button
                type="button"
                disabled={busyId === order.id}
                onClick={() => handleCancel(order.id)}
                className="w-full py-1.5 rounded-lg border border-zinc-200 hover:bg-red-50 hover:text-red-600 hover:border-red-200 text-[11px] font-medium text-zinc-600 transition"
              >
                {busyId === order.id ? 'Cancelling...' : 'Cancel Order'}
              </button>
            )}
          </div>
        );
      })}
    </div>
  );
};
