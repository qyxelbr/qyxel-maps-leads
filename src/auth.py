"""Sistema de Autenticação e Gestão de Dados do Qyxel Leads (Usuários, Buscas e Leads Salvos)."""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
import os
import sqlite3
from typing import Any

import tempfile

from src.supabase_store import is_supabase_configured, sb_insert, sb_select, sb_update

def _get_db_path() -> str:
    """Retorna o caminho seguro para o banco SQLite."""
    default_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "users.db"))
    target_dir = os.path.dirname(default_path)
    try:
        # Testa se o diretório do projeto é gravável
        test_file = os.path.join(target_dir, ".test_perm")
        with open(test_file, "w") as f:
            f.write("1")
        if os.path.exists(test_file):
            os.remove(test_file)
        return default_path
    except Exception:
        # Fallback para tempdir caso esteja em container restrito
        return os.path.join(tempfile.gettempdir(), "qyxel_users.db")


DB_PATH = _get_db_path()


def _init_db() -> None:
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
            except Exception:
                pass
            # Tabela de Usuários
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    plan TEXT NOT NULL DEFAULT 'free',
                    auth_provider TEXT NOT NULL DEFAULT 'email',
                    google_sub TEXT DEFAULT '',
                    whatsapp TEXT DEFAULT '',
                    business_role TEXT DEFAULT '',
                    avatar_url TEXT DEFAULT '',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            # Migrações seguras para bancos existentes
            for col_def in (
                "auth_provider TEXT NOT NULL DEFAULT 'email'",
                "google_sub TEXT DEFAULT ''",
                "whatsapp TEXT DEFAULT ''",
                "business_role TEXT DEFAULT ''",
                "avatar_url TEXT DEFAULT ''",
            ):
                try:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {col_def}")
                    conn.commit()
                except Exception:
                    pass
            # Tabela de Histórico de Buscas (Mockup 2: Minhas buscas)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS search_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_email TEXT NOT NULL,
                    segmento TEXT NOT NULL,
                    cidade TEXT NOT NULL,
                    total_empresas INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            # Tabela de Leads Salvos (Mockup 3: Leads salvos)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS saved_leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_email TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    segmento TEXT NOT NULL,
                    cidade TEXT NOT NULL,
                    telefone TEXT,
                    whatsapp_url TEXT,
                    status TEXT DEFAULT 'Novo',
                    created_at TEXT NOT NULL,
                    UNIQUE(user_email, nome, telefone)
                )
                """
            )
            try:
                conn.execute("ALTER TABLE saved_leads ADD COLUMN status TEXT DEFAULT 'Novo'")
                conn.commit()
            except Exception:
                pass
            # Tabela de Pagamentos e Pedidos (Mockups: Pagamentos & Revisão PIX)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT UNIQUE NOT NULL,
                    user_email TEXT NOT NULL,
                    plan TEXT NOT NULL,
                    amount TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            # Tabela de Cache de Buscas (Instantâneo para Alta Performance)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS search_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_key TEXT UNIQUE NOT NULL,
                    segmento TEXT NOT NULL,
                    cidade TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    total_leads INTEGER NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()
    except Exception:
        pass


_init_db()


def seed_demo_data(user_email: str = "guest@qyxel.com.br") -> None:
    """Popula dados iniciais dos mockups se o banco estiver vazio."""
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM search_history WHERE user_email = ?", (user_email,))
            if cursor.fetchone()[0] == 0:
                demo_searches = [
                    (user_email, "Restaurantes", "São Paulo - SP", 342, "15/01/2025"),
                    (user_email, "Academias", "Rio de Janeiro - RJ", 198, "14/01/2025"),
                    (user_email, "Clínicas odontológicas", "Belo Horizonte - MG", 276, "13/01/2025"),
                    (user_email, "Lojas de roupas", "Curitiba - PR", 421, "10/01/2025"),
                ]
                cursor.executemany(
                    "INSERT INTO search_history (user_email, segmento, cidade, total_empresas, created_at) VALUES (?, ?, ?, ?, ?)",
                    demo_searches,
                )

            cursor.execute("SELECT COUNT(*) FROM saved_leads WHERE user_email = ?", (user_email,))
            if cursor.fetchone()[0] == 0:
                demo_leads = [
                    (user_email, "Sabor Paulista Restaurante", "Restaurantes", "São Paulo - SP", "(11) 98765-4321", "https://wa.me/5511987654321", "15/01/2025"),
                    (user_email, "Villa Gourmet Bistrô", "Restaurantes", "São Paulo - SP", "(11) 99123-4567", "https://wa.me/5511991234567", "15/01/2025"),
                    (user_email, "Clínica Sorriso Fácil", "Clínicas odontológicas", "Belo Horizonte - MG", "(31) 98877-6655", "https://wa.me/5531988776655", "13/01/2025"),
                    (user_email, "FitLife Academia", "Academias", "Rio de Janeiro - RJ", "(21) 99988-7766", "https://wa.me/5521999887766", "14/01/2025"),
                ]
                cursor.executemany(
                    "INSERT OR IGNORE INTO saved_leads (user_email, nome, segmento, cidade, telefone, whatsapp_url, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    demo_leads,
                )

            cursor.execute("SELECT COUNT(*) FROM payments WHERE user_email = ?", (user_email,))
            if cursor.fetchone()[0] == 0:
                id_pro = "QL-1042" if user_email == "guest@qyxel.com.br" else f"QL-{abs(hash(user_email + 'pro')) % 8000 + 1000}"
                id_starter = "QL-1041" if user_email == "guest@qyxel.com.br" else f"QL-{abs(hash(user_email + 'starter')) % 8000 + 1000}"
                demo_payments = [
                    (id_pro, user_email, "PRO", "R$ 47,00", "Aguardando confirmação", "28/11/2026"),
                    (id_starter, user_email, "Starter", "R$ 27,00", "Confirmado", "15/11/2026"),
                ]
                cursor.executemany(
                    "INSERT OR REPLACE INTO payments (order_id, user_email, plan, amount, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    demo_payments,
                )
            conn.commit()
    except Exception:
        pass


def _hash_password(password: str) -> str:
    salt = "qyxel_enterprise_salt_2026"
    return hashlib.sha256((password + salt).encode("utf-8")).hexdigest()


def _row_to_user_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    return {
        "id": row[0],
        "name": row[1],
        "email": row[2],
        "plan": row[3],
        "auth_provider": row[4] if len(row) > 4 and row[4] else "email",
        "google_sub": row[5] if len(row) > 5 and row[5] else "",
        "whatsapp": row[6] if len(row) > 6 and row[6] else "",
        "business_role": row[7] if len(row) > 7 and row[7] else "",
        "avatar_url": row[8] if len(row) > 8 and row[8] else "",
    }


def _dict_to_user(d: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": d.get("id"),
        "name": d.get("name", ""),
        "email": d.get("email", ""),
        "plan": d.get("plan", "free"),
        "auth_provider": d.get("auth_provider") or "email",
        "google_sub": d.get("google_sub") or "",
        "whatsapp": d.get("whatsapp") or "",
        "business_role": d.get("business_role") or "",
        "avatar_url": d.get("avatar_url") or "",
    }


def register_user(
    name: str,
    email: str,
    password: str = "",
    whatsapp: str = "",
    business_role: str = "",
    auth_provider: str = "email",
    google_sub: str = "",
    avatar_url: str = "",
) -> dict[str, Any]:
    """Cadastra um novo usuário no sistema (Supabase PostgreSQL ou SQLite local)."""
    import secrets

    name_clean = name.strip()
    email_clean = email.strip().lower()
    provider_clean = (auth_provider or "email").strip().lower()
    whatsapp_clean = (whatsapp or "").strip()
    role_clean = (business_role or "").strip()

    if not name_clean or not email_clean:
        return {"success": False, "error_code": "invalid_input", "error": "Nome e e-mail são obrigatórios."}

    if "@" not in email_clean or "." not in email_clean:
        return {"success": False, "error_code": "invalid_email", "error": "Endereço de e-mail inválido."}

    if provider_clean == "google":
        pwd_hash = _hash_password(password) if password and len(password) >= 6 else f"google_oauth_{secrets.token_hex(24)}"
    else:
        if not password:
            return {"success": False, "error_code": "invalid_input", "error": "Todos os campos são obrigatórios."}
        if len(password) < 6:
            return {"success": False, "error_code": "weak_password", "error": "A senha deve ter no mínimo 6 caracteres."}
        pwd_hash = _hash_password(password)

    if is_supabase_configured():
        existing = sb_select("users", filters={"email": f"eq.{email_clean}"}, select="id", limit=1)
        if existing:
            return {
                "success": False,
                "error_code": "already_exists",
                "error": "Este e-mail já está cadastrado no sistema.",
            }
        ok, inserted = sb_insert(
            "users",
            {
                "name": name_clean,
                "email": email_clean,
                "password_hash": pwd_hash,
                "plan": "free",
                "auth_provider": provider_clean,
                "google_sub": (google_sub or "").strip(),
                "whatsapp": whatsapp_clean,
                "business_role": role_clean,
                "avatar_url": (avatar_url or "").strip(),
            },
        )
        if ok and isinstance(inserted, list) and inserted:
            return {"success": True, "user": _dict_to_user(inserted[0])}
        if isinstance(inserted, dict) and inserted.get("status") == 409:
            return {
                "success": False,
                "error_code": "already_exists",
                "error": "Este e-mail já está cadastrado no sistema.",
            }
        return {"success": False, "error_code": "internal_error", "error": "Erro ao salvar conta na nuvem. Tente novamente."}

    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash, plan, auth_provider, google_sub, whatsapp, business_role, avatar_url)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name_clean,
                    email_clean,
                    pwd_hash,
                    "free",
                    provider_clean,
                    (google_sub or "").strip(),
                    whatsapp_clean,
                    role_clean,
                    (avatar_url or "").strip(),
                ),
            )
            conn.commit()
            user_id = cursor.lastrowid
            seed_demo_data(email_clean)
            return {
                "success": True,
                "user": {
                    "id": user_id,
                    "name": name_clean,
                    "email": email_clean,
                    "plan": "free",
                    "auth_provider": provider_clean,
                    "google_sub": (google_sub or "").strip(),
                    "whatsapp": whatsapp_clean,
                    "business_role": role_clean,
                    "avatar_url": (avatar_url or "").strip(),
                },
            }
    except sqlite3.IntegrityError:
        return {
            "success": False,
            "error_code": "already_exists",
            "error": "Este e-mail já está cadastrado no sistema.",
        }
    except Exception as exc:
        return {"success": False, "error_code": "internal_error", "error": f"Erro interno: {exc}"}


def authenticate_user(email: str, password: str) -> dict[str, Any]:
    """Valida as credenciais de login e informa claramente se a conta não existe ou é vinculada ao Google."""
    email_clean = email.strip().lower()
    if not email_clean or "@" not in email_clean or "." not in email_clean:
        return {"success": False, "error_code": "invalid_input", "error": "Informe um endereço de e-mail válido."}

    if is_supabase_configured():
        rows = sb_select("users", filters={"email": f"eq.{email_clean}"}, limit=1)
        if rows is None:
            return {"success": False, "error_code": "internal_error", "error": "Erro temporário ao conectar ao banco."}
        if not rows:
            return {
                "success": False,
                "error_code": "not_found",
                "error": "Não encontramos uma conta com este e-mail.",
            }
        u = rows[0]
        stored_hash = str(u.get("password_hash") or "")
        provider = str(u.get("auth_provider") or "email").lower()
        if stored_hash.startswith("google_oauth_") and provider == "google":
            return {
                "success": False,
                "error_code": "google_only",
                "error": "Esta conta foi criada com o Google. Clique em 'Continuar com Google' acima para entrar.",
            }
        if not password:
            return {"success": False, "error_code": "wrong_password", "error": "Informe sua senha para continuar."}
        if stored_hash != _hash_password(password):
            return {"success": False, "error_code": "wrong_password", "error": "E-mail ou senha incorretos."}
        return {"success": True, "user": _dict_to_user(u)}

    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, name, email, plan, auth_provider, google_sub, whatsapp, business_role, avatar_url, password_hash
                FROM users
                WHERE email = ?
                """,
                (email_clean,),
            )
            row = cursor.fetchone()

            if not row:
                return {
                    "success": False,
                    "error_code": "not_found",
                    "error": "Não encontramos uma conta com este e-mail.",
                }

            stored_hash = str(row[9] or "")
            provider = str(row[4] or "email").lower()

            if stored_hash.startswith("google_oauth_") and provider == "google":
                return {
                    "success": False,
                    "error_code": "google_only",
                    "error": "Esta conta foi criada com o Google. Clique em 'Continuar com Google' acima para entrar.",
                }

            if not password:
                return {"success": False, "error_code": "wrong_password", "error": "Informe sua senha para continuar."}

            pwd_hash = _hash_password(password)
            if stored_hash != pwd_hash:
                return {"success": False, "error_code": "wrong_password", "error": "E-mail ou senha incorretos."}

            seed_demo_data(email_clean)
            return {
                "success": True,
                "user": _row_to_user_dict(row[:9]),
            }
    except Exception as exc:
        return {"success": False, "error_code": "internal_error", "error": f"Erro de conexão: {exc}"}


