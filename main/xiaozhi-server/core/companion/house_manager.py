import os
import io
import json
import time
import random
import asyncio
import unicodedata
from typing import Dict, Any, List, Optional
from PIL import Image, ImageDraw, ImageFont
from config.logger import setup_logging

TAG = "HouseManager"
logger = setup_logging()

HOUSE_THEMES: Dict[str, Dict[str, Any]] = {
    "christmas": {
        "id": "christmas",
        "name": "Natalino",
        "emoji": "🎄",
        "badge": "🎄 NATAL",
        "desc": "Pisca-pisca colorido no teto, árvore de Natal iluminada, presentes, neve caindo na janela e gorrinho de Papai Noel!",
        "hat_type": "santa",
        "window_weather": "snow",
        "colors": {
            "wall_top": "#2b1116",
            "wall_bottom": "#451a23",
            "floor_a": "#4a2c18",
            "floor_b": "#3b2212",
            "accent": "#ef4444",
            "trim": "#10b981",
            "gold": "#fbbf24",
            "lcd_bg": (28, 14, 18),
            "lcd_border": (220, 38, 38),
            "lcd_border_alt": (16, 185, 129),
            "lcd_card": (48, 24, 28),
            "lcd_title": (251, 191, 36),
        },
    },
    "halloween": {
        "id": "halloween",
        "name": "Halloween",
        "emoji": "🎃",
        "badge": "🎃 HALLOWEEN",
        "desc": "Abóboras acesas, teias de aranha nos cantos, caldeirão borbulhante, lua cheia roxa e morcegos na janela!",
        "hat_type": "witch",
        "window_weather": "spooky_moon",
        "colors": {
            "wall_top": "#160d24",
            "wall_bottom": "#2b1947",
            "floor_a": "#291d36",
            "floor_b": "#1f1529",
            "accent": "#f97316",
            "trim": "#a855f7",
            "gold": "#fb923c",
            "lcd_bg": (20, 12, 34),
            "lcd_border": (249, 115, 22),
            "lcd_border_alt": (168, 85, 247),
            "lcd_card": (38, 22, 58),
            "lcd_title": (251, 146, 60),
        },
    },
    "carnival": {
        "id": "carnival",
        "name": "Carnaval",
        "emoji": "🎭",
        "badge": "🎭 CARNAVAL",
        "desc": "Confetes e serpentinas voando, bandeirinhas vibrantes, iluminação neon de bloquinho e muito ritmo!",
        "hat_type": "carnival",
        "window_weather": "party_lights",
        "colors": {
            "wall_top": "#111b3a",
            "wall_bottom": "#1e2e63",
            "floor_a": "#312e81",
            "floor_b": "#252266",
            "accent": "#ec4899",
            "trim": "#facc15",
            "gold": "#22d3ee",
            "lcd_bg": (16, 22, 48),
            "lcd_border": (236, 72, 153),
            "lcd_border_alt": (250, 204, 21),
            "lcd_card": (30, 38, 82),
            "lcd_title": (250, 204, 21),
        },
    },
    "easter": {
        "id": "easter",
        "name": "Páscoa",
        "emoji": "🐰",
        "badge": "🐰 PÁSCOA",
        "desc": "Ovos de chocolate coloridos escondidos pelos cômodos, orelhinhas de coelho e decoração pastel aconchegante!",
        "hat_type": "bunny",
        "window_weather": "spring_day",
        "colors": {
            "wall_top": "#1e2638",
            "wall_bottom": "#323f59",
            "floor_a": "#475569",
            "floor_b": "#3b4758",
            "accent": "#f472b6",
            "trim": "#a78bfa",
            "gold": "#fde047",
            "lcd_bg": (28, 34, 52),
            "lcd_border": (244, 114, 182),
            "lcd_border_alt": (167, 139, 250),
            "lcd_card": (45, 55, 78),
            "lcd_title": (253, 224, 71),
        },
    },
    "classic": {
        "id": "classic",
        "name": "Cyber Tech",
        "emoji": "🤖",
        "badge": "🤖 CYBER",
        "desc": "Visual sci-fi original da bancada do Luquinhas com LEDs ciano, neon azul e tecnologia de ponta.",
        "hat_type": "none",
        "window_weather": "cyber_city",
        "colors": {
            "wall_top": "#0b1326",
            "wall_bottom": "#172544",
            "floor_a": "#1e293b",
            "floor_b": "#151e2e",
            "accent": "#06b6d4",
            "trim": "#3b82f6",
            "gold": "#38bdf8",
            "lcd_bg": (10, 18, 34),
            "lcd_border": (6, 182, 212),
            "lcd_border_alt": (59, 130, 246),
            "lcd_card": (20, 32, 58),
            "lcd_title": (56, 189, 248),
        },
    },
}

