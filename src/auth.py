"""Sistema de Autenticação e Gestão de Usuários do Qyxel Leads."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from typing import Any

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "users.db"))


def _init_db() -> None:
    with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                plan TEXT NOT NULL DEFAULT 'free',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


_init_db()


def _hash_password(password: str) -> str:
    salt = "qyxel_enterprise_salt_2026"
    return hashlib.sha256((password + salt).encode("utf-8")).hexdigest()


def register_user(name: str, email: str, password: str) -> dict[str, Any]:
    """Cadastra um novo usuário no sistema."""
    name_clean = name.strip()
    email_clean = email.strip().lower()

    if not name_clean or not email_clean or not password:
        return {"success": False, "error": "Todos os campos são obrigatórios."}

    if "@" not in email_clean or "." not in email_clean:
        return {"success": False, "error": "Endereço de e-mail inválido."}

    if len(password) < 6:
        return {"success": False, "error": "A senha deve ter no mínimo 6 caracteres."}

    pwd_hash = _hash_password(password)

    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (name, email, password_hash, plan) VALUES (?, ?, ?, ?)",
                (name_clean, email_clean, pwd_hash, "free"),
            )
            conn.commit()
            user_id = cursor.lastrowid
            return {
                "success": True,
                "user": {
                    "id": user_id,
                    "name": name_clean,
                    "email": email_clean,
                    "plan": "free",
                },
            }
    except sqlite3.IntegrityError:
        return {"success": False, "error": "Este e-mail já está cadastrado no sistema."}
    except Exception as exc:
        return {"success": False, "error": f"Erro interno: {exc}"}


def authenticate_user(email: str, password: str) -> dict[str, Any]:
    """Valida as credenciais de login de um usuário."""
    email_clean = email.strip().lower()
    pwd_hash = _hash_password(password)

    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, name, email, plan FROM users WHERE email = ? AND password_hash = ?",
                (email_clean, pwd_hash),
            )
            row = cursor.fetchone()

            if not row:
                return {"success": False, "error": "E-mail ou senha incorretos."}

            return {
                "success": True,
                "user": {
                    "id": row[0],
                    "name": row[1],
                    "email": row[2],
                    "plan": row[3],
                },
            }
    except Exception as exc:
        return {"success": False, "error": f"Erro de conexão: {exc}"}


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Busca os dados de um usuário pelo e-mail."""
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, name, email, plan FROM users WHERE email = ?",
                (email.strip().lower(),),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {"id": row[0], "name": row[1], "email": row[2], "plan": row[3]}
    except Exception:
        return None


def upgrade_user_plan(email: str, plan: str = "pro") -> bool:
    """Atualiza o plano do usuário para starter, pro ou enterprise."""
    try:
        with sqlite3.connect(DB_PATH, timeout=20.0) as conn:
            cur = conn.cursor()
            cur.execute(
                "UPDATE users SET plan = ? WHERE email = ?",
                (plan.lower().strip(), email.strip().lower()),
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
            "price": "R$ 37",
        }
    elif plan_clean == "enterprise":
        return {
            "max_leads": 200,
            "allow_export": True,
            "masked": False,
            "title": "Enterprise",
            "price": "R$ 197",
        }
    elif plan_clean == "pro":
        return {
            "max_leads": 200,
            "allow_export": True,
            "masked": False,
            "title": "PRO",
            "price": "R$ 97",
        }
    return {
        "max_leads": 10,
        "allow_export": False,
        "masked": True,
        "title": "Gratuito",
        "price": "R$ 0",
    }