def handle_google_identity(
    email: str,
    name: str = "",
    google_sub: str = "",
    avatar_url: str = "",
) -> dict[str, Any]:
    """Verifica se uma conta Google já existe no banco: se existir, faz login; se não, solicita onboarding simples."""
    email_clean = (email or "").strip().lower()
    name_clean = (name or "").strip() or (email_clean.split("@")[0].replace(".", " ").title() if "@" in email_clean else "Usuário")

    if not email_clean or "@" not in email_clean or "." not in email_clean:
        return {"success": False, "exists": False, "error": "E-mail Google inválido."}

    existing = get_user_by_email(email_clean)
    if existing:
        if is_supabase_configured():
            patch: dict[str, Any] = {}
            if not existing.get("google_sub") and google_sub:
                patch["google_sub"] = google_sub.strip()
            if not existing.get("avatar_url") and avatar_url:
                patch["avatar_url"] = avatar_url.strip()
            if patch:
                sb_update("users", {"email": f"eq.{email_clean}"}, patch)
        else:
            try:
                with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
                    conn.execute(
                        """
                        UPDATE users
                        SET google_sub = CASE WHEN COALESCE(google_sub, '') = '' THEN ? ELSE google_sub END,
                            avatar_url = CASE WHEN COALESCE(avatar_url, '') = '' THEN ? ELSE avatar_url END
                        WHERE email = ?
                        """,
                        ((google_sub or "").strip(), (avatar_url or "").strip(), email_clean),
                    )
                    conn.commit()
            except Exception:
                pass
            seed_demo_data(email_clean)
        refreshed = get_user_by_email(email_clean) or existing
        return {"success": True, "exists": True, "user": refreshed}

    return {
        "success": True,
        "exists": False,
        "pending_google": {
            "provider": "google",
            "email": email_clean,
            "name": name_clean,
            "google_sub": (google_sub or "").strip(),
            "avatar_url": (avatar_url or "").strip(),
        },
    }


