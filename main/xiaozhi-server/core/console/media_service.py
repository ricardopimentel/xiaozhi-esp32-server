import asyncio
import json
import time
import requests
import re
from datetime import datetime, timezone
from config.logger import setup_logging

TAG = "MediaService"
logger = setup_logging()

_instance = None


def clean_media_text(s: str) -> str:
    if not s:
        return ""
    # Remove emojis e simbolos
    cleaned = re.sub(r'[\U00010000-\U0010ffff]', '', s)
    cleaned = re.sub(r'[\u2600-\u27bf]', '', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip(' -|')
    return cleaned


class MediaService:
    def __init__(self):
        self.last_sent_state = None  # None, 'playing', 'idle'
        self.last_track_id = ""
        self.last_check_time = 0.0
        self.active_media_info = None

    def _get_ha_credentials(self):
        # Tenta ler do data/.config.yaml ou config.yaml
        for cfg_path in ["data/.config.yaml", "config.yaml"]:
            try:
                import yaml
                with open(cfg_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                plugins = data.get("plugins", {})
                ha_cfg = plugins.get("home_assistant", {}) or plugins.get("hass_state", {})
                base_url = str(ha_cfg.get("base_url") or "http://homeassistant.local").rstrip("/")
                if "192.168.5.132" in base_url:
                    base_url = "http://homeassistant.local"
                api_key = ha_cfg.get("api_key")
                if base_url and api_key:
                    return base_url, api_key
            except Exception:
                pass
        return "http://homeassistant.local", ""

    def query_home_assistant_media(self):
        """Consulta media_player.home e media_player.tv no Home Assistant."""
        base_url, api_key = self._get_ha_credentials()
        if not api_key:
            return None

        entities = ["media_player.home", "media_player.tv"]
        headers = {"Authorization": f"Bearer {api_key}"}

        playing_items = []
        for eid in entities:
            try:
                r = requests.get(f"{base_url}/api/states/{eid}", headers=headers, timeout=2.5)
                if r.status_code != 200:
                    continue
                data = r.json()
                state = data.get("state", "off")
                if state in ["playing", "paused"]:
                    attrs = data.get("attributes", {})
                    raw_title = clean_media_text(attrs.get("media_title") or attrs.get("app_name") or "")
                    title = raw_title.split("|")[0].strip()
                    if not title and raw_title:
                        title = raw_title[:35].strip()
                    artist = clean_media_text(attrs.get("media_artist") or "")
                    duration = int(float(attrs.get("media_duration") or 0))
                    
                    pos = float(attrs.get("media_position") or 0)
                    pos_updated = attrs.get("media_position_updated_at")
                    if pos_updated and state == "playing":
                        try:
                            # Formato ISO com timezone
                            updated_dt = datetime.fromisoformat(pos_updated)
                            now_dt = datetime.now(timezone.utc)
                            diff = (now_dt - updated_dt).total_seconds()
                            if diff > 0:
                                pos += diff
                        except Exception:
                            pass
                    
                    is_home = ("home" in eid)
                    dev_name = "Google Home" if is_home else "TV da Sala"
                    dev_type = "speaker" if is_home else "tv"
                    
                    item = {
                        "state": state,
                        "title": title or ("Musica no " + dev_name),
                        "artist": artist,
                        "device": dev_name,
                        "device_type": dev_type,
                        "duration": duration,
                        "position": int(pos),
                        "entity_id": eid,
                    }
                    playing_items.append(item)
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro ao consultar {eid}: {e}")

        return playing_items

    async def update_robot_media_status(self, conn):
        """Envia mensagem 'media' via WebSocket para o cliente ESP32 se houver mudança."""
        if not conn or not getattr(conn, "websocket", None):
            return

        now = time.time()
        if now - self.last_check_time < 2.5:
            return
        self.last_check_time = now

        media_list = await asyncio.to_thread(self.query_home_assistant_media)
        self.active_media_info = media_list

        if media_list:
            track_ids = "|".join([f"{m['entity_id']}_{m['title']}" for m in media_list])
            should_send = (track_ids != self.last_track_id) or (self.last_sent_state != "playing")
            if not should_send and (now % 6.0 < 2.5):
                should_send = True

            if should_send:
                first = media_list[0]
                payload = {
                    "type": "media",
                    "state": "playing",
                    "title": first["title"],
                    "artist": first.get("artist", ""),
                    "device": first.get("device", "Home"),
                    "device_type": first.get("device_type", "speaker"),
                    "duration": first.get("duration", 0),
                    "position": first.get("position", 0),
                    "players": media_list,
                }
                try:
                    await conn.websocket.send(json.dumps(payload))
                    self.last_sent_state = "playing"
                    self.last_track_id = track_ids
                    names = ", ".join([f"{m['device']}: {m['title']}" for m in media_list])
                    logger.bind(tag=TAG).info(f"HUD Midia atualizado ({len(media_list)} player(s)): {names}")
                except Exception as e:
                    logger.bind(tag=TAG).debug(f"Erro ao enviar status de midia: {e}")

        elif self.last_sent_state == "playing":
            # Parou de tocar: limpa o HUD no robô
            try:
                await conn.websocket.send(json.dumps({"type": "media", "state": "idle"}))
                self.last_sent_state = "idle"
                self.last_track_id = ""
                logger.bind(tag=TAG).info("Midia parada: HUD do robo limpo.")
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro ao enviar media idle: {e}")


def get_media_service() -> MediaService:
    global _instance
    if _instance is None:
        _instance = MediaService()
    return _instance