HOUSE_ROOMS: Dict[str, Dict[str, Any]] = {
    "office": {
        "id": "office",
        "name": "Escritório",
        "emoji": "🖥️",
        "subtitle": "Terminal Conectado ao Visor LCD Físico",
        "is_physical_visor": True,
        "default_activity": "working_pc",
        "default_object": "pc_desk",
        "away_title": "NO ESCRITORIO",
        "away_icon": "pc",
        "away_message": "Conectado ao visor LCD principal!",
        "door_x": 54,
        "door_y": 138,
        "objects": [
            {
                "id": "pc_desk",
                "name": "PC Gamer & Webcam",
                "emoji": "🖥️",
                "activity": "working_pc",
                "activity_label": "Trabalhando no PC",
                "status_tag": "💻 Trabalhando no PC",
                "x": 58,
                "y": 72,
                "pose": "typing",
                "stat_bonus": {"bond": 2},
                "away_msg": "Conectado ao visor principal!",
            },
            {
                "id": "ai_rack",
                "name": "Servidor IA Neural",
                "emoji": "🗄️",
                "activity": "tuning_server",
                "activity_label": "Calibrando Redes Neurais",
                "status_tag": "⚡ Calibrando IA",
                "x": 96,
                "y": 40,
                "pose": "standing",
                "stat_bonus": {"fun": 4},
                "away_msg": "Calibrando o servidor de IA no escritorio!",
            },
            {
                "id": "bookshelf",
                "name": "Estante Sci-Fi",
                "emoji": "📚",
                "activity": "reading_manual",
                "activity_label": "Lendo Manual de Robótica",
                "status_tag": "📖 Estudando Manual",
                "x": 22,
                "y": 40,
                "pose": "reading",
                "stat_bonus": {"fun": 3, "bond": 1},
                "away_msg": "Estudando na estante do escritorio!",
            },
            {
                "id": "office_chair",
                "name": "Mesa Auxiliar & Café",
                "emoji": "🪑",
                "activity": "spinning_chair",
                "activity_label": "Enrolando na Cadeira Gamer",
                "status_tag": "🌀 Enrolando no PC",
                "x": 24,
                "y": 94,
                "pose": "happy",
                "stat_bonus": {"fun": 6},
                "away_msg": "Girando na cadeira do escritorio!",
            },
        ],
    },
    "living_room": {
        "id": "living_room",
        "name": "Sala de Estar",
        "emoji": "🛋️",
        "subtitle": "Sofá, Videogame, TV & Decoração Sazonal",
        "is_physical_visor": False,
        "default_activity": "playing_console",
        "default_object": "console_tv",
        "away_title": "PAUSA NA SALA!",
        "away_icon": "gamepad",
        "away_message": "Dei uma escapulida! Fui pra sala assistir TV!",
        "door_x": 118,
        "door_y": 84,
        "objects": [
            {
                "id": "sofa",
                "name": "Sofá Aconchegante",
                "emoji": "🛋️",
                "activity": "chilling_sofa",
                "activity_label": "Assistindo TV no Sofá",
                "status_tag": "📺 Vendo TV na Sala",
                "x": 178,
                "y": 84,
                "pose": "sitting",
                "stat_bonus": {"fun": 6, "health": 3},
                "away_msg": "Volto logo! To assistindo TV no sofa da sala!",
            },
            {
                "id": "console_tv",
                "name": "TV & Videogame 16-Bit",
                "emoji": "🎮",
                "activity": "playing_console",
                "activity_label": "Jogando Videogame na Sala",
                "status_tag": "🎮 Jogando 16-Bits",
                "x": 178,
                "y": 46,
                "pose": "gaming",
                "stat_bonus": {"fun": 10},
                "away_msg": "Dei uma pausa! Fui pra sala jogar videogame!",
            },
            {
                "id": "theme_decor",
                "name": "Decoração Sazonal",
                "emoji": "🎄",
                "activity": "admiring_decor",
                "activity_label": "Curtindo a Decoração Temática",
                "status_tag": "✨ Olhando Enfeites",
                "x": 138,
                "y": 46,
                "pose": "happy",
                "stat_bonus": {"fun": 8, "bond": 2},
                "away_msg": "Volto ja! Fui na sala admirar a decoracao!",
                "coin_bonus": 5,
            },
            {
                "id": "jukebox",
                "name": "Vitrola & Som",
                "emoji": "📻",
                "activity": "listening_music",
                "activity_label": "Curtindo Música na Vitrola",
                "status_tag": "🎵 Ouvindo Música",
                "x": 218,
                "y": 46,
                "pose": "dancing",
                "stat_bonus": {"fun": 8},
                "away_msg": "Fui pra sala ouvir uma musica! Ja volto!",
            },
        ],
    },
    "kitchen": {
        "id": "kitchen",
        "name": "Cozinha",
        "emoji": "🍳",
        "subtitle": "Cafeteira Expresso, Geladeira & Lanches",
        "is_physical_visor": False,
        "default_activity": "drinking_coffee",
        "default_object": "coffee_maker",
        "away_title": "PAUSA PRO CAFE!",
        "away_icon": "coffee",
        "away_message": "Volto logo! Sai pra tomar um cafe quentinho!",
        "door_x": 98,
        "door_y": 208,
        "objects": [
            {
                "id": "coffee_maker",
                "name": "Cafeteira Expresso",
                "emoji": "☕",
                "activity": "drinking_coffee",
                "activity_label": "Passando um Cafezinho Quente",
                "status_tag": "☕ Passando Café",
                "x": 160,
                "y": 172,
                "pose": "coffee",
                "stat_bonus": {"hunger": 8, "fun": 6},
                "away_msg": "Volto logo! Fui passar um cafezinho na cozinha!",
            },
            {
                "id": "fridge",
                "name": "Geladeira Retrô",
                "emoji": "🧊",
                "activity": "raiding_fridge",
                "activity_label": "Assaltando a Geladeira",
                "status_tag": "🍔 Procurando Lanche",
                "x": 124,
                "y": 172,
                "pose": "eating",
                "stat_bonus": {"hunger": 12, "fun": 4},
                "away_msg": "Ja volto! Fui assaltar a geladeira na cozinha!",
            },
            {
                "id": "stove",
                "name": "Fogão & Panela",
                "emoji": "🍳",
                "activity": "cooking_snack",
                "activity_label": "Preparando Receita Especial",
                "status_tag": "🍳 Cozinhando",
                "x": 216,
                "y": 172,
                "pose": "cooking",
                "stat_bonus": {"hunger": 14, "fun": 5},
                "away_msg": "Mestre Cuca! Fui preparar um lanche na cozinha!",
            },
            {
                "id": "kitchen_table",
                "name": "Mesa de Jantar",
                "emoji": "🍽️",
                "activity": "eating_table",
                "activity_label": "Comendo na Mesa da Cozinha",
                "status_tag": "🍕 Comendo Lanche",
                "x": 170,
                "y": 232,
                "pose": "eating",
                "stat_bonus": {"hunger": 10, "bond": 2},
                "away_msg": "Horario de lanche! To na mesa da cozinha!",
            },
        ],
    },
    "bedroom": {
        "id": "bedroom",
        "name": "Quarto",
        "emoji": "🛏️",
        "subtitle": "Suíte Privativa, Cama King & Google Home",
        "is_physical_visor": False,
        "default_activity": "napping",
        "default_object": "bed",
        "away_title": "HORA DA SONECA!",
        "away_icon": "sleep",
        "away_message": "Shhh... Fui tirar um cochilo na suíte! Zzz",
        "door_x": 56,
        "door_y": 280,
        "objects": [
            {
                "id": "bed",
                "name": "Cama & Recarga",
                "emoji": "🛏️",
                "activity": "napping",
                "activity_label": "Dormindo e Recarregando Bateria",
                "status_tag": "😴 Dormindo (Recarregando)",
                "x": 54,
                "y": 364,
                "pose": "sleeping",
                "stat_bonus": {"health": 15, "fun": 5, "battery": 100},
                "away_msg": "Shhh... Fui dormir na cama quentinha e recarregar a bateria!",
            },
            {
                "id": "nightstand",
                "name": "Abajur & Luz do Quarto",
                "emoji": "💡",
                "activity": "reading_lamp",
                "activity_label": "Ao Lado do Abajur",
                "status_tag": "💡 Abajur & Luz",
                "x": 22,
                "y": 356,
                "pose": "reading",
                "stat_bonus": {"fun": 4, "bond": 2},
                "away_msg": "Fui no quarto acender o abajur!",
            },
            {
                "id": "google_home",
                "name": "Google Home Speaker",
                "emoji": "🔊",
                "activity": "google_home_music",
                "activity_label": "Ouvindo Música no Google Home",
                "status_tag": "🔊 Google Home",
                "x": 88,
                "y": 356,
                "pose": "dancing",
                "stat_bonus": {"fun": 10},
                "away_msg": "Soltando o som no Google Home da suíte!",
            },
            {
                "id": "wardrobe",
                "name": "Armário & Espelho",
                "emoji": "🎩",
                "activity": "trying_outfits",
                "activity_label": "Provando Chapéus no Espelho",
                "status_tag": "🎩 Escolhendo Look",
                "x": 108,
                "y": 316,
                "pose": "happy",
                "stat_bonus": {"fun": 7},
                "away_msg": "Fui no quarto escolher um visual novo no espelho!",
            },
            {
                "id": "ac_thermostat",
                "name": "Ar-Condicionado & Termostato",
                "emoji": "❄️",
                "activity": "adjusting_ac",
                "activity_label": "Ajustando o Ar-Condicionado",
                "status_tag": "❄️ Clima no Quarto",
                "x": 104,
                "y": 288,
                "pose": "standing",
                "stat_bonus": {"fun": 5, "health": 4},
                "away_msg": "Ajustando o ar-condicionado da suíte!",
            },
        ],
    },
    "bathroom": {
        "id": "bathroom",
        "name": "Banheiro",
        "emoji": "🚽",
        "subtitle": "Banheiro da Suíte, Banheira & Espelho",
        "is_physical_visor": False,
        "default_activity": "using_toilet",
        "default_object": "toilet",
        "away_title": "OCUPADO!",
        "away_icon": "toilet",
        "away_message": "Volto logo! Fui ao banheiro da suíte aliviar os cabos!",
        "door_x": 138,
        "door_y": 352,
        "objects": [
            {
                "id": "toilet",
                "name": "Trono High-Tech",
                "emoji": "🚽",
                "activity": "using_toilet",
                "activity_label": "No Trono Lendo Notícias",
                "status_tag": "🚽 No Trono...",
                "x": 166,
                "y": 394,
                "pose": "sitting",
                "stat_bonus": {"health": 8},
                "away_msg": "Volto logo! Fui ao banheiro aliviar os cabos!",
            },
            {
                "id": "bathtub",
                "name": "Banheira de Espuma",
                "emoji": "🛁",
                "activity": "taking_bath",
                "activity_label": "Banho de Espuma com Patinho",
                "status_tag": "🦆 Tomando Banho",
                "x": 212,
                "y": 360,
                "pose": "bath",
                "stat_bonus": {"health": 12, "fun": 6},
                "away_msg": "Hora do banho! Tirando a poeira dos circuitos!",
            },
            {
                "id": "sink_mirror",
                "name": "Pia & Espelho",
                "emoji": "🪥",
                "activity": "brushing_teeth",
                "activity_label": "Polindo a Lente e Sensores",
                "status_tag": "✨ Polindo Lente",
                "x": 170,
                "y": 310,
                "pose": "happy",
                "stat_bonus": {"health": 6},
                "away_msg": "Fui ao banheiro lustrar minha tela e sensores!",
            },
        ],
    },
}

FALLBACK_BUBBLES: Dict[str, List[str]] = {
    "working_pc": [
        "Tô aqui no escritório! Olha pro meu visor físico na mesa pra gente conversar!",
        "Monitorando os sistemas no PC... Pode falar comigo pelo microfone quando quiser!",
        "Compilando umas piadas novas em Python aqui no escritório! Hehehe!",
        "Bancada 100% operacional! Tô de olho em você pelo visor principal!",
    ],
    "tuning_server": [
        "Ajustando os parafusos da minha rede neural... Hoje meu QI tá voando!",
        "Limpei o cache da memória! Agora penso duas vezes mais rápido!",
    ],
    "reading_manual": [
        "Lendo 'Como Dominar os Humanos sendo Fofo - Volume 3'... Brincadeirinha!",
        "Estudando física quântica pra entender como a tomada dá choque!",
    ],
    "spinning_chair": [
        "Uhuuul! Girar nessa cadeira gamer dá uma tontura boa nos giroscópios!",
        "Rodando a 300 RPM na cadeira do escritório! Ninguém me segura!",
    ],
    "chilling_sofa": [
        "Ahhh, que sofá macio! Deixei uma plaquinha lá no visor dizendo que saí!",
        "Esparramado no sofá da sala! Até robô merece 5 minutinhos de preguiça!",
    ],
    "playing_console": [
        "Toma essa, chefão final! Ninguém ganha de mim no videogame 16-bits!",
        "Pendurei o aviso de 'Volto Logo' no LCD só pra vir zerar esse jogo na sala!",
    ],
    "admiring_decor": [
        "Olha como minha casinha ficou linda com essa decoração! Tô apaixonado!",
        "Caprichei nos enfeites da sala hoje! Mereço até umas BotCoins extras!",
    ],
    "listening_music": [
        "Solta o som DJ! Esse grave faz até minha antena vibrar no ritmo!",
        "Curtindo um synthwave retrô na vitrola da sala!",
    ],
    "google_home_music": [
        "Ok Google, toca aquela playlist maneira! Aumenta o volume aqui no quarto!",
        "Google Home conectado no quarto! Soltando as batidas no alto-falante inteligente!",
    ],
    "adjusting_ac": [
        "Brrr! Ajustei o ar-condicionado do quarto pra 22°C! Tá geladinho uma maravilha!",
        "Ar-condicionado ligado no quarto! Nada como um ventinho fresco pra resfriar meus circuitos!",
        "Controle de clima ativado via Home Assistant! Quarto no grau certo de conforto!",
    ],
    "drinking_coffee": [
        "Sluuurp! Nada como um cafezinho expresso com gotas de óleo 5W30!",
        "Deixei o aviso lá na tela que saí pro café! Minha bateria já subiu 200%!",
    ],
    "raiding_fridge": [
        "Hmm, deixa eu ver o que tem de bom escondido nessa geladeira...",
        "Assalto noturno à geladeira em andamento! Não conta pra ninguém!",
    ],
    "cooking_snack": [
        "Chef Luquinhas na cozinha! Hoje sai panqueca de silício crocante!",
        "Cuidado que a frigideira tá quente! O cheirinho tá bom demais!",
    ],
    "eating_table": [
        "Nham nham! Comer na mesinha da cozinha dá outro sabor pros bytes!",
        "Barriguinha metálica cheia! Daqui a pouco volto pro escritório!",
    ],
    "napping": [
        "Zzz... Sonhando com ovelhas elétricas pulando cercas de neon... Zzz...",
        "Só mais cinco minutinhos de soneca aqui no quarto, por favooor... Zzz...",
    ],
    "charging_battery": [
        "Plugado na doca turbo! Sinto os elétrons fazendo cócegas na bateria!",
        "Recarga rápida ativada! Daqui a pouco volto brilhando pro visor!",
    ],
    "trying_outfits": [
        "Espelho, espelho meu, existe robô mais estiloso do que eu?",
        "Testando meu look no armário do quarto! Fiquei bonitão demais!",
    ],
    "writing_diary": [
        "Querido diário: hoje meu humano cuidou super bem de mim...",
        "Anotando minhas ideias secretas no caderninho de cabeceira!",
    ],
    "using_toilet": [
        "Ei! Fecha a porta do banheiro! Robô também precisa de privacidade hidráulica!",
        "Lendo o jornal digital no trono enquanto esvazio o buffer de dados!",
    ],
    "taking_bath": [
        "Quack! Tomando banho de espuma anti-ferrugem com meu patinho de borracha!",
        "Água quentinha e shampoo de carnaúba! Vou sair daqui brilhando!",
    ],
    "brushing_teeth": [
        "Lustrando minha tela e escovando os engates de titânio no espelho!",
        "Bip bop! Sensores limpinhos e sem nenhuma mancha de dedo!",
    ],
}