def complete_google_registration(
    name: str,
    email: str,
    whatsapp: str = "",
    business_role: str = "",
    google_sub: str = "",
    avatar_url: str = "",
) -> dict[str, Any]:
    """Conclui o cadastro rápido de um novo usuário autenticado com o Google."""
    return register_user(
        name=name,
        email=email,
        password="",
        whatsapp=whatsapp,
        business_role=business_role,
        auth_provider="google",
        google_sub=google_sub,
        avatar_url=avatar_url,
    )


def update_user_profile(email: str, name: str, whatsapp: str = "", business_role: str = "") -> bool:
    """Atualiza nome, WhatsApp e perfil comercial do usuário."""
    email_clean = email.strip().lower()
    if is_supabase_configured():
        ok, rows = sb_update(
            "users",
            {"email": f"eq.{email_clean}"},
            {
                "name": name.strip(),
                "whatsapp": whatsapp.strip(),
                "business_role": business_role.strip(),
            },
        )
        return bool(ok and rows)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                UPDATE users
                SET name = ?, whatsapp = ?, business_role = ?
                WHERE email = ?
                """,
                (name.strip(), whatsapp.strip(), business_role.strip(), email_clean),
            )
            conn.commit()
            return cur.rowcount > 0
    except Exception:
        return False


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Busca os dados de um usuário pelo e-mail."""
    email_clean = email.strip().lower()
    if is_supabase_configured():
        rows = sb_select("users", filters={"email": f"eq.{email_clean}"}, limit=1)
        if rows:
            return _dict_to_user(rows[0])
        return None
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, name, email, plan, auth_provider, google_sub, whatsapp, business_role, avatar_url
                FROM users
                WHERE email = ?
                """,
                (email_clean,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return _row_to_user_dict(row)
    except Exception:
        return None


def upgrade_user_plan(email: str, plan: str = "pro") -> bool:
    """Atualiza o plano do usuário para starter, pro ou enterprise."""
    email_clean = email.strip().lower()
    plan_clean = plan.lower().strip()
    if is_supabase_configured():
        ok, rows = sb_update("users", {"email": f"eq.{email_clean}"}, {"plan": plan_clean})
        return bool(ok and rows)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE users SET plan = ? WHERE email = ?",
                (plan_clean, email_clean),
            )
            conn.commit()
            return cur.rowcount > 0
    except Exception:
        return False


def get_plan_limits(plan: str) -> dict[str, Any]:
    """Retorna os limites operacionais de cada plano."""
    plan_clean = (plan or "free").lower().strip()
    if plan_clean == "starter":
        return {
            "max_leads": 100,
            "allow_export": True,
            "masked": False,
            "title": "Starter",
            "price": "R$ 27",
        }
    elif plan_clean == "enterprise":
        return {
            "max_leads": 500,
            "allow_export": True,
            "masked": False,
            "title": "Enterprise",
            "price": "R$ 97",
        }
    elif plan_clean == "pro":
        return {
            "max_leads": 250,
            "allow_export": True,
            "masked": False,
            "title": "PRO",
            "price": "R$ 47",
        }
    return {
        "max_leads": 10,
        "allow_export": False,
        "masked": True,
        "title": "Gratuito",
        "price": "R$ 0",
    }


def record_search(user_email: str, segmento: str, cidade: str, total_empresas: int) -> None:
    """Salva uma busca realizada no histórico do usuário."""
    now_str = datetime.now().strftime("%d/%m/%Y")
    clean_email = user_email.strip().lower()
    if is_supabase_configured():
        sb_insert(
            "search_history",
            {
                "user_email": clean_email,
                "segmento": segmento.strip(),
                "cidade": cidade.strip(),
                "total_empresas": int(total_empresas),
                "created_at": now_str,
            },
        )
        return
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            conn.execute(
                """
                INSERT INTO search_history (user_email, segmento, cidade, total_empresas, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean_email, segmento.strip(), cidade.strip(), total_empresas, now_str),
            )
            conn.commit()
    except Exception:
        pass


