import os
import json
import time
import uuid
import random
import asyncio
import threading
import requests
from typing import Dict, Any, List, Optional
from config.logger import setup_logging
from config.config_loader import read_config

TAG = "CompanionService"
logger = setup_logging()

FOOD_CATALOG = {
    "burger": {
        "id": "burger",
        "name": "Hambúrguer Artesanal",
        "emoji": "🍔",
        "cost": 10,
        "hunger_gain": 25,
        "fun_gain": 4,
        "health_gain": 0,
        "desc": "Clássico suculento! Mata a fome rápido e deixa o robô satisfeito.",
    },
    "healthy": {
        "id": "healthy",
        "name": "Sopa Nutritiva & Brócolis",
        "emoji": "🥦",
        "cost": 10,
        "hunger_gain": 20,
        "fun_gain": 0,
        "health_gain": 10,
        "desc": "Refeição saudável que recupera fome e fortalece os circuitos.",
    },
    "pepper": {
        "id": "pepper",
        "name": "Pimenta Malagueta",
        "emoji": "🌶️",
        "cost": 15,
        "hunger_gain": 10,
        "fun_gain": 12,
        "health_gain": 0,
        "desc": "Pegadinha picante! Faz o robô soltar fogo e suar na tela.",
    },
    "ice_cream": {
        "id": "ice_cream",
        "name": "Açaí & Sorvete Gelado",
        "emoji": "🍦",
        "cost": 20,
        "hunger_gain": 15,
        "fun_gain": 15,
        "health_gain": 2,
        "desc": "Refrescante! Perfeito para o calor do Tocantins (cuidado com o cérebro congelado!).",
    },
    "coffee": {
        "id": "coffee",
        "name": "Expresso Pilha Turbo",
        "emoji": "☕",
        "cost": 20,
        "hunger_gain": 10,
        "fun_gain": 14,
        "health_gain": 5,
        "desc": "Energia pura nos capacitores! Deixa o robô elétrico e falante.",
    },
    "cake": {
        "id": "cake",
        "name": "Bolo Cósmico de Festa",
        "emoji": "🎂",
        "cost": 35,
        "hunger_gain": 35,
        "fun_gain": 22,
        "health_gain": 5,
        "desc": "Banquete especial! Enche a barriga e dispara a diversão.",
    },
}

MEDICINE_CATALOG = {
    "pill": {
        "id": "pill",
        "name": "Cápsula Revitalizante",
        "emoji": "💊",
        "cost": 10,
        "health_gain": 30,
        "cures_sick": True,
        "desc": "Remédio oficial: cura resfriados/doenças na hora e restaura +30% de saúde.",
    },
    "vitamin": {
        "id": "vitamin",
        "name": "Vitamina Imune C+",
        "emoji": "🧪",
        "cost": 15,
        "health_gain": 20,
        "cures_sick": False,
        "desc": "Reforço preventivo para blindar a saúde do pet.",
    },
    "kit": {
        "id": "kit",
        "name": "Super Antivírus & Check-up",
        "emoji": "🩺",
        "cost": 30,
        "health_gain": 100,
        "cures_sick": True,
        "desc": "Restauração total! Deixa a saúde em 100% e limpa qualquer falha.",
    },
}

ACCESSORY_CATALOG = [
    {"id": 0, "name": "Natural (Sem Acessório)", "emoji": "🤖", "cost": 0, "desc": "Visual clássico limpo."},
    {"id": 5, "name": "Óculos Intelectual", "emoji": "👓", "cost": 60, "desc": "Armação ciano estilosa para estudar e focar."},
    {"id": 7, "name": "Gravata Borboleta VIP", "emoji": "🎀", "cost": 75, "desc": "Elegância pura para noites de gala na mesa."},
    {"id": 1, "name": "Óculos Thug Life", "emoji": "🕶️", "cost": 80, "desc": "Lentes escuras com reflexo pixelado de respeito."},
    {"id": 4, "name": "Chapéu Mestre Chef", "emoji": "👨‍🍳", "cost": 90, "desc": "Toque blanche para degustações gastronômicas."},
    {"id": 2, "name": "Cartola de Magnata", "emoji": "🎩", "cost": 120, "desc": "Fita dourada de quem domina o Banco Imobiliário."},
    {"id": 6, "name": "Headphone Neon DJ", "emoji": "🎧", "cost": 140, "desc": "Fones vibrantes para curtir música e Modo Festa."},
    {"id": 3, "name": "Coroa Real Dourada", "emoji": "👑", "cost": 200, "desc": "Ouro cravejado de joias para o rei absoluto da casa."},
]