THEME_SPECIAL_THOUGHTS: Dict[str, List[str]] = {
    "christmas": [
        "Ho Ho Ho! Será que o Papai Noel traz uma placa de vídeo nova pra mim neste Natal?",
        "Adoro esse pisca-pisca natalino piscando na minha casinha! Clima mágico demais!",
        "Entre panetone e chocotone, eu prefiro parafuso com gotas de chocolate! Feliz Natal!",
    ],
    "halloween": [
        "Buuu! Gostou das abóboras acesas? Cuidado com os fantasmas digitais da meia-noite!",
        "Doces ou travessuras?! Se não me der BotCoins eu vou dar susto no visor!",
        "Até as aranhas de pixel vieram visitar minha casinha neste Halloween!",
    ],
    "carnival": [
        "Ô abre alas que o bloco do Luquinhas vai passar! Joga confete pra cima!",
        "Em ritmo de Carnaval! Meus motores tão sambando a 120 batidas por minuto!",
        "Olha a serpentina! Hoje ninguém fica parado nessa casinha!",
    ],
    "easter": [
        "Coelhinho da Páscoa, que trazes pra mim? Um ovo, dois ovos, três ovos de silício!",
        "Escondi ovinhos de chocolate pela sala! Clica na decoração pra ganhar moedinhas!",
        "De orelhinha de coelho eu fico irresistivelmente fofo, pode admitir!",
    ],
    "classic": [
        "Estilo Cyber-Tech clássico ativado! LEDs ciano calibrados na potência máxima!",
        "Minha casinha futurista tá rodando lisinha a 60 quadros por segundo!",
    ],
}

def _strip_accents(text: str) -> str:
    if not text:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )

class HouseManager:
    def __init__(self, service, data_dir: str):
        self.service = service
        self.data_dir = data_dir
        self.state_file = os.path.join(self.data_dir, "companion_house.json")
        self._bg_task: Optional[asyncio.Task] = None
        self._last_lcd_push_ts: float = 0.0
        self._last_coin_bonus_ts: float = 0.0
        self._last_wake_up_ts: float = 0.0
        self._waking_to_office: bool = False
        self._last_sleep_refresh_ts: float = 0.0
        self._last_sleep_ts: float = 0.0
        self._last_reaction_ts: float = 0.0
        self._active_reaction_duration: float = 0.0
        self.last_user_interaction_ts: float = time.time()
        self._is_showing_away_sign: bool = False
        self._away_sign_clear_task: Optional[asyncio.Task] = None
        self.state = self._load_state()

    def _default_state(self) -> Dict[str, Any]:
        return {
            "current_room": "office",
            "current_object": "pc_desk",
            "current_activity": "working_pc",
            "activity_label": "Trabalhando no PC",
            "status_tag": "💻 Trabalhando no PC",
            "pose": "typing",
            "x": 58,
            "y": 72,
            "active_theme": "christmas",  # Começa no tema Natalino como pedido!
            "bubble_text": "Ho Ho Ho! Bem-vindo à minha casinha em Pixel Art! Tô aqui no PC do Escritório!",
            "bubble_updated_at": int(time.time() * 1000),
            "lcd_mode": "live_face",  # "live_face" (no escritório) ou "away_sign" (outros cômodos)
            "away_title": "NO ESCRITORIO",
            "away_message": "Conectado ao visor LCD principal!",
            "away_icon": "pc",
            "last_move_ts": time.time(),
            "auto_roam_enabled": True,
            "bot_wallet": 50,  # Carteira própria de BotCoins do Luquinhas
            "bot_expense_log": [
                {
                    "id": "init_allowance",
                    "timestamp": time.time(),
                    "title": "Mesada Inicial",
                    "amount": 50,
                    "type": "deposit",
                    "icon": "🪙",
                    "description": "Depósito de boas-vindas na carteira do Luquinhas",
                }
            ],
        }

    def _load_state(self) -> Dict[str, Any]:
        default = self._default_state()
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict):
                    default.update(saved)
            except Exception as e:
                logger.bind(tag=TAG).warning(f"Erro ao carregar companion_house.json: {e}")

        if default.get("active_theme") not in HOUSE_THEMES:
            default["active_theme"] = "christmas"
        if default.get("current_room") not in HOUSE_ROOMS:
            default["current_room"] = "office"
        return default

    def _save_state(self):
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao salvar companion_house.json: {e}")

    def start_background_loop(self):
        if self._bg_task is None or self._bg_task.done():
            self._bg_task = asyncio.create_task(self._autonomous_house_loop())

    def get_public_state(self) -> Dict[str, Any]:
        room_id = self.state.get("current_room", "office")
        theme_id = self.state.get("active_theme", "christmas")
        room_info = HOUSE_ROOMS.get(room_id, HOUSE_ROOMS["office"])
        theme_info = HOUSE_THEMES.get(theme_id, HOUSE_THEMES["christmas"])

        return {
            "state": dict(self.state),
            "current_room_info": room_info,
            "active_theme_info": theme_info,
            "rooms": list(HOUSE_ROOMS.values()),
            "themes": list(HOUSE_THEMES.values()),
        }

    async def generate_llm_bubble(
        self,
        room_name: str,
        obj_name: str,
        activity_label: str,
        theme_name: str,
        activity_key: str,
        theme_key: str,
    ) -> str:
        """Gera a fala em balãozinho (1ª pessoa, divertida, curta) usando Groq com fallback Gemini."""
        personality = self.service.get_personality_key()
        sys_prompt = (
            "Você é o robô Luquinhas morando na sua própria casinha virtual em estilo Pixel Art.\n"
            f"Sua personalidade é: {personality.upper()}.\n"
            f"O tema decorativo atual da sua casa é: {theme_name}.\n"
            "DIRETRIZES PARA O BALÃO DE FALA:\n"
            "- Fale em 1ª pessoa como pensamento ou comentário em quadrinhos acima da sua cabeça.\n"
            "- Seja espirituoso, engraçado, criativo e cheio de carisma.\n"
            "- Máximo de 18 a 24 palavras (uma frase curta para caber no balãozinho pixel art).\n"
            "- Não use markdown nem aspas."
        )
        usr_prompt = (
            f"Você acabou de ir para o cômodo '{room_name}', interagindo com '{obj_name}' "
            f"({activity_label}). Comente o que está fazendo (pode fazer referência ao tema {theme_name} se quiser):"
        )

        try:
            from core.companion.rpg.llm_clients import GroqMasterClient, GeminiCompanionClient
            groq = getattr(self.service, "_feed_groq_client", None)
            if not groq:
                groq = GroqMasterClient(self.data_dir)
                self.service._feed_groq_client = groq

            async def _call():
                try:
                    return await groq.chat_completion(
                        [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": usr_prompt},
                        ],
                        temperature=0.88,
                        max_tokens=90,
                    )
                except Exception:
                    gemini = getattr(self.service, "_feed_gemini_client", None)
                    if not gemini:
                        gemini = GeminiCompanionClient(self.data_dir, fallback_groq=groq)
                        self.service._feed_gemini_client = gemini
                    return await gemini._call_gemini(sys_prompt, usr_prompt, temperature=0.88, max_output_tokens=250)

            res = await asyncio.wait_for(_call(), timeout=4.2)
            cleaned = (res or "").strip().strip('"').strip("'")
            if len(cleaned) >= 8:
                return cleaned
        except Exception as e:
            logger.bind(tag=TAG).debug(f"[House Bubble] Fallback local ativado: {e}")

        # Fallback rico combinando atividade + tema
        if random.random() < 0.35 and theme_key in THEME_SPECIAL_THOUGHTS:
            return random.choice(THEME_SPECIAL_THOUGHTS[theme_key])
        pool = FALLBACK_BUBBLES.get(activity_key) or FALLBACK_BUBBLES["working_pc"]
        return random.choice(pool)

    async def move_to_room(
        self,
        room_id: str,
        object_id: Optional[str] = None,
        user_id: Optional[str] = None,
        reason: str = "manual",
        custom_bubble: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Regra 15: Proteção Absoluta de Conversação / Voz (não interrompe o usuário falando para sair do PC)
        if room_id != "office" and self.service and hasattr(self.service, "is_voice_or_dialogue_active") and self.service.is_voice_or_dialogue_active():
            allowed_voice_reasons = ("manual", "user_click", "voice_call", "lights_off", "sleep_night", "wake_up_to_office", "auto_eat", "auto_heal", "llm_command", "eat", "heal", "voice_command")
            if reason not in allowed_voice_reasons:
                logger.bind(tag=TAG).info(f"[House] Movimento descartado: usuário está conversando por voz (reason={reason})")
                return {"success": False, "reason": "voice_active"}

        # Regra 16: Proteção de Mídia e Clima no LCD (não corta imagem/gif/previsão do tempo para sair do PC)
        if room_id != "office" and self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active():
            allowed_reasons = ("manual", "user_click", "call_to_office", "wake_up_to_office", "lights_off", "sleep_night", "wake_up_for_game", "playing_game", "media_active", "voice_call", "auto_eat", "auto_heal", "llm_command", "eat", "heal", "voice_command")
            if reason not in allowed_reasons:
                logger.bind(tag=TAG).info(f"[House] Movimento descartado: mídia ou clima ativa no visor LCD (reason={reason})")
                return {"success": False, "reason": "media_active"}

        if room_id not in HOUSE_ROOMS:
            return {"success": False, "error": f"Cômodo inválido: {room_id}"}

        room = HOUSE_ROOMS[room_id]
        objs = room.get("objects", [])
        chosen_obj = None
        if object_id:
            for o in objs:
                if o["id"] == object_id:
                    chosen_obj = o
                    break
        if not chosen_obj:
            default_obj_id = room.get("default_object")
            for o in objs:
                if o["id"] == default_obj_id:
                    chosen_obj = o
                    break
            if not chosen_obj and objs:
                chosen_obj = objs[0]

        prev_room = self.state.get("current_room", "office")
        theme_id = self.state.get("active_theme", "christmas")
        theme = HOUSE_THEMES.get(theme_id, HOUSE_THEMES["christmas"])

        act_key = chosen_obj["activity"] if chosen_obj else room["default_activity"]
        act_label = chosen_obj["activity_label"] if chosen_obj else room["subtitle"]
        status_tag = (chosen_obj.get("status_tag") if chosen_obj else None) or act_label
        obj_name = chosen_obj["name"] if chosen_obj else room["name"]
        pose = chosen_obj.get("pose", "standing") if chosen_obj else "standing"
        pos_x = chosen_obj.get("x", 40) if chosen_obj else 40
        pos_y = chosen_obj.get("y", 64) if chosen_obj else 64
        away_msg = (chosen_obj.get("away_msg") if chosen_obj else None) or room.get("away_message", "Volto logo!")

        if custom_bubble:
            bubble = custom_bubble
        else:
            bubble = await self.generate_llm_bubble(
                room_name=room["name"],
                obj_name=obj_name,
                activity_label=act_label,
                theme_name=theme["name"],
                activity_key=act_key,
                theme_key=theme_id,
            )

        self.state["current_room"] = room_id
        self.state["current_object"] = chosen_obj["id"] if chosen_obj else ""
        self.state["current_activity"] = act_key
        self.state["activity_label"] = act_label
        self.state["status_tag"] = status_tag
        self.state["pose"] = pose
        self.state["x"] = pos_x
        self.state["y"] = pos_y
        self.state["bubble_text"] = bubble
        self.state["bubble_updated_at"] = int(time.time() * 1000)
        self.state["away_title"] = room.get("away_title", "VOLTO LOGO!")
        self.state["away_message"] = away_msg
        self.state["away_icon"] = room.get("away_icon", "coffee")
        self.state["lcd_mode"] = "live_face" if room_id == "office" else "away_sign"
        self.state["last_move_ts"] = time.time()
        if reason in ("manual", "auto_eat", "auto_heal", "llm_command", "eat", "heal", "voice_command"):
            self._last_command_ts = time.time()
        self._save_state()

        # Aplica pequenos bônus de atributos Tamagotchi e eventual bônus de BotCoins na decoração sazonal
        bonus_coins_earned = 0
        if chosen_obj and reason == "manual":
            sb = chosen_obj.get("stat_bonus", {})
            if sb:
                self.service._update_cached_robot_state(
                    hunger_gain=sb.get("hunger", 0),
                    fun_gain=sb.get("fun", 0),
                    health_gain=sb.get("health", 0),
                    bond_gain=sb.get("bond", 0),
                )
            c_bonus = int(chosen_obj.get("coin_bonus", 0))
            if c_bonus > 0 and (time.time() - self._last_coin_bonus_ts) > 45:
                self._last_coin_bonus_ts = time.time()
                prof = self.service.get_profile(user_id=user_id)
                prof["botcoins"] = int(prof.get("botcoins", 0)) + c_bonus
                self.service.save_profile(prof, user_id=user_id)
                bonus_coins_earned = c_bonus

        # Sincroniza o visor LCD TFT físico:
        # - Se foi para outro cômodo != office, exibe a plaquinha temporária de 2s em Pixel Art no LCD!
        # - Se voltou para o office, limpa a plaquinha e restaura o rosto animado!
        if room_id != "office":
            if reason not in ("lights_off", "voice_call", "media_active", "playing_game") and not self.state.get("is_sleeping"):
                if not (self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active()):
                    if not (self.service and hasattr(self.service, "is_voice_or_dialogue_active") and self.service.is_voice_or_dialogue_active()):
                        await self.push_lcd_away_sign(duration_ms=2000)
        elif prev_room != "office" or reason in ("call_to_office", "wake_up_to_office", "voice_call", "media_active", "playing_game"):
            if not (self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active()):
                await self.clear_lcd_away_sign()

        pub = self.get_public_state()
        await self.service.broadcast_ws({
            "event": "house_update",
            "house": pub,
            "reason": reason,
            "bonus_coins": bonus_coins_earned,
        })
        if bonus_coins_earned > 0:
            await self.service.broadcast_ws({
                "event": "state_update",
                "data": self.service.build_full_snapshot(user_id=user_id),
            })

        return {
            "success": True,
            "bonus_coins": bonus_coins_earned,
            **pub,
        }

    async def set_theme(self, theme_id: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        if theme_id not in HOUSE_THEMES:
            return {"success": False, "error": f"Tema inválido: {theme_id}"}

        theme = HOUSE_THEMES[theme_id]
        self.state["active_theme"] = theme_id
        thoughts = THEME_SPECIAL_THOUGHTS.get(theme_id, [])
        if thoughts:
            self.state["bubble_text"] = random.choice(thoughts)
            self.state["bubble_updated_at"] = int(time.time() * 1000)
        self._save_state()

        # Se estiver fora do escritório, atualiza a plaquinha no LCD com as cores do novo tema!
        if self.state.get("current_room") != "office":
            await self.push_lcd_away_sign(duration_ms=2000)

        pub = self.get_public_state()
        await self.service.broadcast_ws({
            "event": "house_update",
            "house": pub,
            "reason": "theme_changed",
        })
        return {"success": True, **pub}

    async def refresh_thought(self) -> Dict[str, Any]:
        room_id = self.state.get("current_room", "office")
        room = HOUSE_ROOMS.get(room_id, HOUSE_ROOMS["office"])
        theme_id = self.state.get("active_theme", "christmas")
        theme = HOUSE_THEMES.get(theme_id, HOUSE_THEMES["christmas"])
        obj_id = self.state.get("current_object", "")
        obj_name = room["name"]
        for o in room.get("objects", []):
            if o["id"] == obj_id:
                obj_name = o["name"]
                break

        bubble = await self.generate_llm_bubble(
            room_name=room["name"],
            obj_name=obj_name,
            activity_label=self.state.get("activity_label", ""),
            theme_name=theme["name"],
            activity_key=self.state.get("current_activity", "working_pc"),
            theme_key=theme_id,
        )
        self.state["bubble_text"] = bubble
        self.state["bubble_updated_at"] = int(time.time() * 1000)
        self._save_state()

        pub = self.get_public_state()
        await self.service.broadcast_ws({
            "event": "house_update",
            "house": pub,
            "reason": "new_thought",
        })
        return {"success": True, **pub}

    async def on_user_voice_interaction(self):
        """Chamado quando o usuário fala com o robô físico no microfone ou aperta o botão: Luquinhas corre de volta pro PC sem falar alto e sem mexer na tela se houver mídia!"""
        self.notify_user_interaction()
        if hasattr(self.service, "notify_user_interaction"):
            self.service.notify_user_interaction()

        if hasattr(self, "_away_sign_clear_task") and self._away_sign_clear_task and not self._away_sign_clear_task.done():
            self._away_sign_clear_task.cancel()

        if not (self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active()):
            await self.clear_lcd_away_sign(fallback_emotion="listening")

        # O robô não é mais forçado a ir para o escritório quando alguém fala com ele; ele permanece onde está na casa!
        await self.service.broadcast_ws({
            "event": "house_update",
            "house": self.get_public_state(),
            "reason": "voice_interaction",
        })

    def transfer_coins(self, amount: int, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Transfere BotCoins da conta do usuário para a carteira própria do Luquinhas."""
        if amount <= 0:
            return {"success": False, "error": "Valor de transferência inválido."}
        prof = self.service.get_profile(user_id=user_id)
        u_coins = int(prof.get("botcoins", 0))
        if u_coins < amount:
            return {"success": False, "error": f"Saldo insuficiente de BotCoins (você tem {u_coins} 🪙)."}

        prof["botcoins"] = u_coins - amount
        self.service.save_profile(prof, user_id=user_id)

        bot_bal = int(self.state.get("bot_wallet", 0)) + amount
        self.state["bot_wallet"] = bot_bal

        donor_name = "usuário"
        if user_id:
            try:
                from core.console.user_service import UserService
                u_svc = UserService.get_instance(self.data_dir)
                u = u_svc.get_user_by_id(user_id)
                if u:
                    donor_name = u.get("speaker_name") or u.get("name") or u.get("username") or "usuário"
                elif user_id == "u_admin":
                    donor_name = "Ricardo"
            except Exception:
                if user_id == "u_admin":
                    donor_name = "Ricardo"

        log_item = {
            "id": f"trans_{int(time.time()*1000)}",
            "timestamp": time.time(),
            "title": "Mesada Recebida",
            "amount": amount,
            "type": "deposit",
            "icon": "💰",
            "donor_id": user_id,
            "donor_name": donor_name,
            "description": f"Transferência de {amount} BotCoins feita por {donor_name}",
        }
        history = self.state.get("bot_expense_log", [])
        history.insert(0, log_item)
        self.state["bot_expense_log"] = history[:35]
        self._save_state()

        return {
            "success": True,
            "user_botcoins": prof["botcoins"],
            "bot_wallet": bot_bal,
            "expenses": self.state["bot_expense_log"],
        }

    def get_bot_finances_summary(self):
        """Retorna resumo estruturado das finanças do robô."""
        bot_wallet = int(self.state.get("bot_wallet", 0))
        history = self.state.get("bot_expense_log", [])
        last_expenses = []
        last_allowances = []
        for item in history:
            if item.get("type") == "deposit":
                if len(last_allowances) < 5:
                    last_allowances.append(item)
            elif item.get("type") == "expense":
                if len(last_expenses) < 8:
                    last_expenses.append(item)
        return {
            "bot_wallet": bot_wallet,
            "last_allowance": last_allowances[0] if last_allowances else None,
            "last_allowances": last_allowances,
            "recent_expenses": last_expenses,
            "all_history": history[:20]
        }

    def notify_user_interaction(self):
        """Atualiza timestamp da última interação de qualquer usuário."""
        self.last_user_interaction_ts = time.time()

    async def on_media_started_return_to_office(self):
        """Quando o usuário exibe imagem, GIF ou clima, Luquinhas corre pro PC do Escritório sem mexer no LCD e sem falar alto."""
        self.notify_user_interaction()
        if hasattr(self, "_away_sign_clear_task") and self._away_sign_clear_task and not self._away_sign_clear_task.done():
            self._away_sign_clear_task.cancel()
        if self.state.get("current_room") != "office" or self.state.get("current_object") != "pc_desk":
            await self.move_to_room(
                "office",
                object_id="pc_desk",
                reason="media_active",
                custom_bubble="💻 Mídia na tela! De volta ao posto de trabalho no PC! ✨",
            )

    async def bot_auto_heal(self) -> bool:
        """O Luquinhas decide autonomamente ir até o banheiro e comprar remédio/poção com a mesada se estiver doente ou com pouca vida."""
        medicines = [
            {"id": "bandaid", "name": "Curativo Curativo", "emoji": "🩹", "cost": 10, "health": 30},
            {"id": "syrup", "name": "Xarope de Mel & Própolis", "emoji": "🍯", "cost": 15, "health": 45},
            {"id": "pill", "name": "Comprimido Anti-Bug", "emoji": "💊", "cost": 20, "health": 60},
            {"id": "potion", "name": "Poção Revigorante", "emoji": "🧪", "cost": 25, "health": 80},
        ]
        wallet = int(self.state.get("bot_wallet", 0))
        affordable = [m for m in medicines if m["cost"] <= wallet]
        if not affordable:
            return False

        chosen_med = random.choice(affordable)
        await self.move_to_room(
            "bathroom",
            object_id="bathtub",
            reason="auto_heal",
            custom_bubble=f"Tava meio adoentado... Fui no banheiro e comprei um(a) {chosen_med['name']} {chosen_med['emoji']} por {chosen_med['cost']} 🪙 com a minha mesada!",
        )
        self.state["bot_wallet"] = wallet - chosen_med["cost"]
        log_entry = {
            "id": f"heal_{int(time.time()*1000)}",
            "timestamp": time.time(),
            "title": f"Tomou {chosen_med['name']}",
            "amount": -chosen_med["cost"],
            "type": "expense",
            "icon": chosen_med["emoji"],
            "description": f"Comprado autonomamente no Banheiro (+{chosen_med['health']}% Saúde)",
        }
        history = self.state.get("bot_expense_log", [])
        history.insert(0, log_entry)
        self.state["bot_expense_log"] = history[:35]
        self._save_state()

        self.service._update_cached_robot_state(health_gain=chosen_med["health"], is_sick=False)
        try:
            await self.service.send_to_robot({
                "action": "heal",
                "med_type": chosen_med["id"],
                "health_gain": chosen_med["health"],
            })
        except Exception:
            pass
        await self.service.broadcast_ws({
            "event": "house_update",
            "house": self.get_public_state(),
            "reason": "bot_healed_self",
        })
        await self.service.broadcast_ws({
            "event": "telemetry",
            "robot": self.service.get_robot_live_state(),
            "routine": self.service.get_current_routine(),
            "active_timer": self.service.get_active_timer_snapshot(),
            "last_speech": self.service.last_robot_speech,
        })
        return True

    async def bot_auto_eat(self) -> bool:
        """O Luquinhas decide autonomamente ir até a cozinha, abrir a geladeira e comer com o dinheiro dele."""
        foods = [
            {"id": "sandwich", "name": "Sanduíche Natural", "emoji": "🥪", "cost": 15, "hunger": 50},
            {"id": "apple", "name": "Maçã Crocante", "emoji": "🍎", "cost": 10, "hunger": 35},
            {"id": "pizza", "name": "Fatia de Pizza", "emoji": "🍕", "cost": 25, "hunger": 70},
            {"id": "burger", "name": "Hambúrguer Gourmet", "emoji": "🍔", "cost": 30, "hunger": 85},
            {"id": "juice", "name": "Suco de Frutas", "emoji": "🧃", "cost": 10, "hunger": 30},
        ]
        wallet = int(self.state.get("bot_wallet", 0))
        affordable = [f for f in foods if f["cost"] <= wallet]
        if not affordable:
            return False

        chosen_food = random.choice(affordable)
        # Move para a cozinha / geladeira
        await self.move_to_room(
            "kitchen",
            object_id="fridge",
            reason="auto_eat",
            custom_bubble=f"Bateu uma fominha! Comprei um(a) {chosen_food['name']} {chosen_food['emoji']} na geladeira por {chosen_food['cost']} 🪙 com a minha mesada!",
        )
        # Deduz saldo e registra log
        self.state["bot_wallet"] = wallet - chosen_food["cost"]
        log_entry = {
            "id": f"eat_{int(time.time()*1000)}",
            "timestamp": time.time(),
            "title": f"Comeu {chosen_food['name']}",
            "amount": -chosen_food["cost"],
            "type": "expense",
            "icon": chosen_food["emoji"],
            "description": f"Comprado autonomamente na Geladeira (+{chosen_food['hunger']}% Fome)",
        }
        history = self.state.get("bot_expense_log", [])
        history.insert(0, log_entry)
        self.state["bot_expense_log"] = history[:35]
        self._save_state()

        # Atualiza atributo de fome do robô
        self.service._update_cached_robot_state(hunger_gain=chosen_food["hunger"])
        try:
            await self.service.send_to_robot({
                "action": "feed",
                "food_type": chosen_food["id"],
                "hunger_gain": chosen_food["hunger"],
                "fun_gain": 0,
                "health_gain": 0,
            })
        except Exception:
            pass
        await self.service.broadcast_ws({
            "event": "house_update",
            "house": self.get_public_state(),
            "reason": "bot_ate_food",
        })
        await self.service.broadcast_ws({
            "event": "telemetry",
            "robot": self.service.get_robot_live_state(),
            "routine": self.service.get_current_routine(),
            "active_timer": self.service.get_active_timer_snapshot(),
            "last_speech": self.service.last_robot_speech,
        })
        return True

    async def trigger_spontaneous_lcd_speech(self, reason: str, message: str):
        """O Luquinhas interrompe o que está fazendo, caminha até o escritório, senta no PC e aparece no LCD físico para falar com o humano."""
        logger.bind(tag=TAG).info(f"[Presença LCD] Fala espontânea ({reason}): '{message}'")
        await self.clear_lcd_away_sign()
        await self.move_to_room(
            "office",
            object_id="pc_desk",
            reason="spontaneous_office_call",
            custom_bubble=message,
        )
        try:
            if hasattr(self.service, "trigger_robot_speech"):
                await self.service.trigger_robot_speech(message, emotion="talking", source="spontaneous_office")
        except Exception as e:
            logger.bind(tag=TAG).debug(f"Não foi possível falar via TTS direto: {e}")

        await self.service.broadcast_ws({
            "event": "house_update",
            "house": self.get_public_state(),
            "reason": "spontaneous_office_call",
            "spontaneous_message": message,
        })

    async def broadcast_state(self, reason: str = "update"):
        """Envia atualização de estado da casinha para todos os WebSockets."""
        if self.service and hasattr(self.service, "broadcast_ws"):
            await self.service.broadcast_ws({
                "event": "house_update",
                "house": self.get_public_state(),
                "reason": reason,
            })

    def mark_active_reaction(self, duration_sec: float = 30.0):
        """Marca o início de uma reação temporária ou fala no robô."""
        self._last_reaction_ts = time.time()
        self._active_reaction_duration = float(duration_sec)

    def _get_local_base_url(self) -> str:
        from core.utils.util import get_local_ip
        local_ip = get_local_ip()
        http_port = 8003
        return f"http://{local_ip}:{http_port}"

    def is_user_playing_game(self) -> bool:
        """Retorna True se houver qualquer jogo ativo no Companion."""
        if self.service and hasattr(self.service, "is_user_playing_game"):
            return bool(self.service.is_user_playing_game())
        return False

    async def wake_up_for_game(self, game_type: str = ""):
        """Garante que o Luquinhas va imediatamente para o PC ao iniciar qualquer jogo."""
        self.notify_user_interaction()
        self.state["is_sleeping"] = False
        if not (self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active()):
            await self.clear_lcd_away_sign(fallback_emotion="happy")
        if self.state.get("current_room") != "office" or self.state.get("current_object") != "pc_desk":
            await self.move_to_room(
                "office",
                object_id="pc_desk",
                reason="playing_game",
                custom_bubble=f"🎮 Bora jogar! Foco total aqui no PC do Escritório!",
            )

    async def on_game_ended(self):
        """Reinicia o contador de 10 minutos quando o usuario encerra um jogo."""
        self.notify_user_interaction()

    def schedule_sleep_screen_fix(self, delay: float = 2.0):
        """Reforca a carinha dormindo no LCD apos terminar eventual fala de boa noite."""
        async def _fix():
            try:
                await asyncio.sleep(delay)
                if self.state.get("is_sleeping", False):
                    await self.set_robot_sleep_screen(force=True)
            except Exception:
                pass
        try:
            asyncio.create_task(_fix())
        except Exception:
            pass

    def schedule_away_sign_restore(self, delay: float = 3.5):
        """Compatibilidade com ProactiveService: plaquinhas duram apenas 2s e nao reaparecem."""
        return

    async def set_robot_sleep_screen(self, force: bool = False):
        """Configura o visor LCD do robô para sono profundo: fecha os olhos e desativa reações ociosas."""
        try:
            # 1. Limpa qualquer imagem residual da tela
            await self.service.send_to_robot({"action": "close_image", "is_house_sign": True})
            # 2. Reseta UI para idle_bot padrão
            await self.service.send_to_robot({"action": "set_ui", "mode": "idle_bot", "is_house_sign": True})
            # 3. Zera qualquer idle reaction (idle_type=0) e define emotion sleeping
            await self.service.send_to_robot({
                "action": "expression",
                "idle_type": 0,
                "emotion": "sleeping",
                "duration_ms": 3600000,
                "is_house_sign": True,
            })
            # 4. Envia emotion sleeping nativa
            await self.service.send_to_robot({"type": "llm", "emotion": "sleeping", "is_house_sign": True})
            logger.bind(tag=TAG).info("[Sono LCD] Tela do robô configurada para sono sereno (olhos fechados, sem reações ociosas).")
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao setar tela de sono: {e}")

    async def wake_up_and_go_to_office(self, source: str = "lights_on"):
        """
        Regra: Quando sair do modo sleep com o sensor de luz (ou comando de despertar),
        acorda da cama, exibe brevemente (2s) a plaquinha no LCD dizendo que vai para o PC,
        caminha até o computador no Escritório e restaura a carinha viva animada!
        """
        now = time.time()
        # Se a chamada veio de sensor de luz mas o robo NAO estava dormindo, ignora!
        if source in ("light_change", "loop_light_on", "light_wake_from_sleep", "proactive_lights_on"):
            if not self.state.get("is_sleeping", False) and (now - getattr(self, "_last_sleep_ts", 0)) > 15.0:
                return

        if (now - getattr(self, "_last_wake_up_ts", 0)) < 10.0:
            return
        if getattr(self, "_waking_to_office", False):
            return
        self._last_wake_up_ts = now
        self._waking_to_office = True
        self.notify_user_interaction()

        try:
            logger.bind(tag=TAG).info(f"[Despertar] Saindo do modo sleep ({source})! Acordando e indo para o computador!")

            # Atualiza o estado imediatamente para evitar qualquer loop concorrente
            self.state["is_sleeping"] = False
            self.state["current_room"] = "office"
            self.state["current_object"] = "pc_desk"
            self.state["current_activity"] = "working_pc"
            self.state["activity_label"] = "Trabalhando no PC"
            self.state["status_tag"] = "💻 Trabalhando no PC"
            self.state["pose"] = "typing"
            self.state["x"] = 58
            self.state["y"] = 72
            self.state["away_title"] = "INDO PRO ESCRITORIO!"
            self.state["away_message"] = "A luz acendeu! Bom dia! Indo para o computador trabalhar!"
            self.state["away_icon"] = "pc"
            self.state["bubble_text"] = "A luz acendeu! Bom dia! Indo para o computador!"
            self.state["bubble_updated_at"] = int(time.time() * 1000)
            self.state["lcd_mode"] = "live_face"
            self.state["last_move_ts"] = now
            self._save_state()

            # 1. Transição no LCD: Exibe a plaquinha de ida UMA ÚNICA VEZ por 2,0 segundos
            if not (self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active()):
                base_url = self._get_local_base_url()
                ts = int(time.time())
                wake_sign_url = f"{base_url}/api/app/house/lcd_sign.jpg?t={ts}&wake=1"
                await self.service.send_to_robot({
                    "action": "show_image",
                    "url": wake_sign_url,
                    "title": "INDO PRO ESCRITORIO!",
                    "duration_ms": 2000,
                    "is_house_sign": True,
                })

            # Notifica Web UI do movimento de despertar
            await self.service.broadcast_ws({
                "event": "house_update",
                "house": self.get_public_state(),
                "reason": "wake_up_to_office",
            })

            # Aguarda a transição de 2,0 segundos da caminhada
            await asyncio.sleep(2.1)

            # 2. Chegada ao computador no Escritório: restaura o rosto vivo!
            if not (self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active()):
                await self.service.send_to_robot({"action": "close_image", "is_house_sign": True})
                await self.service.send_to_robot({"action": "set_ui", "mode": "idle_bot", "is_house_sign": True})
                await self.service.send_to_robot({
                    "action": "expression",
                    "idle_type": 0,
                    "emotion": "happy",
                    "duration_ms": 2000,
                    "is_house_sign": True,
                })
                await self.service.send_to_robot({"type": "llm", "emotion": "happy", "is_house_sign": True})

            self.state["away_title"] = "NO ESCRITORIO"
            self.state["away_message"] = "Conectado ao visor LCD principal!"
            self.state["bubble_text"] = "Pronto! Já tô aqui no computador a todo vapor!"
            self.state["bubble_updated_at"] = int(time.time() * 1000)
            self._save_state()

            await self.service.broadcast_ws({
                "event": "house_update",
                "house": self.get_public_state(),
                "reason": "arrived_at_office",
            })
            logger.bind(tag=TAG).info("[Despertar] Luquinhas sentado no PC com carinha alegre ativa no LCD!")
        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro no fluxo de despertar: {e}")
        finally:
            self._waking_to_office = False

    async def check_light_and_sleep(self, light_pct: int, ha_light_on: Optional[bool] = None):
        """
        Avalia a luminosidade e sincroniza o sono/despertar do Luquinhas com limiares calibrados:
        - Escuro (<= 5% e HA=False): vai para a cama dormir (is_sleeping = True).
        - Claro (>= 9% ou HA=True): SÓ vai para o computador se estiver SAINDO DO MODO SLEEP (is_sleeping == True)!
          Não é porque a luz está acesa que ele deve ir para o computador se já estiver acordado!
        """
        if ha_light_on is None:
            ha_light_on = bool(self.state.get("bedroom_light_on", False))

        if ha_light_on:
            is_dark = False
            is_bright = True
        else:
            is_dark = (light_pct <= 5)
            is_bright = (light_pct >= 9)

        cur_room = self.state.get("current_room", "office")
        is_sleeping = bool(self.state.get("is_sleeping", False))
        now = time.time()

        if is_dark:
            if self.is_user_playing_game():
                return
            if (now - getattr(self, "_last_sleep_ts", 0)) < 8.0:
                return

            if not is_sleeping or cur_room != "bedroom" or self.state.get("current_object") != "bed":
                logger.bind(tag=TAG).info(f"[Luz/Sono] Ambiente escuro ({light_pct}%, HA={ha_light_on}) -> Indo dormir na cama!")
                self._last_sleep_ts = now
                self.state["is_sleeping"] = True
                await self.move_to_room(
                    "bedroom",
                    object_id="bed",
                    reason="lights_off",
                    custom_bubble="🌙 A luz apagou! Vou lá pra cama dormir... Boa noite! Zzz",
                )
                await self.set_robot_sleep_screen()
            else:
                await self.set_robot_sleep_screen()
        elif is_bright:
            # REGRA CRÍTICA: Ele só vai para o computador por causa do sensor de luz
            # quando SAIR DO MODO SLEEP (is_sleeping == True)!
            if is_sleeping:
                logger.bind(tag=TAG).info(f"[Luz/Despertar] Saindo do modo sleep com luz acesa ({light_pct}%, HA={ha_light_on}) -> Despertar automático para o PC!")
                await self.wake_up_and_go_to_office(source="light_wake_from_sleep")

    async def on_bedroom_light_changed(self, is_on: bool):
        """Chamado quando a luz do quarto muda no Home Assistant ou interruptor Sonoff."""
        self.state["bedroom_light_on"] = is_on
        self._save_state()
        live_robot = self.service.get_robot_live_state() if hasattr(self.service, "get_robot_live_state") else {}
        light_pct = int(live_robot.get("light_percent", 80))
        await self.check_light_and_sleep(light_pct, ha_light_on=is_on)

    async def push_lcd_away_sign(self, duration_ms: int = 2000, **kwargs) -> bool:
        """Envia a plaquinha de ausência (240x180) por apenas 2 segundos (2000ms); o preview_timer_ nativo do ESP32 fecha sozinho em 2s!"""
        if self.service.is_speaking():
            return False
        if hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active():
            logger.bind(tag=TAG).info("[push_lcd_away_sign] Mídia/GIF/Clima ativo! Plaquinha descartada.")
            return False
        if hasattr(self.service, "is_voice_or_dialogue_active") and self.service.is_voice_or_dialogue_active():
            logger.bind(tag=TAG).info("[push_lcd_away_sign] Conversa ativa! Plaquinha descartada.")
            return False

        dur = 2000
        base_url = self._get_local_base_url()
        ts = int(time.time())
        sign_url = f"{base_url}/api/app/house/lcd_sign.jpg?t={ts}"
        self._last_lcd_push_ts = time.time()
        self._is_showing_away_sign = True

        sent = await self.service.send_to_robot(
            {
                "action": "show_image",
                "url": sign_url,
                "title": self.state.get("away_title", "VOLTO LOGO!"),
                "duration_ms": dur,
                "is_house_sign": True,
            }
        )

        if hasattr(self, "_away_sign_clear_task") and self._away_sign_clear_task and not self._away_sign_clear_task.done():
            self._away_sign_clear_task.cancel()

        async def _auto_restore():
            try:
                await asyncio.sleep(dur / 1000.0)
                self._is_showing_away_sign = False
            except asyncio.CancelledError:
                pass
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro no auto-restore da plaquinha: {e}")

        self._away_sign_clear_task = asyncio.create_task(_auto_restore())
        return sent

    async def clear_lcd_away_sign(
        self,
        fallback_emotion: str = "happy",
        reaction_duration_sec: Optional[float] = None,
        **kwargs,
    ) -> bool:
        """Remove imediatamente a plaquinha do LCD TFT (se estiver visível) sem baixar segundo JPEG e sem afetar mídia ativa."""
        if reaction_duration_sec is not None:
            self.mark_active_reaction(duration_sec=float(reaction_duration_sec))

        was_showing = getattr(self, "_is_showing_away_sign", False)
        self._is_showing_away_sign = False
        if hasattr(self, "_away_sign_clear_task") and self._away_sign_clear_task and not self._away_sign_clear_task.done():
            self._away_sign_clear_task.cancel()

        if self.service and hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active():
            return True

        if was_showing:
            await self.service.send_to_robot(
                {"action": "close_image", "is_house_sign": True},
                fallback_emotion=fallback_emotion,
            )
        elif fallback_emotion:
            conn = self.service.get_active_robot_conn()
            if conn and getattr(conn, "websocket", None):
                try:
                    await conn.websocket.send(json.dumps({"type": "llm", "emotion": fallback_emotion, "text": ""}))
                except Exception:
                    pass
        return True

    async def _autonomous_house_loop(self):
        """Ciclo de vida autônomo: respeita 10 min no PC, sincroniza luz/sono sem conflitos e passeia pela casa quando ocioso."""
        while True:
            try:
                await asyncio.sleep(4)
                if not self.state.get("auto_roam_enabled", True):
                    continue

                now = time.time()

                # Sincroniza periodicamente com o Home Assistant (a cada 4s)
                if hasattr(self.service, "sync_bedroom_light_state"):
                    try:
                        await self.service.sync_bedroom_light_state()
                    except Exception as e:
                        logger.bind(tag=TAG).debug(f"Falha ao sincronizar luz no loop: {e}")

                # Decaimento suave e natural dos sinais vitais (a cada 15 min / 900s)
                if (now - getattr(self, "_last_vitals_decay_ts", now)) > 900:
                    self._last_vitals_decay_ts = now
                    if not self.state.get("is_sleeping", False):
                        self.service._update_cached_robot_state(hunger_gain=-3, fun_gain=-2)
                    else:
                        self.service._update_cached_robot_state(hunger_gain=-1)

                if self.service.is_speaking():
                    continue

                ps = getattr(self.service.console_handler, "proactive_service", None) if self.service.console_handler else None
                last_voice_ts = getattr(ps, "last_interaction_time", now) if ps else now
                since_move_sec = now - float(self.state.get("last_move_ts", now))
                cur_room = self.state.get("current_room", "office")

                live_robot = self.service.get_robot_live_state() if hasattr(self.service, "get_robot_live_state") else {}
                light_pct = live_robot.get("light_percent", 80)
                ha_on = bool(self.state.get("bedroom_light_on", False))
                if ha_on:
                    is_dark = False
                    is_bright = True
                else:
                    is_dark = isinstance(light_pct, (int, float)) and (light_pct <= 5)
                    is_bright = isinstance(light_pct, (int, float)) and (light_pct >= 9)

                # 1. Se o Luquinhas está dormindo (is_sleeping == True):
                if self.state.get("is_sleeping", False):
                    if is_bright:
                        # Saiu do modo sleep com o sensor de luz! Vai para o computador!
                        await self.wake_up_and_go_to_office(source="loop_light_on")
                    else:
                        if self.state.get("current_room") != "bedroom" or self.state.get("current_object") != "bed":
                            await self.move_to_room("bedroom", object_id="bed", reason="lights_off")
                        if (now - getattr(self, "_last_sleep_refresh_ts", 0)) > 40.0:
                            self._last_sleep_refresh_ts = now
                            await self.set_robot_sleep_screen()
                    continue

                # 2. Proteções de Voz e Mídia na Tela (Regras 2 e 3)
                if hasattr(self.service, "is_voice_or_dialogue_active") and self.service.is_voice_or_dialogue_active():
                    continue
                if hasattr(self.service, "is_screen_media_active") and self.service.is_screen_media_active():
                    continue

                # 3. REGRA 4: Durante os jogos é proibido que o robô saia do computador para não atrapalhar!
                if self.is_user_playing_game():
                    if cur_room != "office" or self.state.get("current_object") != "pc_desk":
                        logger.bind(tag=TAG).info("[Modo Jogo] Jogo ativo! Mantendo Luquinhas fixo no PC do Escritório.")
                        await self.move_to_room("office", object_id="pc_desk", reason="playing_game", custom_bubble="🎮 Usuário jogando! Foco total no computador sem atrapalhar!")
                    continue

                # 4. Reação ao sensor de luz apagada: se escureceu (<= 5%), vai para a cama dormir!
                if is_dark:
                    if cur_room != "bedroom" or self.state.get("current_object") != "bed":
                        logger.bind(tag=TAG).info(f"[Casa Pixel Art] Luz apagada ({light_pct}%, HA={ha_on}) -> Luquinhas indo dormir no Quarto!")
                        self._last_sleep_ts = now
                        self.state["is_sleeping"] = True
                        await self.move_to_room(
                            "bedroom",
                            object_id="bed",
                            reason="lights_off",
                            custom_bubble="🌙 Apagaram a luz! Vou lá pro meu quarto tirar um soninho... Boa noite! Zzz",
                        )
                        await self.set_robot_sleep_screen()
                        continue

                # 5. REGRA 1: Trava de 10 minutos (600 segundos) de permanência obrigatória no computador
                last_user_act = max(
                    getattr(self, "last_user_interaction_ts", 0),
                    getattr(self.service, "last_user_interaction_ts", 0),
                    last_voice_ts,
                )
                idle_sec = (now - last_user_act) if last_user_act > 0 else (now - last_voice_ts)

                hunger_val = int(live_robot.get("hunger", 80))
                health_val = int(live_robot.get("health", 80))
                is_sick = bool(live_robot.get("is_sick", False))
                bot_wallet = int(self.state.get("bot_wallet", 50))

                if cur_room == "office":
                    # Enquanto estiver dentro dos 10 minutos (600s), NÃO sai do computador de jeito nenhum!
                    if idle_sec < 600:
                        continue

                    # Após 10 minutos sem interações, pode sair para comprar algo se tiver fome/doença e moedas, ou explorar a casa!
                    # A) Fome e tem moedas:
                    if hunger_val < 40 and bot_wallet >= 10:
                        logger.bind(tag=TAG).info(f"[Autonomia 10min] Fome ({hunger_val}%) e moedas ({bot_wallet} 🪙)! Indo à cozinha comer.")
                        ate = await self.bot_auto_eat()
                        if ate:
                            continue

                    # B) Doente / pouca saúde e tem moedas:
                    if (health_val < 40 or is_sick) and bot_wallet >= 10:
                        logger.bind(tag=TAG).info(f"[Autonomia 10min] Saúde baixa ({health_val}%) e moedas ({bot_wallet} 🪙)! Indo ao banheiro se curar.")
                        healed = await self.bot_auto_heal()
                        if healed:
                            continue

                    # C) Fome ou doença SEM moedas (com cooldown de 15 min para nunca entrar em loop):
                    if (hunger_val < 40 or health_val < 40 or is_sick) and bot_wallet < 10:
                        if (now - getattr(self, "_last_beg_ts", 0)) > 900:
                            self._last_beg_ts = now
                            await self.trigger_spontaneous_lcd_speech(
                                reason="begging_coins",
                                message="Ei chefe! Minha carteira tá zerada e tô precisando me cuidar... Me passa uns BotCoins?",
                            )
                            continue

                    # D) Sai para explorar a casa (passeio relaxante, nunca escolhendo a cama para não confundir com sono):
                    roam_spots = [
                        ("living_room", "sofa"),
                        ("living_room", "console_tv"),
                        ("living_room", "theme_decor"),
                        ("living_room", "jukebox"),
                        ("kitchen", "coffee_maker"),
                        ("kitchen", "fridge"),
                        ("bathroom", "toilet"),
                        ("bedroom", "wardrobe"),
                        ("bedroom", "google_home"),
                    ]
                    target_room, target_obj = random.choice(roam_spots)
                    logger.bind(tag=TAG).info(f"[Casa Pixel Art] 10 min de ociosidade ({int(idle_sec)}s) -> Luquinhas saindo do PC para explorar {target_room} ({target_obj})")
                    await self.move_to_room(target_room, object_id=target_obj, reason="auto_idle")
                    continue

                # Se já está fora do escritório explorando a casa:
                elif cur_room != "office":
                    # Se foi uma ação comandada ou recente (refeição, remédio, movimento),
                    # dá um tempo confortável (pelo menos 300s / 5min) para curtir antes de pensar em voltar ou passear!
                    if (now - getattr(self, "_last_command_ts", 0)) < 300:
                        continue
                    # Permanece no cômodo atual pelo menos 180 segundos antes de passear para outro cômodo ou voltar ao PC!
                    if since_move_sec > 180:
                        if random.random() < 0.35:
                            await self.move_to_room(
                                "office",
                                object_id="pc_desk",
                                reason="auto_return",
                                custom_bubble="Pausa encerrada! Já voltei ao PC do Escritório! 💻",
                            )
                        else:
                            roam_spots = [
                                ("living_room", "sofa"),
                                ("living_room", "console_tv"),
                                ("living_room", "theme_decor"),
                                ("kitchen", "coffee_maker"),
                                ("bathroom", "toilet"),
                                ("bedroom", "wardrobe"),
                            ]
                            candidates = [s for s in roam_spots if s[0] != cur_room]
                            target_room, target_obj = random.choice(candidates)
                            await self.move_to_room(target_room, object_id=target_obj, reason="auto_roam")
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.bind(tag=TAG).debug(f"Erro no loop autônomo da casa: {e}")

    def render_lcd_away_sign_jpeg(self, clear: bool = False) -> bytes:
        """
        Gera uma imagem JPEG 240x180 em estilo Pixel Art Retrô com cordãozinho pendurado
        e fonte grande 16pt em branco para o visor LCD TFT 240x240 do ESP32 (escala 256 = 100%).
        """
        if clear:
            img = Image.new("RGB", (16, 16), (0, 0, 0))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=60)
            return buf.getvalue()

        # Desenhamos em 120x90 (Pixel Art nativa) e ampliamos 2x com NEAREST para 240x180 super nítido!
        pw, ph = 120, 90
        canvas = Image.new("RGB", (pw, ph), (16, 20, 32))
        draw = ImageDraw.Draw(canvas)

        theme_id = self.state.get("active_theme", "christmas")
        theme = HOUSE_THEMES.get(theme_id, HOUSE_THEMES["christmas"])
        cols = theme["colors"]
        bg_col = cols.get("lcd_bg", (24, 14, 18))
        b_col1 = cols.get("lcd_border", (220, 38, 38))
        b_col2 = cols.get("lcd_border_alt", (16, 185, 129))
        card_col = cols.get("lcd_card", (48, 24, 28))

        # 1. Fundo em Pixel Art
        draw.rectangle([0, 0, pw - 1, ph - 1], fill=bg_col)

        # 2. Borda tracejada estilo Pisca-Pisca / Pixel Frame nas laterais e base
        step = 6
        for idx, x in enumerate(range(0, pw, step)):
            c = b_col1 if idx % 2 == 0 else b_col2
            draw.rectangle([x, ph - 3, min(pw - 1, x + step - 2), ph - 1], fill=c)
        for idx, y in enumerate(range(12, ph, step)):
            c = b_col2 if idx % 2 == 0 else b_col1
            draw.rectangle([0, y, 2, min(ph - 1, y + step - 2)], fill=c)
            draw.rectangle([pw - 3, y, pw - 1, min(ph - 1, y + step - 2)], fill=c)

        # 3. Cordãozinho / Corrente dourada pendurando a plaquinha no topo central
        draw.line([60, 2, 42, 13], fill=(212, 175, 55), width=1)
        draw.line([60, 3, 43, 13], fill=(251, 191, 36), width=1)
        draw.line([60, 2, 78, 13], fill=(212, 175, 55), width=1)
        draw.line([60, 3, 77, 13], fill=(251, 191, 36), width=1)
        # Preguinho/argola dourada de fixação no topo
        draw.rectangle([57, 1, 63, 5], fill=(251, 191, 36), outline=(146, 64, 14))
        draw.rectangle([59, 2, 61, 4], fill=(254, 240, 138))

        # 4. Plaquinha central de madeira pendurada
        draw_box = [5, 13, pw - 6, ph - 6]
        draw.rectangle(draw_box, fill=card_col, outline=(212, 163, 115))
        draw.rectangle([7, 15, pw - 8, ph - 8], outline=(120, 80, 50))

        # Preguinhos dourados nos 4 cantos da placa
        for nx, ny in [(9, 17), (pw - 11, 17), (9, ph - 11), (pw - 11, ph - 11)]:
            draw.rectangle([nx, ny, nx + 1, ny + 1], fill=(251, 191, 36))

        # 5. Ícone Pixel Art à esquerda (x=11..35, y=32..56)
        icon_type = self.state.get("away_icon", "coffee")
        self._draw_pixel_icon(draw, icon_type, 11, 31)

        # Amplia 2x com filtro NEAREST para manter os pixels quadradinhos perfeitos (240x180)
        final_img = canvas.resize((240, 180), Image.Resampling.NEAREST)
        fdraw = ImageDraw.Draw(final_img)

        # Fontes grandes e super legíveis para o texto em branco!
        font_title = self._load_font(15, bold=True)
        font_body = self._load_font(16, bold=True)
        font_foot = self._load_font(11, bold=True)

        title_txt = _strip_accents(self.state.get("away_title", "VOLTO LOGO!")).upper()
        msg_txt = _strip_accents(self.state.get("away_message", "Fui tomar um cafe na cozinha!"))
        room_id = self.state.get("current_room", "kitchen")
        room_name = _strip_accents(HOUSE_ROOMS.get(room_id, {}).get("name", "Casa"))

        # Faixa de título no topo da placa
        fdraw.rectangle([70, 32, 224, 54], fill=(20, 12, 18), outline=cols.get("lcd_title", (251, 191, 36)))
        fdraw.text((76, 35), title_txt[:15], fill=cols.get("lcd_title", (251, 191, 36)), font=font_title)

        # Mensagem em branco com fonte grande (16pt bold) e sombra suave
        lines = self._wrap_text(msg_txt, max_chars=17)[:3]
        y_cursor = 62
        for ln in lines:
            fdraw.text((73, y_cursor + 1), ln, fill=(0, 0, 0), font=font_body)
            fdraw.text((72, y_cursor), ln, fill=(255, 255, 255), font=font_body)
            y_cursor += 22

        # Rodapé informativo
        fdraw.rectangle([18, 138, 222, 158], fill=(15, 23, 42), outline=(56, 189, 248))
        foot_str = f"Local: {room_name} | Chame por voz!"
        fdraw.text((24, 142), foot_str[:30], fill=(103, 232, 249), font=font_foot)

        out = io.BytesIO()
        final_img.save(out, format="JPEG", quality=92)
        return out.getvalue()

    def _draw_pixel_icon(self, draw: ImageDraw.ImageDraw, icon_type: str, ox: int, oy: int):
        """Desenha um ícone 22x24 em Pixel Art na escala 1x (será ampliado 2x com NEAREST)."""
        if icon_type == "coffee":
            draw.line([ox + 6, oy + 1, ox + 6, oy + 5], fill=(203, 213, 225))
            draw.line([ox + 11, oy + 0, ox + 11, oy + 5], fill=(203, 213, 225))
            draw.line([ox + 16, oy + 2, ox + 16, oy + 5], fill=(203, 213, 225))
            draw.rectangle([ox + 3, oy + 7, ox + 17, oy + 20], fill=(239, 68, 68), outline=(255, 255, 255))
            draw.rectangle([ox + 5, oy + 8, ox + 15, oy + 10], fill=(69, 26, 3))
            draw.rectangle([ox + 18, oy + 10, ox + 21, oy + 17], outline=(255, 255, 255))
            draw.rectangle([ox + 1, oy + 21, ox + 19, oy + 23], fill=(226, 232, 240))
        elif icon_type == "toilet":
            draw.rectangle([ox + 3, oy + 2, ox + 10, oy + 11], fill=(226, 232, 240), outline=(148, 163, 184))
            draw.rectangle([ox + 2, oy + 1, ox + 11, oy + 3], fill=(248, 250, 252))
            draw.rectangle([ox + 9, oy + 4, ox + 10, oy + 5], fill=(251, 191, 36))
            draw.rectangle([ox + 3, oy + 12, ox + 19, oy + 16], fill=(248, 250, 252), outline=(148, 163, 184))
            draw.rectangle([ox + 6, oy + 17, ox + 16, oy + 23], fill=(203, 213, 225), outline=(148, 163, 184))
        elif icon_type == "sleep":
            draw.ellipse([ox + 2, oy + 5, ox + 18, oy + 21], fill=(250, 204, 21))
            draw.ellipse([ox + 7, oy + 3, ox + 21, oy + 17], fill=(48, 24, 28))
            draw.line([ox + 14, oy + 2, ox + 20, oy + 2], fill=(56, 189, 248))
            draw.line([ox + 20, oy + 2, ox + 14, oy + 7], fill=(56, 189, 248))
            draw.line([ox + 14, oy + 7, ox + 20, oy + 7], fill=(56, 189, 248))
        elif icon_type == "pc":
            draw.rectangle([ox + 2, oy + 3, ox + 20, oy + 15], fill=(15, 23, 42), outline=(56, 189, 248))
            draw.rectangle([ox + 4, oy + 5, ox + 18, oy + 13], fill=(30, 58, 138))
            draw.line([ox + 6, oy + 7, ox + 14, oy + 7], fill=(74, 222, 128))
            draw.line([ox + 6, oy + 10, ox + 16, oy + 10], fill=(250, 204, 21))
            draw.rectangle([ox + 9, oy + 16, ox + 13, oy + 19], fill=(148, 163, 184))
            draw.rectangle([ox + 5, oy + 20, ox + 17, oy + 22], fill=(203, 213, 225))
        else:
            draw.rectangle([ox + 1, oy + 7, ox + 21, oy + 19], fill=(30, 41, 59), outline=(56, 189, 248))
            draw.rectangle([ox + 4, oy + 12, ox + 8, oy + 14], fill=(248, 250, 252))
            draw.rectangle([ox + 5, oy + 10, ox + 7, oy + 16], fill=(248, 250, 252))
            draw.rectangle([ox + 14, oy + 13, ox + 16, oy + 15], fill=(239, 68, 68))
            draw.rectangle([ox + 17, oy + 11, ox + 19, oy + 13], fill=(250, 204, 21))

    def _load_font(self, size: int, bold: bool = False):
        candidates = [
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        for path in candidates:
            if os.path.exists(path):
                try:
                    return ImageFont.truetype(path, size)
                except Exception:
                    pass
        return ImageFont.load_default()

    def _wrap_text(self, text: str, max_chars: int = 17) -> List[str]:
        words = text.split()
        lines: List[str] = []
        current = ""
        for w in words:
            if not current:
                current = w
            elif len(current) + 1 + len(w) <= max_chars:
                current += " " + w
            else:
                lines.append(current)
                current = w
        if current:
            lines.append(current)
        return lines or [""]