def get_cached_search(segmento: str, cidade: str) -> list[dict[str, Any]] | None:
    """Busca resultados no cache persistente (Supabase ou SQLite) para carregamento instantâneo."""
    key = f"{segmento.strip().lower()}_{cidade.strip().lower()}"
    if is_supabase_configured():
        rows = sb_select("search_cache", filters={"query_key": f"eq.{key}"}, select="data_json", limit=1)
        if rows and rows[0].get("data_json"):
            try:
                return json.loads(rows[0]["data_json"])
            except Exception:
                return None
        return None
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT data_json, updated_at
                FROM search_cache
                WHERE query_key = ?
                """,
                (key,),
            )
            row = cursor.fetchone()
            if row and row[0]:
                return json.loads(row[0])
    except Exception:
        pass
    return None


def save_search_cache(segmento: str, cidade: str, leads_data: list[dict[str, Any]]) -> None:
    """Salva os leads no cache global (Supabase ou SQLite) para agilizar consultas repetidas e economizar API."""
    if not leads_data:
        return
    key = f"{segmento.strip().lower()}_{cidade.strip().lower()}"
    if is_supabase_configured():
        sb_insert(
            "search_cache",
            {
                "query_key": key,
                "segmento": segmento.strip(),
                "cidade": cidade.strip(),
                "data_json": json.dumps(leads_data, ensure_ascii=False),
                "total_leads": len(leads_data),
                "updated_at": datetime.utcnow().isoformat() + "Z",
            },
            upsert=True,
            on_conflict="query_key",
        )
        return
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            conn.execute(
                """
                INSERT INTO search_cache (query_key, segmento, cidade, data_json, total_leads, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(query_key) DO UPDATE SET
                    data_json = excluded.data_json,
                    total_leads = excluded.total_leads,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (key, segmento.strip(), cidade.strip(), json.dumps(leads_data, ensure_ascii=False), len(leads_data)),
            )
            conn.commit()
    except Exception:
        pass


