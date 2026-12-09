import os
import json
import time
import secrets
import hashlib
from typing import Dict, List, Optional, Any


class UserService:
    """Serviço de gerenciamento de usuários e autenticação para o Robô Companion App."""

    _instance = None

    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.users_file = os.path.join(data_dir, "users.json")
        self.tokens_file = os.path.join(data_dir, "active_sessions.json")
        self._tokens: Dict[str, Dict[str, Any]] = {}
        self._ensure_storage()
        self._load_tokens()

    @classmethod
    def get_instance(cls, data_dir: str):
        if cls._instance is None:
            cls._instance = cls(data_dir)
        return cls._instance

    def _hash_password(self, password: str, salt: Optional[str] = None) -> tuple[str, str]:
        if not salt:
            salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            100000
        ).hex()
        return pwd_hash, salt

    def _ensure_storage(self):
        os.makedirs(self.data_dir, exist_ok=True)
        if not os.path.exists(self.users_file):
            # Cria o usuário administrador padrão inicial
            default_pwd = "123456"
            pwd_hash, salt = self._hash_password(default_pwd)
            initial_users = [
                {
                    "id": "u_admin",
                    "username": "admin",
                    "name": "Administrador",
                    "speaker_id": "spk_ricardo",
                    "speaker_name": "Ricardo",
                    "password_hash": pwd_hash,
                    "salt": salt,
                    "role": "admin",
                    "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "last_login": None,
                    "active": True
                }
            ]
            self._save_users(initial_users)

    def _load_users(self) -> List[Dict[str, Any]]:
        try:
            if os.path.exists(self.users_file):
                with open(self.users_file, "r", encoding="utf-8") as f:
                    users = json.load(f)
                    dirty = False
                    for u in users:
                        if "speaker_name" not in u:
                            u["speaker_name"] = "Ricardo" if u.get("id") == "u_admin" else (u.get("name") or u.get("username", ""))
                            u["speaker_id"] = "spk_ricardo" if u.get("id") == "u_admin" else ""
                            dirty = True
                    if dirty:
                        self._save_users(users)
                    return users
        except Exception as e:
            print(f"[UserService] Erro ao carregar users.json: {e}")
        return []

    def _save_users(self, users: List[Dict[str, Any]]):
        with open(self.users_file, "w", encoding="utf-8") as f:
            json.dump(users, f, indent=2, ensure_ascii=False)

    def _load_tokens(self):
        try:
            if os.path.exists(self.tokens_file):
                with open(self.tokens_file, "r", encoding="utf-8") as f:
                    self._tokens = json.load(f)
        except Exception:
            self._tokens = {}

    def _save_tokens(self):
        try:
            with open(self.tokens_file, "w", encoding="utf-8") as f:
                json.dump(self._tokens, f, indent=2)
        except Exception:
            pass

    def get_default_user(self) -> Dict[str, Any]:
        users = self._load_users()
        for u in users:
            if u.get("active", True) and u.get("role") == "admin":
                return u
        if users:
            return users[0]
        return {
            "id": "u_admin",
            "username": "admin",
            "name": "Administrador",
            "speaker_id": "spk_ricardo",
            "speaker_name": "Ricardo",
            "role": "admin"
        }

    def list_users(self) -> List[Dict[str, Any]]:
        users = self._load_users()
        safe_list = []
        for u in users:
            safe_list.append({
                "id": u.get("id"),
                "username": u.get("username"),
                "name": u.get("name"),
                "role": u.get("role", "user"),
                "speaker_id": u.get("speaker_id", ""),
                "speaker_name": u.get("speaker_name", "") or u.get("name") or u.get("username", ""),
                "created_at": u.get("created_at"),
                "last_login": u.get("last_login"),
                "active": u.get("active", True)
            })
        return safe_list

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        for u in self._load_users():
            if u.get("id") == user_id:
                return u
        return None

    def get_user_by_speaker(self, speaker: Optional[str]) -> Optional[Dict[str, Any]]:
        if not speaker:
            return None
        spk_clean = str(speaker).strip().lower()
        if not spk_clean or spk_clean in ("desconhecido", "unknown", "none"):
            return None
        users = self._load_users()
        for u in users:
            if not u.get("active", True):
                continue
            if u.get("speaker_id", "").strip().lower() == spk_clean:
                return u
            if u.get("speaker_name", "").strip().lower() == spk_clean:
                return u
            if u.get("name", "").strip().lower() == spk_clean:
                return u
            if u.get("username", "").strip().lower() == spk_clean:
                return u
        return None

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        clean = (username or "").strip().lower()
        for u in self._load_users():
            if u.get("username", "").strip().lower() == clean:
                return u
        return None

    def create_user(self, username: str, name: str, password: str, role: str = "user",
                    speaker_id: Optional[str] = None, speaker_name: Optional[str] = None) -> Dict[str, Any]:
        clean_user = (username or "").strip().lower()
        if not clean_user:
            raise ValueError("O nome de usuário é obrigatório.")
        if len(clean_user) < 3:
            raise ValueError("O usuário deve ter pelo menos 3 caracteres.")
        if not password or len(password) < 4:
            raise ValueError("A senha deve ter pelo menos 4 caracteres.")
        
        users = self._load_users()
        for u in users:
            if u.get("username", "").strip().lower() == clean_user:
                raise ValueError("Este nome de usuário já está em uso.")

        pwd_hash, salt = self._hash_password(password)
        new_id = f"u_{secrets.token_hex(4)}"
        display_name = name.strip() or clean_user.capitalize()
        spk_n = (speaker_name or "").strip() or display_name
        new_user = {
            "id": new_id,
            "username": clean_user,
            "name": display_name,
            "speaker_id": (speaker_id or "").strip(),
            "speaker_name": spk_n,
            "password_hash": pwd_hash,
            "salt": salt,
            "role": role if role in ["admin", "user", "guest"] else "user",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "last_login": None,
            "active": True
        }
        users.append(new_user)
        self._save_users(users)

        return {
            "id": new_user["id"],
            "username": new_user["username"],
            "name": new_user["name"],
            "speaker_id": new_user["speaker_id"],
            "speaker_name": new_user["speaker_name"],
            "role": new_user["role"],
            "created_at": new_user["created_at"],
            "active": new_user["active"]
        }

    def update_user(self, user_id: str, name: Optional[str] = None, role: Optional[str] = None,
                    password: Optional[str] = None, active: Optional[bool] = None,
                    speaker_id: Optional[str] = None, speaker_name: Optional[str] = None) -> Dict[str, Any]:
        users = self._load_users()
        target = None
        for u in users:
            if u.get("id") == user_id:
                target = u
                break
        
        if not target:
            raise ValueError("Usuário não encontrado.")

        if name is not None and name.strip():
            target["name"] = name.strip()

        if speaker_id is not None:
            target["speaker_id"] = speaker_id.strip()

        if speaker_name is not None:
            target["speaker_name"] = speaker_name.strip()

        if role is not None and role in ["admin", "user", "guest"]:
            # Evita rebaixar o único administrador
            if target["role"] == "admin" and role != "admin":
                admins = [u for u in users if u.get("role") == "admin" and u.get("active", True)]
                if len(admins) <= 1:
                    raise ValueError("Não é possível rebaixar o único administrador do sistema.")
            target["role"] = role

        if active is not None:
            if target["role"] == "admin" and not active:
                admins = [u for u in users if u.get("role") == "admin" and u.get("active", True)]
                if len(admins) <= 1:
                    raise ValueError("Não é possível desativar o único administrador do sistema.")
            target["active"] = bool(active)

        if password and len(password.strip()) >= 4:
            pwd_hash, salt = self._hash_password(password.strip())
            target["password_hash"] = pwd_hash
            target["salt"] = salt

        self._save_users(users)

        return {
            "id": target["id"],
            "username": target["username"],
            "name": target["name"],
            "speaker_id": target.get("speaker_id", ""),
            "speaker_name": target.get("speaker_name", target["name"]),
            "role": target["role"],
            "created_at": target.get("created_at"),
            "last_login": target.get("last_login"),
            "active": target.get("active", True)
        }

    def delete_user(self, user_id: str) -> bool:
        users = self._load_users()
        target = None
        for u in users:
            if u.get("id") == user_id:
                target = u
                break

        if not target:
            raise ValueError("Usuário não encontrado.")

        if target.get("role") == "admin":
            admins = [u for u in users if u.get("role") == "admin"]
            if len(admins) <= 1:
                raise ValueError("Não é permitido excluir o único administrador do sistema.")

        users = [u for u in users if u.get("id") != user_id]
        self._save_users(users)

        # Invalida tokens do usuário excluído
        to_del = [tok for tok, sess in self._tokens.items() if sess.get("user_id") == user_id]
        for tok in to_del:
            self._tokens.pop(tok, None)
        self._save_tokens()
        return True

    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        user = self.get_user_by_username(username)
        if not user or not user.get("active", True):
            return None

        salt = user.get("salt", "")
        expected_hash = user.get("password_hash", "")
        test_hash, _ = self._hash_password(password, salt)

        if test_hash != expected_hash:
            return None

        # Atualiza last_login
        users = self._load_users()
        for u in users:
            if u.get("id") == user["id"]:
                u["last_login"] = time.strftime("%Y-%m-%d %H:%M:%S")
                break
        self._save_users(users)

        # Cria token de sessão
        token = secrets.token_hex(32)
        session_data = {
            "token": token,
            "user_id": user["id"],
            "username": user["username"],
            "name": user["name"],
            "speaker_id": user.get("speaker_id", ""),
            "speaker_name": user.get("speaker_name", user["name"]),
            "role": user.get("role", "user"),
            "created_at": time.time(),
            "expires_at": time.time() + (60 * 60 * 24 * 30) # 30 dias
        }
        self._tokens[token] = session_data
        self._save_tokens()

        return {
            "token": token,
            "user": {
                "id": user["id"],
                "username": user["username"],
                "name": user["name"],
                "speaker_id": user.get("speaker_id", ""),
                "speaker_name": user.get("speaker_name", user["name"]),
                "role": user.get("role", "user"),
                "last_login": time.strftime("%Y-%m-%d %H:%M:%S")
            }
        }

    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        if not token:
            return None
        sess = self._tokens.get(token)
        if not sess:
            return None
        if time.time() > sess.get("expires_at", 0):
            self._tokens.pop(token, None)
            self._save_tokens()
            return None
        return sess

    def revoke_token(self, token: str):
        if token in self._tokens:
            self._tokens.pop(token, None)
            self._save_tokens()