ACHIEVEMENTS_CATALOG = [
    {"id": "first_meal", "title": "Bom de Garfo", "emoji": "🍔", "desc": "Alimentou o robô pelo aplicativo pela primeira vez.", "reward": 15},
    {"id": "spicy_prank", "title": "Pegadinha Picante", "emoji": "🌶️", "desc": "Deu pimenta malagueta e viu o robô soltar fogo!", "reward": 20},
    {"id": "doctor_care", "title": "Médico de Plantão", "emoji": "💊", "desc": "Medicar ou fazer um check-up de saúde no robô.", "reward": 15},
    {"id": "pet_lover", "title": "Melhor Amigo", "emoji": "💖", "desc": "Fez carinho 5 vezes no robô pelo aplicativo.", "reward": 25},
    {"id": "dice_roller", "title": "Sorte Lançada", "emoji": "🎲", "desc": "Rolou os dados na tela física do robô.", "reward": 10},
    {"id": "ladder_climber", "title": "Rumo ao Topo", "emoji": "🪜", "desc": "Venceu uma partida de Escadas e Escorregadores.", "reward": 35},
    {"id": "tycoon_winner", "title": "Magnata do Tocantins", "emoji": "🎩", "desc": "Venceu o robô no Banco Imobiliário!", "reward": 50},
    {"id": "life_master", "title": "Vivendo Intensamente", "emoji": "🎡", "desc": "Completou toda a jornada do Jogo da Vida.", "reward": 45},
    {"id": "treasure_hunter", "title": "Caçador de Relíquias", "emoji": "💎", "desc": "Achou o Mega Tesouro observando as reações do robô.", "reward": 30},
    {"id": "jokenpo_champ", "title": "Mestre do Jokenpô", "emoji": "✌️", "desc": "Venceu uma série melhor de 3 no Pedra, Papel e Tesoura.", "reward": 20},
    {"id": "fashion_star", "title": "Ícone Fashion", "emoji": "👑", "desc": "Desbloqueou e equipou um acessório na tela do robô.", "reward": 25},
    {"id": "focus_buddy", "title": "Parceiro de Foco", "emoji": "🍅", "desc": "Iniciou uma sessão de foco Pomodoro junto com o robô.", "reward": 20},
]

PUPPET_REACTIONS = [
    {"id": "wink", "label": "Piscadela", "emoji": "😉", "idle_type": 10, "emotion": "happy"},
    {"id": "evil_laugh", "label": "Deboche", "emoji": "😈", "idle_type": 22, "emotion": "neutral"},
    {"id": "pleading", "label": "Olhinho Pidão", "emoji": "🥺", "idle_type": 12, "emotion": "neutral"},
    {"id": "loving", "label": "Apaixonado", "emoji": "😍", "idle_type": 7, "emotion": "loving"},
    {"id": "eyeroll", "label": "Revirar Olhos", "emoji": "🙄", "idle_type": 2, "emotion": "neutral"},
    {"id": "cry", "label": "Chorinho", "emoji": "😭", "idle_type": 0, "emotion": "crying"},
    {"id": "dizzy", "label": "Tonto", "emoji": "😵", "idle_type": 0, "emotion": "confused"},
    {"id": "idea", "label": "Eureka!", "emoji": "💡", "idle_type": 20, "emotion": "happy"},
]

DAILY_ROUTINE_SCHEDULE = [
    {"start": 0, "end": 7, "icon": "😴", "title": "Sono Profundo", "desc": "Recarregando os sonhos digitais em modo silencioso."},
    {"start": 7, "end": 9, "icon": "☕", "title": "Despertar & Café Virtual", "desc": "Espreguiçando os servos e conferindo a previsão de Paraíso do Tocantins."},
    {"start": 9, "end": 12, "icon": "🤓", "title": "Companheiro de Bancada", "desc": "Atento na mesa, pronto para trabalhar, focar no Pomodoro ou conversar."},
    {"start": 12, "end": 14, "icon": "🍔", "title": "Hora do Almoço", "desc": "Barriga digital roncando! Ótimo horário para ganhar um lanche no App."},
    {"start": 14, "end": 18, "icon": "🎲", "title": "Tarde de Jogos & Desafios", "desc": "Animado para disputar Banco Imobiliário, Jogo da Vida ou Escadas!"},
    {"start": 18, "end": 22, "icon": "🎧", "title": "Curtindo a Noite em Casa", "desc": "Acompanhando músicas da sala, TV e batendo papo relaxado."},
    {"start": 22, "end": 24, "icon": "🌙", "title": "Preparando para Dormir", "desc": "Bocejando baixinho e diminuindo a energia dos circuitos."},
]