def get_user_searches(user_email: str) -> list[dict[str, Any]]:
    """Recupera o histórico de buscas do usuário."""
    clean_email = user_email.strip().lower()
    if is_supabase_configured():
        rows = sb_select(
            "search_history",
            filters={"user_email": f"eq.{clean_email}"},
            select="id,segmento,cidade,total_empresas,created_at",
            order="id.desc",
        )
        if not rows:
            return []
        return [
            {
                "id": r.get("id"),
                "segmento": r.get("segmento", ""),
                "cidade": r.get("cidade", ""),
                "total_empresas": r.get("total_empresas", 0),
                "data": r.get("created_at", ""),
            }
            for r in rows
        ]
    seed_demo_data(user_email)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, segmento, cidade, total_empresas, created_at
                FROM search_history
                WHERE user_email = ?
                ORDER BY id DESC
                """,
                (clean_email,),
            )
            rows = cursor.fetchall()
            return [
                {
                    "id": r[0],
                    "segmento": r[1],
                    "cidade": r[2],
                    "total_empresas": r[3],
                    "data": r[4],
                }
                for r in rows
            ]
    except Exception:
        return []


def get_user_payments(user_email: str) -> list[dict[str, Any]]:
    """Recupera os pedidos de pagamento do usuário."""
    clean_email = user_email.strip().lower()
    if is_supabase_configured():
        rows = sb_select(
            "payments",
            filters={"user_email": f"eq.{clean_email}"},
            select="id,order_id,plan,amount,status,created_at",
            order="id.desc",
        )
        return rows or []
    seed_demo_data(user_email)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, order_id, plan, amount, status, created_at
                FROM payments
                WHERE user_email = ?
                ORDER BY id DESC
                """,
                (clean_email,),
            )
            rows = cursor.fetchall()
            return [
                {
                    "id": r[0],
                    "order_id": r[1],
                    "plan": r[2],
                    "amount": r[3],
                    "status": r[4],
                    "created_at": r[5],
                }
                for r in rows
            ]
    except Exception:
        return []


