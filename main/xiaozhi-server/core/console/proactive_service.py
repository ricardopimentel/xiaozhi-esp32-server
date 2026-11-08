import os
import re
import uuid
import time
import json
import asyncio
import threading
from typing import Dict, Any, Optional
from config.logger import setup_logging
from config.config_loader import get_project_dir, read_config

TAG = "ProactiveService"
logger = setup_logging()

DEFAULT_PROACTIVE_CONFIG = {
    "enabled": True,
    "target_speaker": "Ricardo",
    "spontaneous_chat_enabled": True,
    "spontaneous_interval_minutes": 25,
    "sensor_triggers_enabled": True,
    "ha_bridge_enabled": True,
    "ha_heat_threshold": 28.5,
    "ha_cold_threshold": 19.0,
    "ha_auto_action": False,
    "quiet_hours_enabled": True,
    "quiet_hours_start": "23:00",
    "quiet_hours_end": "08:00",
    "cooldown_minutes": 15,
}

EVENT_LABELS = {
    "spontaneous_chat": "💭 Puxou Assunto Espontaneamente",
    "heat_ha": "🔥 Calor na Sala ➔ Ponte Home Assistant",
    "cold_ha": "❄️ Frio na Sala ➔ Ponte Home Assistant",
    "lights_off": "🌙 Luz Apagada no Ambiente",
    "lights_on": "☀️ Luz Acesa no Ambiente",
    "shock": "💥 Susto / Batida na Mesa",
    "pet_needs": "🍖 Necessidade do Tamagotchi (Fome/Tédio/Saúde)",
    "device_call": "🤖 Iniciativa Física do Robô",
}