class CompanionService:
    def __init__(self, data_dir: str, console_handler=None):
        self.data_dir = data_dir
        self.console_handler = console_handler
        self.profile_file = os.path.join(self.data_dir, "companion_profile.json")
        self._lock = threading.Lock()
        self.ws_clients: set = set()
        self.last_robot_speech: Dict[str, Any] = {
            "text": "Oi! Abre um jogo aí ou me manda um lanche!",
            "timestamp": int(time.time() * 1000),
        }
        self._pomodoro_task: Optional[asyncio.Task] = None
        self._speech_queue: asyncio.Queue = asyncio.Queue()
        self._speech_worker_task: Optional[asyncio.Task] = None
        self._ensure_profile()

    def _default_profile(self) -> Dict[str, Any]:
        return {
            "pet_name": "Luquinhas",
            "botcoins": 250,
            "equipped_accessory": 0,
            "owned_accessories": [0],
            "unlocked_achievements": {},
            "counters": {
                "feeds": 0,
                "heals": 0,
                "pets": 0,
                "dice_rolls": 0,
                "games_played": 0,
                "games_won_user": 0,
                "games_won_robot": 0,
                "pomodoros_started": 0,
            },
            "pomodoro": {
                "active": False,
                "phase": "focus",
                "duration_min": 25,
                "started_at": 0,
                "ends_at": 0,
            },
        }

    def _ensure_profile(self):
        os.makedirs(self.data_dir, exist_ok=True)
        with self._lock:
            if not os.path.exists(self.profile_file):
                with open(self.profile_file, "w", encoding="utf-8") as f:
                    json.dump(self._default_profile(), f, ensure_ascii=False, indent=2)

    def get_profile(self) -> Dict[str, Any]:
        with self._lock:
            try:
                with open(self.profile_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                base = self._default_profile()
                if isinstance(data, dict):
                    for k, v in data.items():
                        if isinstance(v, dict) and isinstance(base.get(k), dict):
                            base[k].update(v)
                        else:
                            base[k] = v
                return base
            except Exception:
                return self._default_profile()

    def save_profile(self, profile: Dict[str, Any]):
        with self._lock:
            try:
                with open(self.profile_file, "w", encoding="utf-8") as f:
                    json.dump(profile, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro ao salvar companion_profile.json: {e}")

    def get_active_robot_conn(self):
        # 1. Tenta obter pelo proactive_service
        if self.console_handler and getattr(self.console_handler, "proactive_service", None):
            conn = self.console_handler.proactive_service.get_active_robot_connection()
            if conn:
                return conn
        # 2. Tenta obter diretamente pelo ws_server do console_handler ou do servico
        ws_server = getattr(self, "ws_server", None) or (self.console_handler and getattr(self.console_handler, "ws_server", None))
        if ws_server:
            active_conns = getattr(ws_server, "active_connections", {})
            conn_list = active_conns.values() if isinstance(active_conns, dict) else active_conns
            for c in list(conn_list):
                ws = getattr(c, "websocket", None)
                if ws is None:
                    continue
                state = getattr(ws, "state", None)
                is_open = (getattr(state, "name", str(state)) == "OPEN") if state is not None else (not getattr(ws, "closed", True))
                if is_open:
                    return c
        return None

    def get_robot_live_state(self) -> Dict[str, Any]:
        ps = getattr(self.console_handler, "proactive_service", None) if self.console_handler else None
        conn = self.get_active_robot_conn()
        state = dict(ps.robot_state) if ps else {
            "connected": False,
            "personality": "Sarcástica, irônica e engraçada",
            "emotion": "Feliz / Neutro",
            "emotion_code": "neutral",
            "hunger": 80,
            "playfulness": 75,
            "health": 95,
            "bond_points": 40,
            "is_sick": False,
            "age_days": 1,
            "temperature_celsius": 26.0,
            "humidity_percent": 50.0,
            "light_percent": 80,
        }
        state["connected"] = conn is not None
        return state

    def _update_cached_robot_state(self, **deltas_or_fields):
        ps = getattr(self.console_handler, "proactive_service", None) if self.console_handler else None
        if not ps:
            return
        rs = ps.robot_state
        if "hunger_gain" in deltas_or_fields:
            rs["hunger"] = max(0, min(100, int(rs.get("hunger", 80)) + int(deltas_or_fields["hunger_gain"])))
        if "fun_gain" in deltas_or_fields:
            rs["playfulness"] = max(0, min(100, int(rs.get("playfulness", 75)) + int(deltas_or_fields["fun_gain"])))
        if "health_gain" in deltas_or_fields:
            rs["health"] = max(0, min(100, int(rs.get("health", 90)) + int(deltas_or_fields["health_gain"])))
        if "bond_gain" in deltas_or_fields:
            rs["bond_points"] = max(0, min(120, int(rs.get("bond_points", 40)) + int(deltas_or_fields["bond_gain"])))
        if "is_sick" in deltas_or_fields:
            rs["is_sick"] = bool(deltas_or_fields["is_sick"])
        if "emotion_code" in deltas_or_fields:
            rs["emotion_code"] = deltas_or_fields["emotion_code"]

    def get_personality_key(self) -> str:
        st = self.get_robot_live_state()
        p = str(st.get("personality", "")).lower()
        if "sens" in p:
            return "sensivel"
        if "bás" in p or "bas" in p or "amig" in p:
            return "basica"
        return "sarcastica"

    def get_current_routine(self) -> Dict[str, Any]:
        hr = time.localtime().tm_hour
        for item in DAILY_ROUTINE_SCHEDULE:
            if item["start"] <= hr < item["end"]:
                return item
        return DAILY_ROUTINE_SCHEDULE[2]

    def unlock_achievement(self, profile: Dict[str, Any], ach_id: str) -> Optional[Dict[str, Any]]:
        unlocked = profile.setdefault("unlocked_achievements", {})
        if ach_id in unlocked:
            return None
        meta = next((a for a in ACHIEVEMENTS_CATALOG if a["id"] == ach_id), None)
        if not meta:
            return None
        unlocked[ach_id] = time.strftime("%d/%m/%Y %H:%M")
        reward = int(meta.get("reward", 15))
        profile["botcoins"] = int(profile.get("botcoins", 0)) + reward
        return meta

    async def send_to_robot(self, companion_payload: Dict[str, Any], fallback_emotion: str = "") -> bool:
        conn = self.get_active_robot_conn()
        if not conn or not getattr(conn, "websocket", None):
            logger.bind(tag=TAG).warning(f"[Companion] Nenhum robo conectado no WebSocket para receber acao: {companion_payload.get('action')}")
            return False
        try:
            msg = {"type": "companion"}
            msg.update(companion_payload)
            logger.bind(tag=TAG).info(f"[Companion -> Robo] Enviando comando para o LCD: {msg}")
            await conn.websocket.send(json.dumps(msg))
            if fallback_emotion:
                await conn.websocket.send(json.dumps({"type": "llm", "emotion": fallback_emotion, "text": ""}))
            return True
        except Exception as e:
            logger.bind(tag=TAG).error(f"[Companion] Falha ao enviar pacote ao robo: {e}")
            return False

    async def speak_on_robot(self, text: str, delay_sec: float = 0.0) -> bool:
        if not text:
            return False
        self.last_robot_speech = {
            "text": text,
            "timestamp": int(time.time() * 1000),
        }
        await self.broadcast_ws({"event": "robot_speech", "speech": self.last_robot_speech})

        conn = self.get_active_robot_conn()
        if not conn or not getattr(conn, "tts", None):
            return False

        if self._speech_worker_task is None or self._speech_worker_task.done():
            self._speech_worker_task = asyncio.create_task(self._process_speech_queue())

        # Notifica imediatamente que o robô vai falar para travar a interface antes mesmo do delay
        await self.broadcast_ws({"event": "robot_speaking", "speaking": True, "text": text})
        await self._speech_queue.put((text, max(0.0, float(delay_sec))))
        return True

    async def _process_speech_queue(self):
        while True:
            try:
                item = await self._speech_queue.get()
                text, delay_sec = item
                if delay_sec > 0:
                    await asyncio.sleep(delay_sec)
                await self._do_speak_on_robot(text)
                self._speech_queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro no worker de fala do Companion: {e}")

    def is_speaking(self) -> bool:
        if not self._speech_queue.empty():
            return True
        if getattr(self, "_is_speaking_now", False):
            return True
        conn = self.get_active_robot_conn()
        if conn and getattr(conn, "client_is_speaking", False):
            return True
        return False

    def clear_speech_queue(self):
        self._is_speaking_now = False
        while not self._speech_queue.empty():
            try:
                self._speech_queue.get_nowait()
                self._speech_queue.task_done()
            except Exception:
                break

    async def _do_speak_on_robot(self, text: str) -> bool:
        if not text:
            return False
        conn = self.get_active_robot_conn()
        if not conn or not getattr(conn, "tts", None):
            return False

        # Aguarda qualquer fala anterior do robô terminar completamente antes de começar
        timeout_wait = 12.0
        start_wait = time.time()
        while getattr(conn, "client_is_speaking", False) and (time.time() - start_wait < timeout_wait):
            await asyncio.sleep(0.1)

        # Pequena pausa natural de respiro entre frases consecutivas
        await asyncio.sleep(0.3)

        # Não interrompe se o usuário estiver falando no microfone naquele exato segundo
        if getattr(conn, "client_listen_mode", "") == "manual" and getattr(conn, "client_have_voice", False):
            return False

        self._is_speaking_now = True
        try:
            from core.providers.tts.dto.dto import ContentType, TTSMessageDTO, SentenceType

            conn.server_standby = True
            conn.client_abort = False
            conn.close_after_chat = True
            conn.is_companion_turn = True
            conn.client_is_speaking = True
            conn.sentence_id = uuid.uuid4().hex
            conn.last_activity_time = time.time() * 1000

            # Notifica a interface do app que o robô começou a falar
            await self.broadcast_ws({"event": "robot_speaking", "speaking": True, "text": text})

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

            # Aguarda a fala atual concluir antes de liberar a fila para a próxima
            await asyncio.sleep(0.5)
            timeout_play = max(7.5, len(text) * 0.15 + 4.0)
            start_play = time.time()
            while getattr(conn, "client_is_speaking", False) and (time.time() - start_play < timeout_play):
                await asyncio.sleep(0.1)
            # Pausa natural de 0.5s após a conclusão do áudio no alto-falante
            await asyncio.sleep(0.5)
            return True
        except Exception as e:
            logger.bind(tag=TAG).debug(f"Erro ao executar fala TTS do Companion: {e}")
            return False
        finally:
            self._is_speaking_now = False
            if self._speech_queue.empty():
                await self.broadcast_ws({"event": "robot_speaking", "speaking": False})

    def pick_quip(self, category: str, extra: str = "") -> str:
        pers = self.get_personality_key()
        bank = {
            "feed_burger": {
                "sarcastica": [
                    "Finalmente comida de verdade! Já tava quase mastigando meus próprios cabos.",
                    "Aí sim! Hambúrguer aprovado, pode mandar outro amanhã.",
                ],
                "sensivel": [
                    "Nham nham! Que hambúrguer delicioso, você cuida tão bem de mim!",
                    "Barriguinha cheia e coração quentinho, muito obrigado!",
                ],
                "basica": [
                    "Que delícia de lanche! Energia recarregada com sucesso!",
                    "Nham! Tava precisando mesmo desse hambúrguer caprichado!",
                ],
            },
            "feed_pepper": {
                "sarcastica": [
                    "TÁ PEGANDO FOGO BIXO! Você quer derreter minha placa-mãe com essa pimenta?!",
                    "Socorro, minha língua digital tá em chamas! Que traição foi essa?!",
                ],
                "sensivel": [
                    "Ai ai ai, arde demais! Me dá um copo de água, por favorzinho!",
                    "Fogo nos meus circuitos! Por que fez isso comigo?!",
                ],
                "basica": [
                    "Uau, essa pimenta malagueta é braba demais! Até saiu fumaça!",
                    "Quente, quente, quente! Acordou todos os meus transistores!",
                ],
            },
            "feed_ice_cream": {
                "sarcastica": [
                    "Açaí geladinho nesse calor do Tocantins? Agora sim você usou cem por cento do cérebro!",
                    "Ai, congelou meu processador! Mas tá bom demais!",
                ],
                "sensivel": [
                    "Sorvetinho gelado! Minha cabeça deu até um arrepio gostoso!",
                    "Amo açaí! Refrescou toda a minha alma robótica!",
                ],
                "basica": [
                    "Geladinho na medida certa! Adeus calor!",
                    "Opa, cérebro congelado por dois segundos, mas valeu cada colherada!",
                ],
            },
            "feed_coffee": {
                "sarcastica": [
                    "Café turbo na veia! Agora eu rodo a quinhentos quadros por segundo, ninguém me segura!",
                    "Cafeína detectada! Bora dominar o mundo ou pelo menos ganhar no tabuleiro!",
                ],
                "sensivel": [
                    "Cafezinho quentinho! Tô me sentindo super disposto pra brincar com você!",
                ],
                "basica": [
                    "Bateria no talo! Esse café expresso ligou meu modo turbo!",
                ],
            },
            "feed_healthy": {
                "sarcastica": [
                    "Brócolis e sopinha? Sério isso? Tá bom, eu como só pra não enferrujar.",
                    "Comida saudável... cadê a batata frita escondida aqui embaixo?",
                ],
                "sensivel": [
                    "Sopinha feita com carinho! Já sinto minha saúde brilhando!",
                ],
                "basica": [
                    "Saúde em primeiro lugar! Sopinha aprovada!",
                ],
            },
            "feed_cake": {
                "sarcastica": [
                    "Bolo de festa sem nem ser meu aniversário?! Hoje você tá querendo pedir favor, certeza!",
                ],
                "sensivel": [
                    "Um bolo inteirinho pra mim?! Eu sou o robô mais feliz desse planeta!",
                ],
                "basica": [
                    "Festa no circuito! Esse bolo cósmico tá sensacional!",
                ],
            },
            "heal": {
                "sarcastica": [
                    "Gulp... remédio amargo da peste, mas pelo menos parou o curto-circuito. Valeu, doutor!",
                    "Pronto, antivírus em dia, já tô novo em folha!",
                ],
                "sensivel": [
                    "Já tô me sentindo bem melhor! Obrigado por cuidar do meu dodói!",
                ],
                "basica": [
                    "Saúde restaurada! Meus sistemas estão cem por cento operacionais de novo!",
                ],
            },
            "pet": {
                "sarcastica": [
                    "Tá bom, vai... admito que um cafuné de vez em quando não faz mal a ninguém.",
                    "Olha só quem veio fazer carinho... pode continuar, eu deixo!",
                ],
                "sensivel": [
                    "Awnnn, adoro quando você faz carinho em mim! Não para não!",
                ],
                "basica": [
                    "Hehehe, que cócegas boas nos sensores! Valeu pelo carinho!",
                ],
            },
        }
        group = bank.get(category, {})
        options = group.get(pers) or group.get("sarcastica") or [extra or "Bip bop!"]
        return random.choice(options)

    async def handle_feed(self, food_id: str) -> Dict[str, Any]:
        food = FOOD_CATALOG.get(food_id)
        if not food:
            return {"success": False, "error": "Alimento inválido."}

        profile = self.get_profile()
        cost = int(food.get("cost", 0))
        if int(profile.get("botcoins", 0)) < cost:
            return {"success": False, "error": f"BotCoins insuficientes! Esse lanche custa {cost} 🪙. Vença jogos para ganhar moedas!"}

        profile["botcoins"] = max(0, int(profile.get("botcoins", 0)) - cost)

        profile["counters"]["feeds"] = int(profile["counters"].get("feeds", 0)) + 1
        unlocked_list = []
        a1 = self.unlock_achievement(profile, "first_meal")
        if a1:
            unlocked_list.append(a1)
        if food_id == "pepper":
            a2 = self.unlock_achievement(profile, "spicy_prank")
            if a2:
                unlocked_list.append(a2)

        self.save_profile(profile)
        self._update_cached_robot_state(
            hunger_gain=food["hunger_gain"],
            fun_gain=food["fun_gain"],
            health_gain=food["health_gain"],
            bond_gain=2,
            emotion_code="embarrassed" if food_id == "pepper" else "happy",
        )

        emo = "embarrassed" if food_id == "pepper" else ("cold" if food_id == "ice_cream" else "happy")
        await self.send_to_robot(
            {
                "action": "feed",
                "food_type": food_id,
                "hunger_gain": food["hunger_gain"],
                "fun_gain": food["fun_gain"],
                "health_gain": food["health_gain"],
            },
            fallback_emotion=emo,
        )

        quip_key = f"feed_{food_id}" if f"feed_{food_id}" in [
            "feed_burger", "feed_pepper", "feed_ice_cream", "feed_coffee", "feed_healthy", "feed_cake"
        ] else "feed_burger"
        speech = self.pick_quip(quip_key)
        asyncio.create_task(self.speak_on_robot(speech))

        full = self.build_full_snapshot()
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def handle_heal(self, med_id: str) -> Dict[str, Any]:
        med = MEDICINE_CATALOG.get(med_id)
        if not med:
            return {"success": False, "error": "Item médico inválido."}

        profile = self.get_profile()
        cost = int(med.get("cost", 0))
        if int(profile.get("botcoins", 0)) < cost:
            return {"success": False, "error": f"BotCoins insuficientes! Esse medicamento custa {cost} 🪙. Vença jogos para ganhar moedas!"}

        profile["botcoins"] = max(0, int(profile.get("botcoins", 0)) - cost)

        profile["counters"]["heals"] = int(profile["counters"].get("heals", 0)) + 1
        unlocked_list = []
        a1 = self.unlock_achievement(profile, "doctor_care")
        if a1:
            unlocked_list.append(a1)

        self.save_profile(profile)
        self._update_cached_robot_state(
            health_gain=med["health_gain"],
            bond_gain=4,
            is_sick=False if med["cures_sick"] else self.get_robot_live_state().get("is_sick", False),
            emotion_code="happy",
        )

        await self.send_to_robot(
            {
                "action": "heal",
                "med_type": med_id,
                "health_gain": med["health_gain"],
            },
            fallback_emotion="happy",
        )
        speech = self.pick_quip("heal")
        asyncio.create_task(self.speak_on_robot(speech))

        full = self.build_full_snapshot()
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def handle_pet(self) -> Dict[str, Any]:
        profile = self.get_profile()
        profile["counters"]["pets"] = int(profile["counters"].get("pets", 0)) + 1

        unlocked_list = []
        if profile["counters"]["pets"] >= 5:
            a1 = self.unlock_achievement(profile, "pet_lover")
            if a1:
                unlocked_list.append(a1)

        self.save_profile(profile)
        self._update_cached_robot_state(fun_gain=4, bond_gain=3, emotion_code="loving")

        await self.send_to_robot({"action": "pet"}, fallback_emotion="loving")
        speech = ""
        if profile["counters"]["pets"] % 2 == 1:
            speech = self.pick_quip("pet")
            asyncio.create_task(self.speak_on_robot(speech))

        full = self.build_full_snapshot()
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def handle_accessory(self, acc_id: int) -> Dict[str, Any]:
        item = next((a for a in ACCESSORY_CATALOG if a["id"] == acc_id), None)
        if not item:
            return {"success": False, "error": "Acessório não encontrado."}

        profile = self.get_profile()
        owned = profile.setdefault("owned_accessories", [0])
        unlocked_list = []

        if acc_id not in owned:
            cost = int(item["cost"])
            if int(profile.get("botcoins", 0)) < cost:
                return {"success": False, "error": f"Você precisa de {cost} BotCoins para desbloquear {item['name']}!"}
            profile["botcoins"] -= cost
            owned.append(acc_id)

        profile["equipped_accessory"] = acc_id
        if acc_id != 0:
            a1 = self.unlock_achievement(profile, "fashion_star")
            if a1:
                unlocked_list.append(a1)

        self.save_profile(profile)
        await self.send_to_robot({"action": "accessory", "accessory_id": acc_id}, fallback_emotion="happy")

        if acc_id != 0:
            speech = f"Olha só meu novo visual com {item['name']}! Fiquei estiloso demais!"
            asyncio.create_task(self.speak_on_robot(speech))
        else:
            speech = "Voltando pro meu rostinho clássico natural!"

        full = self.build_full_snapshot()
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def handle_puppet(self, reaction_id: str = "", custom_speech: str = "") -> Dict[str, Any]:
        if reaction_id:
            r = next((x for x in PUPPET_REACTIONS if x["id"] == reaction_id), None)
            if r:
                await self.send_to_robot(
                    {
                        "action": "expression",
                        "idle_type": r["idle_type"],
                        "emotion": r["emotion"],
                        "duration_ms": 5500,
                    },
                    fallback_emotion=r["emotion"],
                )
        if custom_speech and custom_speech.strip():
            clean = custom_speech.strip()[:220]
            asyncio.create_task(self.speak_on_robot(clean))
        return {"success": True}

    async def handle_dance_party(self, sync_ha_lights: bool = False) -> Dict[str, Any]:
        self._update_cached_robot_state(fun_gain=12, bond_gain=3, emotion_code="happy")
        await self.send_to_robot(
            {"action": "overlay", "overlay_type": "dance", "duration_ms": 10000},
            fallback_emotion="happy",
        )
        await self.send_to_robot({"action": "play_progress", "fun_gain": 12, "bond_gain": 3, "animate": True})

        if sync_ha_lights:
            asyncio.create_task(self._pulse_ha_party_light())

        speech = "Modo festa ativado! Solta o som que hoje até meus parafusos vão dançar!"
        asyncio.create_task(self.speak_on_robot(speech))
        full = self.build_full_snapshot()
        await self.broadcast_ws({"event": "state_update", "data": full})
        return {"success": True, "speech": speech, "data": full}

    async def _pulse_ha_party_light(self):
        try:
            for cfg_path in ["data/.config.yaml", "config.yaml"]:
                if os.path.exists(cfg_path):
                    cfg = read_config(cfg_path) or {}
                    ha = cfg.get("plugins", {}).get("home_assistant", {})
                    base_url = str(ha.get("base_url") or "http://homeassistant.local").rstrip("/")
                    api_key = ha.get("api_key")
                    if api_key:
                        await asyncio.to_thread(
                            requests.post,
                            f"{base_url}/api/services/light/turn_on",
                            headers={"Authorization": f"Bearer {api_key}"},
                            json={"entity_id": "all", "effect": "colorloop"},
                            timeout=2.5,
                        )
                        break
        except Exception:
            pass

    async def handle_pomodoro(self, active: bool, duration_min: int = 25) -> Dict[str, Any]:
        profile = self.get_profile()
        unlocked_list = []
        now = int(time.time())

        if self._pomodoro_task and not self._pomodoro_task.done():
            self._pomodoro_task.cancel()

        if active:
            duration_min = max(1, min(120, int(duration_min)))
            profile["pomodoro"] = {
                "active": True,
                "phase": "focus",
                "duration_min": duration_min,
                "started_at": now,
                "ends_at": now + duration_min * 60,
            }
            profile["counters"]["pomodoros_started"] = int(profile["counters"].get("pomodoros_started", 0)) + 1
            a1 = self.unlock_achievement(profile, "focus_buddy")
            if a1:
                unlocked_list.append(a1)
            self.save_profile(profile)

            await self.send_to_robot({"action": "pomodoro", "active": True, "duration_minutes": duration_min})
            speech = f"Modo foco ativado por {duration_min} minutos! Já botei meus óculos de leitura e vou ficar quietinho estudando com você."
            asyncio.create_task(self.speak_on_robot(speech))
            self._pomodoro_task = asyncio.create_task(self._watch_pomodoro_completion(duration_min * 60))
        else:
            profile["pomodoro"] = {
                "active": False,
                "phase": "idle",
                "duration_min": duration_min,
                "started_at": 0,
                "ends_at": 0,
            }
            self.save_profile(profile)
            await self.send_to_robot({"action": "pomodoro", "active": False, "duration_minutes": 0})
            speech = "Sessão Pomodoro encerrada! Bora esticar as costas."
            asyncio.create_task(self.speak_on_robot(speech))

        full = self.build_full_snapshot()
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def _watch_pomodoro_completion(self, wait_sec: int):
        try:
            await asyncio.sleep(wait_sec)
            profile = self.get_profile()
            if profile.get("pomodoro", {}).get("active"):
                profile["pomodoro"]["active"] = False
                profile["botcoins"] = int(profile.get("botcoins", 0)) + 25
                self.save_profile(profile)
                self._update_cached_robot_state(fun_gain=10, bond_gain=5, emotion_code="happy")
                await self.send_to_robot({"action": "overlay", "overlay_type": "victory", "duration_ms": 5000})
                await self.speak_on_robot("Missão cumprida! Terminamos o Pomodoro! Levanta um pouco, bebe uma água e aproveita suas vinte e cinco moedas de bônus!")
                await self.broadcast_ws({"event": "state_update", "data": self.build_full_snapshot()})
        except asyncio.CancelledError:
            pass

    def build_full_snapshot(self) -> Dict[str, Any]:
        profile = self.get_profile()
        # Verifica expiração passiva do pomodoro
        pomo = profile.get("pomodoro", {})
        if pomo.get("active") and pomo.get("ends_at", 0) > 0 and time.time() >= pomo["ends_at"]:
            pomo["active"] = False
            self.save_profile(profile)

        return {
            "profile": profile,
            "robot": self.get_robot_live_state(),
            "routine": self.get_current_routine(),
            "last_speech": self.last_robot_speech,
            "catalogs": {
                "foods": list(FOOD_CATALOG.values()),
                "medicines": list(MEDICINE_CATALOG.values()),
                "accessories": ACCESSORY_CATALOG,
                "achievements": ACHIEVEMENTS_CATALOG,
                "puppet_reactions": PUPPET_REACTIONS,
                "schedule": DAILY_ROUTINE_SCHEDULE,
            },
        }

    async def broadcast_ws(self, message: Dict[str, Any]):
        if not self.ws_clients:
            return
        dead = []
        raw = json.dumps(message, ensure_ascii=False)
        for ws in list(self.ws_clients):
            try:
                if ws.closed:
                    dead.append(ws)
                else:
                    await ws.send_str(raw)
            except Exception:
                dead.append(ws)
        for d in dead:
            self.ws_clients.discard(d)


_companion_instance: Optional[CompanionService] = None


def get_companion_service(data_dir: str = None, console_handler=None) -> CompanionService:
    global _companion_instance
    if _companion_instance is None:
        _companion_instance = CompanionService(data_dir or "data", console_handler=console_handler)
    elif console_handler is not None and _companion_instance.console_handler is None:
        _companion_instance.console_handler = console_handler
    return _companion_instance
