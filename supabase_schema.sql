-- ============================================================================
-- QYXEL LEADS — Schema Oficial PostgreSQL (Supabase)
-- Cole este script no Supabase -> SQL Editor -> New Query -> Run
-- ============================================================================

-- 1. Usuários (Login E-mail/Senha + Google OAuth + Planos)
CREATE TABLE IF NOT EXISTS public.users (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    plan TEXT NOT NULL DEFAULT 'free',
    auth_provider TEXT NOT NULL DEFAULT 'email',
    google_sub TEXT DEFAULT '',
    whatsapp TEXT DEFAULT '',
    business_role TEXT DEFAULT '',
    avatar_url TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Histórico de Buscas
CREATE TABLE IF NOT EXISTS public.search_history (
    id BIGSERIAL PRIMARY KEY,
    user_email TEXT NOT NULL,
    segmento TEXT NOT NULL,
    cidade TEXT NOT NULL,
    total_empresas INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_search_history_email ON public.search_history (user_email);

-- 3. Leads Salvos (Mini-CRM)
CREATE TABLE IF NOT EXISTS public.saved_leads (
    id BIGSERIAL PRIMARY KEY,
    user_email TEXT NOT NULL,
    nome TEXT NOT NULL,
    segmento TEXT NOT NULL,
    cidade TEXT NOT NULL,
    telefone TEXT DEFAULT '',
    whatsapp_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Novo',
    created_at TEXT NOT NULL,
    UNIQUE(user_email, nome, telefone)
);
CREATE INDEX IF NOT EXISTS idx_saved_leads_email ON public.saved_leads (user_email);

-- 4. Pagamentos e Pedidos PIX
CREATE TABLE IF NOT EXISTS public.payments (
    id BIGSERIAL PRIMARY KEY,
    order_id TEXT UNIQUE NOT NULL,
    user_email TEXT NOT NULL,
    plan TEXT NOT NULL,
    amount TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_payments_email ON public.payments (user_email);

-- 5. Cache Global de Buscas (Economia de API + Carregamento Instantâneo)
CREATE TABLE IF NOT EXISTS public.search_cache (
    id BIGSERIAL PRIMARY KEY,
    query_key TEXT UNIQUE NOT NULL,
    segmento TEXT NOT NULL,
    cidade TEXT NOT NULL,
    data_json TEXT NOT NULL,
    total_leads INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================================
-- SEGURANÇA: Ativa Row Level Security (RLS) em todas as tabelas
-- Assim a chave pública anon NUNCA acessa dados; apenas a service_role no servidor!
-- ============================================================================
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.search_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.search_cache ENABLE ROW LEVEL SECURITY;
