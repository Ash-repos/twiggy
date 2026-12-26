-- Twiggy + MCP + Genie — Supabase PostgreSQL Schema
-- Run this in Supabase SQL Editor if you want to inspect/provision tables explicitly.
-- Note: FastAPI also runs SQLAlchemy create_all() idempotently on startup.

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    address TEXT NOT NULL DEFAULT 'City Center',
    city TEXT NOT NULL DEFAULT 'Bengaluru',
    lat DOUBLE PRECISION NOT NULL DEFAULT 12.9716,
    lng DOUBLE PRECISION NOT NULL DEFAULT 77.5946,
    diet TEXT NOT NULL DEFAULT 'veg' CHECK (diet IN ('veg', 'jain', 'eggetarian', 'nonveg')),
    allergens JSONB NOT NULL DEFAULT '[]'::jsonb,
    default_budget INTEGER NOT NULL DEFAULT 500,
    is_eval_user BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS auth_tokens (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL DEFAULT 'session',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_auth_tokens_user_id ON auth_tokens(user_id);

CREATE TABLE IF NOT EXISTS restaurants (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    cuisine TEXT NOT NULL,
    description TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    rating DOUBLE PRECISION NOT NULL,
    open_hours TEXT NOT NULL,
    is_open BOOLEAN NOT NULL DEFAULT TRUE,
    price_band INTEGER NOT NULL CHECK (price_band BETWEEN 1 AND 4)
);
CREATE INDEX IF NOT EXISTS idx_restaurants_city ON restaurants(city);
CREATE INDEX IF NOT EXISTS idx_restaurants_cuisine ON restaurants(cuisine);

CREATE TABLE IF NOT EXISTS dishes (
    id TEXT PRIMARY KEY,
    restaurant_id TEXT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    veg_type TEXT NOT NULL CHECK (veg_type IN ('veg', 'egg', 'nonveg')),
    jain_friendly BOOLEAN NOT NULL DEFAULT FALSE,
    spice_level INTEGER NOT NULL CHECK (spice_level BETWEEN 1 AND 5),
    allergens JSONB NOT NULL DEFAULT '[]'::jsonb,
    price INTEGER NOT NULL CHECK (price > 0),
    prep_minutes INTEGER NOT NULL CHECK (prep_minutes > 0),
    rating DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_dishes_restaurant_id ON dishes(restaurant_id);
CREATE INDEX IF NOT EXISTS idx_dishes_veg_type ON dishes(veg_type);

CREATE TABLE IF NOT EXISTS cart_items (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id TEXT NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    dish_id TEXT NOT NULL REFERENCES dishes(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, dish_id)
);
CREATE INDEX IF NOT EXISTS idx_cart_items_user_id ON cart_items(user_id);

CREATE TABLE IF NOT EXISTS order_confirmations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    cart_hash TEXT NOT NULL,
    subtotal INTEGER NOT NULL,
    taxes INTEGER NOT NULL,
    delivery_fee INTEGER NOT NULL,
    total_amount INTEGER NOT NULL,
    eta_minutes INTEGER NOT NULL,
    requires_high_value_confirm BOOLEAN NOT NULL DEFAULT FALSE,
    snapshot JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ NULL
);
CREATE INDEX IF NOT EXISTS idx_confirmations_user_id ON order_confirmations(user_id);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    restaurant_id TEXT NOT NULL REFERENCES restaurants(id),
    restaurant_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')),
    delivery_address TEXT NOT NULL,
    items JSONB NOT NULL,
    subtotal INTEGER NOT NULL,
    taxes INTEGER NOT NULL,
    delivery_fee INTEGER NOT NULL,
    total_amount INTEGER NOT NULL,
    eta_minutes INTEGER NOT NULL,
    confirmation_id TEXT UNIQUE NOT NULL REFERENCES order_confirmations(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status_history JSONB NOT NULL DEFAULT '[]'::jsonb
);
CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

CREATE TABLE IF NOT EXISTS chat_messages (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id TEXT NOT NULL DEFAULT 'default',
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    tool_trace JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_chat_messages_user_session ON chat_messages(user_id, session_id);