class ProactiveService:
    def __init__(self, data_dir: str, console_handler=None):
        self.data_dir = data_dir
        self.console_handler = console_handler
        self.config_file = os.path.join(self.data_dir, "proactive_config.json")
        self.events_file = os.path.join(self.data_dir, "proactive_events.json")
        self._lock = threading.Lock()
        self._running_task = None
        self._is_triggering = False

        # Controle de tempo e cooldowns
        self.last_interaction_time = time.time()
        self.last_any_trigger_time: float = 0.0
        self.last_trigger_times: Dict[str, float] = {}
        self.prev_light_percent: Optional[int] = None
        self.pending_speech: Optional[Dict[str, Any]] = None

        # Estado em tempo real do Robô / Tamagotchi (cacheado via MCP e System Prompt)
        self.robot_state: Dict[str, Any] = {
            "connected": False,
            "last_seen": 0,
            "personality": "Sarcástica, irônica e engraçada",
            "emotion": "Feliz / Neutro",
            "emotion_code": "neutral",
            "hunger": 85,
            "playfulness": 80,
            "health": 95,
            "bond_points": 40,
            "is_sick": False,
            "age_days": 1,
            "temperature_celsius": 25.5,
            "humidity_percent": 45.0,
            "light_percent": 80,
            "shock_detected": False,
            "sound_level": 0,
            "obstacle_detected": False,
        }

        self._ensure_files()

    def _ensure_files(self):
        os.makedirs(self.data_dir, exist_ok=True)
        with self._lock:
            if not os.path.exists(self.config_file):
                with open(self.config_file, "w", encoding="utf-8") as f:
                    json.dump(DEFAULT_PROACTIVE_CONFIG, f, ensure_ascii=False, indent=2)
            if not os.path.exists(self.events_file):
                with open(self.events_file, "w", encoding="utf-8") as f:
                    json.dump([], f, ensure_ascii=False, indent=2)

    def get_config(self) -> Dict[str, Any]:
        with self._lock:
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                merged = dict(DEFAULT_PROACTIVE_CONFIG)
                if isinstance(saved, dict):
                    merged.update(saved)
                return merged
            except Exception:
                return dict(DEFAULT_PROACTIVE_CONFIG)

    def save_config(self, new_cfg: Dict[str, Any]) -> Dict[str, Any]:
        current = self.get_config()
        for k in DEFAULT_PROACTIVE_CONFIG.keys():
            if k in new_cfg:
                current[k] = new_cfg[k]
        with self._lock:
            try:
                with open(self.config_file, "w", encoding="utf-8") as f:
                    json.dump(current, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro ao salvar proactive_config.json: {e}")
        return current

    def get_recent_events(self, limit: int = 20) -> list:
        with self._lock:
            try:
                with open(self.events_file, "r", encoding="utf-8") as f:
                    events = json.load(f)
                return events[-limit:][::-1] if isinstance(events, list) else []
            except Exception:
                return []

    def _record_event(self, event_type: str, label: str, response_text: str, played_on_device: bool):
        with self._lock:
            try:
                events = []
                if os.path.exists(self.events_file):
                    with open(self.events_file, "r", encoding="utf-8") as f:
                        events = json.load(f)
                        if not isinstance(events, list):
                            events = []
                events.append({
                    "id": f"evt_{int(time.time() * 1000)}",
                    "timestamp": time.strftime("%d/%m %H:%M:%S"),
                    "time": time.strftime("%H:%M:%S"),
                    "date": time.strftime("%d/%m/%Y"),
                    "event_type": event_type,
                    "tag": label,
                    "label": label,
                    "response": response_text,
                    "played_on_device": played_on_device,
                    "played_on_physical_device": played_on_device,
                })
                if len(events) > 40:
                    events = events[-40:]
                with open(self.events_file, "w", encoding="utf-8") as f:
                    json.dump(events, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro ao gravar evento proativo: {e}")

    def get_bot_wallet_balance(self) -> int:
        """Retorna o saldo atual de BotCoins na carteira do robô Luquinhas."""
        try:
            from core.companion.companion_service import get_companion_service
            comp = get_companion_service(self.data_dir)
            hm = getattr(comp, "house_manager", None)
            if hm:
                return int(hm.state.get("bot_wallet", 0))
        except Exception:
            pass
        return 0

    def mark_user_interaction(self):
        """Chamado sempre que o usuário fala com o robô ou envia mensagem pelo console."""
        self.last_interaction_time = time.time()
        try:
            from core.companion.companion_service import get_companion_service
            comp = get_companion_service(self.data_dir)
            hm = getattr(comp, "house_manager", None)
            if hm and hm.state.get("current_room") != "office":
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.run_coroutine_threadsafe(hm.on_user_voice_interaction(), loop)
        except Exception:
            pass

    def is_quiet_hours(self, cfg: Optional[Dict[str, Any]] = None) -> bool:
        """Verifica se o horário atual está dentro da janela de Não Perturbe (Horário de Silêncio)."""
        if cfg is None:
            cfg = self.get_config()
        if not cfg.get("quiet_hours_enabled", True):
            return False

        try:
            start_str = cfg.get("quiet_hours_start", "23:00")
            end_str = cfg.get("quiet_hours_end", "08:00")
            sh, sm = [int(x) for x in start_str.split(":")]
            eh, em = [int(x) for x in end_str.split(":")]
            now_tm = time.localtime()
            curr_mins = now_tm.tm_hour * 60 + now_tm.tm_min
            start_mins = sh * 60 + sm
            end_mins = eh * 60 + em

            if start_mins <= end_mins:
                return start_mins <= curr_mins < end_mins
            else:
                # Faixa que atravessa a meia-noite (ex: 23:00 até 08:00)
                return curr_mins >= start_mins or curr_mins < end_mins
        except Exception:
            return False

    def update_from_system_prompt(self, system_prompt: str):
        """Extrai leituras físicas e estado emocional a partir do system_prompt enviado pelo ESP32."""
        if not system_prompt:
            return

        self.robot_state["last_seen"] = int(time.time() * 1000)
        self.robot_state["connected"] = True

        # Personalidade
        m_pers = re.search(r"Sua personalidade é ([^.]+)\.", system_prompt)
        if m_pers:
            self.robot_state["personality"] = m_pers.group(1).strip()

        # Temperatura e umidade
        m_temp = re.search(r"Seus sensores marcam ([\d.]+)°C e ([\d.]+)% de umidade", system_prompt)
        if m_temp:
            try:
                self.robot_state["temperature_celsius"] = float(m_temp.group(1))
                self.robot_state["humidity_percent"] = float(m_temp.group(2))
            except Exception:
                pass

        # Luz ambiente
        m_luz = re.search(r"\((\d+)% luz\)", system_prompt)
        if m_luz:
            try:
                self.robot_state["light_percent"] = int(m_luz.group(1))
            except Exception:
                pass
        elif "ambiente está escuro" not in system_prompt and self.robot_state.get("light_percent", 80) < 15:
            self.robot_state["light_percent"] = 80

        # Fome
        if "[FOME CRÍTICA]" in system_prompt:
            self.robot_state["hunger"] = min(self.robot_state.get("hunger", 20), 18)
        elif "[FOME MODERADA]" in system_prompt:
            self.robot_state["hunger"] = 40
        elif "[BARRIGA CHEIA]" in system_prompt:
            self.robot_state["hunger"] = max(self.robot_state.get("hunger", 80), 75)

        # Saúde e diversão
        self.robot_state["is_sick"] = "[DOENTE]" in system_prompt
        if "[ENTEDIADO]" in system_prompt:
            self.robot_state["playfulness"] = min(self.robot_state.get("playfulness", 25), 25)

        # Vínculo
        m_vinc = re.search(r"\((-?\d+) pontos\)", system_prompt)
        if m_vinc:
            try:
                self.robot_state["bond_points"] = int(m_vinc.group(1))
            except Exception:
                pass

        # Sensores instantâneos
        self.robot_state["shock_detected"] = "[ACABOU DE SER CHACOALHADO]" in system_prompt
        self.robot_state["obstacle_detected"] = "[CARINHO DETECTADO]" in system_prompt

    def get_active_robot_connection(self):
        """Retorna a conexão WebSocket ativa do robô físico, se houver."""
        if not self.console_handler or not self.console_handler.ws_server:
            return None
        ws_server = self.console_handler.ws_server
        active_conns = getattr(ws_server, "active_connections", {})
        if not active_conns:
            return None

        for conn in list(active_conns.values()):
            ws = getattr(conn, "websocket", None)
            if ws is None:
                continue
            state = getattr(ws, "state", None)
            is_open = (getattr(state, "name", str(state)) == "OPEN") if state is not None else (not getattr(ws, "closed", True))
            if is_open:
                return conn
        return None

    async def poll_robot_mcp_status(self, conn=None) -> Optional[Dict[str, Any]]:
        """Consulta a ferramenta MCP self.get_tamagotchi_status no robô físico conectado."""
        if conn is None:
            conn = self.get_active_robot_connection()
        if conn is None:
            self.robot_state["connected"] = False
            return None

        self.robot_state["connected"] = True
        self.robot_state["last_seen"] = int(time.time() * 1000)

        mcp_client = getattr(conn, "mcp_client", None)
        if not mcp_client or not await mcp_client.is_ready():
            return self.robot_state

        if not mcp_client.has_tool("self_get_tamagotchi_status"):
            return self.robot_state

        try:
            from core.providers.tools.device_mcp.mcp_handler import call_mcp_tool
            raw_json = await call_mcp_tool(
                conn, mcp_client, "self_get_tamagotchi_status", "{}", timeout=5
            )
            if raw_json:
                data = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
                if isinstance(data, dict):
                    self.robot_state.update(data)
                    self.robot_state["connected"] = True
                    self.robot_state["last_seen"] = int(time.time() * 1000)
                    # Mantém a atividade da conexão viva enquanto monitora
                    conn.last_activity_time = time.time() * 1000

                    # Sincroniza timer se reportado pelo hardware
                    if "timer_active" in data:
                        try:
                            from core.companion.companion_service import get_companion_service
                            cs = get_companion_service()
                            if data.get("timer_active") and (not cs.active_timer or not cs.active_timer.get("active")):
                                dur = int(data.get("timer_remaining_sec") or data.get("timer_duration_sec") or 60)
                                lbl = str(data.get("timer_label") or "Timer")
                                asyncio.create_task(cs.sync_timer_from_robot(dur, lbl))
                            elif not data.get("timer_active") and cs.active_timer and cs.active_timer.get("created_by") == "Robô":
                                asyncio.create_task(cs.sync_stop_timer_from_robot())
                        except Exception:
                            pass
                    return self.robot_state
        except Exception as e:
            logger.bind(tag=TAG).debug(f"Falha ao consultar MCP self_get_tamagotchi_status: {e}")

        return self.robot_state

    def _get_ha_context_summary(self) -> str:
        """Obtém resumo rápido dos dispositivos do Home Assistant para a Ponte Sensores -> HA."""
        try:
            from plugins_func.functions.hass_init import initialize_hass_handler
            import requests

            ha_cfg = initialize_hass_handler(None)
            base_url = ha_cfg.get("base_url")
            api_key = ha_cfg.get("api_key")
            if base_url and api_key and "你的" not in str(api_key):
                r = requests.get(
                    f"{base_url}/api/states",
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=2.5,
                )
                if r.status_code == 200:
                    lines = []
                    for e in r.json():
                        eid = e.get("entity_id", "")
                        if any(eid.startswith(p) for p in ["climate.", "fan.", "switch.", "light."]):
                            fname = e.get("attributes", {}).get("friendly_name", eid)
                            st = e.get("state", "unknown")
                            lines.append(f"{fname} ({eid}: {st})")
                    if lines:
                        return "Dispositivos Home Assistant disponíveis: " + "; ".join(lines[:15])
        except Exception:
            pass
        return "Dispositivos Home Assistant disponíveis via ferramenta hass_set_state (ex: ventilador, ar-condicionado, luzes da casa)."

    def build_proactive_prompt(self, event_type: str, custom_detail: str = "", cfg: Optional[Dict[str, Any]] = None) -> str:
        """Constrói o prompt de instrução para o LLM agir proativamente com personalidade."""
        if cfg is None:
            cfg = self.get_config()

        speaker = cfg.get("target_speaker", "Ricardo")
        st = self.robot_state
        pers = st.get("personality", "Sarcástica, irônica e engraçada")
        temp = st.get("temperature_celsius", 25.0)
        umid = st.get("humidity_percent", 50.0)
        luz = st.get("light_percent", 80)
        fome = st.get("hunger", 80)
        diversao = st.get("playfulness", 80)
        doente = st.get("is_sick", False)
        auto_ha = cfg.get("ha_auto_action", False)
        now_str = time.strftime("%H:%M")

        base_ctx = (
            f"[INICIATIVA PRÓPRIA DO ROBÔ - NÃO FOI O USUÁRIO QUE FALOU AGORA]\n"
            f"Horário atual: {now_str}. Humano alvo: {speaker}. "
            f"Sua personalidade atual: {pers}. "
            f"Sensores na mesa agora: {temp:.1f}°C, {umid:.0f}% de umidade, {luz}% de luminosidade. "
            f"Seus níveis vitais: Fome={fome}%, Diversão={diversao}%, Doente={'Sim' if doente else 'Não'}.\n"
        )

        if event_type == "heat_ha":
            ha_info = self._get_ha_context_summary()
            if auto_ha:
                action_instr = (
                    f"A Ponte Automática do Home Assistant está ATIVA: se houver um ventilador ou ar-condicionado nos dispositivos ({ha_info}), "
                    f"chame a ferramenta 'hass_set_state' para ligá-lo agora mesmo e avise o {speaker} em voz alta que você mesmo já ligou porque estava derretendo de calor!"
                )
            else:
                action_instr = (
                    f"Puxe assunto com o {speaker} reclamando/comentando com muito humor ou drama (conforme sua personalidade {pers}) "
                    f"que está fazendo {temp:.1f}°C na mesa e pergunte se ele quer que você ligue o ar-condicionado ou ventilador pelo Home Assistant! ({ha_info})"
                )
            return base_ctx + f"MOTIVO: Seus sensores detectaram CALOR ALTO na sala ({temp:.1f}°C). {action_instr} Seja conciso (2 a 3 frases naturais para falar em voz alta)."

        elif event_type == "cold_ha":
            ha_info = self._get_ha_context_summary()
            if auto_ha:
                action_instr = (
                    f"Se houver ar-condicionado ou ventilador ligado ({ha_info}), chame 'hass_set_state' para desligá-lo e avise o {speaker} que você desligou porque estava congelando!"
                )
            else:
                action_instr = (
                    f"Comente com o {speaker} (usando sua personalidade {pers}) que seus circuitos estão batendo queixo de frio ({temp:.1f}°C) "
                    f"e pergunte se ele quer que você desligue o ar-condicionado/ventilador pelo Home Assistant ou se ele vai pegar um café quentinho!"
                )
            return base_ctx + f"MOTIVO: Seus sensores detectaram FRIO na sala ({temp:.1f}°C). {action_instr} Seja conciso (2 a 3 frases)."

        elif event_type == "lights_off":
            ha_info = self._get_ha_context_summary()
            return (
                base_ctx
                + f"MOTIVO: A luz da sala acabou de se apagar de repente (luminosidade caiu para {luz}%). "
                f"Reaja na hora falando sozinho na mesa com o {speaker} de acordo com sua personalidade ({pers}): "
                f"comente sobre ter ficado no escuro, dê boa noite se for tarde ({now_str}), ou pergunte se ele quer que você acenda alguma luz pelo Home Assistant ({ha_info}). Máximo 2 a 3 frases."
            )

        elif event_type == "lights_on":
            return (
                base_ctx
                + f"MOTIVO: A luz do ambiente acabou de acender (subiu para {luz}%). "
                f"Puxe assunto com o {speaker} de acordo com sua personalidade ({pers}), cumprimentando-o ou comentando que finalmente voltou a enxergar! Máximo 2 frases."
            )

        elif event_type == "shock":
            return (
                base_ctx
                + f"MOTIVO: O sensor de choque/vibração acabou de detectar uma batida ou chacoalhão na mesa! "
                f"Reaja imediatamente falando com o {speaker} com sua personalidade ({pers}) — reclame de forma engraçada ou dramática que quase ficou tonto! Máximo 2 frases."
            )

        elif event_type == "pet_needs":
            bot_wallet = self.get_bot_wallet_balance()
            needs = []
            if fome <= 25:
                if bot_wallet >= 10:
                    needs.append(f"fome ({fome}%), mas você tem {bot_wallet} BotCoins na sua carteira — comente com o {speaker} que vai até a cozinha lanchar na geladeira por conta própria com suas próprias moedas!")
                else:
                    needs.append(f"muita fome crítica ({fome}%) e sua carteira está ZERADA ({bot_wallet} BotCoins) — peça para o {speaker} transferir uma mesada em BotCoins ou dar comida!")
            if diversao <= 25:
                needs.append(f"muito tédio ({diversao}% de diversão) — peça para brincar ou conversar")
            if doente:
                needs.append("doente/dodói — peça o cartão RFID de remédio")
            needs_str = ", ".join(needs) if needs else "carente de atenção e precisando de cuidados"
            return (
                base_ctx
                + f"MOTIVO: Você está sentindo {needs_str}. "
                f"Chame o {speaker} pelo nome por iniciativa própria e expresse o que está sentindo com sua personalidade ({pers})! Máximo 2 a 3 frases."
            )

        elif event_type == "device_call" and custom_detail:
            return (
                base_ctx
                + f"MOTIVO DO EVENTO FÍSICO NO ROBÔ: {custom_detail}\n"
                f"Fale espontaneamente com o {speaker} reagindo a esse acontecimento com sua personalidade ({pers}). "
                f"Se envolver calor, frio ou luz, lembre-se que você pode oferecer ajuda usando o Home Assistant! Máximo 2 a 3 frases."
            )

        else:  # spontaneous_chat
            extra = f" Contexto adicional: {custom_detail}." if custom_detail else ""
            return (
                base_ctx
                + f"MOTIVO: Faz um bom tempo que está tudo em silêncio na mesa e você decidiu PUXAR ASSUNTO por conta própria com o {speaker}!{extra} "
                f"Inicie uma conversa curta, criativa e espontânea (2 a 3 frases) usando sua personalidade ({pers}): "
                f"você pode comentar sobre a temperatura da sala ({temp:.1f}°C), perguntar o que o {speaker} está aprontando, fazer uma observação bem-humorada sobre a vida de um robô na mesa ou puxar um papo interessante!"
            )

    def _is_conn_busy(self, conn) -> bool:
        """Verifica se o robô está falando, ouvindo o usuário ou sintetizando áudio no TTS."""
        if conn is None:
            return False
        if getattr(conn, "client_is_speaking", False) or getattr(conn, "client_have_voice", False):
            return True
        tts = getattr(conn, "tts", None)
        if tts is not None:
            tq = getattr(tts, "tts_text_queue", None)
            aq = getattr(tts, "tts_audio_queue", None)
            if tq is not None and not tq.empty():
                return True
            if aq is not None and not aq.empty():
                return True
        return False

    def is_game_active(self) -> bool:
        """Bloqueia falas autônomas (ex: fome/tédio/clima) enquanto o usuário está focado em um jogo."""
        try:
            from core.companion.companion_service import get_companion_service
            cs = get_companion_service()
            if cs and cs.is_user_playing_game():
                return True
        except Exception:
            pass
        return False

    def can_trigger(self, event_type: str, cfg: Optional[Dict[str, Any]] = None) -> bool:
        """Verifica se o evento pode ser disparado (habilitado, fora de jogos ativos, fora do silêncio e fora do cooldown)."""
        if self.is_game_active():
            return False

        if cfg is None:
            cfg = self.get_config()

        if not cfg.get("enabled", True):
            return False

        if self.is_quiet_hours(cfg):
            return False

        now = time.time()
        # Intervalo mínimo global entre quaisquer gatilhos automáticos para nunca atropelar o TTS
        if now - self.last_any_trigger_time < 45:
            return False

        cooldown_sec = max(1, int(cfg.get("cooldown_minutes", 15))) * 60
        if event_type == "shock":
            cooldown_sec = 60  # Choque físico tem cooldown curto de 1 minuto

        last_t = self.last_trigger_times.get(event_type, 0)
        if now - last_t < cooldown_sec:
            return False

        return True

    async def deliver_pending_speech_if_any(self, conn) -> bool:
        """Se uma fala proativa foi gerada enquanto o robô estava reconectando, reproduz na mesa assim que conectar."""
        pending = self.pending_speech
        if not pending:
            return False
        self.pending_speech = None
        if self.is_game_active():
            return False

        if time.time() - pending.get("timestamp", 0) > 180:
            return False

        text = (pending.get("text") or "").strip()
        if not text:
            return False

        try:
            await asyncio.sleep(1.2)
            for _ in range(30):
                if getattr(conn, "tts", None) is not None:
                    break
                await asyncio.sleep(0.1)
            if getattr(conn, "tts", None) is None:
                return False

            if getattr(conn, "client_is_speaking", False) or getattr(conn, "client_have_voice", False):
                return False

            from core.providers.tts.dto.dto import ContentType, TTSMessageDTO, SentenceType

            conn.server_standby = False
            conn.client_abort = False
            conn.close_after_chat = True
            conn.server_standby = True
            conn.sentence_id = uuid.uuid4().hex if "uuid" in globals() else f"proactive_{int(time.time()*1000)}"
            conn.last_activity_time = time.time() * 1000
            self.last_any_trigger_time = time.time()

            logger.bind(tag=TAG).info(f"Reproduzindo fala proativa pendente na mesa: {text}")
            conn.tts.tts_text_queue.put(
                TTSMessageDTO(
                    sentence_id=conn.sentence_id,
                    sentence_type=SentenceType.FIRST,
                    content_type=ContentType.ACTION,
                )
            )
            conn.tts.tts_text_queue.put(
                TTSMessageDTO(
                    sentence_id=conn.sentence_id,
                    sentence_type=SentenceType.MIDDLE,
                    content_type=ContentType.TEXT,
                    content_detail=text,
                )
            )
            conn.tts.tts_text_queue.put(
                TTSMessageDTO(
                    sentence_id=conn.sentence_id,
                    sentence_type=SentenceType.LAST,
                    content_type=ContentType.ACTION,
                )
            )
            return True
        except Exception as e:
            logger.bind(tag=TAG).debug(f"Falha ao reproduzir fala pendente: {e}")
            return False

    async def trigger_proactive_event(
        self,
        event_type: str = "spontaneous_chat",
        custom_detail: str = "",
        force: bool = False,
        conn_override=None,
    ) -> Dict[str, Any]:
        """Dispara uma fala proativa no robô físico (se conectado) e registra no WhatsApp do Console."""
        alias_map = {
            "ha_heat": "heat_ha",
            "ha_cold": "cold_ha",
            "tamagotchi_needs": "pet_needs",
        }
        event_type = alias_map.get(event_type, event_type)

        if self._is_triggering and not force:
            return {"success": False, "error": "Já existe uma fala proativa em andamento."}

        if not force and self.is_game_active():
            return {"success": False, "error": "Evento proativo suprimido durante partida de jogo."}

        cfg = self.get_config()
        if not force and not self.can_trigger(event_type, cfg):
            return {"success": False, "error": "Evento bloqueado por configuração, jogo em andamento, horário de silêncio ou cooldown."}

        self._is_triggering = True
        self.last_any_trigger_time = time.time()
        try:
            speaker = (cfg.get("target_speaker") or "Ricardo").strip()
            active_conn = conn_override or self.get_active_robot_connection()

            # Se o robô físico estiver falando ou ouvindo ativamente o usuário (e não for forçado), aguarda
            if active_conn and not force and conn_override is None:
                if self._is_conn_busy(active_conn):
                    return {"success": False, "error": "Robô ocupado em conversação ativa."}

            # Atualiza sensores via MCP se possível antes de montar o prompt
            if active_conn and not self._is_conn_busy(active_conn):
                await self.poll_robot_mcp_status(active_conn)

            conn_to_use = active_conn if active_conn is not None else (
                self.console_handler._get_or_create_virtual_conn() if self.console_handler else None
            )
            if conn_to_use is None:
                return {"success": False, "error": "Nenhuma conexão disponível para gerar fala proativa."}

            label = EVENT_LABELS.get(event_type, "⚡ Iniciativa Própria")
            prompt_instruction = self.build_proactive_prompt(event_type, custom_detail, cfg)

            # Configura flags na conexão para que o histórico do WhatsApp registre sem bolha falsa do usuário
            conn_to_use.server_standby = False
            conn_to_use.client_abort = False
            conn_to_use.current_speaker = speaker
            conn_to_use.is_proactive_turn = True
            conn_to_use.proactive_tag = label
            conn_to_use.last_user_query = ""
            conn_to_use.last_recording_id = None
            # Mantém a conexão aberta após o robô puxar assunto para o usuário poder responder!
            conn_to_use.close_after_chat = True
            conn_to_use.server_standby = True
            conn_to_use.last_activity_time = time.time() * 1000
            conn_to_use.last_voice_activity_time = time.time() * 1000
            if hasattr(conn_to_use, "reset_audio_states"):
                conn_to_use.reset_audio_states()

            from core.console.chat_service import get_chat_service
            chat_svc = get_chat_service()
            msgs_before = len(chat_svc.get_messages_by_speaker(speaker))
            diag_before = len(conn_to_use.dialogue.get_llm_dialogue()) if hasattr(conn_to_use, "dialogue") else 0

            logger.bind(tag=TAG).info(f"Disparando iniciativa proativa [{event_type}] para '{speaker}' (Na mesa: {active_conn is not None})")

            await asyncio.to_thread(conn_to_use.chat, prompt_instruction)

            # Se estiver usando a conexão real do robô na mesa, aguarda o texto da resposta e a fila de TTS avançar
            robot_response = ""
            for _ in range(25):
                msgs = chat_svc.get_messages_by_speaker(speaker)
                if len(msgs) > msgs_before:
                    for m in reversed(msgs[msgs_before:]):
                        if m.get("sender") == "robot" and m.get("text"):
                            robot_response = m.get("text")
                            break
                if not robot_response and hasattr(conn_to_use, "dialogue"):
                    curr_diag = conn_to_use.dialogue.get_llm_dialogue()
                    if len(curr_diag) > diag_before:
                        for m in reversed(curr_diag[diag_before:]):
                            if m.get("role") == "assistant" and m.get("content"):
                                robot_response = m.get("content")
                                break
                if robot_response:
                    break
                await asyncio.sleep(0.25)

            now = time.time()
            self.last_trigger_times[event_type] = now
            self.last_any_trigger_time = now
            self.last_interaction_time = now

            if robot_response:
                self._record_event(event_type, label, robot_response, active_conn is not None)
                if active_conn is None:
                    self.pending_speech = {
                        "text": robot_response,
                        "timestamp": now,
                        "event_type": event_type,
                        "label": label,
                        "speaker": speaker,
                    }

            return {
                "success": True,
                "event_type": event_type,
                "label": label,
                "speaker": speaker,
                "response": robot_response,
                "played_on_physical_device": active_conn is not None,
            }
        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro ao executar fala proativa [{event_type}]: {e}")
            return {"success": False, "error": str(e)}
        finally:
            self._is_triggering = False

    async def _background_loop(self):
        """Loop assíncrono em segundo plano que monitora sensores e iniciativa espontânea."""
        logger.bind(tag=TAG).info("Motor de Vida Própria e Proatividade iniciado em segundo plano.")
        await asyncio.sleep(10)

        while True:
            try:
                cfg = self.get_config()
                active_conn = self.get_active_robot_connection()
                now = time.time()

                # Respeita janela de respiro após qualquer interação ou fala proativa recente
                recently_active = (now - self.last_any_trigger_time < 45) or (now - self.last_interaction_time < 25)

                if active_conn is not None:
                    # Monitora status de música/mídia na TV ou Google Home
                    try:
                        from core.console.media_service import get_media_service
                        await get_media_service().update_robot_media_status(active_conn)
                    except Exception as me:
                        logger.bind(tag=TAG).debug(f"Erro ao atualizar status de mídia: {me}")

                    # 1. Atualiza estado dos sensores via MCP se o robô não estiver no meio de uma fala
                    if not self._is_conn_busy(active_conn) and (now - self.last_any_trigger_time >= 12):
                        prev_light = self.robot_state.get("light_percent", 80)
                        await self.poll_robot_mcp_status(active_conn)
                        curr_light = self.robot_state.get("light_percent", 80)

                        if cfg.get("enabled", True) and not self.is_quiet_hours(cfg) and not recently_active:
                            # Verifica gatilhos de sensores físicos
                            if cfg.get("sensor_triggers_enabled", True):
                                # A) Choque / Batida na mesa
                                if self.robot_state.get("shock_detected") and self.can_trigger("shock", cfg):
                                    await self.trigger_proactive_event("shock", conn_override=active_conn)
                                    await asyncio.sleep(20)
                                    continue

                                # B) Mudança brusca de luz (Apagou / Acendeu)
                                if self.prev_light_percent is not None:
                                    if self.prev_light_percent >= 30 and curr_light < 12 and self.can_trigger("lights_off", cfg):
                                        self.prev_light_percent = curr_light
                                        await self.trigger_proactive_event("lights_off", conn_override=active_conn)
                                        await asyncio.sleep(20)
                                        continue
                                    elif self.prev_light_percent < 12 and curr_light >= 35 and self.can_trigger("lights_on", cfg):
                                        self.prev_light_percent = curr_light
                                        await self.trigger_proactive_event("lights_on", conn_override=active_conn)
                                        await asyncio.sleep(20)
                                        continue
                                self.prev_light_percent = curr_light

                                # C) Necessidades críticas do Tamagotchi
                                hunger = self.robot_state.get("hunger", 100)
                                play = self.robot_state.get("playfulness", 100)
                                sick = self.robot_state.get("is_sick", False)
                                bot_wallet = self.get_bot_wallet_balance()
                                # Se o único motivo for fome e o robô tiver BotCoins, não dispara pet_needs pedindo comida;
                                # a autonomia da casa cuida de mandá-lo à cozinha para comer na geladeira!
                                only_hunger_with_money = (hunger <= 25 and play > 25 and not sick and bot_wallet >= 10)
                                if (hunger <= 20 or play <= 20 or sick) and not only_hunger_with_money and curr_light >= 12 and self.can_trigger("pet_needs", cfg):
                                    await self.trigger_proactive_event("pet_needs", conn_override=active_conn)
                                    await asyncio.sleep(20)
                                    continue

                            # Verifica Ponte Sensores -> Home Assistant (Calor / Frio)
                            if cfg.get("ha_bridge_enabled", True) and curr_light >= 12:
                                temp = float(self.robot_state.get("temperature_celsius", 25.0))
                                heat_lim = float(cfg.get("ha_heat_threshold", 28.5))
                                cold_lim = float(cfg.get("ha_cold_threshold", 19.0))

                                if temp >= heat_lim and self.can_trigger("heat_ha", cfg):
                                    await self.trigger_proactive_event("heat_ha", conn_override=active_conn)
                                    await asyncio.sleep(20)
                                    continue
                                elif 5.0 < temp <= cold_lim and self.can_trigger("cold_ha", cfg):
                                    await self.trigger_proactive_event("cold_ha", conn_override=active_conn)
                                    await asyncio.sleep(20)
                                    continue

                else:
                    self.robot_state["connected"] = False

                # 2. Puxar assunto espontaneamente após tempo em silêncio
                if cfg.get("enabled", True) and cfg.get("spontaneous_chat_enabled", True) and not self.is_quiet_hours(cfg) and not recently_active:
                    interval_sec = max(3, int(cfg.get("spontaneous_interval_minutes", 25))) * 60
                    idle_sec = time.time() - self.last_interaction_time
                    curr_light = self.robot_state.get("light_percent", 80)

                    if idle_sec >= interval_sec and curr_light >= 12 and self.can_trigger("spontaneous_chat", cfg):
                        await self.trigger_proactive_event("spontaneous_chat", conn_override=active_conn)

            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro no loop proativo: {e}")

            await asyncio.sleep(15)

    def start_background_loop(self):
        if self._running_task is None or self._running_task.done():
            loop = asyncio.get_running_loop()
            self._running_task = loop.create_task(self._background_loop())


_proactive_service_instance: Optional[ProactiveService] = None


def get_proactive_service(data_dir: str = None, console_handler=None) -> ProactiveService:
    global _proactive_service_instance
    if _proactive_service_instance is None:
        if data_dir is None:
            data_dir = os.path.join(get_project_dir(), "data")
        _proactive_service_instance = ProactiveService(data_dir, console_handler=console_handler)
    elif console_handler is not None and _proactive_service_instance.console_handler is None:
        _proactive_service_instance.console_handler = console_handler
    return _proactive_service_instance
