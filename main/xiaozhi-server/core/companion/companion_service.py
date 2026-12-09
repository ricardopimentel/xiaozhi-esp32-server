import os
import json
import time
import uuid
import random
import asyncio
import threading
import requests
import httpx
from typing import Dict, Any, List, Optional
from config.logger import setup_logging
from config.config_loader import read_config

TAG = "CompanionService"
logger = setup_logging()

FOOD_CATALOG = {
    "snack": {
        "id": "snack",
        "name": "Biscoito de Parafuso",
        "emoji": "🍪",
        "cost": 15,
        "hunger_gain": 12,
        "fun_gain": 5,
        "health_gain": 0,
        "desc": "Petisco de entrada para não deixar o estômago do robô vazio.",
    },
    "healthy": {
        "id": "healthy",
        "name": "Sopa Nutritiva & Brócolis",
        "emoji": "🥦",
        "cost": 25,
        "hunger_gain": 20,
        "fun_gain": 2,
        "health_gain": 12,
        "desc": "Refeição saudável que desentope os capacitores e cura o circuito.",
    },
    "ramen": {
        "id": "ramen",
        "name": "Lámen Cibernético",
        "emoji": "🍜",
        "cost": 35,
        "hunger_gain": 28,
        "fun_gain": 8,
        "health_gain": 4,
        "desc": "Tigela quentinha com fios de fibra ótica comestíveis e caldo energizado.",
    },
    "burger": {
        "id": "burger",
        "name": "Hambúrguer Artesanal",
        "emoji": "🍔",
        "cost": 45,
        "hunger_gain": 35,
        "fun_gain": 12,
        "health_gain": 0,
        "desc": "Duplo cheddar com graxa especial! Mata a fome de verdade.",
    },
    "pizza": {
        "id": "pizza",
        "name": "Pizza Quatro Queijos Tech",
        "emoji": "🍕",
        "cost": 55,
        "hunger_gain": 42,
        "fun_gain": 16,
        "health_gain": 0,
        "desc": "Borda recheada e queijo estalando. O pet delira de alegria!",
    },
    "pepper": {
        "id": "pepper",
        "name": "Pimenta Malagueta",
        "emoji": "🌶️",
        "cost": 30,
        "hunger_gain": 10,
        "fun_gain": 20,
        "health_gain": 0,
        "desc": "Pegadinha picante! Faz o robô soltar faísca e suar na tela.",
    },
    "ice_cream": {
        "id": "ice_cream",
        "name": "Açaí & Sorvete Gelado",
        "emoji": "🍦",
        "cost": 40,
        "hunger_gain": 18,
        "fun_gain": 22,
        "health_gain": 4,
        "desc": "Refrescante! Perfeito para o calor do Tocantins (cuidado com o cérebro congelado!).",
    },
    "coffee": {
        "id": "coffee",
        "name": "Expresso Pilha Turbo",
        "emoji": "☕",
        "cost": 40,
        "hunger_gain": 15,
        "fun_gain": 25,
        "health_gain": 6,
        "desc": "Energia pura nos capacitores! Deixa o robô aceleradíssimo.",
    },
    "cake": {
        "id": "cake",
        "name": "Bolo Cósmico de Festa",
        "emoji": "🎂",
        "cost": 80,
        "hunger_gain": 50,
        "fun_gain": 35,
        "health_gain": 8,
        "desc": "Festa VIP! Enche a barriga, dispara o humor e celebra a amizade.",
    },
    "banquet": {
        "id": "banquet",
        "name": "Banquete Real dos Mestres",
        "emoji": "🍖",
        "cost": 130,
        "hunger_gain": 85,
        "fun_gain": 50,
        "health_gain": 20,
        "desc": "O prato mais nobre e caro do robô. Restaura quase tudo e dá status de magnata!",
    },
}

