"""Sistema de Autenticação e Gestão de Usuários do Qyxel LeadEngine."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from typing import Any

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "users.db")


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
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
    return conn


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
        conn = _get_connection()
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

    conn = _get_connection()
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


def upgrade_user_plan(email: str, plan: str = "pro") -> bool:
    """Atualiza o plano do usuário para PRO ou ENTERPRISE."""
    try:
        conn = _get_connection()
        conn.execute(
            "UPDATE users SET plan = ? WHERE email = ?",
            (plan, email.strip().lower()),
        )
        conn.commit()
        return True
    except Exception:
        return False
