export type DietType = 'veg' | 'jain' | 'eggetarian' | 'nonveg';

export interface UserProfile {
  id: string;
  email: string;
  name: string;
  address: string;
  city: string;
  lat: number;
  lng: number;
  diet: DietType;
  allergens: string[];
  default_budget: number;
}

export interface ToolTraceEntry {
  id: string;
  name: string;
  args: Record<string, unknown>;
  result?: Record<string, unknown>;
  is_error?: boolean;
  latency_ms?: number;
  pending?: boolean;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  tool_trace: ToolTraceEntry[];
  created_at: string;
  streaming?: boolean;
}

export interface CartItem {
  dish_id: string;
  name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  prep_minutes: number;
}

export interface CartState {
  empty: boolean;
  restaurant_id: string | null;
  restaurant_name: string | null;
  is_open: boolean | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  taxes: number;
  delivery_fee: number;
  total_amount: number;
  eta_minutes: number;
  delivery_address: string;
  warnings: string[];
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  restaurant_name: string;
  total_amount: number;
  eta_minutes: number;
  requires_high_value_confirm: boolean;
  exceeds_profile_budget: boolean;
  warnings: string[];
  next_step: string;
}

export interface OrderState {
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: 'PLACED' | 'ACCEPTED' | 'PREPARING' | 'OUT_FOR_DELIVERY' | 'DELIVERED' | 'CANCELLED';
  delivery_address: string;
  items: CartItem[];
  subtotal: number;
  taxes: number;
  delivery_fee: number;
  total_amount: number;
  eta_minutes: number;
  created_at: string;
  updated_at: string;
  status_history: { status: string; at: string }[];
}

export const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];
export const ALLERGEN_OPTIONS = ['peanut', 'tree_nut', 'dairy', 'egg', 'gluten', 'soy', 'shellfish'];
export const DIET_OPTIONS: { value: DietType; label: string }[] = [
  { value: 'veg', label: 'Vegetarian' },
  { value: 'jain', label: 'Jain' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'nonveg', label: 'Non-Veg' },
];
