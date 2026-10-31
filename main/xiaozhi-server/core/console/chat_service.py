import os
import time
import json
import uuid
import threading
from config.logger import setup_logging

TAG = "ChatService"
logger = setup_logging()

class ChatService:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.chat_file = os.path.join(self.data_dir, "chat_history.json")
        self._lock = threading.Lock()
        self._init_file()

    def _init_file(self):
        with self._lock:
            if not os.path.exists(self.chat_file):
                with open(self.chat_file, "w", encoding="utf-8") as f:
                    json.dump([], f, ensure_ascii=False, indent=2)

    def _clean_text(self, text) -> str:
        if not text:
            return ""
        t = str(text).strip()
        if t.startswith("{") and t.endswith("}"):
            try:
                data = json.loads(t)
                if isinstance(data, dict) and "content" in data:
                    return str(data["content"]).strip()
            except Exception:
                pass
        return t

    def _resolve_recording_text(self, recording_id: str, rec_cache: dict = None) -> str:
        if not recording_id:
            return ""
        if rec_cache is not None and recording_id in rec_cache:
            return rec_cache[recording_id]
        try:
            rec_file = os.path.join(self.data_dir, "recordings_index.json")
            if os.path.exists(rec_file):
                with open(rec_file, "r", encoding="utf-8") as rf:
                    recordings = json.load(rf)
                    for r in recordings:
                        if rec_cache is not None and r.get("id"):
                            rec_cache[r["id"]] = (r.get("text") or "").strip()
                        if r.get("id") == recording_id:
                            return (r.get("text") or "").strip()
        except Exception as e:
            logger.bind(tag=TAG).debug(f"Erro ao buscar transcricao do recording {recording_id}: {e}")
        return ""

    def _load_chats(self):
        with self._lock:
            try:
                with open(self.chat_file, "r", encoding="utf-8") as f:
                    chats = json.load(f)
                    dirty = False
                    rec_cache = {}
                    for item in chats:
                        if not item.get("user_message") and item.get("recording_id"):
                            recovered = self._resolve_recording_text(item.get("recording_id"), rec_cache)
                            if recovered:
                                item["user_message"] = recovered
                                dirty = True
                        elif item.get("user_message"):
                            cleaned = self._clean_text(item.get("user_message"))
                            if cleaned != item["user_message"]:
                                item["user_message"] = cleaned
                                dirty = True
                    if dirty:
                        with open(self.chat_file, "w", encoding="utf-8") as f:
                            json.dump(chats, f, ensure_ascii=False, indent=2)
                    return chats
            except Exception:
                return []

    def _save_chats(self, chats):
        with self._lock:
            try:
                with open(self.chat_file, "w", encoding="utf-8") as f:
                    json.dump(chats, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro ao salvar chat history: {e}")

    def add_interaction(self, speaker: str, user_message: str, robot_response: str, recording_id: str = None, session_id: str = None, proactive_tag: str = None):
        """Registra uma interação no histórico de conversas."""
        clean_user = self._clean_text(user_message)
        clean_robot = (robot_response or "").strip()

        # Se user_message for vazio mas foi fornecido recording_id, tenta recuperar a transcrição
        if not clean_user and recording_id:
            clean_user = self._resolve_recording_text(recording_id)

        if not clean_user and not clean_robot:
            return

        speaker_name = (speaker or "Desconhecido").strip()
        if not speaker_name or speaker_name in ["未知用户", "未知说话人", "None", "null"]:
            speaker_name = "Desconhecido"

        now = time.time()
        interaction = {
            "id": f"chat_{int(now * 1000)}_{uuid.uuid4().hex[:6]}",
            "timestamp": int(now * 1000),
            "date": time.strftime("%d/%m/%Y"),
            "time": time.strftime("%H:%M"),
            "speaker": speaker_name,
            "user_message": clean_user,
            "robot_response": clean_robot,
            "recording_id": recording_id,
            "session_id": session_id,
            "proactive_tag": proactive_tag
        }

        chats = self._load_chats()
        chats.append(interaction)

        # Mantém até 2.000 mensagens no histórico
        if len(chats) > 2000:
            chats = chats[-2000:]

        self._save_chats(chats)
        logger.bind(tag=TAG).info(f"Conversa registrada para '{speaker_name}': {(clean_user or clean_robot)[:30]}...")

    def get_contacts(self):
        """Retorna lista de pessoas/locutores com resumo da última mensagem (estilo WhatsApp)."""
        chats = self._load_chats()
        contacts_dict = {}

        for item in chats:
            spk = item.get("speaker", "Desconhecido")
            if spk not in contacts_dict:
                contacts_dict[spk] = {
                    "speaker": spk,
                    "last_message": item.get("robot_response") or item.get("user_message") or "",
                    "last_time": item.get("time", ""),
                    "last_date": item.get("date", ""),
                    "timestamp": item.get("timestamp", 0),
                    "total_messages": 0
                }
            contacts_dict[spk]["total_messages"] += 1
            if item.get("timestamp", 0) >= contacts_dict[spk]["timestamp"]:
                contacts_dict[spk]["last_message"] = item.get("robot_response") or item.get("user_message") or ""
                contacts_dict[spk]["last_time"] = item.get("time", "")
                contacts_dict[spk]["last_date"] = item.get("date", "")
                contacts_dict[spk]["timestamp"] = item.get("timestamp", 0)

        # Ordena contatos pelo horário da última mensagem (mais recente primeiro)
        contacts = list(contacts_dict.values())
        contacts.sort(key=lambda x: x["timestamp"], reverse=True)
        return contacts

    def get_messages_by_speaker(self, speaker: str):
        """Retorna todas as mensagens da pessoa formatadas em sequência cronológica."""
        chats = self._load_chats()
        target = (speaker or "").strip().lower()
        messages = []

        for item in chats:
            if item.get("speaker", "").strip().lower() == target:
                user_msg = self._clean_text(item.get("user_message"))
                if not user_msg and item.get("recording_id"):
                    user_msg = self._resolve_recording_text(item.get("recording_id"))

                # Mensagem do usuário
                if user_msg:
                    messages.append({
                        "id": f"{item['id']}_u",
                        "sender": "user",
                        "speaker": item.get("speaker"),
                        "text": user_msg,
                        "time": item.get("time"),
                        "date": item.get("date"),
                        "timestamp": item.get("timestamp"),
                        "recording_id": item.get("recording_id")
                    })
                # Resposta do robô
                if item.get("robot_response"):
                    messages.append({
                        "id": f"{item['id']}_r",
                        "sender": "robot",
                        "speaker": "Robô XiaoZhi",
                        "text": item.get("robot_response"),
                        "time": item.get("time"),
                        "date": item.get("date"),
                        "timestamp": item.get("timestamp") + 1,
                        "recording_id": None,
                        "proactive_tag": item.get("proactive_tag")
                    })

        return messages

    def clear_speaker_chat(self, speaker: str):
        """Limpa o histórico de mensagens de uma pessoa."""
        chats = self._load_chats()
        target = (speaker or "").strip().lower()
        filtered = [c for c in chats if c.get("speaker", "").strip().lower() != target]
        self._save_chats(filtered)
        return True

    def rename_speaker_chat(self, old_speaker: str, new_speaker: str):
        """Renomeia conversas (ex: de 'Desconhecido' para o nome da pessoa)."""
        chats = self._load_chats()
        old_target = (old_speaker or "").strip().lower()
        clean_new = (new_speaker or "").strip()
        updated_count = 0

        for c in chats:
            if c.get("speaker", "").strip().lower() == old_target:
                c["speaker"] = clean_new
                updated_count += 1

        if updated_count > 0:
            self._save_chats(chats)
        return updated_count

# Instância Singleton compartilhada
_chat_service_instance = None

def get_chat_service(data_dir: str = None):
    global _chat_service_instance
    if _chat_service_instance is None:
        if data_dir is None:
            from config.config_loader import get_project_dir
            data_dir = os.path.join(get_project_dir(), "data")
        _chat_service_instance = ChatService(data_dir)
    return _chat_service_instance