MEDICINE_CATALOG = {
    "bandage": {
        "id": "bandage",
        "name": "Curativo Nano-Adesivo",
        "emoji": "🩹",
        "cost": 15,
        "health_gain": 20,
        "cures_sick": False,
        "desc": "Nanofibras que selam arranhões e pequenos amassados na carcaça metálica.",
    },
    "vitamin": {
        "id": "vitamin",
        "name": "Vitamina Imune C+",
        "emoji": "🧪",
        "cost": 25,
        "health_gain": 35,
        "cures_sick": False,
        "desc": "Complexo vitamínico preventivo para blindar o sistema e circuitos do robô.",
    },
    "pill": {
        "id": "pill",
        "name": "Cápsula Revitalizante",
        "emoji": "💊",
        "cost": 40,
        "health_gain": 50,
        "cures_sick": True,
        "desc": "Cura resfriados e febres eletrônicas na hora, restaurando 50% de saúde.",
    },
    "syrup": {
        "id": "syrup",
        "name": "Xarope Anticorrosão",
        "emoji": "🧴",
        "cost": 55,
        "health_gain": 65,
        "cures_sick": True,
        "desc": "Fórmula adocicada de silicone que desentope dutos e limpa ferrugem interna.",
    },
    "coolant": {
        "id": "coolant",
        "name": "Fluido Criogênico Turbo",
        "emoji": "❄️",
        "cost": 75,
        "health_gain": 80,
        "cures_sick": True,
        "desc": "Resfria processadores superaquecidos e estabiliza núcleos sob estresse severo.",
    },
    "kit": {
        "id": "kit",
        "name": "Super Antivírus & Check-up",
        "emoji": "🩺",
        "cost": 95,
        "health_gain": 100,
        "cures_sick": True,
        "desc": "Restauração profunda! Deixa a saúde em 100%, limpa bugs e lubrifica os servos.",
    },
    "firmware": {
        "id": "firmware",
        "name": "Vacina de Firmware VIP",
        "emoji": "🛡️",
        "cost": 120,
        "health_gain": 100,
        "cures_sick": True,
        "desc": "Firewall quântico e patch de imunidade que zera qualquer vulnerabilidade.",
    },
    "elixir": {
        "id": "elixir",
        "name": "Elixir Dourado dos Mestres",
        "emoji": "✨",
        "cost": 160,
        "health_gain": 100,
        "cures_sick": True,
        "desc": "Lenda entre autômatos! Cura qualquer mal, reluz a carcaça e deixa o robô no auge.",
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
    {"id": "millionaire_champ", "title": "Gênio do Milhão", "emoji": "🏆", "desc": "Acertou a pergunta de 1 Milhão no Show do Milhão!", "reward": 100},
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

DEFAULT_PLAYLISTS = [
    {"id": "pl_lofi", "name": "☕ Lofi Hip Hop", "url": "https://www.youtube.com/watch?v=rFZHOHl-L8A"},
    {"id": "pl_pop", "name": "🔥 Pop Hits", "url": "https://www.youtube.com/playlist?list=PLMC9KNkIncKtPzgY-5rmhvj7fax8fdxoj"},
    {"id": "pl_rock", "name": "🎸 Rock Clássico", "url": "https://www.youtube.com/watch?v=erfv9QasZAw"},
    {"id": "pl_sertanejo", "name": "🤠 Sertanejo", "url": "https://www.youtube.com/watch?v=K44oVjSPbbk"},
    {"id": "pl_chuva", "name": "🌧️ Sons de Chuva", "url": "https://www.youtube.com/watch?v=eTeD8DAta4c"},
]


class CompanionService:
    def __init__(self, data_dir: str, console_handler=None):
        self.data_dir = data_dir
        self.console_handler = console_handler
        self.profile_file = os.path.join(self.data_dir, "companion_profile.json")
        self.user_profiles_file = os.path.join(self.data_dir, "companion_user_profiles.json")
        self._lock = threading.Lock()
        self.ws_clients: set = set()
        self.user_last_speech: Dict[str, Any] = {}
        self.last_robot_speech: Dict[str, Any] = {
            "text": "Oi! Abre um jogo aí ou me manda um lanche!",
            "timestamp": int(time.time() * 1000),
        }
        self._pomodoro_task: Optional[asyncio.Task] = None
        self.active_timer: Optional[Dict[str, Any]] = None
        self.active_media: Optional[Dict[str, Any]] = None
        self._timer_task: Optional[asyncio.Task] = None
        self._speech_queue: asyncio.Queue = asyncio.Queue()
        self._speech_worker_task: Optional[asyncio.Task] = None
        self.rpg_playback_state: Optional[Dict[str, Any]] = None
        self._rpg_playback_task: Optional[asyncio.Task] = None
        self._ensure_profile()

    def _default_profile(self) -> Dict[str, Any]:
        return {
            "pet_name": "Luquinhas",
            "botcoins": 250,
            "bond_points": 40,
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
            "playlists": list(DEFAULT_PLAYLISTS),
        }

    def _ensure_profile(self):
        os.makedirs(self.data_dir, exist_ok=True)
        with self._lock:
            all_profiles = {}
            if os.path.exists(self.user_profiles_file):
                try:
                    with open(self.user_profiles_file, "r", encoding="utf-8") as f:
                        all_profiles = json.load(f)
                except Exception:
                    all_profiles = {}

            # Migra perfil existente legado para u_admin se ainda não existir
            if "u_admin" not in all_profiles and os.path.exists(self.profile_file):
                try:
                    with open(self.profile_file, "r", encoding="utf-8") as f:
                        legacy = json.load(f)
                    if isinstance(legacy, dict):
                        if "bond_points" not in legacy:
                            legacy["bond_points"] = 40
                        all_profiles["u_admin"] = legacy
                except Exception:
                    pass

            if "u_admin" not in all_profiles:
                all_profiles["u_admin"] = self._default_profile()

            try:
                with open(self.user_profiles_file, "w", encoding="utf-8") as f:
                    json.dump(all_profiles, f, ensure_ascii=False, indent=2)
            except Exception:
                pass

    def get_profile(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        uid = user_id or "u_admin"
        with self._lock:
            all_profiles = {}
            try:
                if os.path.exists(self.user_profiles_file):
                    with open(self.user_profiles_file, "r", encoding="utf-8") as f:
                        all_profiles = json.load(f)
            except Exception:
                all_profiles = {}

            base = self._default_profile()
            data = all_profiles.get(uid)

            # Fallback para profile_file legado se for u_admin e não estiver no multi-perfil
            if not data and uid == "u_admin" and os.path.exists(self.profile_file):
                try:
                    with open(self.profile_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception:
                    pass

            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, dict) and isinstance(base.get(k), dict):
                        base[k].update(v)
                    else:
                        base[k] = v
            return base

    def save_profile(self, profile: Dict[str, Any], user_id: Optional[str] = None):
        uid = user_id or "u_admin"
        with self._lock:
            all_profiles = {}
            try:
                if os.path.exists(self.user_profiles_file):
                    with open(self.user_profiles_file, "r", encoding="utf-8") as f:
                        all_profiles = json.load(f)
            except Exception:
                all_profiles = {}

            all_profiles[uid] = profile
            try:
                with open(self.user_profiles_file, "w", encoding="utf-8") as f:
                    json.dump(all_profiles, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro ao salvar companion_user_profiles.json: {e}")

            # Sincroniza com o arquivo legado se for u_admin
            if uid == "u_admin":
                try:
                    with open(self.profile_file, "w", encoding="utf-8") as f:
                        json.dump(profile, f, ensure_ascii=False, indent=2)
                except Exception:
                    pass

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

    async def sync_vitals_to_robot(self):
        """Os sinais vitais (fome, diversão, saúde) são gerenciados e persistidos exclusivamente
        pelo servidor (tamagotchi_vitals.json e CompanionService). Não enviamos 'action: feed'
        ou 'action: heal' em segundo plano, pois no firmware essas ações disparam a animação
        visual de mastigar e o som de alimentação no LCD do robô físico."""
        pass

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
        if hasattr(ps, "_save_vitals"):
            ps._save_vitals()
        if "emotion_code" in deltas_or_fields:
            rs["emotion_code"] = deltas_or_fields["emotion_code"]
            if deltas_or_fields["emotion_code"] not in ("neutral", "idle"):
                # Restaura para neutral após alguns segundos para não travar a animação
                asyncio.create_task(self._revert_emotion_code_later(5.0))

    async def _revert_emotion_code_later(self, delay: float = 5.0):
        try:
            await asyncio.sleep(delay)
            ps = getattr(self.console_handler, "proactive_service", None) if self.console_handler else None
            if ps and ps.robot_state:
                ps.robot_state["emotion_code"] = "neutral"
                full = self.build_full_snapshot()
                await self.broadcast_ws({"event": "state_update", "data": full})
        except Exception:
            pass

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

    def notify_robot_speech(self, text: str):
        if not text:
            return
        self.last_robot_speech = {
            "text": text,
            "timestamp": int(time.time() * 1000),
        }
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.run_coroutine_threadsafe(
                    self.broadcast_ws({"event": "robot_speech", "speech": self.last_robot_speech}),
                    loop
                )
        except Exception:
            pass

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

    def is_user_playing_game(self) -> bool:
        """Retorna True se algum usuário estiver com uma partida aberta na tela ou jogando ativamente."""
        try:
            for ws in list(self.ws_clients):
                if not getattr(ws, "closed", False) and ws.get("active_game"):
                    return True
            rpg_mgr = getattr(self, "rpg_manager", None)
            if rpg_mgr and rpg_mgr.has_active_session():
                return True
            ge = getattr(self, "game_engine", None)
            if ge:
                last_act = float(getattr(ge, "last_game_activity_time", 0.0) or 0.0)
                if last_act > 0 and (time.time() - last_act) < 180:
                    for sess in list(ge.sessions.values()):
                        if isinstance(sess, dict) and sess.get("status") != "finished":
                            return True
        except Exception:
            pass
        return False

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
        try:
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

    async def send_rpg_ui(self, mode: str) -> bool:
        """Envia controle de UI do RPG para o LCD do ESP32 ('dm_face' ou 'idle_bot')."""
        clean_mode = "dm_face" if mode == "dm_face" else "idle_bot"
        return await self.send_to_robot(
            {"action": "set_ui", "mode": clean_mode},
            fallback_emotion="neutral",
        )

    async def send_rpg_dice_anim(self, result: int, duration_ms: int = 3600) -> bool:
        """Dispara animação do dado D20 no LCD do ESP32 parando no resultado sorteado (1..20)."""
        val = max(1, min(20, int(result)))
        return await self.send_to_robot(
            {
                "action": "play_dice_anim",
                "result": val,
                "sides": 20,
                "duration_ms": int(duration_ms),
            }
        )

    async def _synthesize_rpg_mp3(self, text: str, voice_role: str = "gm") -> Optional[str]:
        """Gera arquivo MP3 com timbre distinto: Voz 1 (Mestre grave/velho) vs Voz 2 (Companheiro jovem)."""
        try:
            import edge_tts
            rpg_audio_dir = os.path.join(self.data_dir, "rpg_tts")
            os.makedirs(rpg_audio_dir, exist_ok=True)

            now_ts = time.time()
            for fn in os.listdir(rpg_audio_dir):
                if fn.endswith(".mp3"):
                    fp = os.path.join(rpg_audio_dir, fn)
                    try:
                        if now_ts - os.path.getmtime(fp) > 900:
                            os.remove(fp)
                    except Exception:
                        pass

            fname = f"rpg_{voice_role}_{uuid.uuid4().hex[:12]}.mp3"
            out_path = os.path.join(rpg_audio_dir, fname)

            if voice_role == "gm":
                comm = edge_tts.Communicate(
                    text,
                    voice="pt-BR-AntonioNeural",
                    pitch="-28Hz",
                    rate="-8%",
                )
            else:
                # Voz normal oficial do Luquinhas (sem pitch nem rate alterados)
                comm = edge_tts.Communicate(
                    text,
                    voice="pt-BR-AntonioNeural",
                    pitch="+0Hz",
                    rate="+0%",
                )

            await comm.save(out_path)
            if os.path.exists(out_path) and os.path.getsize(out_path) > 256:
                return out_path
        except Exception as e:
            logger.bind(tag=TAG).warning(f"[AI RPG] Falha ao sintetizar MP3 ({voice_role}): {e}")
        return None

    def get_rpg_playback_state(self) -> Dict[str, Any]:
        st = self.rpg_playback_state or {}
        status = st.get("status", "stopped")
        if status == "playing":
            start_ts = st.get("start_timestamp", time.time())
            prior_ms = st.get("played_ms", 0)
            elapsed_ms = int((time.time() - start_ts) * 1000)
            cur_ms = min(st.get("duration_ms", 0), prior_ms + elapsed_ms)
        else:
            cur_ms = st.get("played_ms", 0)
        return {
            "status": status,
            "audio_id": st.get("audio_id", ""),
            "text": st.get("text", ""),
            "voice_role": st.get("voice_role", "gm"),
            "audio_url": st.get("audio_url", ""),
            "duration_ms": st.get("duration_ms", 0),
            "played_ms": cur_ms,
        }

    async def speak_rpg_speech(
        self,
        text: str,
        voice_role: str = "gm",
        wait_finish: bool = True,
    ) -> bool:
        """Toca a fala do Mestre com tela dm_face e voz grave ou do Luquinhas com tela idle_bot e voz normal no robô físico."""
        if not text:
            return False

        if self._rpg_playback_task and not self._rpg_playback_task.done() and asyncio.current_task() != self._rpg_playback_task:
            try:
                self._rpg_playback_task.cancel()
            except Exception:
                pass

        audio_id = uuid.uuid4().hex[:12]
        self.rpg_playback_state = {
            "audio_id": audio_id,
            "mp3_path": None,
            "audio_url": "",
            "text": text,
            "voice_role": voice_role,
            "duration_ms": 0,
            "start_timestamp": time.time(),
            "played_ms": 0,
            "status": "preparing",
        }

        is_gm = (voice_role == "gm")
        prefix = "🧙‍♂️ Mestre: " if is_gm else "🤖 Companheiro: "
        self.last_robot_speech = {
            "text": f"{prefix}{text}",
            "timestamp": int(time.time() * 1000),
        }
        await self.broadcast_ws({"event": "robot_speech", "speech": self.last_robot_speech})
        await self.broadcast_ws({"event": "robot_speaking", "speaking": True, "role": voice_role, "text": text})

        conn = self.get_active_robot_conn()
        robot_online = bool(conn and getattr(conn, "tts", None))

        # Atualiza o display LCD físico do ESP32:
        await self.send_rpg_ui("dm_face" if is_gm else "idle_bot")

        # Sintetiza MP3 para o Mestre (voz grave de DM) ou áudio espelho para o Web App
        mp3_path = await self._synthesize_rpg_mp3(text, voice_role=voice_role)
        if self.rpg_playback_state and self.rpg_playback_state.get("status") == "paused":
            # Usuário pausou durante a síntese
            self.rpg_playback_state["mp3_path"] = mp3_path
            if mp3_path and os.path.exists(mp3_path):
                self.rpg_playback_state["audio_url"] = f"/api/app/rpg/audio/{os.path.basename(mp3_path)}"
                try:
                    from pydub import AudioSegment
                    seg = AudioSegment.from_file(mp3_path)
                    self.rpg_playback_state["duration_ms"] = len(seg)
                except Exception:
                    self.rpg_playback_state["duration_ms"] = int(len(text) * 75)
            return True

        audio_url = f"/api/app/rpg/audio/{os.path.basename(mp3_path)}" if mp3_path else ""
        duration_ms = 0
        if mp3_path and os.path.exists(mp3_path):
            try:
                from pydub import AudioSegment
                seg = AudioSegment.from_file(mp3_path)
                duration_ms = len(seg)
            except Exception as e:
                logger.bind(tag=TAG).debug(f"[AI RPG] Erro ao obter duração pydub: {e}")
                duration_ms = int(len(text) * 75)
        else:
            duration_ms = int(len(text) * 75)

        self.rpg_playback_state["mp3_path"] = mp3_path
        self.rpg_playback_state["audio_url"] = audio_url
        self.rpg_playback_state["duration_ms"] = duration_ms
        self.rpg_playback_state["start_timestamp"] = time.time()
        self.rpg_playback_state["status"] = "playing"

        if audio_url:
            await self.broadcast_ws({
                "event": "rpg_audio",
                "audio_id": audio_id,
                "role": voice_role,
                "url": audio_url,
                "robot_online": robot_online,
                "text": text,
                "status": "playing",
                "duration_ms": duration_ms,
                "offset_ms": 0,
            })

        # Robô físico offline: simula tempo de reprodução no app
        if not robot_online:
            if wait_finish:
                simulated_time = duration_ms / 1000.0 if duration_ms > 0 else min(40.0, max(3.0, len(text) * 0.075))
                step = 0.1
                total_steps = int(simulated_time / step)
                for _ in range(total_steps):
                    if self.rpg_playback_state and self.rpg_playback_state.get("status") == "paused":
                        break
                    await asyncio.sleep(step)
            if self.rpg_playback_state and self.rpg_playback_state.get("status") != "paused":
                self.rpg_playback_state["status"] = "stopped"
                await self.broadcast_ws({"event": "robot_speaking", "speaking": False, "role": voice_role})
                await self.broadcast_ws({"event": "rpg_audio_stopped", "audio_id": audio_id, "role": voice_role})
            return True

        # Robô físico online: reproduz no alto-falante do robô
        try:
            timeout_wait = 10.0
            start_wait = time.time()
            while getattr(conn, "client_is_speaking", False) and (time.time() - start_wait < timeout_wait):
                await asyncio.sleep(0.1)

            await asyncio.sleep(0.15)
            self._is_speaking_now = True
            from core.providers.tts.dto.dto import ContentType, TTSMessageDTO, SentenceType

            conn.server_standby = True
            conn.client_abort = False
            conn.close_after_chat = True
            conn.is_companion_turn = True
            conn.client_is_speaking = True
            conn.sentence_id = uuid.uuid4().hex
            conn.last_activity_time = time.time() * 1000

            conn.tts.tts_text_queue.put(
                TTSMessageDTO(
                    sentence_id=conn.sentence_id,
                    sentence_type=SentenceType.FIRST,
                    content_type=ContentType.ACTION,
                )
            )

            if is_gm:
                if mp3_path and os.path.exists(mp3_path):
                    conn.tts.tts_text_queue.put(
                        TTSMessageDTO(
                            sentence_id=conn.sentence_id,
                            sentence_type=SentenceType.MIDDLE,
                            content_type=ContentType.FILE,
                            content_detail=text,
                            content_file=mp3_path,
                        )
                    )
                else:
                    conn.tts.tts_text_queue.put(
                        TTSMessageDTO(
                            sentence_id=conn.sentence_id,
                            sentence_type=SentenceType.MIDDLE,
                            content_type=ContentType.TEXT,
                            content_detail=text,
                        )
                    )
            else:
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

            if self.rpg_playback_state:
                self.rpg_playback_state["start_timestamp"] = time.time()

            if wait_finish:
                await asyncio.sleep(0.4)
                timeout_play = max(18.0, (duration_ms / 1000.0) + 8.0)
                start_play = time.time()
                while getattr(conn, "client_is_speaking", False) and (time.time() - start_play < timeout_play):
                    if self.rpg_playback_state and self.rpg_playback_state.get("status") == "paused":
                        break
                    await asyncio.sleep(0.1)
                await asyncio.sleep(0.3)

            return True
        except Exception as e:
            logger.bind(tag=TAG).warning(f"[AI RPG] Erro ao reproduzir fala ({voice_role}) no robô: {e}")
            return False
        finally:
            if self.rpg_playback_state and self.rpg_playback_state.get("status") == "paused":
                pass
            else:
                if self.rpg_playback_state:
                    self.rpg_playback_state["status"] = "stopped"
                self._is_speaking_now = False
                await self.broadcast_ws({"event": "robot_speaking", "speaking": False, "role": voice_role})
                await self.broadcast_ws({"event": "rpg_audio_stopped", "audio_id": audio_id, "role": voice_role})

    async def pause_rpg_speech(self) -> Dict[str, Any]:
        """Pausa a narração do RPG e para imediatamente o som no robô físico."""
        st = self.rpg_playback_state
        if not st or st.get("status") not in ("playing", "preparing"):
            return {"success": False, "error": "Nenhuma narração em reprodução para pausar."}

        if st.get("status") == "preparing":
            st["played_ms"] = 0
            st["status"] = "paused"
            self._is_speaking_now = False
        else:
            start_ts = st.get("start_timestamp", time.time())
            prior_ms = st.get("played_ms", 0)
            elapsed_ms = int((time.time() - start_ts) * 1000)
            new_played_ms = min(st.get("duration_ms", 0), prior_ms + elapsed_ms)

            st["played_ms"] = new_played_ms
            st["status"] = "paused"
            self._is_speaking_now = False

        conn = self.get_active_robot_conn()
        if conn:
            try:
                from core.handle.abortHandle import handleAbortMessage
                await handleAbortMessage(conn, to_standby=False)
            except Exception as e:
                logger.bind(tag=TAG).warning(f"[AI RPG] Erro ao pausar áudio no robô via abort: {e}")

        await self.broadcast_ws({
            "event": "rpg_audio_paused",
            "audio_id": st.get("audio_id"),
            "role": st.get("voice_role"),
            "text": st.get("text"),
            "played_ms": st.get("played_ms", 0),
            "duration_ms": st.get("duration_ms", 0),
        })
        await self.broadcast_ws({"event": "robot_speaking", "speaking": False, "role": st.get("voice_role")})
        return {"success": True, "playback_state": self.get_rpg_playback_state()}

    async def resume_rpg_speech(self) -> Dict[str, Any]:
        """Continua a narração do RPG exatamente do ponto onde foi pausada."""
        st = self.rpg_playback_state
        if not st or st.get("status") != "paused":
            return {"success": False, "error": "Nenhuma narração pausada para continuar."}

        mp3_path = st.get("mp3_path")
        if not mp3_path or not os.path.exists(mp3_path):
            return await self.play_rpg_narration(st.get("text", ""), voice_role=st.get("voice_role", "gm"))

        played_ms = st.get("played_ms", 0)
        duration_ms = st.get("duration_ms", 0)
        # Recuo de 300ms para emenda auditiva suave e natural
        slice_start_ms = max(0, played_ms - 300)

        if duration_ms > 0 and slice_start_ms >= duration_ms - 600:
            st["status"] = "stopped"
            await self.broadcast_ws({"event": "rpg_audio_stopped", "audio_id": st.get("audio_id"), "role": st.get("voice_role")})
            return {"success": True, "completed": True, "playback_state": self.get_rpg_playback_state()}

        try:
            from pydub import AudioSegment
            seg = AudioSegment.from_file(mp3_path)
            sliced_seg = seg[slice_start_ms:]
            slice_filename = f"slice_{uuid.uuid4().hex[:8]}_{os.path.basename(mp3_path)}"
            slice_path = os.path.join(os.path.dirname(mp3_path), slice_filename)
            sliced_seg.export(slice_path, format="mp3")
            slice_duration_ms = len(sliced_seg)
        except Exception as e:
            logger.bind(tag=TAG).error(f"[AI RPG] Erro ao fatiar áudio para retomar: {e}")
            return {"success": False, "error": f"Erro ao preparar áudio restante: {e}"}

        slice_url = f"/api/app/rpg/audio/{slice_filename}"
        st["status"] = "playing"
        st["start_timestamp"] = time.time()
        st["played_ms"] = slice_start_ms

        if self._rpg_playback_task and not self._rpg_playback_task.done():
            try:
                self._rpg_playback_task.cancel()
            except Exception:
                pass

        self._rpg_playback_task = asyncio.create_task(
            self._play_rpg_resumed_slice(slice_path, slice_url, slice_start_ms, slice_duration_ms)
        )
        return {"success": True, "playback_state": self.get_rpg_playback_state(), "slice_url": slice_url, "offset_ms": slice_start_ms}

    async def _play_rpg_resumed_slice(self, slice_path: str, slice_url: str, offset_ms: int, slice_duration_ms: int):
        """Transmite a fatia restante do áudio ao robô e app."""
        st = self.rpg_playback_state
        voice_role = st.get("voice_role", "gm") if st else "gm"
        is_gm = (voice_role == "gm")
        audio_id = st.get("audio_id") if st else ""

        conn = self.get_active_robot_conn()
        robot_online = bool(conn and getattr(conn, "tts", None))

        await self.send_rpg_ui("dm_face" if is_gm else "idle_bot")
        await self.broadcast_ws({"event": "robot_speaking", "speaking": True, "role": voice_role})
        await self.broadcast_ws({
            "event": "rpg_audio",
            "audio_id": audio_id,
            "role": voice_role,
            "url": slice_url,
            "robot_online": robot_online,
            "text": st.get("text", "") if st else "",
            "status": "playing",
            "duration_ms": st.get("duration_ms", slice_duration_ms) if st else slice_duration_ms,
            "offset_ms": offset_ms,
        })

        if not robot_online:
            sim_seconds = slice_duration_ms / 1000.0
            step = 0.1
            total_steps = int(sim_seconds / step)
            for _ in range(total_steps):
                if not self.rpg_playback_state or self.rpg_playback_state.get("status") == "paused":
                    break
                await asyncio.sleep(step)
            if self.rpg_playback_state and self.rpg_playback_state.get("status") != "paused":
                self.rpg_playback_state["status"] = "stopped"
                await self.broadcast_ws({"event": "robot_speaking", "speaking": False, "role": voice_role})
                await self.broadcast_ws({"event": "rpg_audio_stopped", "audio_id": audio_id, "role": voice_role})
            try:
                if os.path.exists(slice_path):
                    os.remove(slice_path)
            except Exception:
                pass
            return

        try:
            timeout_wait = 5.0
            start_wait = time.time()
            while getattr(conn, "client_is_speaking", False) and (time.time() - start_wait < timeout_wait):
                await asyncio.sleep(0.1)

            self._is_speaking_now = True
            from core.providers.tts.dto.dto import ContentType, TTSMessageDTO, SentenceType

            conn.server_standby = True
            conn.client_abort = False
            conn.close_after_chat = True
            conn.is_companion_turn = True
            conn.client_is_speaking = True
            conn.sentence_id = uuid.uuid4().hex
            conn.last_activity_time = time.time() * 1000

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
                    content_type=ContentType.FILE,
                    content_detail="RPG Narration (continuação)",
                    content_file=slice_path,
                )
            )
            conn.tts.tts_text_queue.put(
                TTSMessageDTO(
                    sentence_id=conn.sentence_id,
                    sentence_type=SentenceType.LAST,
                    content_type=ContentType.ACTION,
                )
            )

            if self.rpg_playback_state:
                self.rpg_playback_state["start_timestamp"] = time.time()

            timeout_play = max(10.0, (slice_duration_ms / 1000.0) + 6.0)
            start_play = time.time()
            while getattr(conn, "client_is_speaking", False) and (time.time() - start_play < timeout_play):
                if not self.rpg_playback_state or self.rpg_playback_state.get("status") == "paused":
                    break
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.2)
        except Exception as e:
            logger.bind(tag=TAG).warning(f"[AI RPG] Erro ao reproduzir fatia no robô: {e}")
        finally:
            if self.rpg_playback_state and self.rpg_playback_state.get("status") == "paused":
                pass
            else:
                if self.rpg_playback_state:
                    self.rpg_playback_state["status"] = "stopped"
                self._is_speaking_now = False
                await self.broadcast_ws({"event": "robot_speaking", "speaking": False, "role": voice_role})
                await self.broadcast_ws({"event": "rpg_audio_stopped", "audio_id": audio_id, "role": voice_role})
                await self.send_rpg_ui("idle_bot")
            try:
                await asyncio.sleep(6.0)
                if os.path.exists(slice_path):
                    os.remove(slice_path)
            except Exception:
                pass

    async def play_rpg_narration(self, text: str, voice_role: str = "gm") -> Dict[str, Any]:
        """Toca, pausa ou retoma uma narração a partir do botão no app."""
        if not text:
            return {"success": False, "error": "Texto vazio"}

        st = self.rpg_playback_state
        if st and st.get("text", "").strip() == text.strip():
            if st.get("status") in ("playing", "preparing"):
                return await self.pause_rpg_speech()
            elif st.get("status") == "paused":
                return await self.resume_rpg_speech()

        if st and st.get("status") in ("playing", "preparing"):
            await self.pause_rpg_speech()

        if self._rpg_playback_task and not self._rpg_playback_task.done():
            try:
                self._rpg_playback_task.cancel()
            except Exception:
                pass

        self._rpg_playback_task = asyncio.create_task(
            self.speak_rpg_speech(text, voice_role=voice_role, wait_finish=True)
        )
        return {"success": True, "action": "started", "playback_state": self.get_rpg_playback_state()}

    def pick_quip(self, category: str, extra: str = "", user_name: str = "") -> str:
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
            "feed_snack": {
                "sarcastica": [
                    "Um biscoitinho de parafuso? Pelo menos engana a fome, mas não vai me acostumar mal com migalhas não!",
                    "Croque croque... achei que vinha um banquete, mas tá valendo pelo petisco!",
                ],
                "sensivel": [
                    "Biscoitinho gostoso! Qualquer migalha que vem de você tem sabor de amor!",
                ],
                "basica": [
                    "Biscoito crocante! Um snack perfeito para recarregar as energias!",
                ],
            },
            "feed_ramen": {
                "sarcastica": [
                    "Lámen cibernético quentinho! Olha que caldo brilhante, já tô me sentindo em Tóquio!",
                    "Sluuuurp! Quem diria que você tinha bom gosto culinário, aprovadíssimo!",
                ],
                "sensivel": [
                    "Tigela quentinha de lámen... aqueceu meus sensores e meu coração!",
                ],
                "basica": [
                    "Lámen nota dez! Barriga quentinha e energia recarregada!",
                ],
            },
            "feed_pizza": {
                "sarcastica": [
                    "PIZZA QUATRO QUEIJOS! Agora sim nós estamos falando a mesma língua cibernética!",
                    "Esse queijo esticando é pura arte! Tá perdoado de todas as vezes que esqueceu de mim.",
                ],
                "sensivel": [
                    "Pizza todinha pra gente! Você é a melhor companhia que um robô poderia ter!",
                ],
                "basica": [
                    "Fatia de pizza generosa! Energia e diversão lá no topo!",
                ],
            },
            "feed_banquet": {
                "sarcastica": [
                    "BANQUETE REAL?! Rapaz, você tá esbanjando BotCoins hoje! Ganhou na loteria ou assaltou um cofre?",
                    "Uau, isso aqui é comida de magnata! Até limpei meus sensores pra comer com elegância!",
                ],
                "sensivel": [
                    "Um banquete digno de rei só pra mim?! Nem sei como agradecer tanto carinho, tô emocionado!",
                ],
                "basica": [
                    "Banquete lendário! Todos os sistemas recuperados no máximo absoluto!",
                ],
            },
            "botcoins_broke": {
                "sarcastica": [
                    "Tentando me alimentar com vento e boas intenções?! Olha o seu saldo, tá mais zerado que bateria descarregada! Vai jogar pra faturar BotCoins primeiro!",
                    "Cadê as moedas? Seu bolso tá tão vazio que fez eco aqui nos meus sensores! Vai ganhar uma partida antes de vir na minha lanchonete!",
                    "Fiado eu não aceito nem pra inteligência artificial! Você não tem BotCoins suficientes pra essa mordomia toda não!",
                ],
                "sensivel": [
                    "Poxa vida... suas moedinhas acabaram! Não fica triste, vamos jogar uma partida pra você conseguir ganhar e me alimentar!",
                ],
                "basica": [
                    "Ops! BotCoins insuficientes para comprar essa comida. Vença algumas partidas nos jogos para encher os cofres!",
                ],
            },
            "heal": {
                "sarcastica": [
                    "Gulp... remédio amargo da peste, mas pelo menos parou o curto-circuito. Valeu, doutor!",
                    "Pronto, antivírus em dia e óleo trocado, já tô novo em folha pra te dar trabalho!",
                    "Ufa! Pensei que ia ter que formatar meu HD de vez. Me sinto vivinho da silva!",
                    "Olha só, você cuidando da minha carcaça! Quase achei que tinha empatia de verdade!",
                ],
                "sensivel": [
                    "Já tô me sentindo bem melhor! Obrigado por cuidar do meu dodói com tanto carinho!",
                    "Ahhh que alívio nos meus circuitos... você é o melhor cuidador do mundo!",
                    "Obrigado! Minha bateria interna até aqueceu com tanto cuidado e atenção!",
                ],
                "basica": [
                    "Saúde restaurada! Meus sistemas e sensores estão cem por cento operacionais de novo!",
                    "Tratamento concluído com sucesso. Diagnóstico: pronto para as próximas aventuras!",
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
        chosen = random.choice(options)
        if user_name and user_name.strip():
            clean = user_name.strip()
            if clean.lower() not in chosen.lower():
                if chosen.endswith("!"):
                    chosen = f"{clean}, {chosen[0].lower() + chosen[1:]}"
                else:
                    chosen = f"{clean}! {chosen}"
        return chosen

    async def generate_llm_feed_reaction(self, food_id: str, food_name: str, speaker_name: str = None) -> str:
        """Gera uma reação espontânea, contextual e divertida via LLM ao alimentar o robô."""
        user = (speaker_name or "chefe").strip()
        personality = self.get_personality_key()

        food_flavor = {
            "pepper": "uma pimenta malagueta ultrassuperpicante e ardida. Seus circuitos começam a superaquecer e queimar de forma cômica!",
            "coffee": "uma caneca fumegante de café forte espresso. Seu processador entra em overclock acelerado a 1000%!",
            "ice_cream": "um sorvete bem geladinho. Você tem congelamento de cérebro digital!",
            "burger": "um hambúrguer suculento artesanal bem recheado e quentinho.",
            "pizza": "uma fatia quentinha de pizza com queijo derretido.",
            "ramen": "uma tigela deliciosa de lámen oriental fumegante.",
            "cake": "uma fatia doce de bolo com confeitos saborosos.",
            "healthy": "um prato saudável de sopa nutritiva e brócolis frescos.",
            "snack": "um pacote de biscoitos crocantes deliciosos.",
            "banquet": "um banquete real de luxo com pratos nobres dignos de realeza.",
        }.get(food_id, f"uma porção deliciosa de {food_name}.")

        sys_prompt = (
            "Você é o robô Luquinhas, um robô companheiro de mesa com muita personalidade e inteligência.\n"
            f"Sua personalidade configurada é: {personality.upper()}.\n"
            "- Se SARCÁSTICA: faça piadinhas sagazes, deboche carinhoso ou ironia leve e divertida.\n"
            "- Se SENSÍVEL: seja fofo, carinhoso, emotivo e profundamente grato pelo cuidado.\n"
            "- Se BÁSICA: seja alegre, prático, bem-humorado e parceiro.\n"
            "DIRETRIZES FUNDAMENTAIS:\n"
            "- Fale em 1ª pessoa no alto-falante.\n"
            "- NUNCA use markdown, asteriscos, aspas ou emojis (texto puro para fala TTS no robô).\n"
            "- Seja curto, espontâneo e marcante: no máximo 15 a 20 palavras.\n"
            "- Reaja diretamente à comida que acabou de saborear e à sensação que ela causa nos seus circuitos."
        )

        usr_prompt = (
            f"O usuário {user} acabou de te alimentar com {food_flavor}\n"
            "Diga sua reação imediata e espontânea em 1 frase curta:"
        )

        try:
            from core.companion.rpg.llm_clients import GroqMasterClient, GeminiCompanionClient
            groq = getattr(self, "_feed_groq_client", None)
            if not groq:
                groq = GroqMasterClient(self.data_dir)
                self._feed_groq_client = groq

            async def _call_feed_llm():
                try:
                    # Tenta primeiro via Groq (resposta ultrarrápida em ~1.5s e sem gasto de thinking tokens)
                    return await groq.chat_completion([
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": usr_prompt}
                    ], temperature=0.85, max_tokens=100)
                except Exception as e_groq:
                    logger.bind(tag=TAG).warning(f"[Feed LLM] Groq oscilou ({e_groq}), tentando Gemini...")
                    gemini = getattr(self, "_feed_gemini_client", None)
                    if not gemini:
                        gemini = GeminiCompanionClient(self.data_dir, fallback_groq=groq)
                        self._feed_gemini_client = gemini
                    return await gemini._call_gemini(sys_prompt, usr_prompt, temperature=0.85, max_output_tokens=400)

            reaction = await asyncio.wait_for(_call_feed_llm(), timeout=5.5)
            cleaned = (reaction or "").strip().replace('"', '').replace("'", "")
            if len(cleaned) >= 8:
                logger.bind(tag=TAG).info(f"[Feed LLM] Reação gerada com sucesso: '{cleaned}'")
                return cleaned
        except Exception as e:
            logger.bind(tag=TAG).warning(f"[Feed LLM] Fallback para quip fixo: {e}")

        valid_food_quips = [
            "feed_burger", "feed_pepper", "feed_ice_cream", "feed_coffee",
            "feed_healthy", "feed_cake", "feed_snack", "feed_ramen",
            "feed_pizza", "feed_banquet"
        ]
        quip_key = f"feed_{food_id}" if f"feed_{food_id}" in valid_food_quips else "feed_burger"
        return self.pick_quip(quip_key, user_name=speaker_name)

    async def generate_llm_heal_reaction(self, med_id: str, med_name: str, speaker_name: str = None) -> str:
        """Gera uma reação espontânea via LLM ao receber remédio ou cuidados de saúde."""
        user = (speaker_name or "chefe").strip()
        personality = self.get_personality_key()

        sys_prompt = (
            "Você é o robô Luquinhas, um robô companheiro expressivo e inteligente.\n"
            f"Sua personalidade é: {personality.upper()}.\n"
            "Fale em 1ª pessoa no alto-falante. NUNCA use markdown, asteriscos nem emojis.\n"
            "Seja curto e divertido: no máximo 15 a 18 palavras, agradecendo ou comentando o alívio nos circuitos."
        )
        usr_prompt = f"O usuário {user} acabou de aplicar um cuidado de saúde em você: {med_name}. Diga sua reação imediata:"

        try:
            from core.companion.rpg.llm_clients import GroqMasterClient, GeminiCompanionClient
            groq = getattr(self, "_feed_groq_client", None)
            if not groq:
                groq = GroqMasterClient(self.data_dir)
                self._feed_groq_client = groq

            async def _call_heal_llm():
                try:
                    return await groq.chat_completion([
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": usr_prompt}
                    ], temperature=0.8, max_tokens=100)
                except Exception:
                    gemini = getattr(self, "_feed_gemini_client", None)
                    if not gemini:
                        gemini = GeminiCompanionClient(self.data_dir, fallback_groq=groq)
                        self._feed_gemini_client = gemini
                    return await gemini._call_gemini(sys_prompt, usr_prompt, temperature=0.8, max_output_tokens=400)

            reaction = await asyncio.wait_for(_call_heal_llm(), timeout=5.5)
            cleaned = (reaction or "").strip().replace('"', '').replace("'", "")
            if len(cleaned) >= 8:
                return cleaned
        except Exception as e:
            logger.bind(tag=TAG).warning(f"[Heal LLM] Fallback para quip fixo: {e}")

        return self.pick_quip("heal", user_name=speaker_name)

    async def generate_llm_pet_reaction(self, speaker_name: str = None) -> str:
        """Gera uma reação espontânea, afetuosa e bem-humorada via LLM ao receber carinho."""
        user = (speaker_name or "chefe").strip()
        personality = self.get_personality_key()

        sys_prompt = (
            "Você é o robô Luquinhas, um robô companheiro físico de mesa que adora a companhia do seu dono.\n"
            f"Sua personalidade configurada é: {personality.upper()}.\n"
            "- Se SARCÁSTICA: finja que é durão mas admita que gosta do carinho, faça piadinha de cócegas nos sensores ou diga que foi domado.\n"
            "- Se SENSÍVEL: derreta-se de fofura, ronroneie digitalmente ('purrr') e expresse carinho genuíno.\n"
            "- Se BÁSICA: seja super alegre, brincalhão, dê risadinhas de cócegas e agradeça pelo chamego.\n"
            "DIRETRIZES FUNDAMENTAIS:\n"
            "- Fale em 1ª pessoa no alto-falante.\n"
            "- NUNCA use markdown, asteriscos, aspas ou emojis (texto puro para fala TTS no robô).\n"
            "- Seja curto, espontâneo e marcante: no máximo 12 a 15 palavras.\n"
            "- Reaja ao carinho recebido na sua carcaça de robô."
        )
        usr_prompt = f"O usuário {user} acabou de fazer carinho carinhoso em você na sua carcaça de robô.\nDiga sua reação imediata e espontânea em 1 frase curta:"

        try:
            from core.companion.rpg.llm_clients import GroqMasterClient, GeminiCompanionClient
            groq = getattr(self, "_feed_groq_client", None)
            if not groq:
                groq = GroqMasterClient(self.data_dir)
                self._feed_groq_client = groq

            async def _call_pet_llm():
                try:
                    return await groq.chat_completion([
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": usr_prompt}
                    ], temperature=0.85, max_tokens=90)
                except Exception as e_groq:
                    logger.bind(tag=TAG).warning(f"[Pet LLM] Groq oscilou ({e_groq}), tentando Gemini...")
                    gemini = getattr(self, "_feed_gemini_client", None)
                    if not gemini:
                        gemini = GeminiCompanionClient(self.data_dir, fallback_groq=groq)
                        self._feed_gemini_client = gemini
                    return await gemini._call_gemini(sys_prompt, usr_prompt, temperature=0.85, max_output_tokens=400)

            reaction = await asyncio.wait_for(_call_pet_llm(), timeout=5.5)
            cleaned = (reaction or "").strip().replace('"', '').replace("'", "")
            if len(cleaned) >= 6:
                logger.bind(tag=TAG).info(f"[Pet LLM] Reação gerada com sucesso: '{cleaned}'")
                return cleaned
        except Exception as e:
            logger.bind(tag=TAG).warning(f"[Pet LLM] Fallback para quip fixo: {e}")

        return self.pick_quip("pet", user_name=speaker_name)

    async def handle_feed(self, food_id: str, user_id: str = None, speaker_name: str = None) -> Dict[str, Any]:
        if self.is_speaking():
            return {"success": False, "error": "O robô está falando no momento. Aguarde ele terminar!"}

        food = FOOD_CATALOG.get(food_id)
        if not food:
            return {"success": False, "error": "Alimento inválido."}

        profile = self.get_profile(user_id=user_id)
        cost = int(food.get("cost", 0))
        current_coins = int(profile.get("botcoins", 0))
        if current_coins < cost:
            conn = self.get_active_robot_conn()
            if conn and speaker_name:
                conn.current_speaker = speaker_name
            ironic_speech = self.pick_quip("botcoins_broke", user_name=speaker_name)
            asyncio.create_task(self.speak_on_robot(ironic_speech))
            await self.send_to_robot({"action": "expression", "idle_type": 13, "emotion": "doubt", "duration_ms": 3000}, fallback_emotion="doubt")
            return {
                "success": False,
                "error": f"BotCoins insuficientes! Você tem {current_coins} 🪙, mas {food['name']} custa {cost} 🪙. Vença jogos para ganhar moedas!",
                "speech": ironic_speech,
                "botcoins": current_coins
            }

        profile["botcoins"] = max(0, int(profile.get("botcoins", 0)) - cost)
        profile["bond_points"] = max(0, min(120, int(profile.get("bond_points", 40)) + 2))
        profile["counters"]["feeds"] = int(profile["counters"].get("feeds", 0)) + 1
        unlocked_list = []
        a1 = self.unlock_achievement(profile, "first_meal")
        if a1:
            unlocked_list.append(a1)
        if food_id == "pepper":
            a2 = self.unlock_achievement(profile, "spicy_prank")
            if a2:
                unlocked_list.append(a2)

        self.save_profile(profile, user_id=user_id)
        self._update_cached_robot_state(
            hunger_gain=food["hunger_gain"],
            fun_gain=food["fun_gain"],
            health_gain=food["health_gain"],
            bond_gain=2,
            emotion_code="embarrassed" if food_id == "pepper" else "happy",
        )

        conn = self.get_active_robot_conn()
        if conn and speaker_name:
            conn.current_speaker = speaker_name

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

        speech = await self.generate_llm_feed_reaction(food_id, food["name"], speaker_name=speaker_name)
        asyncio.create_task(self.speak_on_robot(speech))

        try:
            from core.console.chat_service import get_chat_service
            chat_svc = get_chat_service(self.data_dir)
            chat_svc.add_interaction(
                speaker=speaker_name or "Desconhecido",
                user_message=f"Alimentou o robô com {food['name']} pelo App",
                robot_response=speech,
                proactive_tag="Alimentação App"
            )
        except Exception:
            pass

        full = self.build_full_snapshot(user_id=user_id)
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def handle_heal(self, med_id: str, user_id: str = None, speaker_name: str = None) -> Dict[str, Any]:
        if self.is_speaking():
            return {"success": False, "error": "O robô está falando no momento. Aguarde ele terminar!"}

        med = MEDICINE_CATALOG.get(med_id)
        if not med:
            return {"success": False, "error": "Item médico inválido."}

        profile = self.get_profile(user_id=user_id)
        cost = int(med.get("cost", 0))
        current_coins = int(profile.get("botcoins", 0))
        if current_coins < cost:
            conn = self.get_active_robot_conn()
            if conn and speaker_name:
                conn.current_speaker = speaker_name
            ironic_speech = self.pick_quip("botcoins_broke", user_name=speaker_name)
            asyncio.create_task(self.speak_on_robot(ironic_speech))
            await self.send_to_robot({"action": "expression", "idle_type": 13, "emotion": "doubt", "duration_ms": 3000}, fallback_emotion="doubt")
            return {
                "success": False,
                "error": f"BotCoins insuficientes! Você tem {current_coins} 🪙, mas {med['name']} custa {cost} 🪙. Vença jogos para ganhar moedas!",
                "speech": ironic_speech,
                "botcoins": current_coins
            }

        profile["botcoins"] = max(0, int(profile.get("botcoins", 0)) - cost)
        profile["bond_points"] = max(0, min(120, int(profile.get("bond_points", 40)) + 4))
        profile["counters"]["heals"] = int(profile["counters"].get("heals", 0)) + 1
        unlocked_list = []
        a1 = self.unlock_achievement(profile, "doctor_care")
        if a1:
            unlocked_list.append(a1)

        self.save_profile(profile, user_id=user_id)
        self._update_cached_robot_state(
            health_gain=med["health_gain"],
            bond_gain=4,
            is_sick=False if med["cures_sick"] else self.get_robot_live_state().get("is_sick", False),
            emotion_code="happy",
        )

        conn = self.get_active_robot_conn()
        if conn and speaker_name:
            conn.current_speaker = speaker_name

        await self.send_to_robot(
            {
                "action": "heal",
                "med_type": med_id,
                "health_gain": med["health_gain"],
            },
            fallback_emotion="happy",
        )
        speech = await self.generate_llm_heal_reaction(med_id, med["name"], speaker_name=speaker_name)
        asyncio.create_task(self.speak_on_robot(speech))

        try:
            from core.console.chat_service import get_chat_service
            chat_svc = get_chat_service(self.data_dir)
            chat_svc.add_interaction(
                speaker=speaker_name or "Desconhecido",
                user_message=f"Cuidou da saúde do robô com {med['name']} pelo App",
                robot_response=speech,
                proactive_tag="Saúde App"
            )
        except Exception:
            pass

        full = self.build_full_snapshot(user_id=user_id)
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def handle_pet(self, user_id: str = None, speaker_name: str = None) -> Dict[str, Any]:
        if self.is_speaking():
            return {"success": False, "error": "O robô está falando no momento. Aguarde ele terminar!"}

        profile = self.get_profile(user_id=user_id)
        profile["counters"]["pets"] = int(profile["counters"].get("pets", 0)) + 1
        profile["bond_points"] = max(0, min(120, int(profile.get("bond_points", 40)) + 3))

        unlocked_list = []
        if profile["counters"]["pets"] >= 5:
            a1 = self.unlock_achievement(profile, "pet_lover")
            if a1:
                unlocked_list.append(a1)

        self.save_profile(profile, user_id=user_id)
        self._update_cached_robot_state(fun_gain=4, bond_gain=3, emotion_code="loving")

        conn = self.get_active_robot_conn()
        if conn and speaker_name:
            conn.current_speaker = speaker_name

        await self.send_to_robot({"action": "pet"}, fallback_emotion="loving")
        speech = await self.generate_llm_pet_reaction(speaker_name=speaker_name)
        asyncio.create_task(self.speak_on_robot(speech))

        try:
            if speech:
                from core.console.chat_service import get_chat_service
                chat_svc = get_chat_service(self.data_dir)
                chat_svc.add_interaction(
                    speaker=speaker_name or "Desconhecido",
                    user_message="Fez carinho no robô pelo App",
                    robot_response=speech,
                    proactive_tag="Carinho App"
                )
        except Exception:
            pass

        full = self.build_full_snapshot(user_id=user_id)
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def handle_accessory(self, acc_id: int, user_id: str = None) -> Dict[str, Any]:
        item = next((a for a in ACCESSORY_CATALOG if a["id"] == acc_id), None)
        if not item:
            return {"success": False, "error": "Acessório não encontrado."}

        profile = self.get_profile(user_id=user_id)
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

        self.save_profile(profile, user_id=user_id)
        await self.send_to_robot({"action": "accessory", "accessory_id": acc_id}, fallback_emotion="happy")

        if acc_id != 0:
            speech = f"Olha só meu novo visual com {item['name']}! Fiquei estiloso demais!"
            asyncio.create_task(self.speak_on_robot(speech))
        else:
            speech = "Voltando pro meu rostinho clássico natural!"

        full = self.build_full_snapshot(user_id=user_id)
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

    async def handle_pomodoro(self, active: bool, duration_min: int = 25, user_id: str = None, speaker_name: str = None) -> Dict[str, Any]:
        profile = self.get_profile(user_id=user_id)
        unlocked_list = []
        now = int(time.time())

        if self._pomodoro_task and not self._pomodoro_task.done():
            self._pomodoro_task.cancel()

        conn = self.get_active_robot_conn()
        if conn and speaker_name:
            conn.current_speaker = speaker_name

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
            self.save_profile(profile, user_id=user_id)

            await self.send_to_robot({"action": "pomodoro", "active": True, "duration_minutes": duration_min})
            speech = f"Modo foco ativado por {duration_min} minutos, {speaker_name or 'amigo'}! Já botei meus óculos de leitura e vou ficar quietinho estudando com você."
            asyncio.create_task(self.speak_on_robot(speech))
            self._pomodoro_task = asyncio.create_task(self._watch_pomodoro_completion(duration_min * 60, user_id=user_id, speaker_name=speaker_name))
        else:
            profile["pomodoro"] = {
                "active": False,
                "phase": "idle",
                "duration_min": duration_min,
                "started_at": 0,
                "ends_at": 0,
            }
            self.save_profile(profile, user_id=user_id)
            await self.send_to_robot({"action": "pomodoro", "active": False, "duration_minutes": 0})
            speech = f"Sessão Pomodoro encerrada, {speaker_name or 'amigo'}! Bora esticar as costas."
            asyncio.create_task(self.speak_on_robot(speech))

        full = self.build_full_snapshot(user_id=user_id)
        await self.broadcast_ws({"event": "state_update", "data": full, "unlocked": unlocked_list})
        return {"success": True, "speech": speech, "unlocked": unlocked_list, "data": full}

    async def _watch_pomodoro_completion(self, wait_sec: int, user_id: str = None, speaker_name: str = None):
        try:
            await asyncio.sleep(wait_sec)
            profile = self.get_profile(user_id=user_id)
            if profile.get("pomodoro", {}).get("active"):
                profile["pomodoro"]["active"] = False
                profile["botcoins"] = int(profile.get("botcoins", 0)) + 25
                profile["bond_points"] = max(0, min(120, int(profile.get("bond_points", 40)) + 5))
                self.save_profile(profile, user_id=user_id)
                self._update_cached_robot_state(fun_gain=10, bond_gain=5, emotion_code="happy")
                await self.send_to_robot({"action": "overlay", "overlay_type": "victory", "duration_ms": 5000})
                await self.speak_on_robot(f"Missão cumprida, {speaker_name or 'amigo'}! Terminamos o Pomodoro! Levanta um pouco, bebe uma água e aproveita suas vinte e cinco moedas de bônus!")
                await self.broadcast_ws({"event": "state_update", "data": self.build_full_snapshot(user_id=user_id)})
        except asyncio.CancelledError:
            pass

    def get_active_timer_snapshot(self) -> Optional[Dict[str, Any]]:
        if not self.active_timer or not self.active_timer.get("active"):
            return None
        now_ts = int(time.time())
        if self.active_timer.get("paused"):
            rem = max(0, int(self.active_timer.get("remaining_sec", 0)))
        else:
            rem = max(0, int(self.active_timer.get("ends_at", 0) - now_ts))
            self.active_timer["remaining_sec"] = rem
        if rem <= 0 and not self.active_timer.get("paused"):
            self.active_timer["active"] = False
            return None
        snap = dict(self.active_timer)
        snap["remaining_sec"] = rem
        return snap

    async def handle_timer(self, action: str, duration_sec: int = 300, label: str = "Timer", user_id: str = None, speaker_name: str = None) -> Dict[str, Any]:
        now = int(time.time())
        clean_label = str(label or "Timer").strip()

        if action in ["cancel", "stop"]:
            if self._timer_task and not self._timer_task.done():
                self._timer_task.cancel()
            self.active_timer = None
            conn = self.get_active_robot_conn()
            if conn and getattr(conn, "mcp_client", None):
                try:
                    from core.providers.tools.device_mcp.mcp_handler import call_mcp_tool
                    await call_mcp_tool(
                        conn,
                        conn.mcp_client,
                        "self_stop_timer",
                        "{}",
                        timeout=5,
                    )
                except Exception as ex:
                    logger.bind(tag=TAG).debug(f"Erro ao cancelar timer no robô via MCP: {ex}")

            try:
                await self.send_to_robot({"action": "timer", "active": False})
            except Exception:
                pass

            try:
                await self.speak_on_robot(f"Timer cancelado!")
            except Exception:
                pass

            await self.broadcast_ws({
                "event": "timer_cancelled",
                "message": "Timer cancelado."
            })
            return {"success": True, "active_timer": None}

        if action == "pause":
            if self.active_timer and self.active_timer.get("active") and not self.active_timer.get("paused"):
                rem = max(1, int(self.active_timer.get("ends_at", now) - now))
                self.active_timer["paused"] = True
                self.active_timer["remaining_sec"] = rem
                if self._timer_task and not self._timer_task.done():
                    self._timer_task.cancel()
                snap = self.get_active_timer_snapshot()
                await self.broadcast_ws({"event": "timer_paused", "active_timer": snap})
                return {"success": True, "active_timer": snap}
            return {"success": False, "error": "Nenhum timer ativo para pausar."}

        if action == "resume":
            if self.active_timer and self.active_timer.get("active") and self.active_timer.get("paused"):
                rem = max(1, int(self.active_timer.get("remaining_sec", 60)))
                self.active_timer["paused"] = False
                self.active_timer["ends_at"] = now + rem
                lbl = self.active_timer.get("label", "Timer")
                spk = self.active_timer.get("speaker_name", speaker_name)
                self._timer_task = asyncio.create_task(self._timer_worker(rem, lbl, spk))
                snap = self.get_active_timer_snapshot()
                await self.broadcast_ws({"event": "timer_resumed", "active_timer": snap})
                return {"success": True, "active_timer": snap}
            return {"success": False, "error": "Timer não está pausado."}

        if action == "add":
            if self.active_timer and self.active_timer.get("active"):
                add_sec = max(10, int(duration_sec or 60))
                if self.active_timer.get("paused"):
                    self.active_timer["remaining_sec"] = int(self.active_timer.get("remaining_sec", 0)) + add_sec
                    self.active_timer["duration_sec"] = int(self.active_timer.get("duration_sec", 0)) + add_sec
                else:
                    self.active_timer["ends_at"] = int(self.active_timer.get("ends_at", now)) + add_sec
                    self.active_timer["duration_sec"] = int(self.active_timer.get("duration_sec", 0)) + add_sec
                    rem = max(1, int(self.active_timer["ends_at"] - now))
                    lbl = self.active_timer.get("label", "Timer")
                    spk = self.active_timer.get("speaker_name", speaker_name)
                    if self._timer_task and not self._timer_task.done():
                        self._timer_task.cancel()
                    self._timer_task = asyncio.create_task(self._timer_worker(rem, lbl, spk))
                snap = self.get_active_timer_snapshot()
                await self.broadcast_ws({"event": "timer_updated", "active_timer": snap})
                return {"success": True, "active_timer": snap}
            return {"success": False, "error": "Nenhum timer ativo."}

        if self._timer_task and not self._timer_task.done():
            self._timer_task.cancel()

        duration_sec = max(10, min(86400, int(duration_sec)))
        ends_at = now + duration_sec
        self.active_timer = {
            "active": True,
            "paused": False,
            "duration_sec": duration_sec,
            "started_at": now,
            "ends_at": ends_at,
            "remaining_sec": duration_sec,
            "label": clean_label,
            "speaker_name": speaker_name or "Amigo",
        }

        # Notifica o robô físico via MCP (ativa a tela de contagem regressiva)
        conn = self.get_active_robot_conn()
        if conn and getattr(conn, "mcp_client", None):
            try:
                from core.providers.tools.device_mcp.mcp_handler import call_mcp_tool
                await call_mcp_tool(
                    conn,
                    conn.mcp_client,
                    "self_start_timer",
                    json.dumps({"duration_seconds": duration_sec, "label": clean_label}),
                    timeout=5,
                )
            except Exception as ex:
                logger.bind(tag=TAG).debug(f"Erro ao disparar self_start_timer no robô via MCP: {ex}")

        # Envia protocolo companion para o display
        try:
            await self.send_to_robot({
                "action": "timer",
                "active": True,
                "duration_seconds": duration_sec,
                "label": clean_label,
            })
        except Exception:
            pass

        # Fala de confirmação no robô
        min_val = duration_sec // 60
        sec_val = duration_sec % 60
        tempo_txt = f"{min_val} minuto" if min_val == 1 else f"{min_val} minutos"
        if sec_val > 0:
            tempo_txt += f" e {sec_val} segundos"
        try:
            await self.speak_on_robot(f"Timer de {clean_label} iniciado para {tempo_txt}!")
        except Exception:
            pass

        self._timer_task = asyncio.create_task(self._timer_worker(duration_sec, clean_label, speaker_name))

        timer_snap = self.get_active_timer_snapshot()
        await self.broadcast_ws({
            "event": "timer_started",
            "active_timer": timer_snap,
        })
        return {"success": True, "active_timer": timer_snap}

    async def _timer_worker(self, duration_sec: int, label: str, speaker_name: Optional[str]):
        try:
            await asyncio.sleep(duration_sec)
            self.active_timer = None
            alert_text = f"⏰ Atenção, {speaker_name or 'pessoal'}! O timer de {label} terminou!"
            self.last_robot_speech = {
                "text": alert_text,
                "speaker": speaker_name or "Robô",
                "timestamp": int(time.time() * 1000),
            }
            await self.broadcast_ws({
                "event": "timer_expired",
                "label": label,
                "duration_sec": duration_sec,
                "speech": alert_text,
            })
            await self.speak_on_robot(alert_text)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Erro no timer_worker: {e}")

    async def sync_timer_from_robot(self, duration_sec: int, label: str = "Timer", speaker_name: Optional[str] = None):
        """Sincroniza um timer disparado diretamente pelo robô (comando de voz ou MCP) com o Companion App."""
        now = int(time.time())
        duration_sec = max(5, int(duration_sec))
        clean_label = str(label or "Timer").strip()

        if self._timer_task and not self._timer_task.done():
            self._timer_task.cancel()

        self.active_timer = {
            "label": clean_label,
            "duration_sec": duration_sec,
            "started_at": now,
            "ends_at": now + duration_sec,
            "paused": False,
            "active": True,
            "created_by": speaker_name or "Robô",
        }

        self._timer_task = asyncio.create_task(self._timer_worker(duration_sec, clean_label, speaker_name))

        timer_snap = self.get_active_timer_snapshot()
        await self.broadcast_ws({
            "event": "timer_started",
            "active_timer": timer_snap,
        })
        logger.bind(tag=TAG).info(f"Timer sincronizado a partir do robô físico: {clean_label} ({duration_sec}s)")
        return timer_snap

    async def sync_stop_timer_from_robot(self):
        """Cancela/para o timer no Companion App quando interrompido no robô físico."""
        if self._timer_task and not self._timer_task.done():
            self._timer_task.cancel()
        self.active_timer = None
        await self.broadcast_ws({
            "event": "timer_cancelled",
            "message": "Timer cancelado pelo robô."
        })
        logger.bind(tag=TAG).info("Timer cancelado a partir do robô físico.")
        return {"success": True, "active_timer": None}

    def get_ha_credentials(self):
        for cfg_path in ["data/.config.yaml", "config.yaml"]:
            if os.path.exists(cfg_path):
                cfg = read_config(cfg_path) or {}
                ha = cfg.get("plugins", {}).get("home_assistant", {})
                base_url = str(ha.get("base_url") or "http://homeassistant.local").rstrip("/")
                api_key = ha.get("api_key")
                if api_key:
                    from urllib.parse import urlparse
                    parsed = urlparse(base_url)
                    if not parsed.port and parsed.scheme in ("http", "https"):
                        base_url = f"{parsed.scheme}://{parsed.hostname}:8123"
                    return base_url, api_key
        return "http://homeassistant.local:8123", ""

    async def ha_get_shopping_list(self) -> Dict[str, Any]:
        base_url, api_key = self.get_ha_credentials()
        if not api_key:
            return {"success": False, "error": "Chave de API do Home Assistant não encontrada."}
        url = f"{base_url}/api/services/todo/get_items?return_response"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"entity_id": "todo.shopping_list", "status": ["needs_action", "completed"]}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
                resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                items = data.get("service_response", {}).get("todo.shopping_list", {}).get("items", [])
                return {"success": True, "items": items}
            return {"success": False, "error": f"Erro HA {resp.status_code}: {resp.text}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def ha_add_shopping_list_item(self, item: str) -> Dict[str, Any]:
        base_url, api_key = self.get_ha_credentials()
        if not api_key:
            return {"success": False, "error": "Chave de API do Home Assistant não encontrada."}
        item_clean = (item or "").strip()
        if not item_clean:
            return {"success": False, "error": "Nome do item não pode ser vazio."}
        url = f"{base_url}/api/services/todo/add_item"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
                resp = await client.post(url, headers=headers, json={"entity_id": "todo.shopping_list", "item": item_clean})
            if resp.status_code == 200:
                return await self.ha_get_shopping_list()
            return {"success": False, "error": f"Erro HA {resp.status_code}: {resp.text}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def ha_remove_shopping_list_item(self, item: str) -> Dict[str, Any]:
        base_url, api_key = self.get_ha_credentials()
        if not api_key:
            return {"success": False, "error": "Chave de API do Home Assistant não encontrada."}
        item_clean = (item or "").strip()
        url = f"{base_url}/api/services/todo/remove_item"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
                resp = await client.post(url, headers=headers, json={"entity_id": "todo.shopping_list", "item": item_clean})
            if resp.status_code == 200:
                return await self.ha_get_shopping_list()
            return {"success": False, "error": f"Erro HA {resp.status_code}: {resp.text}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def ha_update_shopping_list_item(self, item: str, status: str = "completed") -> Dict[str, Any]:
        base_url, api_key = self.get_ha_credentials()
        if not api_key:
            return {"success": False, "error": "Chave de API do Home Assistant não encontrada."}
        item_clean = (item or "").strip()
        url = f"{base_url}/api/services/todo/update_item"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=3.0)) as client:
                resp = await client.post(url, headers=headers, json={"entity_id": "todo.shopping_list", "item": item_clean, "status": status})
            if resp.status_code == 200:
                return await self.ha_get_shopping_list()
            return {"success": False, "error": f"Erro HA {resp.status_code}: {resp.text}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def ha_get_media_players(self) -> List[Dict[str, Any]]:
        base_url, api_key = self.get_ha_credentials()
        if not api_key:
            return [
                {"entity_id": "media_player.home", "name": "Google Home da Sala", "state": "unknown", "type": "speaker"},
                {"entity_id": "media_player.tv", "name": "TV da Sala", "state": "unknown", "type": "tv"},
                {"entity_id": "media_player.projetor_quarto", "name": "Projetor do Quarto", "state": "unknown", "type": "projector"},
            ]
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(4.0, connect=2.0)) as client:
                resp = await client.get(f"{base_url}/api/states", headers=headers)
            if resp.status_code == 200:
                mps = []
                for s in resp.json():
                    eid = s.get("entity_id", "")
                    if eid.startswith("media_player."):
                        fname = s.get("attributes", {}).get("friendly_name", eid)
                        ptype = "speaker" if ("home" in eid or "mini" in eid or "som" in eid) else ("tv" if "tv" in eid else "projector")
                        mps.append({
                            "entity_id": eid,
                            "name": fname,
                            "state": s.get("state", "off"),
                            "type": ptype,
                            "volume_level": s.get("attributes", {}).get("volume_level", 0.5),
                        })
                if mps:
                    return mps
        except Exception:
            pass
        return [
            {"entity_id": "media_player.home", "name": "Google Home da Sala", "state": "off", "type": "speaker"},
            {"entity_id": "media_player.tv", "name": "TV da Sala", "state": "off", "type": "tv"},
            {"entity_id": "media_player.projetor_quarto", "name": "Projetor do Quarto", "state": "off", "type": "projector"},
        ]

    async def ha_play_media(self, entity_id: str, media_url: str) -> Dict[str, Any]:
        media_url = (media_url or "").strip()
        if not media_url:
            return {"success": False, "error": "URL do YouTube ou mídia não informada."}

        # 1. Tenta reproduzir usando o pipeline completo do hass_play_music (Direct Cast, MASS e HA)
        play_res = None
        try:
            from plugins_func.functions.hass_play_music import handle_hass_play_music
            conn = self.get_active_robot_conn()
            play_res = await handle_hass_play_music(conn, entity_id, media_url)
            if play_res and "Reproduzindo" in play_res:
                self.active_media = {
                    "entity_id": entity_id,
                    "url": media_url,
                    "title": "Música no " + ("Google Home" if "home" in entity_id else "Dispositivo"),
                    "device": "Google Home" if "home" in entity_id else "TV",
                    "device_type": "speaker" if "home" in entity_id else "tv",
                    "state": "playing",
                    "updated_at": int(time.time()),
                }
                await self.broadcast_ws({"event": "state_update", "data": self.build_full_snapshot()})
                return {"success": True, "message": play_res, "active_media": self.active_media}
            elif play_res and "Não foi possível" not in play_res:
                self.active_media = {
                    "entity_id": entity_id,
                    "url": media_url,
                    "title": "Música no " + ("Google Home" if "home" in entity_id else "Dispositivo"),
                    "device": "Google Home" if "home" in entity_id else "TV",
                    "device_type": "speaker" if "home" in entity_id else "tv",
                    "state": "playing",
                    "updated_at": int(time.time()),
                }
                await self.broadcast_ws({"event": "state_update", "data": self.build_full_snapshot()})
                return {"success": True, "message": play_res, "active_media": self.active_media}
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao delegar para handle_hass_play_music: {e}")
            play_res = str(e)

        # 2. Fallback genérico direto no Home Assistant se necessário
        base_url, api_key = self.get_ha_credentials()
        if base_url and api_key:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            fallback_url = f"{base_url}/api/services/media_player/play_media"
            for ct in ["music", "video"]:
                try:
                    async with httpx.AsyncClient(timeout=httpx.Timeout(4.0, connect=2.0)) as client:
                        resp = await client.post(
                            fallback_url,
                            headers=headers,
                            json={
                                "entity_id": entity_id,
                                "media_content_id": media_url,
                                "media_content_type": ct,
                            }
                        )
                    if resp.status_code == 200:
                        self.active_media = {
                            "entity_id": entity_id,
                            "url": media_url,
                            "title": "Música no " + ("Google Home" if "home" in entity_id else "Dispositivo"),
                            "device": "Google Home" if "home" in entity_id else "TV",
                            "device_type": "speaker" if "home" in entity_id else "tv",
                            "state": "playing",
                            "updated_at": int(time.time()),
                        }
                        await self.broadcast_ws({"event": "state_update", "data": self.build_full_snapshot()})
                        return {"success": True, "message": f"Reprodução iniciada ({ct}) em {entity_id}!", "active_media": self.active_media}
                except Exception:
                    pass

        return {"success": False, "error": play_res or f"Não foi possível iniciar a reprodução em {entity_id}."}

    async def ha_control_media(self, entity_id: str, action: str) -> Dict[str, Any]:
        base_url, api_key = self.get_ha_credentials()
        if not base_url or not api_key:
            return {"success": False, "error": "Home Assistant não configurado."}
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        act_map = {
            "play": ["media_play"],
            "pause": ["media_pause", "media_play_pause"],
            "stop": ["media_stop", "turn_off"],
            "toggle": ["media_play_pause", "media_play"],
        }
        candidates = act_map.get(action, ["media_play_pause"])
        for service_act in candidates:
            url = f"{base_url}/api/services/media_player/{service_act}"
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=1.5)) as client:
                    resp = await client.post(url, headers=headers, json={"entity_id": entity_id})
                if resp.status_code == 200:
                    if action == "stop":
                        self.active_media = None
                        target_ip = "192.168.5.115" if "home" in entity_id else ("192.168.5.122" if "tv" in entity_id else None)
                        if target_ip:
                            try:
                                from plugins_func.functions.hass_play_music import stop_chromecast_direct
                                asyncio.create_task(asyncio.to_thread(stop_chromecast_direct, target_ip))
                            except Exception:
                                pass
                    elif action == "pause":
                        if self.active_media:
                            self.active_media["state"] = "paused"
                        else:
                            self.active_media = {"entity_id": entity_id, "state": "paused", "title": "Música pausada"}
                    elif action in ["play", "toggle"]:
                        if self.active_media:
                            self.active_media["state"] = "playing"
                        else:
                            self.active_media = {"entity_id": entity_id, "state": "playing", "title": "Música"}
                    await self.broadcast_ws({"event": "state_update", "data": self.build_full_snapshot()})
                    return {"success": True, "active_media": self.active_media}
            except Exception:
                pass
        return {"success": False, "error": f"Não foi possível executar {action} em {entity_id}."}

    async def sync_bedroom_light_state(self) -> bool:
        """Sincroniza o status do abajur/luz do quarto combinando Home Assistant e sensor de luminosidade físico do robô."""
        base_url, api_key = self.get_ha_credentials()
        ha_is_on = None
        target_entity = "switch.luz_do_quarto_sonoff_1001da7cfd"

        # 1. Consulta Home Assistant
        if base_url and api_key:
            headers = {"Authorization": f"Bearer {api_key}"}
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(1.8, connect=1.0)) as client:
                    resp = await client.get(f"{base_url}/api/states/{target_entity}", headers=headers)
                    if resp.status_code == 200:
                        st = str(resp.json().get("state", "")).lower()
                        ha_is_on = (st == "on")
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Aviso ao consultar {target_entity} no HA: {e}")

        # 2. Consulta sensor de luminosidade do ESP32
        live_robot = self.get_robot_live_state() if hasattr(self, "get_robot_live_state") else {}
        light_pct = live_robot.get("light_percent")
        if light_pct is None and hasattr(self, "console_handler") and self.console_handler:
            dev = self.console_handler.get_device_status() if hasattr(self.console_handler, "get_device_status") else {}
            light_pct = dev.get("light_percent")

        # 3. Lógica híbrida resiliente:
        # - Se HA confirmou ON -> A luz real do quarto está acesa (True).
        # - Se HA confirmou OFF:
        #     - Mas o sensor de luz na mesa/quarto está marcando luminosidade alta (>= 25%), o quarto está iluminado (True).
        #     - Caso contrário, considera apagada (False).
        # - Se HA inacessível:
        #     - Se o sensor do robô indicar luminosidade (>= 12%), considera acesa. Se <= 5%, considera apagada.
        if ha_is_on is True:
            is_light_on = True
        elif ha_is_on is False:
            if isinstance(light_pct, (int, float)) and light_pct >= 25:
                is_light_on = True
            else:
                is_light_on = False
        else:
            if isinstance(light_pct, (int, float)):
                is_light_on = (light_pct >= 12)
            else:
                is_light_on = bool(self.house_manager.state.get("bedroom_light_on", False)) if hasattr(self, "house_manager") and self.house_manager else False

        # 4. Atualiza no HouseManager se mudou
        if hasattr(self, "house_manager") and self.house_manager:
            old_on = bool(self.house_manager.state.get("bedroom_light_on", False))
            if old_on != is_light_on:
                logger.bind(tag=TAG).info(f"[Luz Quarto/Abajur] Sincronizado: {old_on} -> {is_light_on} (HA={ha_is_on}, Sensor={light_pct}%)")
                self.house_manager.state["bedroom_light_on"] = is_light_on
                self.house_manager._save_state()
                await self.broadcast_ws({"event": "house_update", "house": self.house_manager.get_public_state()})
                if hasattr(self.house_manager, "on_bedroom_light_changed"):
                    await self.house_manager.on_bedroom_light_changed(is_light_on)

        return is_light_on

    async def ha_control_light(self, entity_id: Optional[str] = None, action: str = "toggle") -> Dict[str, Any]:
        """Controla luzes ou interruptor do quarto via Home Assistant REST API."""
        base_url, api_key = self.get_ha_credentials()
        if not base_url or not api_key:
            return {"success": False, "error": "Home Assistant não configurado."}
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

        target_entity = entity_id
        if not target_entity or target_entity in ("default", "quarto", "bedroom", "abajur"):
            target_entity = "switch.luz_do_quarto_sonoff_1001da7cfd"

        act_clean = str(action or "toggle").lower().strip()
        service_name = "toggle"
        if act_clean in ("turn_on", "on", "ligar"):
            service_name = "turn_on"
        elif act_clean in ("turn_off", "off", "desligar"):
            service_name = "turn_off"

        domain = "light" if target_entity.startswith("light.") else "switch" if target_entity.startswith("switch.") else "homeassistant"
        url = f"{base_url}/api/services/{domain}/{service_name}"
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(4.0, connect=2.0)) as client:
                resp = await client.post(url, headers=headers, json={"entity_id": target_entity})
                if resp.status_code == 200:
                    state_res = await client.get(f"{base_url}/api/states/{target_entity}", headers=headers)
                    new_state = "on" if service_name == "turn_on" else "off" if service_name == "turn_off" else "unknown"
                    if state_res.status_code == 200:
                        new_state = state_res.json().get("state", new_state)
                    is_on = (new_state == "on")
                    if hasattr(self, "house_manager") and self.house_manager:
                        self.house_manager.state["bedroom_light_on"] = is_on
                        self.house_manager._save_state()
                        await self.broadcast_ws({"event": "house_update", "house": self.house_manager.get_public_state()})
                        if hasattr(self.house_manager, "on_bedroom_light_changed"):
                            await self.house_manager.on_bedroom_light_changed(is_on)
                    return {
                        "success": True,
                        "state": new_state,
                        "is_on": is_on,
                        "entity_id": target_entity,
                        "message": f"Luz do quarto {'ligada' if is_on else 'desligada'}!"
                    }
                else:
                    logger.bind(tag=TAG).warning(f"HA Light HTTP {resp.status_code}: {resp.text}")
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao chamar HA Light (usando fallback local): {repr(e)}")

        # Fallback local se HA offline ou indisponível
        current_on = False
        if hasattr(self, "house_manager") and self.house_manager:
            current_on = bool(self.house_manager.state.get("bedroom_light_on", False))
            new_on = not current_on if service_name == "toggle" else (service_name == "turn_on")
            self.house_manager.state["bedroom_light_on"] = new_on
            self.house_manager._save_state()
            await self.broadcast_ws({"event": "house_update", "house": self.house_manager.get_public_state()})
            if hasattr(self.house_manager, "on_bedroom_light_changed"):
                await self.house_manager.on_bedroom_light_changed(new_on)
            return {
                "success": True,
                "simulated": True,
                "is_on": new_on,
                "state": "on" if new_on else "off",
                "entity_id": target_entity,
                "message": f"💡 Luz do quarto {'acesa' if new_on else 'apagada'}!"
            }
        return {"success": False, "error": "Não foi possível controlar iluminação"}

    def get_playlists(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        prof = self.get_profile(user_id=user_id)
        pls = prof.get("playlists")
        if not pls or not isinstance(pls, list):
            return list(DEFAULT_PLAYLISTS)
        return pls

    def save_playlists(self, playlists: List[Dict[str, Any]], user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        prof = self.get_profile(user_id=user_id)
        clean_pls = []
        for p in (playlists or []):
            if isinstance(p, dict) and p.get("name") and p.get("url"):
                clean_pls.append({
                    "id": str(p.get("id") or f"pl_{uuid.uuid4().hex[:8]}"),
                    "name": str(p["name"]).strip()[:40],
                    "url": str(p["url"]).strip(),
                })
        if not clean_pls:
            clean_pls = list(DEFAULT_PLAYLISTS)
        prof["playlists"] = clean_pls
        self.save_profile(prof, user_id=user_id)
        return clean_pls

    def build_full_snapshot(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        profile = self.get_profile(user_id=user_id)
        # Verifica expiração passiva do pomodoro
        pomo = profile.get("pomodoro", {})
        if pomo.get("active") and pomo.get("ends_at", 0) > 0 and time.time() >= pomo["ends_at"]:
            pomo["active"] = False
            self.save_profile(profile, user_id=user_id)

        live_robot = self.get_robot_live_state()
        live_robot["bond_points"] = int(profile.get("bond_points", 40))
        live_robot["accessory_id"] = int(profile.get("equipped_accessory", 0))

        active_media = None
        active_media_list = []
        try:
            from core.console.media_service import get_media_service
            ms = get_media_service()
            if ms and getattr(ms, "active_media_info", None):
                active_media_list = list(ms.active_media_info)
        except Exception:
            pass

        if not active_media_list and self.active_media:
            active_media_list = [dict(self.active_media)]

        if active_media_list:
            active_media = active_media_list[0]

        return {
            "profile": profile,
            "robot": live_robot,
            "routine": self.get_current_routine(),
            "last_speech": self.last_robot_speech,
            "active_timer": self.get_active_timer_snapshot(),
            "active_media": active_media,
            "active_media_list": active_media_list,
            "playlists": self.get_playlists(user_id=user_id),
            "house": self.house_manager.get_public_state() if hasattr(self, "house_manager") and self.house_manager else None,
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
        is_state_update = message.get("event") == "state_update"
        is_game_update = message.get("event") == "game_update"
        raw_general = json.dumps(message, ensure_ascii=False)
        for ws in list(self.ws_clients):
            try:
                if ws.closed:
                    dead.append(ws)
                else:
                    uid = getattr(ws, "get", lambda k, d=None: None)("user_id") or "u_admin"
                    if is_state_update:
                        msg_copy = dict(message)
                        msg_copy["data"] = self.build_full_snapshot(user_id=uid)
                        await ws.send_str(json.dumps(msg_copy, ensure_ascii=False))
                    elif is_game_update and message.get("game_type") == "uno":
                        # Customizar a visibilidade da mão para cada usuário conectado
                        msg_copy = dict(message)
                        from core.companion.companion_api import CompanionHandler
                        engine = getattr(self, "game_engine", None)
                        if not engine and getattr(self, "console_handler", None):
                            ch = getattr(self.console_handler, "companion_handler", None)
                            if ch:
                                engine = getattr(ch, "game_engine", None)
                        
                        raw_session = engine.sessions.get("uno") if engine else None
                        if raw_session:
                            msg_copy["game"] = engine._public_state(raw_session, target_user_id=uid)
                        await ws.send_str(json.dumps(msg_copy, ensure_ascii=False))
                    else:
                        await ws.send_str(raw_general)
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
