import React, { useState } from 'react';
import { AlertTriangle, Clock, MapPin, Minus, Plus, ShieldCheck, ShoppingBag, Trash2 } from 'lucide-react';
import { clearCart, placeOrder, previewOrder, updateCartItem } from '../api';
import type { CartState, OrderPreview, OrderState } from '../types';

interface Props {
  cart: CartState | null;
  onCartChange: (cart: CartState) => void;
  onOrderPlaced: (order: OrderState) => void;
}

const VegDot: React.FC<{ vegType: string }> = ({ vegType }) => {
  const color =
    vegType === 'veg'
      ? 'border-emerald-600 bg-emerald-600'
      : vegType === 'egg'
      ? 'border-amber-500 bg-amber-500'
      : 'border-red-600 bg-red-600';
  return (
    <span className={`inline-flex items-center justify-center w-3.5 h-3.5 rounded-sm border shrink-0 ${color.split(' ')[0]}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${color.split(' ')[1]}`} />
    </span>
  );
};

export const CartPanel: React.FC<Props> = ({ cart, onCartChange, onOrderPlaced }) => {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [highValAck, setHighValAck] = useState(false);

  const handleQty = async (dishId: string, nextQty: number) => {
    setBusy(true);
    setError(null);
    setPreview(null);
    setHighValAck(false);
    try {
      const res = await updateCartItem(dishId, nextQty, 'set');
      onCartChange(res.cart);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Update failed');
    } finally {
      setBusy(false);
    }
  };

  const handleClear = async () => {
    setBusy(true);
    setError(null);
    setPreview(null);
    try {
      const updated = await clearCart();
      onCartChange(updated);
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setBusy(true);
    setError(null);
    setHighValAck(false);
    try {
      const p = await previewOrder();
      setPreview(p);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Preview failed');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmPlace = async () => {
    if (!preview) return;
    if (preview.requires_high_value_confirm && !highValAck) {
      setHighValAck(true);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await placeOrder(preview.confirmation_id, preview.requires_high_value_confirm);
      setPreview(null);
      setHighValAck(false);
      onOrderPlaced(res.order);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Order failed');
    } finally {
      setBusy(false);
    }
  };

  if (!cart || cart.empty) {
    return (
      <div className="bg-white rounded-2xl border border-zinc-200 p-6 text-center">
        <div className="w-12 h-12 rounded-2xl bg-orange-50 flex items-center justify-center mx-auto mb-3">
          <ShoppingBag className="w-6 h-6 text-brand-500" />
        </div>
        <h3 className="text-sm font-semibold text-zinc-800">Your cart is empty</h3>
        <p className="text-xs text-zinc-500 mt-1">Ask Genie to find something tasty and safe for your diet.</p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-2xl border border-zinc-200 overflow-hidden shadow-xs">
      <div className="px-4 py-3 border-b border-zinc-100 flex items-center justify-between bg-orange-50/50">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-600">Live Cart</p>
          <h3 className="text-sm font-bold text-zinc-900">{cart.restaurant_name}</h3>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={handleClear}
          className="p-1.5 rounded-lg text-zinc-400 hover:text-red-600 hover:bg-red-50 transition"
          title="Clear cart"
        >
          <Trash2 className="w-4 h-4" />
        </button>
      </div>

      <div className="p-4 space-y-3">
        {cart.items.map((item) => (
          <div key={item.dish_id} className="flex items-start justify-between gap-2">
            <div className="flex items-start gap-2 min-w-0">
              <div className="mt-1">
                <VegDot vegType={item.veg_type} />
              </div>
              <div className="min-w-0">
                <div className="text-xs font-semibold text-zinc-900 truncate">{item.name}</div>
                <div className="text-[11px] text-zinc-500 flex items-center gap-1.5 flex-wrap">
                  <span>₹{item.unit_price}</span>
                  {item.jain_friendly && (
                    <span className="px-1.5 rounded bg-emerald-50 text-emerald-700 text-[10px] font-medium">Jain</span>
                  )}
                  <span className="text-zinc-400">Spice {item.spice_level}/5</span>
                </div>
              </div>
            </div>
            <div className="flex flex-col items-end gap-1 shrink-0">
              <div className="inline-flex items-center border border-zinc-200 rounded-lg overflow-hidden">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                  className="px-1.5 py-1 hover:bg-zinc-100"
                >
                  <Minus className="w-3 h-3" />
                </button>
                <span className="px-2 text-xs font-semibold">{item.quantity}</span>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                  className="px-1.5 py-1 hover:bg-zinc-100"
                >
                  <Plus className="w-3 h-3" />
                </button>
              </div>
              <span className="text-[11px] font-semibold text-zinc-700">₹{item.line_total}</span>
            </div>
          </div>
        ))}

        <div className="pt-3 border-t border-zinc-100 space-y-1.5 text-xs">
          <div className="flex justify-between text-zinc-500">
            <span>Subtotal</span>
            <span>₹{cart.subtotal}</span>
          </div>
          <div className="flex justify-between text-zinc-500">
            <span>GST (5%)</span>
            <span>₹{cart.taxes}</span>
          </div>
          <div className="flex justify-between text-zinc-500">
            <span>Delivery fee</span>
            <span>{cart.delivery_fee === 0 ? 'FREE' : `₹${cart.delivery_fee}`}</span>
          </div>
          <div className="flex justify-between font-bold text-zinc-900 pt-1.5 border-t border-zinc-100 text-sm">
            <span>Total</span>
            <span>₹{cart.total_amount}</span>
          </div>
        </div>

        <div className="flex items-center justify-between text-[11px] text-zinc-500 bg-zinc-50 rounded-xl px-3 py-2">
          <span className="inline-flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-brand-500" /> {cart.eta_minutes} mins
          </span>
          <span className="inline-flex items-center gap-1 truncate max-w-[160px]">
            <MapPin className="w-3.5 h-3.5 text-brand-500 shrink-0" />
            <span className="truncate">{cart.delivery_address}</span>
          </span>
        </div>

        {cart.warnings.map((w, idx) => (
          <div
            key={idx}
            className="flex items-start gap-2 text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2"
          >
            <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span>{w}</span>
          </div>
        ))}

        {error && (
          <div className="text-[11px] text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2">{error}</div>
        )}

        {!preview ? (
          <button
            type="button"
            disabled={busy}
            onClick={handlePreview}
            className="w-full py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-xs font-semibold transition disabled:opacity-60"
          >
            Preview Order & Get Confirmation ID
          </button>
        ) : (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 space-y-2">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-emerald-800">
              <ShieldCheck className="w-4 h-4" />
              Ready to order ({preview.confirmation_id})
            </div>
            {preview.requires_high_value_confirm && (
              <p className="text-[11px] text-amber-800 font-medium">
                {highValAck
                  ? 'Second confirmation ready: click again to place this > ₹2,000 order.'
                  : 'Order exceeds ₹2,000! Extra confirmation required.'}
              </p>
            )}
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setPreview(null);
                  setHighValAck(false);
                }}
                className="flex-1 py-2 rounded-lg bg-white border border-zinc-200 text-xs font-medium text-zinc-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleConfirmPlace}
                className={`flex-1 py-2 rounded-lg text-white text-xs font-semibold transition ${
                  preview.requires_high_value_confirm && !highValAck
                    ? 'bg-amber-600 hover:bg-amber-700'
                    : 'bg-emerald-600 hover:bg-emerald-700'
                }`}
              >
                {preview.requires_high_value_confirm && !highValAck ? 'Confirm > ₹2,000' : 'Place Order'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