def get_all_payments_admin() -> list[dict[str, Any]]:
    """Recupera todos os pagamentos para a tela administrativa de revisão."""
    if is_supabase_configured():
        rows = sb_select(
            "payments",
            select="id,order_id,user_email,plan,amount,status,created_at",
            order="id.desc",
        )
        return rows or []
    seed_demo_data()
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id, order_id, user_email, plan, amount, status, created_at
                FROM payments
                ORDER BY id DESC
                """
            )
            rows = cursor.fetchall()
            return [
                {
                    "id": r[0],
                    "order_id": r[1],
                    "user_email": r[2],
                    "plan": r[3],
                    "amount": r[4],
                    "status": r[5],
                    "created_at": r[6],
                }
                for r in rows
            ]
    except Exception:
        return []


def update_payment_status(order_id: str, new_status: str) -> bool:
    """Atualiza o status de um pedido no banco."""
    if is_supabase_configured():
        ok, rows = sb_update("payments", {"order_id": f"eq.{order_id.strip()}"}, {"status": new_status})
        return bool(ok and rows)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE payments SET status = ? WHERE order_id = ?",
                (new_status, order_id.strip()),
            )
            conn.commit()
            return cur.rowcount > 0
    except Exception:
        return False


def save_lead(
    user_email: str,
    nome: str,
    segmento: str,
    cidade: str,
    telefone: str,
    whatsapp_url: str,
    status: str = "Novo",
) -> bool:
    """Salva um lead na base do usuário com status inicial."""
    now_str = datetime.now().strftime("%d/%m/%Y")
    clean_email = user_email.strip().lower()
    if is_supabase_configured():
        ok, _ = sb_insert(
            "saved_leads",
            {
                "user_email": clean_email,
                "nome": nome.strip(),
                "segmento": segmento.strip(),
                "cidade": cidade.strip(),
                "telefone": telefone.strip(),
                "whatsapp_url": whatsapp_url.strip(),
                "status": status.strip(),
                "created_at": now_str,
            },
            ignore_duplicates=True,
            on_conflict="user_email,nome,telefone",
        )
        return bool(ok)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO saved_leads (user_email, nome, segmento, cidade, telefone, whatsapp_url, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (clean_email, nome.strip(), segmento.strip(), cidade.strip(), telefone.strip(), whatsapp_url.strip(), status.strip(), now_str),
            )
            conn.commit()
            return True
    except Exception:
        return False


def update_lead_status(lead_id: int, new_status: str) -> bool:
    """Atualiza o status de prospecção do lead (Mini-CRM)."""
    if is_supabase_configured():
        ok, rows = sb_update("saved_leads", {"id": f"eq.{int(lead_id)}"}, {"status": new_status.strip()})
        return bool(ok and rows)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE saved_leads SET status = ? WHERE id = ?",
                (new_status.strip(), int(lead_id)),
            )
            conn.commit()
            return cur.rowcount > 0
    except Exception:
        return False


def get_saved_leads(user_email: str, query: str = "") -> list[dict[str, Any]]:
    """Recupera os leads salvos do usuário com status do Mini-CRM e suporte a busca textual."""
    clean_email = user_email.strip().lower()
    if is_supabase_configured():
        rows = sb_select(
            "saved_leads",
            filters={"user_email": f"eq.{clean_email}"},
            select="id,nome,segmento,cidade,telefone,whatsapp_url,created_at,status",
            order="id.desc",
        )
        items = [
            {
                "id": r.get("id"),
                "nome": r.get("nome", ""),
                "segmento": r.get("segmento", ""),
                "cidade": r.get("cidade", ""),
                "telefone": r.get("telefone", ""),
                "whatsapp_url": r.get("whatsapp_url", ""),
                "data": r.get("created_at", ""),
                "status": r.get("status") or "Novo",
            }
            for r in (rows or [])
        ]
        q_clean = query.strip().lower()
        if q_clean:
            items = [
                it for it in items
                if q_clean in it["nome"].lower() or q_clean in it["segmento"].lower() or q_clean in it["cidade"].lower()
            ]
        return items
    seed_demo_data(user_email)
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            if query.strip():
                q = f"%{query.strip().lower()}%"
                cursor.execute(
                    """
                    SELECT id, nome, segmento, cidade, telefone, whatsapp_url, created_at, status
                    FROM saved_leads
                    WHERE user_email = ? AND (LOWER(nome) LIKE ? OR LOWER(segmento) LIKE ? OR LOWER(cidade) LIKE ?)
                    ORDER BY id DESC
                    """,
                    (clean_email, q, q, q),
                )
            else:
                cursor.execute(
                    """
                    SELECT id, nome, segmento, cidade, telefone, whatsapp_url, created_at, status
                    FROM saved_leads
                    WHERE user_email = ?
                    ORDER BY id DESC
                    """,
                    (clean_email,),
                )
            rows = cursor.fetchall()
            return [
                {
                    "id": r[0],
                    "nome": r[1],
                    "segmento": r[2],
                    "cidade": r[3],
                    "telefone": r[4],
                    "whatsapp_url": r[5],
                    "data": r[6],
                    "status": r[7] if len(r) > 7 and r[7] else "Novo",
                }
                for r in rows
            ]
    except Exception:
        return []


def create_payment_order(user_email: str, plan: str, amount: str, status: str = "Aguardando confirmação") -> str:
    """Cria ou recupera pedido ativo para o usuário e plano."""
    import random

    clean_email = user_email.strip().lower() if user_email else "guest@qyxel.com.br"
    clean_plan = plan.strip().capitalize()

    if is_supabase_configured():
        existing = sb_select(
            "payments",
            filters={
                "user_email": f"eq.{clean_email}",
                "plan": f"eq.{clean_plan}",
                "status": "eq.Aguardando confirmação",
            },
            select="order_id",
            order="id.desc",
            limit=1,
        )
        if existing and existing[0].get("order_id"):
            return str(existing[0]["order_id"])

        order_id = f"QL-{random.randint(1000, 9999)}"
        today_str = datetime.now().strftime("%d/%m/%Y")
        sb_insert(
            "payments",
            {
                "order_id": order_id,
                "user_email": clean_email,
                "plan": clean_plan,
                "amount": amount,
                "status": status,
                "created_at": today_str,
            },
        )
        return order_id

    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT order_id FROM payments
                WHERE user_email = ? AND plan = ? AND status = 'Aguardando confirmação'
                ORDER BY id DESC LIMIT 1
                """,
                (clean_email, clean_plan),
            )
            existing = cursor.fetchone()
            if existing:
                return existing[0]

            order_id = f"QL-{random.randint(1000, 9999)}"
            today_str = datetime.now().strftime("%d/%m/%Y")
            cursor.execute(
                """
                INSERT INTO payments (order_id, user_email, plan, amount, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (order_id, clean_email, clean_plan, amount, status, today_str),
            )
            conn.commit()
            return order_id
    except Exception:
        return f"QL-{random.randint(1000, 9999)}"

