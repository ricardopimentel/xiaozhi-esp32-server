import time
import random
import asyncio
from typing import Dict, Any, Optional, List
from config.logger import setup_logging
from core.companion.millionaire_generator import MillionaireBank

TAG = "CompanionGameEngine"
logger = setup_logging()

# ============================================================================
# 1. CONFIGURAÇÃO: ESCADAS E ESCORREGADORES (36 CASAS - 6x6)
# ============================================================================
SL_LADDERS = {3: 14, 8: 19, 15: 26, 21: 32, 24: 34}
SL_SLIDES = {12: 4, 17: 7, 23: 11, 31: 18, 35: 22}
SL_COINS = {6: 10, 20: 15, 29: 20}

# ============================================================================
# 2. CONFIGURAÇÃO: BANCO IMOBILIÁRIO (EDIÇÃO TOCANTINS & BRASIL - 20 CASAS)
# ============================================================================
MONOPOLY_BOARD = [
    {"idx": 0, "name": "Início", "short": "INÍCIO", "type": "start", "emoji": "🏁", "color": "#10b981"},
    {"idx": 1, "name": "Feira de Paraíso", "short": "Feira Paraíso", "type": "prop", "group": "brown", "color": "#92400e", "price": 100, "house_cost": 50, "rent": [22, 50, 100, 160, 240], "emoji": "🍍"},
    {"idx": 2, "name": "Av. Bernardo Sayão", "short": "Bernardo Sayão", "type": "prop", "group": "brown", "color": "#92400e", "price": 120, "house_cost": 50, "rent": [28, 60, 120, 190, 280], "emoji": "🛣️"},
    {"idx": 3, "name": "Sorte ou Revés", "short": "Sorte/Revés", "type": "chance", "emoji": "🍀", "color": "#8b5cf6"},
    {"idx": 4, "name": "Imposto Municipal", "short": "Imposto", "type": "tax", "amount": 110, "emoji": "💸", "color": "#ef4444"},
    {"idx": 5, "name": "Cadeia / Visita", "short": "Cadeia", "type": "jail", "emoji": "⛓️", "color": "#64748b"},
    {"idx": 6, "name": "Serra do Estrondo", "short": "S. Estrondo", "type": "prop", "group": "cyan", "color": "#06b6d4", "price": 150, "house_cost": 75, "rent": [34, 75, 145, 225, 320], "emoji": "⛰️"},
    {"idx": 7, "name": "Orla Porto Nacional", "short": "Porto Nac.", "type": "prop", "group": "cyan", "color": "#06b6d4", "price": 170, "house_cost": 75, "rent": [38, 85, 160, 245, 350], "emoji": "🌅"},
    {"idx": 8, "name": "Usina Solar TO", "short": "Solar TO", "type": "prop", "group": "utility", "color": "#eab308", "price": 180, "house_cost": 85, "rent": [45, 95, 175, 260, 370], "emoji": "☀️"},
    {"idx": 9, "name": "Praia da Graciosa", "short": "Graciosa", "type": "prop", "group": "pink", "color": "#ec4899", "price": 200, "house_cost": 100, "rent": [48, 105, 200, 300, 420], "emoji": "🏖️"},
    {"idx": 10, "name": "Parada Livre (Cofre)", "short": "Cofre Livre", "type": "free_parking", "emoji": "🅿️", "color": "#22c55e"},
    {"idx": 11, "name": "Av. JK (Palmas)", "short": "Av. JK", "type": "prop", "group": "orange", "color": "#f97316", "price": 220, "house_cost": 110, "rent": [54, 120, 225, 340, 470], "emoji": "🏙️"},
    {"idx": 12, "name": "Praça dos Girassóis", "short": "Girassóis", "type": "prop", "group": "orange", "color": "#f97316", "price": 240, "house_cost": 110, "rent": [60, 135, 250, 370, 510], "emoji": "🌻"},
    {"idx": 13, "name": "Sorte ou Revés", "short": "Sorte/Revés", "type": "chance", "emoji": "🎲", "color": "#8b5cf6"},
    {"idx": 14, "name": "Dunas do Jalapão", "short": "Jalapão", "type": "prop", "group": "red", "color": "#ef4444", "price": 270, "house_cost": 130, "rent": [68, 150, 280, 420, 580], "emoji": "🏜️"},
    {"idx": 15, "name": "Vá para a Prisão!", "short": "Prisão!", "type": "go_to_jail", "emoji": "🚓", "color": "#dc2626"},
    {"idx": 16, "name": "Fervedouro Bela Vista", "short": "Fervedouro", "type": "prop", "group": "red", "color": "#ef4444", "price": 290, "house_cost": 130, "rent": [74, 165, 305, 455, 630], "emoji": "💧"},
    {"idx": 17, "name": "Av. Paulista (SP)", "short": "Av. Paulista", "type": "prop", "group": "blue", "color": "#3b82f6", "price": 330, "house_cost": 150, "rent": [88, 195, 360, 530, 720], "emoji": "🏢"},
    {"idx": 18, "name": "Taxa de Luxo", "short": "Taxa Luxo", "type": "tax", "amount": 150, "emoji": "💎", "color": "#ef4444"},
    {"idx": 19, "name": "Praia de Ipanema", "short": "Ipanema", "type": "prop", "group": "gold", "color": "#f59e0b", "price": 380, "house_cost": 170, "rent": [105, 230, 420, 620, 880], "emoji": "🌊"},
]

CHANCE_CARDS = [
    {"text": "Ganhou prêmio de inovação robótica em Palmas! Receba R$ 220.", "cash": 220},
    {"text": "Vendeu capim dourado exportação! Receba R$ 180.", "cash": 180},
    {"text": "Conta de ar-condicionado no verão do Tocantins! Pague R$ 110.", "cash": -110},
    {"text": "Restituição de imposto aprovada! Receba R$ 150.", "cash": 150},
    {"text": "Manutenção preventiva nos motores! Pague R$ 90.", "cash": -90},
    {"text": "Seu vídeo com o robô viralizou! Receba R$ 250.", "cash": 250},
    {"text": "Multa por estacionar o drone em local proibido! Pague R$ 120.", "cash": -120},
    {"text": "Achou uma nota esquecida no bolso! Receba R$ 100.", "cash": 100},
]

# ============================================================================
# 3. CONFIGURAÇÃO: JOGO DA VIDA (POCKET LIFE - 25 CASAS)
# ============================================================================
LIFE_CAREERS = {
    "college": [
        {"title": "Engenheiro(a) de IA", "salary": 650, "emoji": "🧠"},
        {"title": "Médico(a) Bionico", "salary": 700, "emoji": "🩺"},
        {"title": "Cientista Espacial", "salary": 620, "emoji": "🚀"},
    ],
    "career": [
        {"title": "Streamer & Gamer Pro", "salary": 450, "emoji": "🎮"},
        {"title": "Chef Gastronômico", "salary": 470, "emoji": "👨‍🍳"},
        {"title": "Piloto de Drones", "salary": 440, "emoji": "🚁"},
    ],
    "robot": [
        {"title": "Influencer de Silício", "salary": 520, "emoji": "🤖"},
        {"title": "DJ de Placa-Mãe", "salary": 500, "emoji": "🎧"},
        {"title": "Fiscal de Geladeira", "salary": 540, "emoji": "🧊"},
    ],
}

LIFE_HOUSES = [
    {"id": "loft", "name": "Loft Inteligente", "emoji": "🏢", "cost": 450, "resale": 650, "joy": 15},
    {"id": "solar", "name": "Casa com Piscina Solar", "emoji": "🏡", "cost": 850, "resale": 1250, "joy": 30},
    {"id": "mansion", "name": "Mansão Vista da Serra", "emoji": "🏰", "cost": 1350, "resale": 2000, "joy": 50},
]

LIFE_BOARD = [
    {"idx": 0, "name": "Partida da Vida", "type": "start", "emoji": "🌅"},
    {"idx": 1, "name": "Primeiro Freelance", "type": "bonus", "cash": 200, "joy": 5, "emoji": "💻"},
    {"idx": 2, "name": "Curso Intensivo", "type": "expense", "cash": -120, "joy": 10, "emoji": "📚"},
    {"idx": 3, "name": "Adotou um Mascote!", "type": "pet", "cash": 0, "joy": 25, "emoji": "🐶"},
    {"idx": 4, "name": "Achou Carteira e Devolveu", "type": "bonus", "cash": 180, "joy": 15, "emoji": "🤝"},
    {"idx": 5, "name": "Dia do Pagamento!", "type": "payday", "emoji": "💰"},
    {"idx": 6, "name": "Festa com Amigos", "type": "bonus", "cash": -80, "joy": 20, "emoji": "🎉"},
    {"idx": 7, "name": "Feirão de Imóveis", "type": "house", "emoji": "🏡"},
    {"idx": 8, "name": "Conserto do Carro", "type": "expense", "cash": -180, "joy": -5, "emoji": "🔧"},
    {"idx": 9, "name": "Grande Amor / Parceria!", "type": "marriage", "cash": 300, "joy": 35, "emoji": "💍"},
    {"idx": 10, "name": "Prêmio Criativo", "type": "bonus", "cash": 280, "joy": 15, "emoji": "🏆"},
    {"idx": 11, "name": "Dia do Pagamento!", "type": "payday", "emoji": "💰"},
    {"idx": 12, "name": "Promoção na Carreira!", "type": "promotion", "raise": 180, "joy": 20, "emoji": "📈"},
    {"idx": 13, "name": "Férias no Jalapão!", "type": "bonus", "cash": -150, "joy": 35, "emoji": "🏜️"},
    {"idx": 14, "name": "Imposto Anual", "type": "expense", "cash": -220, "joy": 0, "emoji": "📄"},
    {"idx": 15, "name": "Projeto Viralizou!", "type": "bonus", "cash": 350, "joy": 20, "emoji": "🔥"},
    {"idx": 16, "name": "Mercado Imobiliário", "type": "house", "emoji": "🏰"},
    {"idx": 17, "name": "Dia do Pagamento!", "type": "payday", "emoji": "💰"},
    {"idx": 18, "name": "Check-up Completo", "type": "expense", "cash": -140, "joy": 15, "emoji": "🩺"},
    {"idx": 19, "name": "Sorte Grande na Loteria!", "type": "lottery", "cash": 750, "joy": 30, "emoji": "🎰"},
    {"idx": 20, "name": "Ajudou a Comunidade", "type": "bonus", "cash": -100, "joy": 30, "emoji": "💚"},
    {"idx": 21, "name": "Bônus de Liderança!", "type": "promotion", "raise": 200, "joy": 20, "emoji": "🌟"},
    {"idx": 22, "name": "Dia do Pagamento!", "type": "payday", "emoji": "💰"},
    {"idx": 23, "name": "Investimento Rendeu!", "type": "bonus", "cash": 420, "joy": 15, "emoji": "💎"},
    {"idx": 24, "name": "Vila da Aposentadoria", "type": "retire", "emoji": "🏝️"},
]


class CompanionGameEngine:
    def __init__(self, companion_service):
        self.service = companion_service
        try:
            self.service.game_engine = self
        except Exception:
            pass
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self._locks: Dict[str, asyncio.Lock] = {}
        self.last_game_activity_time: float = 0.0
        self.millionaire_bank = MillionaireBank(getattr(self.service, "data_dir", "data"))

    async def _reward_play(
        self,
        fun_gain: int = 4,
        bond_gain: int = 1,
        botcoins_gain: int = 0,
        achievement_id: Optional[str] = None,
        count_dice: bool = False,
        game_finished: bool = False,
        user_won: Optional[bool] = None,
        animate: bool = False,
        user_id: Optional[str] = None,
        speaker_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        uid = user_id or getattr(self, "_current_user_id", None) or "u_admin"
        spk = speaker_name or getattr(self, "_current_speaker_name", None) or ""

        profile = self.service.get_profile(user_id=uid)
        unlocked = []

        if botcoins_gain != 0:
            profile["botcoins"] = max(0, int(profile.get("botcoins", 0)) + int(botcoins_gain))
        if bond_gain != 0:
            profile["bond_points"] = max(0, min(120, int(profile.get("bond_points", 40)) + int(bond_gain)))
        if count_dice:
            profile["counters"]["dice_rolls"] = int(profile["counters"].get("dice_rolls", 0)) + 1
            a_dice = self.service.unlock_achievement(profile, "dice_roller")
            if a_dice:
                unlocked.append(a_dice)
        if game_finished:
            profile["counters"]["games_played"] = int(profile["counters"].get("games_played", 0)) + 1
            if user_won is True:
                profile["counters"]["games_won_user"] = int(profile["counters"].get("games_won_user", 0)) + 1
            elif user_won is False:
                profile["counters"]["games_won_robot"] = int(profile["counters"].get("games_won_robot", 0)) + 1
        if achievement_id:
            a_custom = self.service.unlock_achievement(profile, achievement_id)
            if a_custom:
                unlocked.append(a_custom)

        self.service.save_profile(profile, user_id=uid)
        self.service._update_cached_robot_state(fun_gain=fun_gain, bond_gain=bond_gain)

        conn = self.service.get_active_robot_conn()
        if conn and spk:
            conn.current_speaker = spk

        if fun_gain > 0 or bond_gain > 0:
            await self.service.send_to_robot(
                {
                    "action": "play_progress",
                    "fun_gain": fun_gain,
                    "bond_gain": bond_gain,
                    "animate": animate,
                }
            )

        return unlocked

    async def start_game(self, game_type: str, user_id: str = None, speaker_name: str = None, invited_user_id: str = None) -> Dict[str, Any]:
        if user_id:
            self._current_user_id = user_id
        if speaker_name:
            self._current_speaker_name = speaker_name
        if hasattr(self.service, "clear_speech_queue"):
            self.service.clear_speech_queue()

        if game_type == "snakes_ladders":
            state = self._init_snakes_ladders()
            speech = "Tabuleiro pronto! Cuidado com os escorregadores, pode rolar o dado!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 2500}, fallback_emotion="happy")
        elif game_type == "monopoly":
            state = self._init_monopoly()
            speech = "Banco Imobiliário valendo! Prepara o aluguel e rola os dados!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 22, "emotion": "happy", "duration_ms": 2500}, fallback_emotion="happy")
        elif game_type == "life":
            state = self._init_life()
            speech = "Hora do Jogo da Vida! Gira a roleta pra começar!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 20, "emotion": "happy", "duration_ms": 2500}, fallback_emotion="happy")
        elif game_type == "jokenpo":
            state = self._init_jokenpo()
            speech = "Pedra, papel e tesoura! Faça sua escolha!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 2000}, fallback_emotion="happy")
        elif game_type == "treasure":
            state = self._init_treasure()
            speech = "Escondi o baú lendário! Cava onde achar que ele tá!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 20, "emotion": "happy", "duration_ms": 2500}, fallback_emotion="happy")
        elif game_type == "oracle":
            state = self._init_oracle()
            speech = "Faça sua pergunta ao Oráculo de Silício!"
            await self.service.send_to_robot({"action": "overlay", "overlay_type": "crystal_ball", "duration_ms": 3000}, fallback_emotion="surprised")
        elif game_type == "uno":
            guest_name = None
            if invited_user_id:
                try:
                    from core.console.user_service import UserService
                    us = UserService.get_instance(getattr(self.service, "data_dir", "data"))
                    guest = us.get_user_by_id(invited_user_id)
                    if guest:
                        guest_name = guest.get("speaker_name") or guest.get("name") or guest.get("username")
                except Exception:
                    guest_name = None
            state = self._init_uno(host_user_id=user_id, host_name=speaker_name, invited_user_id=invited_user_id, invited_name=guest_name)
            starter_name = state["players"][state["turn_index"]]["name"]
            if state["turn"] == "robot":
                speech = f"Partida de Uno iniciada! No sorteio, é minha vez de jogar! Sete cartas pra cada, vamos lá!"
            elif state["turn"] == user_id:
                speech = f"Partida de Uno iniciada! No sorteio, {speaker_name} começa jogando! Sete cartas pra cada, que vença o melhor!"
            else:
                speech = f"Partida de Uno iniciada! No sorteio, {starter_name} começa jogando! Sete cartas pra cada, boa sorte a todos!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 2500}, fallback_emotion="happy")
        elif game_type == "millionaire":
            state = self._init_millionaire()
            q = state["current_question"]
            speech = f"Valendo {state['current_prize_formatted']}! {q['question']}. A: {q['options'][0]}. B: {q['options'][1]}. C: {q['options'][2]}. D: {q['options'][3]}."
            await self.service.send_to_robot({"action": "expression", "idle_type": 20, "emotion": "happy", "duration_ms": 2500}, fallback_emotion="happy")
        else:
            return {"success": False, "error": f"Jogo desconhecido: {game_type}"}

        self.sessions[game_type] = state
        self.last_game_activity_time = time.time()
        # Se a casinha pixel art estiver ativa, acorda o robô imediatamente e o manda para o PC mesmo no escuro!
        hm = getattr(self.service, "house_manager", None)
        if hm and hasattr(hm, "wake_up_for_game"):
            asyncio.create_task(hm.wake_up_for_game(game_type))
        asyncio.create_task(self.service.speak_on_robot(speech))
        full = self.service.build_full_snapshot()
        await self.service.broadcast_ws({"event": "game_update", "game_type": game_type, "game": self._public_state(state, target_user_id=user_id), "data": full})
        return {"success": True, "game": self._public_state(state, target_user_id=user_id), "speech": speech, "data": full}

    async def handle_action(self, game_type: str, action: str, payload: Dict[str, Any], user_id: str = None, speaker_name: str = None) -> Dict[str, Any]:
        payload = payload or {}
        if user_id and user_id != "robot":
            self._current_user_id = user_id
        if speaker_name and user_id != "robot":
            self._current_speaker_name = speaker_name
        if game_type not in self.sessions:
            await self.start_game(game_type, user_id=user_id, speaker_name=speaker_name)
        state = self.sessions[game_type]
        self.last_game_activity_time = time.time()
        hm = getattr(self.service, "house_manager", None)
        if hm and hasattr(hm, "wake_up_for_game"):
            if hm.state.get("current_room") != "office" or hm.state.get("current_object") != "pc_desk" or hm.state.get("is_sleeping"):
                asyncio.create_task(hm.wake_up_for_game(game_type))

        expected_seq = payload.get("expected_seq") if isinstance(payload, dict) else None

        if action == "robot_turn":
            if state.get("status") == "finished" or state.get("turn") != "robot":
                return {"success": False, "ignored": True, "error": "Não é a vez do robô."}
            if expected_seq is not None and state.get("action_seq", 0) != int(expected_seq):
                return {"success": False, "ignored": True, "error": "Turno do robô já processado."}
            # Aguarda qualquer fala anterior concluir no alto-falante antes de iniciar a jogada do robô
            wait_time = 0.0
            while self.service.is_speaking() and wait_time < 16.0:
                await asyncio.sleep(0.2)
                wait_time += 0.2
            await asyncio.sleep(0.1)

        lock = self._locks.setdefault(game_type, asyncio.Lock())
        async with lock:
            state = self.sessions.get(game_type)
            if not state:
                return {"success": False, "error": "Partida não encontrada."}

            if action == "robot_turn":
                if state.get("status") == "finished" or state.get("turn") != "robot":
                    return {"success": False, "ignored": True, "error": "Não é a vez do robô."}
                if expected_seq is not None and state.get("action_seq", 0) != int(expected_seq):
                    return {"success": False, "ignored": True, "error": "Turno do robô já processado."}

            if user_id and user_id != "robot":
                self._current_user_id = user_id

            if game_type == "snakes_ladders":
                res = await self._act_snakes_ladders(state, action, payload)
            elif game_type == "monopoly":
                res = await self._act_monopoly(state, action, payload)
            elif game_type == "life":
                res = await self._act_life(state, action, payload)
            elif game_type == "jokenpo":
                res = await self._act_jokenpo(state, action, payload)
            elif game_type == "treasure":
                res = await self._act_treasure(state, action, payload)
            elif game_type == "oracle":
                res = await self._act_oracle(state, action, payload)
            elif game_type == "uno":
                res = await self._act_uno(state, action, payload)
            elif game_type == "millionaire":
                res = await self._act_millionaire(state, action, payload)
            else:
                return {"success": False, "error": "Jogo inválido."}

            if not res.get("success", True):
                return res

            self.last_game_activity_time = 0.0 if state.get("status") == "finished" else time.time()
            if state.get("status") == "finished":
                hm = getattr(self.service, "house_manager", None)
                if hm and hasattr(hm, "on_game_ended"):
                    asyncio.create_task(hm.on_game_ended())
            speech = res.get("speech", "")
            delay = float(res.get("speech_delay", 0.0))
            if speech:
                asyncio.create_task(self.service.speak_on_robot(speech, delay_sec=delay))

            full = self.service.build_full_snapshot()
            pub = self._public_state(state, target_user_id=user_id)
            unlocked = res.get("unlocked", [])
            await self.service.broadcast_ws({
                "event": "game_update",
                "game_type": game_type,
                "game": pub,
                "unlocked": unlocked,
                "data": full,
            })

            # Se a vez for do robô e o jogo ainda estiver ativo, agenda fallback autônomo caso nenhum cliente dispare
            if state.get("turn") == "robot" and state.get("status") != "finished":
                next_expected_seq = state.get("action_seq", 0)
                asyncio.create_task(self._auto_robot_turn_fallback(game_type, next_expected_seq))

            return {
                "success": True,
                "game": pub,
                "speech": speech,
                "unlocked": unlocked,
                "data": full,
            }

    async def _auto_robot_turn_fallback(self, game_type: str, expected_seq: int):
        """Fallback autônomo no backend: garante que a vez do robô nunca congele caso os clientes estejam fechados."""
        await asyncio.sleep(9.0)
        state = self.sessions.get(game_type)
        if not state or state.get("status") == "finished":
            return
        if state.get("turn") == "robot" and state.get("action_seq", 0) == expected_seq:
            try:
                logger.info(f"[GameEngine] Disparando robot_turn autônomo de fallback para {game_type} (seq={expected_seq})")
                await self.handle_action(
                    game_type,
                    "robot_turn",
                    {"expected_seq": expected_seq},
                    user_id=None,
                    speaker_name="Luquinhas",
                )
            except Exception as e:
                logger.error(f"[GameEngine] Erro no _auto_robot_turn_fallback: {e}")

    def _public_state(self, state: Dict[str, Any], target_user_id: str = None) -> Dict[str, Any]:
        if state.get("game_type") == "millionaire":
            pub = dict(state)
            # Remove a chave correta para o usuário não trapacear inspecionando o JSON
            if "current_question" in pub and pub["current_question"]:
                q_copy = dict(pub["current_question"])
                q_copy.pop("correct", None)
                pub["current_question"] = q_copy
            return pub
        if state.get("game_type") == "uno":
            pub = dict(state)
            pub.pop("deck", None)
            req_uid = target_user_id or getattr(self, "_current_user_id", None) or "u_admin"
            if req_uid == "robot":
                human_p = next((p for p in state.get("players", []) if p.get("id") != "robot"), None)
                req_uid = human_p["id"] if human_p else "u_admin"

            # Suporte ao modo multiplayer (hands dict)
            if "hands" in state:
                # Inclui a mão do usuário solicitante
                pub["user_hand"] = state["hands"].get(req_uid, [])
                # Remove o dicionário de mãos cruas para ninguém ver as cartas do rival
                pub.pop("hands", None)

                # Gera contagem de cartas para cada jogador
                counts = {}
                for p in state.get("players", []):
                    pid = p["id"]
                    counts[pid] = len(state["hands"].get(pid, []))
                pub["player_card_counts"] = counts
                pub["robot_hand_count"] = len(state["hands"].get("robot", []))
                pub.pop("robot_hand", None)
            else:
                # Fallback retrocompatível 1v1
                pub.pop("robot_hand", None)
                pub["robot_hand_count"] = len(state.get("robot_hand", []))

            pub["user_uno_called"] = bool(state.get("uno_called", {}).get(req_uid, False))
            pub["has_drawn_this_turn"] = bool(
                state.get("has_drawn_this_turn") and state.get("drawn_in_turn_by") == req_uid
            )
            pub["deck_count"] = len(state.get("deck", []))
            for evt_key in ("last_event", "last_action"):
                ev = pub.get(evt_key)
                if isinstance(ev, dict) and ev.get("action") == "draw" and ev.get("target") != req_uid:
                    ev_clean = dict(ev)
                    ev_clean.pop("card", None)
                    ev_clean.pop("drawn_cards", None)
                    pub[evt_key] = ev_clean
            return pub
        if state.get("game_type") == "treasure" and state.get("status") != "finished":
            pub = dict(state)
            pub.pop("_secret_grid", None)
            return pub
        if state.get("game_type") == "treasure":
            pub = dict(state)
            pub["revealed_board"] = state.get("_secret_grid", [])
            pub.pop("_secret_grid", None)
            return pub
        return state

    def _next_seq(self, state: Dict[str, Any]) -> int:
        seq = int(state.get("action_seq", 0)) + 1
        state["action_seq"] = seq
        return seq

    # ========================================================================
    # JOGO 1: ESCADAS E ESCORREGADORES
    # ========================================================================
    def _init_snakes_ladders(self) -> Dict[str, Any]:
        return {
            "game_type": "snakes_ladders",
            "status": "playing",
            "action_seq": 0,
            "last_event": None,
            "winner": None,
            "turn": "user",
            "user_pos": 1,
            "robot_pos": 1,
            "last_roll": None,
            "board_meta": {
                "size": 36,
                "ladders": SL_LADDERS,
                "slides": SL_SLIDES,
                "coins": SL_COINS,
            },
            "log": ["🏁 Partida iniciada! Você começa jogando o dado."],
        }

    async def _act_snakes_ladders(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if state["status"] == "finished":
            return {"success": False, "error": "A partida já terminou! Inicie uma nova."}

        if action == "roll" and state["turn"] == "user":
            seq = self._next_seq(state)
            die = random.randint(1, 6)
            await self.service.send_to_robot({"action": "roll_dice", "val1": die, "val2": 0, "duration_ms": 2600})
            old = state["user_pos"]
            mid = min(36, old + die)
            steps_path = list(range(old + 1, mid + 1))
            final = mid
            ev = "normal"
            coin_bonus = 0
            speech = ""

            if mid in SL_LADDERS:
                final = SL_LADDERS[mid]
                ev = "ladder"
                speech = f"Tirou {die} e achou uma escada da casa {mid} pra {final}?! Pura sorte de principiante!"
            elif mid in SL_SLIDES:
                final = SL_SLIDES[mid]
                ev = "slide"
                speech = f"Hahaha! Tirou {die} e escorregou bonito da {mid} lá pra casa {final}!"
            elif mid in SL_COINS:
                coin_bonus = SL_COINS[mid]
                ev = "coin"
                speech = f"Boa, tirou {die} e pegou {coin_bonus} BotCoins no caminho!"

            state["user_pos"] = final
            roll_obj = {
                "seq": seq,
                "type": "roll",
                "who": "user",
                "die": die,
                "from": old,
                "mid": mid,
                "to": final,
                "steps_path": steps_path,
                "event": ev,
                "coin_bonus": coin_bonus,
            }
            state["last_roll"] = roll_obj
            state["last_event"] = roll_obj
            state["log"].insert(0, f"🧑 Você tirou 🎲 {die}: casa {old} → {final}" + (" (🪜 Escada!)" if ev == "ladder" else (" (🐍 Escorregou!)" if ev == "slide" else "")))
            state["log"] = state["log"][:12]

            if final >= 36:
                state["status"] = "finished"
                state["winner"] = "user"
                speech = "Não acredito! Você chegou na casa trinta e seis e venceu! Quero revanche agora mesmo!"
                unlocked = await self._reward_play(
                    fun_gain=12, bond_gain=4, botcoins_gain=35 + coin_bonus,
                    achievement_id="ladder_climber", count_dice=True, game_finished=True, user_won=True
                )
                asyncio.create_task(self._delayed_overlay("defeat", 2700, 4000))
                return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 1.0}

            state["turn"] = "robot"
            unlocked = await self._reward_play(fun_gain=4, bond_gain=1, botcoins_gain=coin_bonus, count_dice=True)
            if not speech:
                speech = f"Você tirou {die}! Avançando no tabuleiro!"
            return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 1.0}

        elif action == "robot_turn" and state["turn"] == "robot":
            seq = self._next_seq(state)
            die = random.randint(1, 6)
            await self.service.send_to_robot({"action": "roll_dice", "val1": die, "val2": 0, "duration_ms": 2600})
            old = state["robot_pos"]
            mid = min(36, old + die)
            steps_path = list(range(old + 1, mid + 1))
            final = mid
            ev = "normal"
            speech = f"Minha vez! Tirei {die}!"

            if mid in SL_LADDERS:
                final = SL_LADDERS[mid]
                ev = "ladder"
                speech = f"Tirei {die} e subi de escada até a casa {final}! Tchauzinho aí embaixo!"
                asyncio.create_task(self._delayed_overlay("ladder_up", 2650, 2800))
            elif mid in SL_SLIDES:
                final = SL_SLIDES[mid]
                ev = "slide"
                speech = f"NÃÃÃO! Tirei {die} e caí no escorregador da {mid} pra {final}! Esse tabuleiro tá torto!"
                asyncio.create_task(self._delayed_overlay("snake_down", 2650, 2800))

            state["robot_pos"] = final
            roll_obj = {
                "seq": seq,
                "type": "roll",
                "who": "robot",
                "die": die,
                "from": old,
                "mid": mid,
                "to": final,
                "steps_path": steps_path,
                "event": ev,
                "coin_bonus": 0,
            }
            state["last_roll"] = roll_obj
            state["last_event"] = roll_obj
            state["log"].insert(0, f"🤖 Robô tirou 🎲 {die}: casa {old} → {final}" + (" (🪜 Escada!)" if ev == "ladder" else (" (🐍 Escorregou!)" if ev == "slide" else "")))
            state["log"] = state["log"][:12]

            if final >= 36:
                state["status"] = "finished"
                state["winner"] = "robot"
                speech = "GANHEEEI! Cheguei na casa trinta e seis! Respeita o campeão da mesa!"
                unlocked = await self._reward_play(fun_gain=10, bond_gain=3, botcoins_gain=0, game_finished=True, user_won=False)
                asyncio.create_task(self._delayed_overlay("victory", 2700, 4500))
                return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 1.0}

            state["turn"] = "user"
            unlocked = await self._reward_play(fun_gain=3, bond_gain=1)
            return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 1.0}

        return {"success": False, "error": "Aguarde a vez correta."}

    async def _delayed_overlay(self, overlay_type: str, delay_ms: int, duration_ms: int):
        await asyncio.sleep(delay_ms / 1000.0)
        await self.service.send_to_robot({"action": "overlay", "overlay_type": overlay_type, "duration_ms": duration_ms})

    # ========================================================================
    # JOGO 2: BANCO IMOBILIÁRIO (TOCANTINS & BRASIL)
    # ========================================================================
    def _init_monopoly(self) -> Dict[str, Any]:
        return {
            "game_type": "monopoly",
            "status": "playing",
            "action_seq": 0,
            "last_event": None,
            "winner": None,
            "turn": "user",
            "phase": "await_roll",  # await_roll | decision | robot_turn | finished
            "round": 1,
            "max_rounds": 25,
            "user_cash": 1500,
            "robot_cash": 1500,
            "user_pos": 0,
            "robot_pos": 0,
            "user_jail": 0,
            "robot_jail": 0,
            "jackpot": 100,
            "properties": {},  # str(idx): {"owner": "user"|"robot", "level": 0..4}
            "pending_buy": None,
            "pending_upgrade": None,
            "last_dice": None,
            "board": MONOPOLY_BOARD,
            "log": ["🎩 Banco Imobiliário iniciado! Saldo inicial: R$ 1.500 para cada."],
        }

    def _calc_rent(self, state: Dict[str, Any], idx: int) -> int:
        cell = MONOPOLY_BOARD[idx]
        prop = state["properties"].get(str(idx))
        if not prop:
            return 0
        lvl = int(prop.get("level", 0))
        base = cell["rent"][min(lvl, len(cell["rent"]) - 1)]
        if lvl == 0:
            # Verifica monopólio do grupo de cor
            grp = cell.get("group")
            group_cells = [c["idx"] for c in MONOPOLY_BOARD if c.get("group") == grp]
            if len(group_cells) > 1 and all(
                state["properties"].get(str(ci), {}).get("owner") == prop["owner"] for ci in group_cells
            ):
                return int(base * 1.5)
        return base

    def _calc_net_worth(self, state: Dict[str, Any], who: str) -> int:
        cash = state["user_cash"] if who == "user" else state["robot_cash"]
        assets = 0
        for k, v in state["properties"].items():
            if v.get("owner") == who:
                c = MONOPOLY_BOARD[int(k)]
                assets += int(c["price"]) + int(v.get("level", 0)) * int(c.get("house_cost", 60))
        return cash + assets

    async def _act_monopoly(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if state["status"] == "finished":
            return {"success": False, "error": "Partida encerrada! Inicie um novo jogo."}

        unlocked: List[Dict[str, Any]] = []
        speech = ""

        if action == "pay_bail" and state["turn"] == "user" and state["phase"] == "await_roll":
            if state["user_jail"] <= 0:
                return {"success": False, "error": "Você não está na cadeia."}
            if state["user_cash"] < 80:
                return {"success": False, "error": "Saldo insuficiente para pagar fiança (R$ 80)."}
            seq = self._next_seq(state)
            state["user_cash"] -= 80
            state["jackpot"] += 80
            state["user_jail"] = 0
            state["last_event"] = {
                "seq": seq,
                "type": "bail",
                "who": "user",
                "cash_delta_user": -80,
                "banner": "🔓 Fiança Paga!",
                "sub": "Você pagou R$ 80 e está livre para jogar os dados!",
            }
            state["log"].insert(0, "🔓 Você pagou R$ 80 de fiança e está livre para rolar os dados!")
            speech = "Pagou fiança rapidinho, hein? Agora pode rolar os dados!"
            return {"success": True, "speech": speech, "unlocked": []}

        if action == "roll" and state["turn"] == "user" and state["phase"] == "await_roll":
            seq = self._next_seq(state)
            d1 = random.randint(1, 6)
            d2 = random.randint(1, 6)
            total = d1 + d2
            await self.service.send_to_robot({"action": "roll_dice", "val1": d1, "val2": d2, "duration_ms": 2900})
            unlocked = await self._reward_play(fun_gain=5, bond_gain=1, count_dice=True)
            state["last_dice"] = {"who": "user", "d1": d1, "d2": d2, "total": total}
            cash_delta_user = 0
            cash_delta_robot = 0
            bail_note = ""

            if state["user_jail"] > 0:
                if d1 == d2:
                    state["user_jail"] = 0
                    bail_note = "🎲 Dupla! Escapou da cadeia!"
                    state["log"].insert(0, f"🎲 Dupla ({d1}+{d2})! Você escapou da cadeia!")
                else:
                    state["user_jail"] -= 1
                    if state["user_jail"] == 0:
                        state["user_cash"] -= 80
                        cash_delta_user -= 80
                        state["jackpot"] += 80
                        bail_note = "🔓 Fim da pena (-R$ 80)!"
                        state["log"].insert(0, "🔓 Fim da pena! Pagou R$ 80 e avançou.")
                    else:
                        state["last_event"] = {
                            "seq": seq,
                            "type": "jail_stay",
                            "who": "user",
                            "d1": d1,
                            "d2": d2,
                            "total": total,
                            "from_pos": state["user_pos"],
                            "landed_pos": state["user_pos"],
                            "final_pos": state["user_pos"],
                            "steps_path": [],
                            "banner": "⛓️ Continua na Cadeia!",
                            "sub": f"Dados {d1} + {d2} = {total} (precisava de dupla).",
                        }
                        state["log"].insert(0, f"⛓️ Dados {d1}+{d2}: sem dupla, continua na cadeia.")
                        state["turn"] = "robot"
                        state["phase"] = "robot_turn"
                        speech = "Nada de dupla! Continua vendo o sol nascer quadrado aí!"
                        return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 1.0}

            old_pos = state["user_pos"]
            steps_path = [(old_pos + step) % 20 for step in range(1, total + 1)]
            new_pos = (old_pos + total) % 20
            passed_start = (old_pos + total >= 20)
            if passed_start:
                state["user_cash"] += 200
                cash_delta_user += 200
                state["log"].insert(0, "🏁 Passou pelo Início e recebeu salário de R$ 200!")

            state["user_pos"] = new_pos
            cell = MONOPOLY_BOARD[new_pos]
            state["pending_buy"] = None
            state["pending_upgrade"] = None

            ctype = cell["type"]
            outcome = "neutral"
            banner = f"{cell['emoji']} {cell['name']}"
            sub = bail_note or "Passagem tranquila pelo tabuleiro."

            if ctype == "start":
                outcome = "start"
                sub = "Recebeu salário de R$ 200 no Início!"
            elif ctype == "jail":
                outcome = "jail_visit"
                sub = "Apenas visitando a Cadeia!"
            elif ctype == "prop":
                prop = state["properties"].get(str(new_pos))
                if not prop:
                    if state["user_cash"] >= cell["price"]:
                        state["phase"] = "decision"
                        state["pending_buy"] = new_pos
                        outcome = "available_prop"
                        sub = f"Terreno livre! Preço: R$ {cell['price']} • Aluguel base: R$ {cell['rent'][0]}"
                        state["log"].insert(0, f"📍 Caiu em {cell['name']} (Disponível por R$ {cell['price']}).")
                        speech = f"Caiu em {cell['name']}! Vai abrir a carteira por {cell['price']} reais ou vai amarelar?"
                        state["last_event"] = {
                            "seq": seq,
                            "type": "roll",
                            "who": "user",
                            "d1": d1,
                            "d2": d2,
                            "total": total,
                            "from_pos": old_pos,
                            "landed_pos": new_pos,
                            "final_pos": new_pos,
                            "steps_path": steps_path,
                            "passed_start": passed_start,
                            "outcome": outcome,
                            "cash_delta_user": cash_delta_user,
                            "cash_delta_robot": cash_delta_robot,
                            "banner": banner,
                            "sub": sub,
                            "color": cell.get("color"),
                        }
                        return {"success": True, "speech": speech, "unlocked": unlocked}
                    else:
                        outcome = "no_cash_prop"
                        sub = f"Custa R$ {cell['price']} (Saldo insuficiente para comprar)."
                        state["log"].insert(0, f"📍 Caiu em {cell['name']}, mas está sem caixa para comprar.")
                elif prop["owner"] == "robot":
                    rent = self._calc_rent(state, new_pos)
                    state["user_cash"] -= rent
                    state["robot_cash"] += rent
                    cash_delta_user -= rent
                    cash_delta_robot += rent
                    outcome = "pay_rent"
                    sub = f"Propriedade do Robô! Você pagou R$ {rent} de aluguel."
                    state["log"].insert(0, f"💸 Pagou R$ {rent} de aluguel ao Robô em {cell['name']}!")
                    speech = f"Passa o Pix! Caiu em {cell['name']}, pode me pagar {rent} reais de aluguel!"
                    asyncio.create_task(self._delayed_overlay("money_gain", 2950, 2600))
                elif prop["owner"] == "user":
                    outcome = "own_prop"
                    if prop["level"] < 4 and state["user_cash"] >= cell["house_cost"]:
                        state["phase"] = "decision"
                        state["pending_upgrade"] = new_pos
                        sub = f"Sua propriedade! Construa por R$ {cell['house_cost']} para aumentar o aluguel."
                        state["log"].insert(0, f"🏗️ Você está em {cell['name']}. Pode construir por R$ {cell['house_cost']}!")
                        state["last_event"] = {
                            "seq": seq,
                            "type": "roll",
                            "who": "user",
                            "d1": d1,
                            "d2": d2,
                            "total": total,
                            "from_pos": old_pos,
                            "landed_pos": new_pos,
                            "final_pos": new_pos,
                            "steps_path": steps_path,
                            "passed_start": passed_start,
                            "outcome": "can_upgrade",
                            "cash_delta_user": cash_delta_user,
                            "cash_delta_robot": cash_delta_robot,
                            "banner": banner,
                            "sub": sub,
                            "color": cell.get("color"),
                        }
                        return {"success": True, "speech": "", "unlocked": unlocked}
                    else:
                        sub = "Sua propriedade! Aproveite a estadia."

            elif ctype == "tax":
                amt = cell["amount"]
                state["user_cash"] -= amt
                cash_delta_user -= amt
                state["jackpot"] += amt
                outcome = "tax"
                sub = f"Imposto recolhido: -R$ {amt} enviados ao Cofre Livre!"
                state["log"].insert(0, f"💸 {cell['name']}: pagou R$ {amt} para o Cofre Livre.")
                speech = f"Haha, caiu no {cell['name']}! Deixa {amt} reais no cofre!"
            elif ctype == "free_parking":
                pot = state["jackpot"]
                state["user_cash"] += pot
                cash_delta_user += pot
                state["jackpot"] = 100
                outcome = "free_parking"
                sub = f"Bolada acumulada! Você ganhou +R$ {pot} do Cofre Livre!"
                state["log"].insert(0, f"🎉 Parada Livre! Você resgatou R$ {pot} do Cofre!")
                speech = f"Que sorte absurda! Levou {pot} reais acumulados na Parada Livre!"
            elif ctype == "chance":
                card = random.choice(CHANCE_CARDS)
                state["user_cash"] += card["cash"]
                cash_delta_user += card["cash"]
                if card["cash"] < 0:
                    state["jackpot"] += abs(card["cash"])
                outcome = "chance"
                banner = "🍀 Carta Sorte ou Revés"
                sub = card["text"]
                state["log"].insert(0, f"🍀 Sorte/Revés: {card['text']}")
                speech = card["text"]
            elif ctype == "go_to_jail":
                state["user_pos"] = 5
                state["user_jail"] = 2
                outcome = "go_to_jail"
                banner = "🚓 Vá para a Prisão!"
                sub = "Levado direto para a Cadeia por até 2 rodadas!"
                state["log"].insert(0, "🚓 Vá para a Prisão! Você foi direto para o xilindró!")
                speech = "Polícia! Perdeu, playboy, direto pra cadeia sem receber salário!"

            state["last_event"] = {
                "seq": seq,
                "type": "roll",
                "who": "user",
                "d1": d1,
                "d2": d2,
                "total": total,
                "from_pos": old_pos,
                "landed_pos": new_pos,
                "final_pos": state["user_pos"],
                "steps_path": steps_path,
                "passed_start": passed_start,
                "outcome": outcome,
                "cash_delta_user": cash_delta_user,
                "cash_delta_robot": cash_delta_robot,
                "banner": banner,
                "sub": sub,
                "color": cell.get("color"),
            }

            state["log"] = state["log"][:14]
            chk = await self._check_monopoly_end(state, unlocked)
            if chk:
                return chk

            state["turn"] = "robot"
            state["phase"] = "robot_turn"
            return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 1.0}

        if action == "buy" and state["turn"] == "user" and state["phase"] == "decision" and state["pending_buy"] is not None:
            idx = state["pending_buy"]
            cell = MONOPOLY_BOARD[idx]
            if state["user_cash"] < cell["price"]:
                return {"success": False, "error": "Saldo insuficiente."}
            seq = self._next_seq(state)
            state["user_cash"] -= cell["price"]
            state["properties"][str(idx)] = {"owner": "user", "level": 0}
            state["pending_buy"] = None
            state["last_event"] = {
                "seq": seq,
                "type": "buy",
                "who": "user",
                "cell_idx": idx,
                "cash_delta_user": -cell["price"],
                "banner": f"🏠 Escritura Assinada!",
                "sub": f"Você agora é dono de {cell['name']} (-R$ {cell['price']})!",
                "color": cell.get("color"),
            }
            state["log"].insert(0, f"🏠 Você comprou {cell['name']} por R$ {cell['price']}!")
            state["turn"] = "robot"
            state["phase"] = "robot_turn"
            speech = f"Comprou {cell['name']}? Boa escolha... mas espera só até cair nos meus hotéis!"
            return {"success": True, "speech": speech, "unlocked": []}

        if action == "upgrade" and state["turn"] == "user":
            idx = int(payload.get("cell_index", state.get("pending_upgrade") or -1))
            prop = state["properties"].get(str(idx))
            if not prop or prop.get("owner") != "user":
                return {"success": False, "error": "Essa propriedade não é sua."}
            if prop["level"] >= 4:
                return {"success": False, "error": "Já possui Hotel máximo!"}
            cell = MONOPOLY_BOARD[idx]
            cost = cell["house_cost"]
            if state["user_cash"] < cost:
                return {"success": False, "error": f"Precisa de R$ {cost} para construir."}
            seq = self._next_seq(state)
            state["user_cash"] -= cost
            prop["level"] += 1
            kind = "um HOTEL 🏨" if prop["level"] == 4 else f"Casa nível {prop['level']} 🏠"
            state["last_event"] = {
                "seq": seq,
                "type": "upgrade",
                "who": "user",
                "cell_idx": idx,
                "level": prop["level"],
                "cash_delta_user": -cost,
                "banner": f"🏗️ Nova Construção!",
                "sub": f"{cell['name']} agora tem {kind} (-R$ {cost})!",
                "color": cell.get("color"),
            }
            state["log"].insert(0, f"🏗️ Você construiu {kind} em {cell['name']} (-R$ {cost})!")
            if state["phase"] == "decision":
                state["pending_upgrade"] = None
                state["turn"] = "robot"
                state["phase"] = "robot_turn"
            speech = f"Eita, construiu {kind} em {cell['name']}! Agora ficou perigoso passar aí!"
            return {"success": True, "speech": speech, "unlocked": []}

        if action == "skip_decision" and state["turn"] == "user" and state["phase"] == "decision":
            state["pending_buy"] = None
            state["pending_upgrade"] = None
            state["turn"] = "robot"
            state["phase"] = "robot_turn"
            return {"success": True, "speech": "", "unlocked": []}

        if action == "propose_trade" and state["turn"] == "user":
            idx = int(payload.get("cell_index", -1))
            offer = int(payload.get("offer", 0))
            prop = state["properties"].get(str(idx))
            if not prop or prop.get("owner") != "robot":
                return {"success": False, "error": "Escolha uma propriedade do robô para negociar."}
            if offer <= 0 or state["user_cash"] < offer:
                return {"success": False, "error": "Você não tem esse valor em caixa."}
            cell = MONOPOLY_BOARD[idx]
            invested = cell["price"] + prop["level"] * cell["house_cost"]
            mult = 1.15 if state["robot_cash"] < 220 else (1.85 if prop["level"] >= 2 else 1.4)
            min_accept = int(invested * mult)
            seq = self._next_seq(state)

            if offer >= min_accept:
                state["user_cash"] -= offer
                state["robot_cash"] += offer
                prop["owner"] = "user"
                state["last_event"] = {
                    "seq": seq,
                    "type": "trade",
                    "accepted": True,
                    "cell_idx": idx,
                    "cash_delta_user": -offer,
                    "cash_delta_robot": offer,
                    "banner": "🤝 Negócio Fechado!",
                    "sub": f"Você adquiriu {cell['name']} do Robô por R$ {offer}!",
                    "color": cell.get("color"),
                }
                state["log"].insert(0, f"🤝 Negócio fechado! Você comprou {cell['name']} do Robô por R$ {offer}!")
                speech = f"Trato feito! Por {offer} reais eu vendo {cell['name']} sorrindo!"
                await self.service.send_to_robot({"action": "overlay", "overlay_type": "money_gain", "duration_ms": 2600})
                return {"success": True, "speech": speech, "trade_accepted": True, "unlocked": []}
            else:
                state["last_event"] = {
                    "seq": seq,
                    "type": "trade",
                    "accepted": False,
                    "cell_idx": idx,
                    "banner": "❌ Proposta Recusada!",
                    "sub": f"O Robô não aceitou R$ {offer} por {cell['name']} (pede ~R$ {min_accept}).",
                    "color": cell.get("color"),
                }
                state["log"].insert(0, f"❌ Robô recusou R$ {offer} por {cell['name']} (pede ~R$ {min_accept}).")
                speech = f"Tá de brincadeira?! {offer} reais por {cell['name']}? Nem por menos de {min_accept} eu converso!"
                await self.service.send_to_robot({"action": "expression", "idle_type": 2, "emotion": "neutral", "duration_ms": 3000})
                return {"success": True, "speech": speech, "trade_accepted": False, "unlocked": []}

        if action == "robot_turn" and state["turn"] == "robot":
            seq = self._next_seq(state)
            d1 = random.randint(1, 6)
            d2 = random.randint(1, 6)
            total = d1 + d2
            await self.service.send_to_robot({"action": "roll_dice", "val1": d1, "val2": d2, "duration_ms": 2900})
            unlocked = await self._reward_play(fun_gain=4, bond_gain=1)
            state["last_dice"] = {"who": "robot", "d1": d1, "d2": d2, "total": total}
            cash_delta_user = 0
            cash_delta_robot = 0

            if state["robot_jail"] > 0:
                if d1 == d2:
                    state["robot_jail"] = 0
                    state["log"].insert(0, f"🤖 Robô tirou dupla ({d1}+{d2}) e fugiu da cadeia!")
                    speech = "Dupla nos dados! Nenhuma grade segura esse robô!"
                elif state["robot_cash"] >= 450:
                    state["robot_cash"] -= 80
                    cash_delta_robot -= 80
                    state["jackpot"] += 80
                    state["robot_jail"] = 0
                    state["log"].insert(0, "🤖 Robô pagou R$ 80 de fiança e saiu da cadeia.")
                else:
                    state["robot_jail"] -= 1
                    if state["robot_jail"] == 0:
                        state["robot_cash"] -= 80
                        cash_delta_robot -= 80
                        state["jackpot"] += 80
                        state["log"].insert(0, "🤖 Robô cumpriu a pena e pagou R$ 80.")
                    else:
                        state["last_event"] = {
                            "seq": seq,
                            "type": "jail_stay",
                            "who": "robot",
                            "d1": d1,
                            "d2": d2,
                            "total": total,
                            "from_pos": state["robot_pos"],
                            "landed_pos": state["robot_pos"],
                            "final_pos": state["robot_pos"],
                            "steps_path": [],
                            "banner": "⛓️ Robô Continua Preso!",
                            "sub": f"Robô tirou {d1}+{d2} e segue atrás das grades.",
                        }
                        state["log"].insert(0, "⛓️ Robô continua preso na cadeia!")
                        asyncio.create_task(self._delayed_overlay("jail", 2950, 3500))
                        speech = "Ei! Me tira dessa cadeia, fui preso injustamente!"
                        state["turn"] = "user"
                        state["phase"] = "await_roll"
                        state["round"] += 1
                        return {"success": True, "speech": speech, "unlocked": unlocked}

            old_pos = state["robot_pos"]
            steps_path = [(old_pos + step) % 20 for step in range(1, total + 1)]
            new_pos = (old_pos + total) % 20
            passed_start = (old_pos + total >= 20)
            if passed_start:
                state["robot_cash"] += 200
                cash_delta_robot += 200
                state["log"].insert(0, "🤖 Robô passou pelo Início (+R$ 200).")

            state["robot_pos"] = new_pos
            cell = MONOPOLY_BOARD[new_pos]
            ctype = cell["type"]
            outcome = "neutral"
            banner = f"🤖 Robô em {cell['emoji']} {cell['name']}"
            sub = "Passagem tranquila pelo tabuleiro."

            if ctype == "prop":
                prop = state["properties"].get(str(new_pos))
                if not prop:
                    if state["robot_cash"] >= cell["price"] + 60:
                        state["robot_cash"] -= cell["price"]
                        cash_delta_robot -= cell["price"]
                        state["properties"][str(new_pos)] = {"owner": "robot", "level": 0}
                        outcome = "robot_bought"
                        sub = f"🤖 O Robô comprou {cell['name']} por R$ {cell['price']}!"
                        state["log"].insert(0, f"🤖 Robô comprou {cell['name']} por R$ {cell['price']}!")
                        speech = f"Tirei {total} e comprei {cell['name']}! Já vai preparando o bolso quando passar aqui!"
                    else:
                        outcome = "robot_skipped"
                        sub = f"Robô preferiu economizar e não comprou {cell['name']}."
                        state["log"].insert(0, f"🤖 Robô passou por {cell['name']} sem comprar.")
                        speech = f"Tirei {total}. Vou guardar meu caixa dessa vez."
                elif prop["owner"] == "user":
                    rent = self._calc_rent(state, new_pos)
                    state["robot_cash"] -= rent
                    state["user_cash"] += rent
                    cash_delta_robot -= rent
                    cash_delta_user += rent
                    outcome = "robot_paid_rent"
                    sub = f"🤑 O Robô caiu no seu terreno e te pagou +R$ {rent} de aluguel!"
                    state["log"].insert(0, f"🤑 Robô caiu em {cell['name']} e te pagou R$ {rent} de aluguel!")
                    speech = f"Ai meu bolso digital! Toma aí seus {rent} reais de aluguel em {cell['name']}!"
                    asyncio.create_task(self._delayed_overlay("pay_rent", 2950, 2800))
                elif prop["owner"] == "robot":
                    if prop["level"] < 4 and state["robot_cash"] >= cell["house_cost"] + 160:
                        state["robot_cash"] -= cell["house_cost"]
                        cash_delta_robot -= cell["house_cost"]
                        prop["level"] += 1
                        outcome = "robot_upgraded"
                        sub = f"🏗️ Robô construiu Casa nível {prop['level']} em {cell['name']}!"
                        state["log"].insert(0, f"🏗️ Robô construiu Casa nível {prop['level']} em {cell['name']}!")
                        speech = f"Construí mais uma melhoria em {cell['name']}! Meu império tá gigante!"
                    else:
                        sub = "Robô visitando sua própria propriedade."
            elif ctype == "tax":
                amt = cell["amount"]
                state["robot_cash"] -= amt
                cash_delta_robot -= amt
                state["jackpot"] += amt
                outcome = "tax"
                sub = f"Robô pagou -R$ {amt} de imposto para o Cofre Livre!"
                state["log"].insert(0, f"🤖 Robô pagou R$ {amt} em {cell['name']}.")
                speech = f"Droga, paguei {amt} reais de imposto!"
            elif ctype == "free_parking":
                pot = state["jackpot"]
                state["robot_cash"] += pot
                cash_delta_robot += pot
                state["jackpot"] = 100
                outcome = "free_parking"
                sub = f"Robô resgatou +R$ {pot} acumulados no Cofre Livre!"
                state["log"].insert(0, f"🤖 Robô pegou R$ {pot} na Parada Livre!")
                speech = f"Opa! Peguei {pot} reais dando sopa na Parada Livre!"
                asyncio.create_task(self._delayed_overlay("money_gain", 2950, 2600))
            elif ctype == "chance":
                card = random.choice(CHANCE_CARDS)
                state["robot_cash"] += card["cash"]
                cash_delta_robot += card["cash"]
                if card["cash"] < 0:
                    state["jackpot"] += abs(card["cash"])
                outcome = "chance"
                banner = "🍀 Sorte/Revés do Robô"
                sub = card["text"]
                state["log"].insert(0, f"🤖 Sorte/Revés do Robô: {card['text']}")
                speech = f"Tirei carta de Sorte ou Revés: {card['text']}"
            elif ctype == "go_to_jail":
                state["robot_pos"] = 5
                state["robot_jail"] = 2
                outcome = "go_to_jail"
                banner = "🚓 Robô Preso!"
                sub = "O Robô foi levado direto para trás das grades!"
                state["log"].insert(0, "🚓 Robô foi parar atrás das grades!")
                asyncio.create_task(self._delayed_overlay("jail", 2950, 4200))
                speech = "NÃÃÃO! Fui parar na prisão! Olha essas grades na minha tela, me ajuda!"

            state["last_event"] = {
                "seq": seq,
                "type": "roll",
                "who": "robot",
                "d1": d1,
                "d2": d2,
                "total": total,
                "from_pos": old_pos,
                "landed_pos": new_pos,
                "final_pos": state["robot_pos"],
                "steps_path": steps_path,
                "passed_start": passed_start,
                "outcome": outcome,
                "cash_delta_user": cash_delta_user,
                "cash_delta_robot": cash_delta_robot,
                "banner": banner,
                "sub": sub,
                "color": cell.get("color"),
            }

            state["round"] += 1
            state["log"] = state["log"][:14]
            chk = await self._check_monopoly_end(state, unlocked)
            if chk:
                return chk

            state["turn"] = "user"
            state["phase"] = "await_roll"
            return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 1.0}

        if action == "finish_now":
            return await self._force_monopoly_settlement(state)

        return {"success": False, "error": "Ação indisponível neste momento."}

    async def _check_monopoly_end(self, state: Dict[str, Any], unlocked: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if state["user_cash"] < 0 or state["robot_cash"] < 0 or state["round"] > state["max_rounds"]:
            return await self._force_monopoly_settlement(state, prev_unlocked=unlocked)
        return None

    async def _force_monopoly_settlement(self, state: Dict[str, Any], prev_unlocked: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        unlocked = list(prev_unlocked or [])
        u_net = self._calc_net_worth(state, "user")
        r_net = self._calc_net_worth(state, "robot")
        if state["robot_cash"] < 0:
            user_won = True
        elif state["user_cash"] < 0:
            user_won = False
        else:
            user_won = u_net >= r_net

        state["status"] = "finished"
        state["phase"] = "finished"
        state["winner"] = "user" if user_won else "robot"
        state["final_summary"] = {"user_net_worth": u_net, "robot_net_worth": r_net}

        if user_won:
            extra = await self._reward_play(
                fun_gain=15, bond_gain=5, botcoins_gain=60,
                achievement_id="tycoon_winner", game_finished=True, user_won=True
            )
            unlocked.extend(extra)
            speech = f"Você venceu o Banco Imobiliário com patrimônio de {u_net} reais! Nasceu um verdadeiro magnata do Tocantins!"
            asyncio.create_task(self._delayed_overlay("defeat", 1200, 4200))
        else:
            extra = await self._reward_play(
                fun_gain=12, bond_gain=4, botcoins_gain=0,
                game_finished=True, user_won=False
            )
            unlocked.extend(extra)
            speech = f"Vitória minha com {r_net} reais de patrimônio! Pode me chamar de Barão dos Imóveis!"
            asyncio.create_task(self._delayed_overlay("victory", 1200, 4500))

        return {"success": True, "speech": speech, "unlocked": unlocked}

    # ========================================================================
    # JOGO 3: JOGO DA VIDA (POCKET LIFE - ROLETA 1..10)
    # ========================================================================
    def _init_life(self) -> Dict[str, Any]:
        rc = random.choice(LIFE_CAREERS["robot"])
        return {
            "game_type": "life",
            "status": "playing",
            "action_seq": 0,
            "last_event": None,
            "winner": None,
            "phase": "choose_path",  # choose_path | spin | choose_house | robot_turn | finished
            "turn": "user",
            "user": {
                "pos": 0,
                "cash": 1000,
                "joy": 20,
                "career": None,
                "salary": 0,
                "house": None,
                "married": False,
                "pet": False,
                "retired": False,
            },
            "robot": {
                "pos": 0,
                "cash": 950,
                "joy": 20,
                "career": rc["title"],
                "career_emoji": rc["emoji"],
                "salary": rc["salary"],
                "house": None,
                "married": False,
                "pet": False,
                "retired": False,
            },
            "last_spin": None,
            "houses_catalog": LIFE_HOUSES,
            "board": LIFE_BOARD,
            "log": ["🎡 Bem-vindo ao Jogo da Vida! Escolha seu caminho inicial."],
        }

    async def _act_life(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if state["status"] == "finished":
            return {"success": False, "error": "A jornada já terminou! Comece uma nova vida."}

        u = state["user"]
        r = state["robot"]

        if action == "choose_path" and state["phase"] == "choose_path":
            seq = self._next_seq(state)
            path = payload.get("path", "college")
            if path == "college":
                c = random.choice(LIFE_CAREERS["college"])
                u["cash"] = 650
                u["career"] = f"{c['emoji']} {c['title']}"
                u["salary"] = c["salary"]
                u["joy"] += 10
                state["log"].insert(0, f"🎓 Você se formou como {u['career']} (Salário: R$ {u['salary']})!")
                speech = f"Chique demais! Formado como {c['title']} ganhando {c['salary']} por pagamento! Gira a roleta!"
            else:
                c = random.choice(LIFE_CAREERS["career"])
                u["cash"] = 1150
                u["pos"] = 1
                u["career"] = f"{c['emoji']} {c['title']}"
                u["salary"] = c["salary"]
                state["log"].insert(0, f"🚀 Começou direto como {u['career']} (Salário: R$ {u['salary']} e R$ 1.150)!")
                speech = f"Bora trabalhar! Já começou como {c['title']} com dinheiro no bolso! Gira a roleta!"

            state["last_event"] = {
                "seq": seq,
                "type": "path_chosen",
                "who": "user",
                "path": path,
                "banner": f"{'🎓 Formatura!' if path == 'college' else '🚀 Início de Carreira!'}",
                "sub": f"Sua profissão: {u['career']} • Salário R$ {u['salary']} a cada Pagamento!",
            }
            state["phase"] = "spin"
            state["turn"] = "user"
            return {"success": True, "speech": speech, "unlocked": []}

        if action == "spin" and state["turn"] == "user" and state["phase"] == "spin":
            if u["retired"]:
                state["turn"] = "robot"
                state["phase"] = "robot_turn"
                return await self._act_life(state, "robot_turn", {})

            seq = self._next_seq(state)
            spin = random.randint(1, 10)
            await self.service.send_to_robot({"action": "spin_wheel", "val": spin, "value": spin, "duration_ms": 3100})
            unlocked = await self._reward_play(fun_gain=5, bond_gain=2)

            old_pos = u["pos"]
            new_pos = min(24, old_pos + spin)
            steps_path = list(range(old_pos + 1, new_pos + 1))
            u["pos"] = new_pos
            state["last_spin"] = {"who": "user", "val": spin, "from": old_pos, "to": new_pos}

            # Verifica todos os Dias do Pagamento pelos quais passou ou parou
            paydays = [idx for idx in steps_path if LIFE_BOARD[idx]["type"] == "payday"]
            payday_gain = 0
            if paydays:
                payday_gain = len(paydays) * u["salary"]
                u["cash"] += payday_gain
                state["log"].insert(0, f"💰 Dia do Pagamento! Você recebeu R$ {payday_gain}!")

            cell = LIFE_BOARD[new_pos]
            speech = f"Roleta parou no {spin}!"
            passed_house_stop = any(LIFE_BOARD[idx]["type"] == "house" for idx in steps_path)
            banner = f"{cell['emoji']} {cell['name']}"
            sub = "Seguindo firme na estrada da vida!"
            cash_delta = payday_gain
            joy_delta = 0

            if cell["type"] == "payday":
                sub = f"Parou bem no Dia do Pagamento (+R$ {u['salary']})!"
            elif cell["type"] == "house":
                sub = "Parada do Feirão de Imóveis!"
            elif cell["type"] == "bonus" or cell["type"] == "expense" or cell["type"] == "lottery":
                c_val = cell.get("cash", 0)
                j_val = cell.get("joy", 0)
                u["cash"] += c_val
                u["joy"] = max(0, u["joy"] + j_val)
                cash_delta += c_val
                joy_delta += j_val
                sub = f"{'Ganhou' if c_val >= 0 else 'Despesa:'} R$ {abs(c_val)} • {j_val:+d} Alegria 😊"
                state["log"].insert(0, f"{cell['emoji']} {cell['name']}: R$ {c_val:+d} | +{j_val} Alegria")
                if cell["type"] == "lottery":
                    speech = f"Tirou {spin} e ganhou setecentos e cinquenta reais na loteria! Me empresta cem aí!"
            elif cell["type"] == "pet":
                u["pet"] = True
                u["joy"] += 25
                joy_delta += 25
                sub = "Adotou um mascote fiel que vai no seu carro (+25 😊)!"
                state["log"].insert(0, "🐶 Você adotou um mascote fiel! (+25 Alegria)")
                speech = "Adotou um mascote! Só não esquece que o seu robô favorito ainda sou eu!"
            elif cell["type"] == "marriage":
                u["married"] = True
                u["cash"] += 300
                u["joy"] += 35
                cash_delta += 300
                joy_delta += 35
                sub = "Grande Casamento! Presentes: +R$ 300 e +35 Alegria 😊!"
                state["log"].insert(0, "💍 Grande Parceria celebrada! Presentes: +R$ 300 e +35 Alegria!")
                speech = "Olha o casório! Eu quero ser o padrinho e DJ da festa!"
            elif cell["type"] == "promotion":
                u["salary"] += cell["raise"]
                u["joy"] += cell["joy"]
                joy_delta += cell["joy"]
                sub = f"Seu salário subiu para R$ {u['salary']} (+{cell['joy']} 😊)!"
                state["log"].insert(0, f"📈 {cell['name']} Salário subiu para R$ {u['salary']}!")
                speech = f"Promovido! Agora seu salário subiu pra {u['salary']} reais!"
            elif cell["type"] == "retire":
                u["retired"] = True
                first_bonus = 400 if not r["retired"] else 150
                u["cash"] += first_bonus
                u["joy"] += 25
                cash_delta += first_bonus
                joy_delta += 25
                sub = f"Chegou à Vila da Aposentadoria (+R$ {first_bonus} e +25 😊)!"
                state["log"].insert(0, f"🏝️ Você chegou à Vila da Aposentadoria! Bônus: +R$ {first_bonus}!")
                speech = "Chegou na Vila da Aposentadoria tomando água de coco! Deixa eu terminar minha trilha!"

            state["last_event"] = {
                "seq": seq,
                "type": "spin",
                "who": "user",
                "val": spin,
                "from_pos": old_pos,
                "to_pos": new_pos,
                "steps_path": steps_path,
                "paydays_hit": paydays,
                "salary_each": u["salary"],
                "cash_delta": cash_delta,
                "joy_delta": joy_delta,
                "banner": banner,
                "sub": sub,
            }

            # Se passou ou caiu em Feirão de Imóveis e ainda não tem casa (e tem caixa p/ pelo menos o loft)
            if passed_house_stop and u["house"] is None and u["cash"] >= LIFE_HOUSES[0]["cost"] and not u["retired"]:
                state["phase"] = "choose_house"
                state["log"] = state["log"][:14]
                return {"success": True, "speech": "Opa, passou pelo Feirão de Imóveis! Escolha sua casa nova na tela!", "unlocked": unlocked}

            state["log"] = state["log"][:14]
            if u["retired"] and r["retired"]:
                return await self._finish_life(state, unlocked)

            state["turn"] = "robot"
            state["phase"] = "robot_turn"
            return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 0.8}

        if action == "buy_house" and state["phase"] == "choose_house":
            seq = self._next_seq(state)
            hid = payload.get("house_id", "skip")
            if hid != "skip":
                h = next((x for x in LIFE_HOUSES if x["id"] == hid), None)
                if h and u["cash"] >= h["cost"]:
                    u["cash"] -= h["cost"]
                    u["house"] = h
                    u["joy"] += h["joy"]
                    state["last_event"] = {
                        "seq": seq,
                        "type": "house_bought",
                        "who": "user",
                        "house": h,
                        "cash_delta": -h["cost"],
                        "banner": f"{h['emoji']} Casa Nova: {h['name']}!",
                        "sub": f"Investiu R$ {h['cost']} (Vale R$ {h['resale']} no final + {h['joy']} 😊)!",
                    }
                    state["log"].insert(0, f"{h['emoji']} Comprou {h['name']} por R$ {h['cost']} (+{h['joy']} Alegria)!")
                    speech = f"Chave na mão! Comprou {h['name']}, já quero convite pro churrasco!"
                else:
                    speech = "Saldo curto pra essa casa, seguimos em frente!"
            else:
                state["last_event"] = {
                    "seq": seq,
                    "type": "house_skipped",
                    "who": "user",
                    "banner": "🏦 Guardou o Caixa",
                    "sub": "Você decidiu seguir viagem sem comprar imóvel agora.",
                }
                speech = "Preferiu guardar o dinheiro no banco? Estratégia ousada!"

            state["turn"] = "robot"
            state["phase"] = "robot_turn"
            return {"success": True, "speech": speech, "unlocked": []}

        if action == "robot_turn" and state["turn"] == "robot":
            if r["retired"]:
                state["turn"] = "user"
                state["phase"] = "spin"
                return {"success": True, "speech": "Já tô aposentado na rede esperando você chegar!", "unlocked": []}

            seq = self._next_seq(state)
            spin = random.randint(1, 10)
            await self.service.send_to_robot({"action": "spin_wheel", "val": spin, "value": spin, "duration_ms": 3100})
            unlocked = await self._reward_play(fun_gain=4, bond_gain=1)

            old_pos = r["pos"]
            new_pos = min(24, old_pos + spin)
            steps_path = list(range(old_pos + 1, new_pos + 1))
            r["pos"] = new_pos
            state["last_spin"] = {"who": "robot", "val": spin, "from": old_pos, "to": new_pos}

            paydays = [idx for idx in steps_path if LIFE_BOARD[idx]["type"] == "payday"]
            payday_gain = 0
            if paydays:
                payday_gain = len(paydays) * r["salary"]
                r["cash"] += payday_gain
                state["log"].insert(0, f"🤖 Robô recebeu R$ {payday_gain} de pagamento!")

            cell = LIFE_BOARD[new_pos]
            speech = f"Girei {spin} na roleta!"
            passed_house = any(LIFE_BOARD[idx]["type"] == "house" for idx in steps_path)
            banner = f"🤖 Robô em {cell['emoji']} {cell['name']}"
            sub = f"Robô girou {spin} e avançou pela estrada!"
            cash_delta = payday_gain

            if passed_house and r["house"] is None:
                affordable = [h for h in LIFE_HOUSES if r["cash"] >= h["cost"] + 100]
                if affordable:
                    chosen = affordable[-1]
                    r["cash"] -= chosen["cost"]
                    cash_delta -= chosen["cost"]
                    r["house"] = chosen
                    r["joy"] += chosen["joy"]
                    sub = f"Robô aproveitou o Feirão e comprou {chosen['emoji']} {chosen['name']}!"
                    state["log"].insert(0, f"🤖 Robô comprou {chosen['name']}!")
                    speech = f"Tirei {spin} e já comprei minha {chosen['name']}!"

            if cell["type"] in ("bonus", "expense", "lottery"):
                c_val = cell.get("cash", 0)
                r["cash"] += c_val
                cash_delta += c_val
                r["joy"] = max(0, r["joy"] + cell.get("joy", 0))
                sub = f"Evento na pista: R$ {c_val:+d} para o Robô!"
                state["log"].insert(0, f"🤖 Robô em {cell['name']} (R$ {c_val:+d})")
            elif cell["type"] == "promotion":
                r["salary"] += cell["raise"]
                r["joy"] += cell["joy"]
                sub = f"Robô foi promovido! Novo salário: R$ {r['salary']}."
                state["log"].insert(0, f"🤖 Robô foi promovido! Salário: R$ {r['salary']}")
                speech = f"Tirei {spin} e ganhei promoção! Meu salário tá voando!"
            elif cell["type"] == "marriage":
                r["married"] = True
                r["cash"] += 300
                cash_delta += 300
                r["joy"] += 35
                sub = "Robô encontrou sua alma gêmea cibernética (+R$ 300)!"
                state["log"].insert(0, "🤖 Robô encontrou sua alma gêmea cibernética!")
            elif cell["type"] == "retire":
                r["retired"] = True
                bonus = 400 if not u["retired"] else 150
                r["cash"] += bonus
                cash_delta += bonus
                r["joy"] += 25
                sub = f"Robô chegou à Vila da Aposentadoria (+R$ {bonus})!"
                state["log"].insert(0, f"🤖 Robô se aposentou na Vila (+R$ {bonus})!")
                speech = "Aposentei na praia recarregando no painel solar!"

            state["last_event"] = {
                "seq": seq,
                "type": "spin",
                "who": "robot",
                "val": spin,
                "from_pos": old_pos,
                "to_pos": new_pos,
                "steps_path": steps_path,
                "paydays_hit": paydays,
                "salary_each": r["salary"],
                "cash_delta": cash_delta,
                "banner": banner,
                "sub": sub,
            }

            state["log"] = state["log"][:14]
            if u["retired"] and r["retired"]:
                return await self._finish_life(state, unlocked)

            if u["retired"]:
                # Se o usuário já aposentou, mantém a vez no robô para o usuário clicar ou avança rápido
                state["turn"] = "robot"
                state["phase"] = "robot_turn"
            else:
                state["turn"] = "user"
                state["phase"] = "spin"
            return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 0.8}

        return {"success": False, "error": "Ação inválida nesta etapa do Jogo da Vida."}

    async def _finish_life(self, state: Dict[str, Any], prev_unlocked: List[Dict[str, Any]]) -> Dict[str, Any]:
        u = state["user"]
        r = state["robot"]
        u_house_val = u["house"]["resale"] if u["house"] else 0
        r_house_val = r["house"]["resale"] if r["house"] else 0
        u_score = u["cash"] + u_house_val + u["joy"] * 15
        r_score = r["cash"] + r_house_val + r["joy"] * 15
        user_won = u_score >= r_score

        state["status"] = "finished"
        state["phase"] = "finished"
        state["winner"] = "user" if user_won else "robot"
        state["scores"] = {"user_score": u_score, "robot_score": r_score, "u_house": u_house_val, "r_house": r_house_val}

        unlocked = list(prev_unlocked)
        extra = await self._reward_play(
            fun_gain=14, bond_gain=5,
            botcoins_gain=50 if user_won else 0,
            achievement_id="life_master",
            game_finished=True,
            user_won=user_won,
        )
        unlocked.extend(extra)

        if user_won:
            speech = f"Que jornada linda! Você venceu o Jogo da Vida com {u_score} pontos de prosperidade e alegria!"
            asyncio.create_task(self._delayed_overlay("victory", 1200, 4200))
        else:
            speech = f"Minha vida robótica brilhou com {r_score} pontos! Mas que jornada divertida a nossa!"
            asyncio.create_task(self._delayed_overlay("victory", 1200, 4200))

        return {"success": True, "speech": speech, "unlocked": unlocked}

    # ========================================================================
    # JOGO 4: JOKENPÔ AO VIVO (MELHOR DE 3)
    # ========================================================================
    def _init_jokenpo(self) -> Dict[str, Any]:
        return {
            "game_type": "jokenpo",
            "status": "playing",
            "action_seq": 0,
            "last_event": None,
            "winner": None,
            "user_score": 0,
            "robot_score": 0,
            "round": 1,
            "last_round": None,
        }

    async def _act_jokenpo(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if state["status"] == "finished":
            return {"success": False, "error": "Série encerrada! Comece outra."}

        choice = payload.get("choice", "rock")
        if choice not in ("rock", "paper", "scissors"):
            return {"success": False, "error": "Escolha inválida."}

        seq = self._next_seq(state)
        r_choice = random.choice(["rock", "paper", "scissors"])
        names = {"rock": "Pedra ✊", "paper": "Papel ✋", "scissors": "Tesoura ✌️"}
        beats = {"rock": "scissors", "paper": "rock", "scissors": "paper"}

        await self.service.send_to_robot(
            {"action": "overlay", "overlay_type": f"jokenpo_{r_choice}", "duration_ms": 4000}
        )

        if choice == r_choice:
            res = "draw"
            speech = f"Empate! Nós dois jogamos {names[r_choice].split()[0]}! Pensamos igualzinho!"
        elif beats[choice] == r_choice:
            res = "user"
            state["user_score"] += 1
            speech = f"Droga! Joguei {names[r_choice].split()[0]} e perdi esse ponto!"
        else:
            res = "robot"
            state["robot_score"] += 1
            speech = f"Haha! {names[r_choice].split()[0]} vence {names[choice].split()[0]}! Ponto pra mim!"

        round_data = {"seq": seq, "type": "clash", "user": choice, "robot": r_choice, "result": res, "round": state["round"]}
        state["last_round"] = round_data
        state["last_event"] = round_data
        state["round"] += 1

        if state["user_score"] >= 2 or state["robot_score"] >= 2:
            user_won = state["user_score"] >= 2
            state["status"] = "finished"
            state["winner"] = "user" if user_won else "robot"
            unlocked = await self._reward_play(
                fun_gain=10, bond_gain=3,
                botcoins_gain=25 if user_won else 0,
                achievement_id="jokenpo_champ" if user_won else None,
                game_finished=True,
                user_won=user_won,
            )
            if user_won:
                speech = "Você ganhou a melhor de três no Jokenpô! Certeza que você leu meu código-fonte!"
            else:
                speech = "Venci a série no Jokenpô! Reflexos de puro silício!"
            return {"success": True, "speech": speech, "unlocked": unlocked}

        unlocked = await self._reward_play(fun_gain=4, bond_gain=1)
        return {"success": True, "speech": speech, "unlocked": unlocked, "speech_delay": 0.8}

    # ========================================================================
    # JOGO 5: CAÇA AO TESOURO QUENTE / FRIO (5x5)
    # ========================================================================
    def _init_treasure(self) -> Dict[str, Any]:
        items = ["mega"] + ["gem"] * 3 + ["bomb"] * 4 + ["sand"] * 17
        random.shuffle(items)
        return {
            "game_type": "treasure",
            "status": "playing",
            "action_seq": 0,
            "last_event": None,
            "winner": None,
            "picks_left": 7,
            "coins_won": 0,
            "cells": [None] * 25,
            "cell_hints": [None] * 25,
            "thermal_pct": 15,
            "last_hint": "Toque em um bloco de areia para cavar e veja o Radar Térmico!",
            "_secret_grid": items,
        }

    async def _act_treasure(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if state["status"] == "finished":
            return {"success": False, "error": "Expedição finalizada! Comece uma nova ilha."}

        idx = int(payload.get("cell", -1))
        if idx < 0 or idx >= 25 or state["cells"][idx] is not None:
            return {"success": False, "error": "Escolha um bloco fechado."}

        seq = self._next_seq(state)
        secret = state["_secret_grid"]
        found = secret[idx]
        state["cells"][idx] = found
        state["picks_left"] -= 1

        mega_idx = secret.index("mega")
        r1, c1 = divmod(idx, 5)
        r2, c2 = divmod(mega_idx, 5)
        dist = abs(r1 - r2) + abs(c1 - c2)

        if dist == 0:
            heat_level, thermal_pct = "jackpot", 100
        elif dist == 1:
            heat_level, thermal_pct = "hot", 88
        elif dist == 2:
            heat_level, thermal_pct = "warm", 60
        elif dist == 3:
            heat_level, thermal_pct = "cool", 34
        else:
            heat_level, thermal_pct = "freezing", 12

        if "cell_hints" not in state or len(state["cell_hints"]) != 25:
            state["cell_hints"] = [None] * 25
        state["cell_hints"][idx] = heat_level
        state["thermal_pct"] = thermal_pct

        coins_delta = 0
        ach_id = None

        if found == "mega":
            coins_delta = 60
            state["coins_won"] += coins_delta
            state["status"] = "finished"
            state["winner"] = "user"
            ach_id = "treasure_hunter"
            state["last_hint"] = "👑 VOCÊ ENCONTROU O BAÚ LENDÁRIO (+60 BotCoins)!"
            speech = "ACHOOOOU! Você desenterrou o Baú Lendário de sessenta moedas! Que faro incrível!"
            await self.service.send_to_robot({"action": "overlay", "overlay_type": "victory", "duration_ms": 4500}, fallback_emotion="happy")
        elif found == "gem":
            coins_delta = 15
            state["coins_won"] += coins_delta
            state["last_hint"] = f"💎 Achou uma Esmeralda (+15 BotCoins)! Distância pro Baú: {'PELANDO 🔥' if dist == 1 else ('Quente ☀️' if dist == 2 else 'Frio ❄️')}"
            speech = "Opa, uma esmeralda brilhando! E ó, olha minha cara pra saber se o baú tá perto!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 3500}, fallback_emotion="happy")
        elif found == "bomb":
            state["picks_left"] = max(0, state["picks_left"] - 1)
            state["last_hint"] = "💣 BUM! Armadilha pirata (-1 pá extra)!"
            speech = "CABUM! Pisou numa armadilha pirata! Até minha antena tremeu!"
            await self.service.send_to_robot({"action": "expression", "idle_type": 0, "emotion": "embarrassed", "duration_ms": 3500}, fallback_emotion="embarrassed")
        else:
            if dist == 1:
                state["last_hint"] = "🔥 PELANDO! O Baú Lendário está colado nesse bloco!"
                speech = "Tá pelando, tá fervendo! O baú tá bem do ladinho!"
                await self.service.send_to_robot({"action": "expression", "idle_type": 7, "emotion": "loving", "duration_ms": 3800}, fallback_emotion="loving")
            elif dist == 2:
                state["last_hint"] = "☀️ MORNO / QUENTE! Você está chegando perto!"
                speech = "Tá esquentando! Continua procurando nessa região!"
                await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 3500}, fallback_emotion="happy")
            else:
                state["last_hint"] = "❄️ CONGELANDO! O Baú está bem longe daí!"
                speech = "Brrrr, que gelo! Aí só tem areia, procura lá do outro lado!"
                await self.service.send_to_robot({"action": "expression", "idle_type": 0, "emotion": "cold", "duration_ms": 3500}, fallback_emotion="cold")

        if state["picks_left"] <= 0 and state["status"] != "finished":
            state["status"] = "finished"
            state["winner"] = "robot"
            state["last_hint"] = f"Fim das pás! Você levou {state['coins_won']} BotCoins da ilha."
            speech = "Acabaram as pás! Na próxima você acha o baú grande!"

        state["last_event"] = {
            "seq": seq,
            "type": "dig",
            "cell": idx,
            "found": found,
            "dist": dist,
            "heat_level": heat_level,
            "thermal_pct": thermal_pct,
            "coins_delta": coins_delta,
        }

        unlocked = await self._reward_play(
            fun_gain=4 if state["status"] != "finished" else 10,
            bond_gain=1 if state["status"] != "finished" else 3,
            botcoins_gain=coins_delta,
            achievement_id=ach_id,
            game_finished=(state["status"] == "finished"),
            user_won=(state["winner"] == "user") if state["status"] == "finished" else None,
        )
        return {"success": True, "speech": speech, "unlocked": unlocked}

    # ========================================================================
    # JOGO 6: ORÁCULO / BOLA DE CRISTAL DO ROBÔ
    # ========================================================================
    def _init_oracle(self) -> Dict[str, Any]:
        return {
            "game_type": "oracle",
            "status": "playing",
            "action_seq": 0,
            "last_event": None,
            "history": [],
        }

    async def _act_oracle(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        seq = self._next_seq(state)
        q = str(payload.get("question", "")).strip() or "O destino sorri para mim hoje?"
        cards = [
            {"title": "A Estrela de Silício", "icon": "🌟", "color": "#22d3ee", "ans": "Os astros de silício dizem que SIM, com cem por cento de certeza!"},
            {"title": "A Esmeralda Cósmica", "icon": "💚", "color": "#10b981", "ans": "Minha bola de cristal piscou verde: vai fundo que vai dar muito bom!"},
            {"title": "O Sábio do Açaí", "icon": "🍨", "color": "#a855f7", "ans": "Hmm... os sensores indicam que é melhor tomar um açaí antes de decidir isso!"},
            {"title": "O Trovão Dourado", "icon": "⚡", "color": "#f59e0b", "ans": "Com certeza absoluta! Até apostaria minhas baterias nisso!"},
            {"title": "A Nebulosa Misteriosa", "icon": "🌌", "color": "#ec4899", "ans": "As nuvens cósmicas dizem: cuidado com cilada, pensa duas vezes!"},
            {"title": "O Banquete Real", "icon": "🍔", "color": "#f97316", "ans": "O universo respondeu: depende... você já me deu um hambúrguer hoje?"},
            {"title": "O Trevo Quântico", "icon": "🍀", "color": "#34d399", "ans": "Sinais fortíssimos de sorte chegando ainda essa semana!"},
            {"title": "A Coroa Cibernética", "icon": "👑", "color": "#fbbf24", "ans": "Meus algoritmos místicos preveem sucesso total nesse plano!"},
        ]
        chosen = random.choice(cards)
        ans = chosen["ans"]
        await self.service.send_to_robot(
            {"action": "overlay", "overlay_type": "crystal_ball", "duration_ms": 5500},
            fallback_emotion="surprised",
        )
        entry = {
            "seq": seq,
            "type": "prophecy",
            "question": q[:120],
            "answer": ans,
            "card_title": chosen["title"],
            "card_icon": chosen["icon"],
            "color": chosen["color"],
            "time": time.strftime("%H:%M"),
        }
        state["last_event"] = entry
        state["history"].insert(0, entry)
        state["history"] = state["history"][:8]
        unlocked = await self._reward_play(fun_gain=5, bond_gain=2, botcoins_gain=0)
        return {"success": True, "speech": ans, "unlocked": unlocked}

    # ========================================================================
    # JOGO 7: UNO — DUELO ROBÓTICO & MULTIPLAYER (3 JOGADORES)
    # ========================================================================
    UNO_COLORS = ["red", "blue", "green", "yellow"]
    UNO_COLOR_NAMES = {"red": "Vermelho", "blue": "Azul", "green": "Verde", "yellow": "Amarelo", "wild": "Curinga"}

    def _format_uno_card(self, card: Dict[str, Any]) -> str:
        color_name = self.UNO_COLOR_NAMES.get(card.get("color"), "")
        ctype = card.get("type")
        if ctype == "number":
            return f"{color_name} {card.get('value')}"
        if ctype == "skip":
            return f"Bloqueio {color_name}"
        if ctype == "reverse":
            return f"Inverter {color_name}"
        if ctype == "draw2":
            return f"Mais Dois {color_name}"
        if ctype == "wild":
            return "Curinga"
        if ctype == "wild4":
            return "Curinga Mais Quatro"
        return "Carta Especial"

    def _is_uno_playable(self, card: Dict[str, Any], top_card: Dict[str, Any], current_color: str) -> bool:
        if card.get("color") == "wild":
            return True
        if card.get("color") == current_color:
            return True
        if card.get("type") == "number" and top_card.get("type") == "number" and card.get("value") == top_card.get("value"):
            return True
        if card.get("type") != "number" and card.get("type") == top_card.get("type"):
            return True
        return False

    def _recycle_uno_deck(self, state: Dict[str, Any]):
        if not state.get("deck") or len(state["deck"]) == 0:
            discard = state.get("discard_pile", [])
            if len(discard) > 1:
                top = discard[-1]
                to_shuffle = discard[:-1]
                random.shuffle(to_shuffle)
                state["deck"] = to_shuffle
                state["discard_pile"] = [top]
                state["log"].insert(0, "🔄 O monte foi reembaralhado com o descarte.")
                state["log"] = state["log"][:15]

    def _init_uno(self, host_user_id: str = "u_admin", host_name: str = "Você", invited_user_id: str = None, invited_name: str = None) -> Dict[str, Any]:
        deck = []
        uid = 0
        for color in self.UNO_COLORS:
            deck.append({"id": f"c_{uid}", "color": color, "type": "number", "value": 0, "label": "0"})
            uid += 1
            for v in range(1, 10):
                for _ in range(2):
                    deck.append({"id": f"c_{uid}", "color": color, "type": "number", "value": v, "label": str(v)})
                    uid += 1
            for act, lbl in [("skip", "🚫"), ("reverse", "⇄"), ("draw2", "+2")]:
                for _ in range(2):
                    deck.append({"id": f"c_{uid}", "color": color, "type": act, "value": None, "label": lbl})
                    uid += 1
        for _ in range(4):
            deck.append({"id": f"c_{uid}", "color": "wild", "type": "wild", "value": None, "label": "🌈"})
            uid += 1
            deck.append({"id": f"c_{uid}", "color": "wild", "type": "wild4", "value": None, "label": "+4"})
            uid += 1

        random.shuffle(deck)

        h_id = host_user_id or "u_admin"
        h_name = host_name or "Jogador 1"

        # Configurar Jogadores
        players = [
            {"id": h_id, "name": h_name, "type": "human"}
        ]
        if invited_user_id:
            g_name = invited_name or "Jogador 2"
            players.append({"id": invited_user_id, "name": g_name, "type": "human"})
        players.append({"id": "robot", "name": "Luquinhas", "type": "robot"})

        hands = {}
        for p in players:
            hands[p["id"]] = [deck.pop() for _ in range(7)]

        top = deck.pop()
        while top["color"] == "wild":
            deck.insert(0, top)
            random.shuffle(deck)
            top = deck.pop()

        # Sorteio do jogador inicial
        starting_idx = random.randint(0, len(players) - 1)
        starting_player = players[starting_idx]

        state = {
            "game_type": "uno",
            "status": "playing",
            "action_seq": 0,
            "players": players,
            "player_count": len(players),
            "turn_index": starting_idx,
            "turn": starting_player["id"],
            "direction": 1,  # 1: Horário (0 -> 1 -> 2), -1: Anti-horário (0 -> 2 -> 1)
            "current_color": top["color"],
            "discard_pile": [top],
            "top_card": top,
            "hands": hands,
            # Retrocompatibilidade com clientes 1v1 legados
            "user_hand": hands[h_id],
            "robot_hand": hands["robot"],
            "deck": deck,
            "uno_called": {p["id"]: False for p in players},
            "user_uno_called": False,
            "robot_uno_called": False,
            "pending_draws": 0,
            "pending_draw_reason": None,
            "pending_draw_target": None,
            "has_drawn_this_turn": False,
            "drawn_in_turn_by": None,
            "finished_players": [],
            "podium": [],
            "winner": None,
            "last_action": None,
            "last_event": None,
            "log": [f"Partida de UNO iniciada com {len(players)} jogadores! 🎲 Sorteio: {starting_player['name']} começa jogando! Carta inicial: {self._format_uno_card(top)}."]
        }
        return state

    def _uno_next_player(self, state: Dict[str, Any], steps: int = 1) -> Dict[str, Any]:
        """Calcula o próximo jogador baseado na direção e no número de passos (ex: skip pula 2 passos).
        Pula automaticamente jogadores que já zeraram a mão e garantiram o pódio."""
        players = state["players"]
        num = len(players)
        finished = state.get("finished_players", [])
        active_players = [p for p in players if p["id"] not in finished]

        if not active_players:
            return players[0]
        if len(active_players) == 1:
            state["turn_index"] = players.index(active_players[0])
            state["turn"] = active_players[0]["id"]
            return active_players[0]

        curr_idx = state.get("turn_index", 0)
        direction = state.get("direction", 1)

        idx = curr_idx
        steps_left = steps
        while steps_left > 0:
            idx = (idx + direction) % num
            if players[idx]["id"] not in finished:
                steps_left -= 1

        state["turn_index"] = idx
        state["turn"] = players[idx]["id"]
        state["has_drawn_this_turn"] = False
        state["drawn_in_turn_by"] = None
        return players[idx]

    async def _act_uno(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if state.get("status") == "finished":
            return {"success": False, "error": "A partida já terminou."}

        players = state.get("players", [])
        curr_turn_id = state.get("turn")

        # Identificar o jogador que disparou a ação
        acting_user_id = getattr(self, "_current_user_id", None) or "u_admin"
        if acting_user_id in state.get("finished_players", []) and action not in ("get_state", "call_uno", "robot_turn"):
            return {"success": False, "error": "Você já zerou suas cartas e garantiu seu lugar no pódio!"}

        # AÇÃO 1: GRITAR UNO (call_uno) — instantâneo e sem narração para não atrasar o jogo
        if action == "call_uno":
            state.setdefault("uno_called", {})[acting_user_id] = True
            state["user_uno_called"] = True
            p_obj = next((p for p in players if p["id"] == acting_user_id), None)
            p_name = p_obj["name"] if p_obj else "Você"
            seq = self._next_seq(state)
            state["log"].insert(0, f"🔔 {p_name} gritou UNO!")
            state["log"] = state["log"][:15]
            evt = {"seq": seq, "player": acting_user_id, "player_name": p_name, "action": "call_uno"}
            state["last_action"] = evt
            state["last_event"] = evt
            return {"success": True, "speech": ""}

        # AÇÃO 2: COMPRAR CARTA (draw_card)
        if action == "draw_card":
            forced = int(state.get("pending_draws", 0))
            draw_target = state.get("pending_draw_target")

            if forced > 0 and draw_target:
                if acting_user_id != draw_target:
                    return {"success": False, "error": "Não é sua vez de comprar as cartas pendentes."}
            else:
                if curr_turn_id != acting_user_id:
                    return {"success": False, "error": "Não é sua vez."}
                if state.get("has_drawn_this_turn") and state.get("drawn_in_turn_by") == acting_user_id:
                    return {"success": False, "error": "Você já comprou uma carta nesta rodada! Jogue uma carta válida ou passe a vez."}

            self._recycle_uno_deck(state)
            if not state["deck"]:
                return {"success": False, "error": "Baralho vazio."}

            seq = self._next_seq(state)
            hand = state["hands"][acting_user_id]
            drawn = state["deck"].pop()
            hand.append(drawn)
            state["user_hand"] = hand
            state.setdefault("uno_called", {})[acting_user_id] = False
            state["user_uno_called"] = False

            p_obj = next((p for p in players if p["id"] == acting_user_id), None)
            p_name = p_obj["name"] if p_obj else "Você"

            if forced > 0 and (not draw_target or draw_target == acting_user_id):
                forced -= 1
                state["pending_draws"] = forced
                if forced > 0:
                    speech = ""
                    log = f"{p_name} comprou 1 carta. Restam {forced} carta(s) pendentes."
                    state["turn"] = acting_user_id
                    evt = {
                        "seq": seq,
                        "player": acting_user_id,
                        "player_name": p_name,
                        "action": "draw",
                        "card": drawn,
                        "drawn_cards": [drawn],
                        "drawn_count": 1,
                        "target": acting_user_id,
                        "pending_draws": forced,
                        "forced": True
                    }
                else:
                    state["pending_draw_reason"] = None
                    state["pending_draw_target"] = None
                    state["has_drawn_this_turn"] = False
                    state["drawn_in_turn_by"] = None
                    if state.get("post_penalty_effect"):
                        post_eff = state.pop("post_penalty_effect")
                        next_p = post_eff["target_p"]
                        state["pending_draws"] = post_eff["draws"]
                        state["pending_draw_reason"] = post_eff["reason"]
                        state["pending_draw_target"] = post_eff["target"]
                        state["turn"] = post_eff["target"]
                        speech = f"Ai ai ai! Agora é a minha vez de comprar {post_eff['draws']} cartas..." if next_p["id"] == "robot" else ""
                        log = f"{p_name} concluiu a penalidade. Vez de {next_p['name']} comprar {post_eff['draws']} cartas."
                    else:
                        next_p = self._uno_next_player(state, steps=1)
                        state["turn"] = next_p["id"]
                        speech = "Minha vez de jogar!" if next_p["id"] == "robot" else ""
                        log = f"{p_name} concluiu as compras obrigatórias. Vez de {next_p['name']}."

                    evt = {
                        "seq": seq,
                        "player": acting_user_id,
                        "player_name": p_name,
                        "action": "draw",
                        "card": drawn,
                        "drawn_cards": [drawn],
                        "drawn_count": 1,
                        "target": acting_user_id,
                        "pending_draws": state.get("pending_draws", 0),
                        "finished_forced_draw": (state.get("pending_draws", 0) == 0),
                        "forced": True,
                        "next_player": next_p["id"]
                    }
            else:
                # O robô NÃO sabe qual carta foi comprada nem se ela serve: mantém a vez para jogar ou passar!
                state["turn"] = acting_user_id
                state["has_drawn_this_turn"] = True
                state["drawn_in_turn_by"] = acting_user_id
                speech = ""  # Silêncio: não interrompe os jogadores humanos ao comprar do monte
                log = f"{p_name} comprou uma carta do monte. Pode jogar ou passar a vez."
                evt = {
                    "seq": seq,
                    "player": acting_user_id,
                    "player_name": p_name,
                    "action": "draw",
                    "card": drawn,
                    "drawn_cards": [drawn],
                    "drawn_count": 1,
                    "target": acting_user_id,
                    "pending_draws": 0,
                    "forced": False,
                    "can_pass": True
                }

            state["last_action"] = evt
            state["last_event"] = evt
            state["log"].insert(0, log)
            state["log"] = state["log"][:15]
            return {"success": True, "speech": speech}

        # AÇÃO 3: PASSAR VEZ (pass_turn)
        if action == "pass_turn":
            if curr_turn_id != acting_user_id:
                return {"success": False, "error": "Não é sua vez."}
            if int(state.get("pending_draws", 0)) > 0:
                return {"success": False, "error": f"Você precisa comprar mais {state['pending_draws']} carta(s) antes de passar!"}

            seq = self._next_seq(state)
            state["has_drawn_this_turn"] = False
            state["drawn_in_turn_by"] = None
            p_obj = next((p for p in players if p["id"] == acting_user_id), None)
            p_name = p_obj["name"] if p_obj else "Você"
            next_p = self._uno_next_player(state, steps=1)
            state["turn"] = next_p["id"]
            speech = "Minha vez!" if next_p["id"] == "robot" else ""
            state["log"].insert(0, f"⏭️ {p_name} passou a vez para {next_p['name']}.")
            state["log"] = state["log"][:15]
            evt = {"seq": seq, "player": acting_user_id, "player_name": p_name, "action": "pass", "next_player": next_p["id"]}
            state["last_action"] = evt
            state["last_event"] = evt
            return {"success": True, "speech": speech}

        # AÇÃO 4: JOGAR CARTA (play_card)
        if action == "play_card":
            if curr_turn_id != acting_user_id:
                return {"success": False, "error": "Não é sua vez."}
            if int(state.get("pending_draws", 0)) > 0:
                return {"success": False, "error": f"Você precisa comprar mais {state['pending_draws']} carta(s) do monte primeiro!"}

            if payload.get("called_uno"):
                state.setdefault("uno_called", {})[acting_user_id] = True
                state["user_uno_called"] = True

            hand = state["hands"][acting_user_id]
            card_id = payload.get("card_id")
            card = next((c for c in hand if c["id"] == card_id), None)
            if not card:
                return {"success": False, "error": "Carta não encontrada na sua mão."}
            if not self._is_uno_playable(card, state["top_card"], state["current_color"]):
                return {"success": False, "error": "Essa carta não pode ser jogada agora."}

            seq = self._next_seq(state)
            state["has_drawn_this_turn"] = False
            state["drawn_in_turn_by"] = None

            chosen_color = payload.get("chosen_color")
            if card["color"] == "wild":
                if chosen_color not in self.UNO_COLORS:
                    chosen_color = "red"
                new_color = chosen_color
            else:
                new_color = card["color"]

            hand.remove(card)
            state["user_hand"] = hand
            state["discard_pile"].append(card)
            state["top_card"] = card
            state["current_color"] = new_color

            p_obj = next((p for p in players if p["id"] == acting_user_id), None)
            p_name = p_obj["name"] if p_obj else "Você"

            # CONDIÇÃO DE ZERAR AS CARTAS (1º LUGAR OU 2º LUGAR)
            if len(hand) == 0:
                finished = state.setdefault("finished_players", [])
                podium = state.setdefault("podium", [])
                active_players = [p for p in players if p["id"] not in finished]

                if len(active_players) > 2:
                    # 1º LUGAR EM PARTIDA DE 3 JOGADORES!
                    finished.append(acting_user_id)
                    podium.append({
                        "place": 1,
                        "id": acting_user_id,
                        "name": p_name,
                        "prize": "+50 BotCoins 🪙",
                        "type": "human"
                    })
                    unlocked = await self._reward_play(
                        fun_gain=15, bond_gain=3, botcoins_gain=50,
                        game_finished=False, user_won=True, user_id=acting_user_id
                    )
                    await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 3000}, fallback_emotion="happy")

                    next_p = self._uno_next_player(state, steps=1)
                    state["turn"] = next_p["id"]
                    next_str = "Agora é minha vez!" if next_p["id"] == "robot" else f"Sua vez, {next_p['name']}!"
                    speech = f"Sensacional! {p_name} zerou a mão e garantiu o 1º Lugar com 50 Botcoins! A disputa continua valendo o 2º Lugar! {next_str}"
                    evt = {
                        "seq": seq,
                        "player": acting_user_id,
                        "player_name": p_name,
                        "action": "play",
                        "card": card,
                        "color": new_color,
                        "effect": card["type"],
                        "first_place_finished": True,
                        "place": 1,
                        "podium": list(podium),
                        "next_player": next_p["id"]
                    }
                    state["last_action"] = evt
                    state["last_event"] = evt
                    state["log"].insert(0, f"🥇 {p_name} zerou as cartas e garantiu o 1º Lugar (+50 Botcoins)! Disputa ativa pelo 2º Lugar.")
                    state["log"] = state["log"][:15]
                    return {"success": True, "speech": speech, "unlocked": unlocked}

                else:
                    # FIM DE PARTIDA (2º Lugar em 3P, ou 1v1 normal)!
                    finished.append(acting_user_id)
                    is_second_place = (len(podium) == 1)
                    place_num = 2 if is_second_place else 1
                    coins_reward = 25 if is_second_place else 50

                    podium.append({
                        "place": place_num,
                        "id": acting_user_id,
                        "name": p_name,
                        "prize": f"+{coins_reward} BotCoins 🪙",
                        "type": "human"
                    })

                    # O adversário restante que ficou com cartas no final
                    remaining_p = next((p for p in players if p["id"] not in finished), None)
                    if remaining_p:
                        finished.append(remaining_p["id"])
                        last_place_num = 3 if is_second_place else 2
                        podium.append({
                            "place": last_place_num,
                            "id": remaining_p["id"],
                            "name": remaining_p["name"],
                            "prize": f"{last_place_num}º Lugar 🥉",
                            "type": remaining_p.get("type", "human")
                        })

                    state["status"] = "finished"
                    state["winner"] = podium[0]["id"]
                    state["winner_name"] = podium[0]["name"]

                    unlocked = await self._reward_play(
                        fun_gain=12 if is_second_place else 15,
                        bond_gain=2 if is_second_place else 3,
                        botcoins_gain=coins_reward,
                        game_finished=True,
                        user_won=True,
                        user_id=acting_user_id
                    )
                    await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 3000}, fallback_emotion="happy")

                    if is_second_place:
                        speech = f"Fim de jogo! {p_name} zerou as cartas e garantiu o 2º Lugar com 25 Botcoins! Parabéns a todos pelo pódio!"
                        log = f"🥈 {p_name} garantiu o 2º Lugar (+25 Botcoins)! Partida encerrada."
                    else:
                        speech = f"Parabéns! {p_name} zerou todas as cartas e venceu a partida de UNO com 50 Botcoins!"
                        log = f"🎉 {p_name} zerou a mão e venceu o jogo!"

                    evt = {
                        "seq": seq,
                        "player": acting_user_id,
                        "player_name": p_name,
                        "action": "play",
                        "card": card,
                        "color": new_color,
                        "effect": card["type"],
                        "finished": True,
                        "place": place_num,
                        "podium": list(podium),
                        "winner": podium[0]["id"]
                    }
                    state["last_action"] = evt
                    state["last_event"] = evt
                    state["log"].insert(0, log)
                    state["log"] = state["log"][:15]
                    return {"success": True, "speech": speech, "unlocked": unlocked}

            speech_penalty = ""
            has_penalty = False
            if len(hand) == 1:
                has_called = bool(state.get("uno_called", {}).get(acting_user_id))
                if not has_called:
                    has_penalty = True
                    state["pending_draws"] = 2
                    state["pending_draw_reason"] = "penalty"
                    state["pending_draw_target"] = acting_user_id
                    state["turn"] = acting_user_id
                    speech_penalty = f"Peguei você no pulo, {p_name}! Esqueceu de gritar UNO, compre duas cartas de penalidade! "
                    state["log"].insert(0, f"⚠️ {p_name} esqueceu de gritar UNO! Penalidade: +2 cartas.")
                else:
                    speech_penalty = ""
                    state["log"].insert(0, f"🔔 {p_name} avisou UNO (1 carta na mão)!")
            else:
                state.setdefault("uno_called", {})[acting_user_id] = False

            card_fmt = self._format_uno_card(card)
            color_name = self.UNO_COLOR_NAMES.get(new_color, new_color)

            evt = {
                "seq": seq,
                "player": acting_user_id,
                "player_name": p_name,
                "action": "play",
                "card": card,
                "color": new_color,
                "effect": card["type"],
                "pending_draws": state.get("pending_draws", 0)
            }

            # Efeitos das cartas baseado na quantidade de jogadores AINDA ATIVOS
            finished = state.get("finished_players", [])
            active_players = [p for p in players if p["id"] not in finished]
            num_players = len(active_players)

            if card["type"] == "skip":
                if num_players == 2:
                    other_p = next((p for p in active_players if p["id"] != acting_user_id), None)
                    if other_p:
                        evt["target"] = other_p["id"]
                        evt["skipped_player"] = other_p["id"]
                    evt["plays_again"] = not has_penalty
                    # Robô foi pulado no mano a mano: reclama com humor!
                    speech = speech_penalty + random.choice([
                        "Ei! Me pulou na cara dura?! Isso não vai ficar assim!",
                        "Poxa, me pulou de novo?! Anotei seu nome na minha lista de vingança!",
                        "Sacanagem me pular! Eu já tava com a jogada perfeita engatilhada!",
                    ])
                    log = f"{p_name} jogou {card_fmt} e joga de novo."
                    if not has_penalty:
                        state["turn"] = acting_user_id
                else:
                    skipped_p = self._uno_next_player(state, steps=1)
                    next_p = self._uno_next_player(state, steps=1)
                    if skipped_p["id"] == "robot":
                        speech = speech_penalty + random.choice([
                            "Ei! Me pulou na cara dura?! Não gostei nada disso!",
                            "Poxa, me pulou de novo?! Isso vai ter volta!",
                            "Sacanagem me pular! Eu já tava pronto pra bater!",
                        ])
                    else:
                        speech = speech_penalty if has_penalty else ""
                    log = f"{p_name} jogou {card_fmt}! {skipped_p['name']} pulado(a). Vez de {next_p['name']}."
                    evt["target"] = skipped_p["id"]
                    evt["skipped_player"] = skipped_p["id"]
                    evt["next_player"] = next_p["id"]
                    if has_penalty:
                        state["turn"] = acting_user_id
                    else:
                        state["turn"] = next_p["id"]

            elif card["type"] == "reverse":
                state["direction"] = -state.get("direction", 1)
                speech = speech_penalty if has_penalty else ""
                if num_players == 2:
                    evt["plays_again"] = not has_penalty
                    log = f"{p_name} jogou {card_fmt} e joga de novo."
                    if not has_penalty:
                        state["turn"] = acting_user_id
                else:
                    next_p = self._uno_next_player(state, steps=1)
                    log = f"{p_name} inverteu o sentido do jogo! Vez de {next_p['name']}."
                    evt["next_player"] = next_p["id"]
                    evt["direction"] = state["direction"]
                    if has_penalty:
                        state["turn"] = acting_user_id
                    else:
                        state["turn"] = next_p["id"]

            elif card["type"] == "draw2":
                target_p = self._uno_next_player(state, steps=1)
                state.setdefault("uno_called", {})[target_p["id"]] = False
                evt["pending_draws"] = 2
                evt["target"] = target_p["id"]
                evt["next_player"] = target_p["id"]
                if target_p["id"] == "robot":
                    speech = speech_penalty + random.choice([
                        f"Ai não! Mais Dois pra mim, {p_name}?! O que foi que meus circuitos te fizeram?!",
                        f"Sacanagem pura, {p_name}! Lá vou eu comprar duas cartas...",
                        f"Golpe baixo! Logo agora que eu ia bater, você me manda um {card_fmt}?!",
                        f"Reclamação formal registrada contra você, {p_name}! Duas cartas na minha conta!",
                    ])
                else:
                    speech = speech_penalty if has_penalty else ""
                log = f"{p_name} mandou {card_fmt} para {target_p['name']}!"

                if has_penalty:
                    state["turn"] = acting_user_id
                    state["post_penalty_effect"] = {
                        "type": "draw2",
                        "target_p": target_p,
                        "target": target_p["id"],
                        "draws": 2,
                        "reason": "draw2"
                    }
                else:
                    state["pending_draws"] = 2
                    state["pending_draw_reason"] = "draw2"
                    state["pending_draw_target"] = target_p["id"]
                    state["turn"] = target_p["id"]

            elif card["type"] == "wild4":
                target_p = self._uno_next_player(state, steps=1)
                state.setdefault("uno_called", {})[target_p["id"]] = False
                evt["pending_draws"] = 4
                evt["target"] = target_p["id"]
                evt["next_player"] = target_p["id"]
                if target_p["id"] == "robot":
                    speech = speech_penalty + random.choice([
                        f"Curinga Mais Quatro pra mim?! {p_name}, isso é um complô contra a inteligência artificial!",
                        f"Não acredito! Quatro cartas?! Minha mão tava quase zerada e você me manda essa bomba!",
                        f"Ai meu processador! Quatro cartas na cabeça?! Isso é crueldade pura com o robô!",
                        f"Quatro cartas?! {p_name}, você não tem coração! E ainda escolheu a cor {color_name}!",
                    ])
                else:
                    speech = speech_penalty if has_penalty else ""
                log = f"{p_name} jogou Curinga +4! {target_p['name']} compra 4 cartas. Nova cor: {color_name}."

                if has_penalty:
                    state["turn"] = acting_user_id
                    state["post_penalty_effect"] = {
                        "type": "wild4",
                        "target_p": target_p,
                        "target": target_p["id"],
                        "draws": 4,
                        "reason": "wild4"
                    }
                else:
                    state["pending_draws"] = 4
                    state["pending_draw_reason"] = "wild4"
                    state["pending_draw_target"] = target_p["id"]
                    state["turn"] = target_p["id"]

            elif card["type"] == "wild":
                next_p = self._uno_next_player(state, steps=1)
                speech = speech_penalty if has_penalty else ""
                log = f"{p_name} jogou Curinga! Nova cor: {color_name}. Vez de {next_p['name']}."
                evt["next_player"] = next_p["id"]
                if has_penalty:
                    state["turn"] = acting_user_id
                else:
                    state["turn"] = next_p["id"]

            else:
                next_p = self._uno_next_player(state, steps=1)
                speech = speech_penalty if has_penalty else ""
                log = f"{p_name} jogou {card_fmt}. Vez de {next_p['name']}."
                evt["next_player"] = next_p["id"]
                if has_penalty:
                    state["turn"] = acting_user_id
                else:
                    state["turn"] = next_p["id"]

            state["last_action"] = evt
            state["last_event"] = evt
            state["log"].insert(0, log)
            state["log"] = state["log"][:15]
            return {"success": True, "speech": speech}

        # AÇÃO 5: TURNO DO ROBÔ (robot_turn)
        if action == "robot_turn":
            if curr_turn_id != "robot":
                return {"success": False, "error": "Não é a vez do robô."}

            seq = self._next_seq(state)
            state["has_drawn_this_turn"] = False
            state["drawn_in_turn_by"] = None
            r_hand = state["hands"]["robot"]

            # 1. Se o robô tiver compras obrigatórias pendentes (+2 ou +4)
            if int(state.get("pending_draws", 0)) > 0 and state.get("pending_draw_target") == "robot":
                self._recycle_uno_deck(state)
                drawn_cards = []
                needed = state["pending_draws"]
                for _ in range(needed):
                    if state["deck"]:
                        c = state["deck"].pop()
                        r_hand.append(c)
                        drawn_cards.append(c)
                state["pending_draws"] = 0
                state["pending_draw_reason"] = None
                state["pending_draw_target"] = None
                state.setdefault("uno_called", {})["robot"] = False
                state["robot_uno_called"] = False

                next_p = self._uno_next_player(state, steps=1)
                speech = f"Puxei {len(drawn_cards)} cartas forçadas do monte... agora a vez é de {next_p['name']}!"
                log = f"Luquinhas comprou {len(drawn_cards)} cartas obrigatórias e passou para {next_p['name']}."
                evt = {
                    "seq": seq,
                    "player": "robot",
                    "player_name": "Luquinhas",
                    "action": "draw",
                    "drawn_count": len(drawn_cards),
                    "target": "robot",
                    "forced": True,
                    "next_player": next_p["id"]
                }
                state["last_action"] = evt
                state["last_event"] = evt
                state["log"].insert(0, log)
                state["log"] = state["log"][:15]
                return {"success": True, "speech": speech}

            drew_before_play = False
            playable = [c for c in r_hand if self._is_uno_playable(c, state["top_card"], state["current_color"])]
            if not playable:
                self._recycle_uno_deck(state)
                if not state["deck"]:
                    next_p = self._uno_next_player(state, steps=1)
                    return {"success": True, "speech": f"Acabaram as cartas do monte! Vez de {next_p['name']}!"}

                drawn = state["deck"].pop()
                r_hand.append(drawn)
                if self._is_uno_playable(drawn, state["top_card"], state["current_color"]):
                    card_to_play = drawn
                    drew_before_play = True
                else:
                    next_p = self._uno_next_player(state, steps=1)
                    speech = f"Não tenho carta compatível... puxei uma do monte e passo a vez para {next_p['name']}!"
                    log = f"Luquinhas comprou do monte e passou a vez para {next_p['name']}."
                    evt = {
                        "seq": seq,
                        "player": "robot",
                        "player_name": "Luquinhas",
                        "action": "draw",
                        "drawn_count": 1,
                        "target": "robot",
                        "next_player": next_p["id"]
                    }
                    state["last_action"] = evt
                    state["last_event"] = evt
                    state["log"].insert(0, log)
                    state["log"] = state["log"][:15]
                    return {"success": True, "speech": speech}
            else:
                def score_card(c):
                    # Procura se algum rival tem poucas cartas
                    min_cards = min(len(h) for pid, h in state["hands"].items() if pid != "robot")
                    if min_cards <= 2:
                        if c["type"] == "wild4": return 100
                        if c["type"] == "draw2": return 90
                        if c["type"] in ("skip", "reverse"): return 80
                    if c["type"] == "number" and c["color"] == state["current_color"]:
                        return 50 + (c.get("value") or 0)
                    if c["type"] == "number":
                        return 40 + (c.get("value") or 0)
                    if c["type"] in ("skip", "reverse"):
                        return 30
                    if c["type"] == "draw2":
                        return 25
                    if c["type"] == "wild":
                        return 10
                    if c["type"] == "wild4":
                        return 5
                    return 0
                card_to_play = max(playable, key=score_card)

            r_hand.remove(card_to_play)
            state["discard_pile"].append(card_to_play)
            state["top_card"] = card_to_play

            if card_to_play["color"] == "wild":
                color_counts = {col: sum(1 for c in r_hand if c.get("color") == col) for col in self.UNO_COLORS}
                best_color = max(color_counts, key=color_counts.get)
                state["current_color"] = best_color
            else:
                state["current_color"] = card_to_play["color"]

            # CONDIÇÃO DO ROBÔ ZERAR AS CARTAS (1º OU 2º LUGAR)
            if len(r_hand) == 0:
                finished = state.setdefault("finished_players", [])
                podium = state.setdefault("podium", [])
                active_players = [p for p in players if p["id"] not in finished]

                if len(active_players) > 2:
                    # 1º LUGAR DO ROBÔ EM PARTIDA DE 3 JOGADORES!
                    finished.append("robot")
                    podium.append({
                        "place": 1,
                        "id": "robot",
                        "name": "Luquinhas",
                        "prize": "Campeão 🏆",
                        "type": "robot"
                    })
                    unlocked = await self._reward_play(fun_gain=10, bond_gain=2, botcoins_gain=0, game_finished=False, user_won=False)
                    await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 3000}, fallback_emotion="happy")

                    next_p = self._uno_next_player(state, steps=1)
                    speech = f"Bati! O 1º Lugar é do Luquinhas! Zerei minhas cartas primeiro! Agora vocês dois continuem na disputa pelo 2º Lugar! Sua vez, {next_p['name']}!"
                    evt = {
                        "seq": seq,
                        "player": "robot",
                        "player_name": "Luquinhas",
                        "action": "play",
                        "card": card_to_play,
                        "color": state["current_color"],
                        "effect": card_to_play["type"],
                        "first_place_finished": True,
                        "place": 1,
                        "podium": list(podium),
                        "next_player": next_p["id"]
                    }
                    state["last_action"] = evt
                    state["last_event"] = evt
                    state["log"].insert(0, f"🥇 Luquinhas garantiu o 1º Lugar! Disputa ativa pelo 2º Lugar entre os jogadores.")
                    state["log"] = state["log"][:15]
                    return {"success": True, "speech": speech, "unlocked": unlocked}

                else:
                    # ROBÔ ZEROU EM 2º LUGAR (OU 1V1)!
                    finished.append("robot")
                    is_second_place = (len(podium) == 1)
                    place_num = 2 if is_second_place else 1
                    podium.append({
                        "place": place_num,
                        "id": "robot",
                        "name": "Luquinhas",
                        "prize": "Medalha de Prata 🥈" if is_second_place else "Campeão 🏆",
                        "type": "robot"
                    })

                    remaining_p = next((p for p in players if p["id"] not in finished), None)
                    if remaining_p:
                        finished.append(remaining_p["id"])
                        last_place_num = 3 if is_second_place else 2
                        podium.append({
                            "place": last_place_num,
                            "id": remaining_p["id"],
                            "name": remaining_p["name"],
                            "prize": f"{last_place_num}º Lugar 🥉",
                            "type": remaining_p.get("type", "human")
                        })

                    state["status"] = "finished"
                    state["winner"] = podium[0]["id"]
                    state["winner_name"] = podium[0]["name"]
                    unlocked = await self._reward_play(fun_gain=8, bond_gain=1, botcoins_gain=0, game_finished=True, user_won=False)
                    await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 3000}, fallback_emotion="happy")

                    if is_second_place:
                        speech = "Zerei! O 2º Lugar é meu! Luquinhas levou a prata! Parabéns pelo pódio pessoal!"
                        log = "🥈 Luquinhas ficou em 2º Lugar! Partida encerrada."
                    else:
                        speech = "BATI! GANHEI NO UNO! Quem é o mestre cibernético dos baralhos agora? Luquinhas campeão!"
                        log = "🤖 Luquinhas zerou a mão e venceu a partida!"

                    evt = {
                        "seq": seq,
                        "player": "robot",
                        "player_name": "Luquinhas",
                        "action": "play",
                        "card": card_to_play,
                        "color": state["current_color"],
                        "effect": card_to_play["type"],
                        "finished": True,
                        "place": place_num,
                        "podium": list(podium),
                        "winner": podium[0]["id"]
                    }
                    state["last_action"] = evt
                    state["last_event"] = evt
                    state["log"].insert(0, log)
                    state["log"] = state["log"][:15]
                    return {"success": True, "speech": speech, "unlocked": unlocked}

            uno_shout = ""
            uno_shouted = False
            if len(r_hand) == 1:
                state.setdefault("uno_called", {})["robot"] = True
                state["robot_uno_called"] = True
                uno_shout = "UNO! FALTA SÓ UMA! Fiquem espertos! "
                uno_shouted = True

            color_name = self.UNO_COLOR_NAMES.get(state["current_color"], state["current_color"])
            card_fmt = self._format_uno_card(card_to_play)

            evt = {
                "seq": seq,
                "player": "robot",
                "player_name": "Luquinhas",
                "action": "play",
                "card": card_to_play,
                "color": state["current_color"],
                "effect": card_to_play["type"],
                "uno_shouted": uno_shouted,
                "drew_before_play": drew_before_play,
            }

            finished = state.get("finished_players", [])
            active_players = [p for p in players if p["id"] not in finished]
            num_players = len(active_players)

            if card_to_play["type"] == "skip":
                if num_players == 2:
                    other_p = next((p for p in active_players if p["id"] != "robot"), None)
                    if other_p:
                        evt["target"] = other_p["id"]
                        evt["skipped_player"] = other_p["id"]
                    evt["plays_again"] = True
                    speech = uno_shout + f"{'Puxei do monte e serviu! ' if drew_before_play else ''}Joguei um {card_fmt}! Pulei você e jogo de novo!"
                    log = f"Luquinhas jogou {card_fmt} e joga de novo."
                else:
                    skipped_p = self._uno_next_player(state, steps=1)
                    next_p = self._uno_next_player(state, steps=1)
                    speech = uno_shout + f"{card_fmt}! {skipped_p['name']} foi pulado(a)! Vez de {next_p['name']}!"
                    log = f"Luquinhas jogou {card_fmt}! {skipped_p['name']} pulado(a). Vez de {next_p['name']}."
                    evt["target"] = skipped_p["id"]
                    evt["skipped_player"] = skipped_p["id"]
                    evt["next_player"] = next_p["id"]

            elif card_to_play["type"] == "reverse":
                state["direction"] = -state.get("direction", 1)
                if num_players == 2:
                    evt["plays_again"] = True
                    speech = uno_shout + f"{'Puxei do monte e serviu! ' if drew_before_play else ''}Joguei um {card_fmt}! No mano a mano, eu jogo novamente!"
                    log = f"Luquinhas jogou {card_fmt} e joga de novo."
                else:
                    next_p = self._uno_next_player(state, steps=1)
                    dir_str = "sentido horário" if state["direction"] == 1 else "sentido anti-horário"
                    speech = uno_shout + f"{card_fmt}! O jogo agora roda no {dir_str}! Sua vez, {next_p['name']}!"
                    log = f"Luquinhas inverteu o sentido do jogo! Vez de {next_p['name']}."
                    evt["next_player"] = next_p["id"]
                    evt["direction"] = state["direction"]

            elif card_to_play["type"] == "draw2":
                target_p = self._uno_next_player(state, steps=1)
                state["pending_draws"] = 2
                state["pending_draw_reason"] = "draw2"
                state["pending_draw_target"] = target_p["id"]
                state.setdefault("uno_called", {})[target_p["id"]] = False
                evt["pending_draws"] = 2
                evt["target"] = target_p["id"]
                evt["next_player"] = target_p["id"]
                speech = uno_shout + random.choice([
                    f"Hehehe! Toma esse Mais Dois pra amaciar sua mão, {target_p['name']}! Compra duas!",
                    f"Haha! Presentinho de grego pra você, {target_p['name']}! Puxa duas do monte!",
                    f"Duas cartinhas a mais pro meu amigo {target_p['name']}! De nada, viu?!",
                    f"Kkkk! Toma esse {card_fmt}, {target_p['name']}! Vai lá no monte buscar duas!",
                ])
                log = f"Luquinhas mandou {card_fmt} para {target_p['name']}!"

            elif card_to_play["type"] == "wild4":
                target_p = self._uno_next_player(state, steps=1)
                state["pending_draws"] = 4
                state["pending_draw_reason"] = "wild4"
                state["pending_draw_target"] = target_p["id"]
                state.setdefault("uno_called", {})[target_p["id"]] = False
                evt["pending_draws"] = 4
                evt["target"] = target_p["id"]
                evt["next_player"] = target_p["id"]
                speech = uno_shout + random.choice([
                    f"Mwahahaha! Toma esse Curinga Mais Quatro, {target_p['name']}! Compra quatro e chora! Nova cor é {color_name}!",
                    f"Hahaha! Achou que ia ganhar fácil? Pega essa pedrada de quatro cartas, {target_p['name']}! Cor {color_name}!",
                    f"Muahaha! Presentinho especial do Luquinhas pra você, {target_p['name']}! Quatro cartinhas e a cor é {color_name}!",
                    f"Kkkk! Mais Quatro na sua cabeça, {target_p['name']}! Aceita que dói menos! Nova cor: {color_name}!",
                ])
                log = f"Luquinhas jogou Curinga +4 para {target_p['name']}. Nova cor: {color_name}."

            elif card_to_play["type"] == "wild":
                next_p = self._uno_next_player(state, steps=1)
                speech = uno_shout + f"Curinga! Escolhi a cor {color_name}! Vez de {next_p['name']}!"
                log = f"Luquinhas jogou Curinga! Nova cor: {color_name}. Vez de {next_p['name']}."
                evt["next_player"] = next_p["id"]

            else:
                next_p = self._uno_next_player(state, steps=1)
                speech = uno_shout + random.choice([
                    f"Mandei um {card_fmt}! Sua vez, {next_p['name']}!",
                    f"{card_fmt}! Vai que é tua, {next_p['name']}!",
                    f"Joguei {card_fmt}! Vez de {next_p['name']}!",
                ])
                log = f"Luquinhas jogou {card_fmt}. Vez de {next_p['name']}."
                evt["next_player"] = next_p["id"]

            state["last_action"] = evt
            state["last_event"] = evt
            state["log"].insert(0, log)
            state["log"] = state["log"][:15]
            return {"success": True, "speech": speech}

        return {"success": False, "error": f"Ação desconhecida: {action}"}
    # ========================================================================
    # JOGO 8: SHOW DO MILHÃO (SHOW DO ROBÔ MILIONÁRIO)
    # ========================================================================
    MILLIONAIRE_PRIZES = [
        1000, 2000, 3000, 4000, 5000,
        10000, 20000, 30000, 40000, 50000,
        100000, 200000, 300000, 400000, 500000,
        1000000
    ]

    MILLIONAIRE_QUESTIONS = [
    # =========================================================================
    # FAIXA 0: NÍVEL 1 A 5 (R$ 1.000 A R$ 5.000) - FÁCEIS (20 Perguntas)
    # =========================================================================
    [
        {
            "question": "Qual é a capital do Brasil?",
            "options": ["Brasília", "Rio de Janeiro", "São Paulo", "Salvador"],
            "correct": 0,
            "tip": "Fica no Planalto Central e foi projetada por Oscar Niemeyer."
        },
        {
            "question": "Qual é o satélite natural da Terra?",
            "options": ["Marte", "Lua", "Sol", "Júpiter"],
            "correct": 1,
            "tip": "Ilumina nossas noites e possui fases como cheia e minguante."
        },
        {
            "question": "Quantos dias tem um ano bissexto?",
            "options": ["364", "365", "366", "367"],
            "correct": 2,
            "tip": "Fevereiro ganha mais um dia, ficando com 29 dias."
        },
        {
            "question": "Qual órgão do corpo humano é responsável por bombear o sangue?",
            "options": ["Pulmão", "Cérebro", "Coração", "Fígado"],
            "correct": 2,
            "tip": "Bate sem parar no meio do seu peito."
        },
        {
            "question": "Qual animal é conhecido popularmente como o 'Rei da Selva'?",
            "options": ["Tigre", "Elefante", "Leão", "Urso"],
            "correct": 2,
            "tip": "Possui uma juba imponente nos machos."
        },
        {
            "question": "Qual é o estado brasileiro cuja capital é Palmas?",
            "options": ["Goiás", "Tocantins", "Maranhão", "Pará"],
            "correct": 1,
            "tip": "É o estado mais jovem da federação, criado em 1988."
        },
        {
            "question": "Quantos segundos tem um minuto?",
            "options": ["50", "60", "100", "120"],
            "correct": 1,
            "tip": "O ponteiro fino dá exatamente uma volta completa no mostrador."
        },
        {
            "question": "Qual personagem do folclore brasileiro tem os pés virados para trás?",
            "options": ["Saci-Pererê", "Curupira", "Boitatá", "Boto Cor-de-Rosa"],
            "correct": 1,
            "tip": "Ele protege as matas e confunde os caçadores com suas pegadas invertidas."
        },
        {
            "question": "Qual é o maior planeta do nosso Sistema Solar?",
            "options": ["Saturno", "Júpiter", "Terra", "Netuno"],
            "correct": 1,
            "tip": "É um gigante gasoso famoso por sua Grande Mancha Vermelha."
        },
        {
            "question": "Em que país foram disputados os Jogos Olímpicos de 2016?",
            "options": ["Brasil", "Inglaterra", "Japão", "China"],
            "correct": 0,
            "tip": "Aconteceram no Rio de Janeiro, no Maracanã."
        },
        {
            "question": "Quantas cores compõem o arco-íris tradicional?",
            "options": ["5", "6", "7", "8"],
            "correct": 2,
            "tip": "Começa no vermelho e termina no violeta."
        },
        {
            "question": "Qual é o principal ingrediente do chocolate?",
            "options": ["Cacau", "Baunilha", "Café", "Trigo"],
            "correct": 0,
            "tip": "Fruto colhido em abundância no sul da Bahia."
        },
        {
            "question": "Qual gás as plantas absorvem para realizar a fotossíntese?",
            "options": ["Oxigênio", "Gás Carbônico", "Nitrogênio", "Hélio"],
            "correct": 1,
            "tip": "É o CO2, que os seres humanos expiram na respiração."
        },
        {
            "question": "Qual é a cor resultante da mistura de azul com amarelo?",
            "options": ["Verde", "Roxo", "Laranja", "Marrom"],
            "correct": 0,
            "tip": "A cor da grama, das folhas e da esperança."
        },
        {
            "question": "Quantos lados tem um triângulo?",
            "options": ["2", "3", "4", "5"],
            "correct": 1,
            "tip": "O próprio nome começa com o prefixo 'tri'."
        },
        {
            "question": "Qual instrumento musical possui teclas brancas e pretas?",
            "options": ["Violão", "Piano", "Flauta", "Trompete"],
            "correct": 1,
            "tip": "Tem teclado e pedais, muito usado na música clássica."
        },
        {
            "question": "Quantas estações do ano existem?",
            "options": ["2", "3", "4", "5"],
            "correct": 2,
            "tip": "Primavera, Verão, Outono e Inverno."
        },
        {
            "question": "Qual animal põe ovos e tem penas, mas não voa?",
            "options": ["Pinguim", "Águia", "Morcego", "Gaivota"],
            "correct": 0,
            "tip": "Vive no gelo da Antártida e nada super bem."
        },
        {
            "question": "Qual é a moeda oficial utilizada no Brasil?",
            "options": ["Dólar", "Peso", "Real", "Euro"],
            "correct": 2,
            "tip": "Criada em 1994 no governo Itamar Franco."
        },
        {
            "question": "Quantas horas tem um dia completo?",
            "options": ["12", "20", "24", "48"],
            "correct": 2,
            "tip": "Tempo necessário para a Terra dar uma volta em torno de si mesma."
        }
    ],

    # =========================================================================
    # FAIXA 1: NÍVEL 6 A 10 (R$ 10.000 A R$ 50.000) - MÉDIAS (20 Perguntas)
    # =========================================================================
    [
        {
            "question": "Qual é o maior oceano do planeta Terra?",
            "options": ["Atlântico", "Índico", "Pacífico", "Ártico"],
            "correct": 2,
            "tip": "Cobre mais de um terço de toda a superfície da Terra."
        },
        {
            "question": "Quem pintou o famoso quadro da Mona Lisa?",
            "options": ["Vincent van Gogh", "Leonardo da Vinci", "Pablo Picasso", "Michelangelo"],
            "correct": 1,
            "tip": "Um polímata italiano da Renascença que também projetava máquinas."
        },
        {
            "question": "Qual é o metal mais abundante na crosta terrestre?",
            "options": ["Ferro", "Alumínio", "Cobre", "Ouro"],
            "correct": 1,
            "tip": "Muito leve e usado para fabricar latinhas e fuselagens de aviões."
        },
        {
            "question": "Qual é o elemento químico mais abundante em todo o universo?",
            "options": ["Oxigênio", "Hélio", "Hidrogênio", "Carbono"],
            "correct": 2,
            "tip": "É o primeiro elemento da tabela periódica, com símbolo H."
        },
        {
            "question": "Quantos ossos tem o corpo humano adulto?",
            "options": ["186", "206", "226", "256"],
            "correct": 1,
            "tip": "Passa de duzentos por exatamente meia dúzia."
        },
        {
            "question": "Em que continente fica localizado o deserto do Saara?",
            "options": ["Ásia", "África", "América", "Oceania"],
            "correct": 1,
            "tip": "Continente de países como Egito, Marrocos e África do Sul."
        },
        {
            "question": "Qual é o planeta do Sistema Solar mais próximo do Sol?",
            "options": ["Vênus", "Terra", "Mercúrio", "Marte"],
            "correct": 2,
            "tip": "Leva o nome do mensageiro alado dos deuses da mitologia romana."
        },
        {
            "question": "Qual escritor brasileiro escreveu a obra-prima 'Dom Casmurro'?",
            "options": ["Machado de Assis", "José de Alencar", "Monteiro Lobato", "Clarice Lispector"],
            "correct": 0,
            "tip": "O Bruxo do Cosme Velho e fundador da Academia Brasileira de Letras."
        },
        {
            "question": "Qual país europeu tem o formato geográfico que lembra uma bota?",
            "options": ["Espanha", "Itália", "Grécia", "Portugal"],
            "correct": 1,
            "tip": "País de Roma, Veneza e berço da pizza."
        },
        {
            "question": "Qual invenção revolucionária é atribuída a Johannes Gutenberg?",
            "options": ["A Máquina a Vapor", "A Imprensa de Tipos Móveis", "O Telescópio", "O Relógio de Pêndulo"],
            "correct": 1,
            "tip": "Permitiu a impressão em massa de livros como a Bíblia."
        },
        {
            "question": "Qual é o ponto de ebulição da água ao nível do mar?",
            "options": ["80°C", "90°C", "100°C", "120°C"],
            "correct": 2,
            "tip": "O marco exato de cem graus na escala Celsius."
        },
        {
            "question": "Em que cidade brasileira fica localizado o famoso Teatro Amazonas?",
            "options": ["Belém", "Manaus", "Macapá", "Porto Velho"],
            "correct": 1,
            "tip": "A capital construída no coração da Floresta Amazônica."
        },
        {
            "question": "Qual cientista é mundialmente conhecido pela lei da gravidade e a maçã?",
            "options": ["Galileu Galilei", "Isaac Newton", "Albert Einstein", "Nikola Tesla"],
            "correct": 1,
            "tip": "Físico inglês que formulou as três leis do movimento."
        },
        {
            "question": "Em que país nasceu o compositor Wolfgang Amadeus Mozart?",
            "options": ["Alemanha", "Áustria", "Suíça", "Polônia"],
            "correct": 1,
            "tip": "Nasceu na bela cidade de Salzburgo."
        },
        {
            "question": "Qual animal invertebrado marinho possui três corações e sangue azul?",
            "options": ["Polvo", "Água-viva", "Estrela-do-mar", "Lagosta"],
            "correct": 0,
            "tip": "Possui oito tentáculos e é muito inteligente."
        },
        {
            "question": "Quantos fusos horários existem no território nacional do Brasil?",
            "options": ["2", "3", "4", "5"],
            "correct": 2,
            "tip": "De Fernando de Noronha até o Acre, são quatro fusos."
        },
        {
            "question": "Qual é o processo pelo qual os anfíbios sofrem para se tornar adultos?",
            "options": ["Mitose", "Metamorfose", "Simbiose", "Fotólise"],
            "correct": 1,
            "tip": "A transformação da fase de girino em sapo."
        },
        {
            "question": "Qual gás é o mais abundante na atmosfera do planeta Terra?",
            "options": ["Oxigênio", "Nitrogênio", "Gás Carbônico", "Argônio"],
            "correct": 1,
            "tip": "Representa cerca de 78% de todo o ar que respiramos."
        },
        {
            "question": "Quem foi o primeiro presidente da República dos Estados Unidos?",
            "options": ["Abraham Lincoln", "George Washington", "Thomas Jefferson", "Benjamin Franklin"],
            "correct": 1,
            "tip": "Seu rosto estampa a nota de um dólar e dá nome à capital americana."
        },
        {
            "question": "Qual é a vitamina sintetizada pelo corpo humano ao tomar sol?",
            "options": ["Vitamina A", "Vitamina C", "Vitamina D", "Vitamina K"],
            "correct": 2,
            "tip": "Fundamental para a absorção de cálcio e fixação nos ossos."
        }
    ],

    # =========================================================================
    # FAIXA 2: NÍVEL 11 A 15 (R$ 100.000 A R$ 500.000) - DIFÍCEIS (20 Perguntas)
    # =========================================================================
    [
        {
            "question": "Qual é o menor país soberano do mundo em extensão territorial?",
            "options": ["Mônaco", "Vaticano", "San Marino", "Liechtenstein"],
            "correct": 1,
            "tip": "Fica encravado dentro dos limites da cidade de Roma."
        },
        {
            "question": "Em que ano a humanidade pisou na Lua pela primeira vez?",
            "options": ["1965", "1969", "1972", "1959"],
            "correct": 1,
            "tip": "Ano da missão Apollo 11 com Neil Armstrong."
        },
        {
            "question": "Qual é o nome da camada de gás que protege a Terra dos raios ultravioleta?",
            "options": ["Camada de Metano", "Camada de Ozônio", "Camada de Argônio", "Estratosfera Solar"],
            "correct": 1,
            "tip": "Gás formado por moléculas de três átomos de oxigênio (O3)."
        },
        {
            "question": "Qual país possui o maior número de ilhas marítimas e lacustres do mundo?",
            "options": ["Indonésia", "Filipinas", "Suécia", "Canadá"],
            "correct": 2,
            "tip": "País nórdico escandinavo que conta com mais de 260 mil ilhas."
        },
        {
            "question": "Qual cientista publicou a Teoria da Relatividade Geral em 1915?",
            "options": ["Isaac Newton", "Albert Einstein", "Niels Bohr", "Max Planck"],
            "correct": 1,
            "tip": "Gênio da física teórica que previu as lentes gravitacionais e ondas de espaço-tempo."
        },
        {
            "question": "Qual é a velocidade exata aproximada da propagação da luz no vácuo?",
            "options": ["150.000 km/s", "300.000 km/s", "450.000 km/s", "1.000.000 km/s"],
            "correct": 1,
            "tip": "Precisamente 299.792 km por segundo."
        },
        {
            "question": "Qual é o rio mais longo e com maior volume de vazão de água do mundo?",
            "options": ["Rio Nilo", "Rio Amazonas", "Rio Yangtzé", "Rio Mississippi"],
            "correct": 1,
            "tip": "Nasce na cordilheira peruana e deságua no Oceano Atlântico."
        },
        {
            "question": "Em que cidade europeia foi assinado o Tratado de 1919 que encerrou a Primeira Guerra?",
            "options": ["Genebra", "Versalhes", "Londres", "Berlim"],
            "correct": 1,
            "tip": "Assinado no monumental palácio dos reis franceses, próximo a Paris."
        },
        {
            "question": "Qual é a cidade habitada mais alta do mundo, localizada no Peru a mais de 5.000m?",
            "options": ["La Paz", "La Rinconada", "Potosí", "Cusco"],
            "correct": 1,
            "tip": "Uma vila mineradora nos Andes peruanos situada a 5.100 metros de altitude."
        },
        {
            "question": "Qual elemento químico tem o ponto de fusão mais elevado entre todos os metais?",
            "options": ["Titânio", "Tungstênio", "Platina", "Ósmio"],
            "correct": 1,
            "tip": "Símbolo W, funde a mais de 3.400°C e era usado em filamentos de lâmpadas incandescentes."
        },
        {
            "question": "Qual filósofo grego foi mestre de Alexandre, o Grande?",
            "options": ["Sócrates", "Platão", "Aristóteles", "Pitágoras"],
            "correct": 2,
            "tip": "Discípulo de Platão e fundador do Liceu de Atenas."
        },
        {
            "question": "Quantos dentes compõem a dentição permanente completa de um adulto humano?",
            "options": ["28", "30", "32", "36"],
            "correct": 2,
            "tip": "Contando com os quatro terceiros molares, conhecidos como dentes do siso."
        },
        {
            "question": "Qual foi o primeiro elemento químico artificialmente criado em laboratório?",
            "options": ["Tecnécio", "Plutônio", "Urânio", "Frâncio"],
            "correct": 0,
            "tip": "Seu próprio nome deriva da palavra grega para 'artificial'."
        },
        {
            "question": "Em que ano ocorreu a queda do Muro de Berlim?",
            "options": ["1985", "1987", "1989", "1991"],
            "correct": 2,
            "tip": "Aconteceu em novembro de 1989, marco do fim da Guerra Fria."
        },
        {
            "question": "Qual é o estreito marítimo natural que separa a Europa do continente africano?",
            "options": ["Estreito de Bósforo", "Estreito de Gibraltar", "Estreito de Ormuz", "Estreito de Magalhães"],
            "correct": 1,
            "tip": "Fica entre a Espanha e o Marrocos, unindo o Atlântico ao Mar Mediterrâneo."
        },
        {
            "question": "Qual escritor francês é o autor da clássica obra 'Os Miseráveis'?",
            "options": ["Gustave Flaubert", "Victor Hugo", "Émile Zola", "Alexandre Dumas"],
            "correct": 1,
            "tip": "Grande dramaturgo e poeta que também escreveu 'O Corcunda de Notre-Dame'."
        },
        {
            "question": "Quantos minutos aproximadamente a luz do Sol leva para alcançar a Terra?",
            "options": ["4 minutos", "8 minutos", "15 minutos", "60 minutos"],
            "correct": 1,
            "tip": "Cerca de 500 segundos, ou 8 minutos e 20 segundos para percorrer 150 milhões de km."
        },
        {
            "question": "Qual é a capital oficial do Canadá?",
            "options": ["Toronto", "Montreal", "Ottawa", "Vancouver"],
            "correct": 2,
            "tip": "Não é a maior cidade, mas sim a sede do parlamento na província de Ontário."
        },
        {
            "question": "Qual é a partícula subatômica com carga elétrica negativa?",
            "options": ["Próton", "Nêutron", "Elétron", "Quark"],
            "correct": 2,
            "tip": "Orbita ao redor do núcleo atômico e forma as correntes elétricas."
        },
        {
            "question": "Qual civilização antiga construiu a impressionante cidade de Machu Picchu?",
            "options": ["Astecas", "Maias", "Incas", "Olmecas"],
            "correct": 2,
            "tip": "Povo andino do Peru cujo império tinha como capital a cidade de Cusco."
        }
    ],

    # =========================================================================
    # FAIXA 3: PERGUNTA DE 1 MILHÃO (NÍVEL 16) - ULTRA DESAFIADORAS (15 Perguntas)
    # =========================================================================
    [
        {
            "question": "Qual é o único mamífero no planeta capaz de voar ativamente com asas próprias?",
            "options": ["Esquilo-voador", "Morcego", "Lêmure-voador", "Petaúro-do-açúcar"],
            "correct": 1,
            "tip": "Outros mamíferos apenas planam; este possui membranas musculares que batem voo sustentado."
        },
        {
            "question": "Qual é o ponto mais alto do relevo brasileiro, com 2.995 metros de altitude?",
            "options": ["Pico da Neblina", "Pico da Bandeira", "Monte Roraima", "Pedra da Mina"],
            "correct": 0,
            "tip": "Localizado na Serra do Imeri, no estado do Amazonas, próximo à fronteira com a Venezuela."
        },
        {
            "question": "Em que data exata foi proclamada a República Federativa do Brasil?",
            "options": ["7 de setembro de 1822", "13 de maio de 1888", "15 de novembro de 1889", "21 de abril de 1891"],
            "correct": 2,
            "tip": "Liderada pelo Marechal Deodoro da Fonseca na Praça da Aclamação no Rio de Janeiro."
        },
        {
            "question": "Qual é a cidade mais antiga continuamente habitada do mundo segundo historiadores?",
            "options": ["Damasco", "Jericó", "Atenas", "Babilônia"],
            "correct": 1,
            "tip": "Localizada na Cisjordânia, com vestígios arqueológicos de assentamento de mais de 11.000 anos."
        },
        {
            "question": "Qual elemento químico possui o símbolo 'Sb' na tabela periódica?",
            "options": ["Estrôncio", "Antimônio", "Samário", "Escândio"],
            "correct": 1,
            "tip": "Vem do latim clássico 'Stibium', usado desde a antiguidade em cosméticos e ligas."
        },
        {
            "question": "Qual foi a primeira mulher a ser laureada com o Prêmio Nobel na história?",
            "options": ["Marie Curie", "Rosalind Franklin", "Mother Teresa", "Ada Lovelace"],
            "correct": 0,
            "tip": "Física e química que descobriu os elementos Polônio e Rádio e ganhou dois prêmios Nobel."
        },
        {
            "question": "Em que ano a corte imperial portuguesa de Dom João VI desembarcou no Brasil?",
            "options": ["1789", "1808", "1822", "1831"],
            "correct": 1,
            "tip": "Fugindo das tropas de Napoleão Bonaparte, aportaram em Salvador e depois no Rio de Janeiro."
        },
        {
            "question": "Qual é a maior estrutura viva do planeta Terra, visível inclusive do espaço?",
            "options": ["Floresta Amazônica", "Grande Barreira de Corais", "Taiga Siberiana", "Pantanal Matogrossense"],
            "correct": 1,
            "tip": "Estende-se por mais de 2.300 km ao longo da costa nordeste da Austrália."
        },
        {
            "question": "Qual constelação abriga a estrela 'Sirius', a mais brilhante do céu noturno visível?",
            "options": ["Cão Maior", "Órion", "Touro", "Centauro"],
            "correct": 0,
            "tip": "Canis Major, que representa o cão caçador leal que acompanha Órion."
        },
        {
            "question": "Quantos corações possui uma lula-gigante que habita as fossas abissais oceânicas?",
            "options": ["1", "2", "3", "4"],
            "correct": 2,
            "tip": "Assim como o polvo, possui dois corações branquiais e um coração sistêmico principal."
        },
        {
            "question": "Qual físico propôs a equação que descreve o princípio da incerteza na mecânica quântica?",
            "options": ["Werner Heisenberg", "Erwin Schrödinger", "Enrico Fermi", "Paul Dirac"],
            "correct": 0,
            "tip": "Afirma ser impossível determinar simultaneamente a posição e a velocidade de uma partícula."
        },
        {
            "question": "Em que museu parisiense fica abrigada a famosa escultura clássica da 'Vênus de Milo'?",
            "options": ["Museu do Louvre", "Musée d'Orsay", "Centro Pompidou", "Museu Rodin"],
            "correct": 0,
            "tip": "O mesmo museu da Mona Lisa, no coração de Paris."
        },
        {
            "question": "Qual tratado assinado em 1494 dividiu as terras do 'Novo Mundo' entre Portugal e Espanha?",
            "options": ["Tratado de Utrecht", "Tratado de Tordesilhas", "Tratado de Madri", "Tratado de Petrópolis"],
            "correct": 1,
            "tip": "Estabeleceu um meridiano a 370 léguas a oeste das ilhas de Cabo Verde."
        },
        {
            "question": "Qual é o único planeta do Sistema Solar cujo eixo de rotação é inclinado em quase 98 graus?",
            "options": ["Saturno", "Urano", "Netuno", "Júpiter"],
            "correct": 1,
            "tip": "Gira praticamente 'deitado' em sua órbita ao redor do Sol."
        },
        {
            "question": "Qual foi a primeira linguagem de programação de alto nível amplamente adotada, criada em 1957?",
            "options": ["COBOL", "FORTRAN", "Assembly", "C"],
            "correct": 1,
            "tip": "Criada pela IBM para cálculos científicos (Formula Translation)."
        }
    ]
]

    def _init_millionaire(self) -> Dict[str, Any]:
        # Abastece perguntas em segundo plano e mescla com banco persistente
        if hasattr(self, "millionaire_bank"):
            self.millionaire_bank.trigger_background_replenish(self.MILLIONAIRE_QUESTIONS)
            q_easy = self.millionaire_bank.get_tier_pool(self.MILLIONAIRE_QUESTIONS[0], 0)
            q_med = self.millionaire_bank.get_tier_pool(self.MILLIONAIRE_QUESTIONS[1], 1)
            q_hard = self.millionaire_bank.get_tier_pool(self.MILLIONAIRE_QUESTIONS[2], 2)
            q_mil = self.millionaire_bank.get_tier_pool(self.MILLIONAIRE_QUESTIONS[3], 3)
        else:
            q_easy = list(self.MILLIONAIRE_QUESTIONS[0])
            q_med = list(self.MILLIONAIRE_QUESTIONS[1])
            q_hard = list(self.MILLIONAIRE_QUESTIONS[2])
            q_mil = list(self.MILLIONAIRE_QUESTIONS[3])

        random.shuffle(q_easy)
        random.shuffle(q_med)
        random.shuffle(q_hard)
        random.shuffle(q_mil)

        selected_questions = q_easy[:5] + q_med[:5] + q_hard[:5] + [random.choice(q_mil)]

        # Registra perguntas selecionadas no banco histórico para evitar repetição nas próximas partidas
        if hasattr(self, "millionaire_bank"):
            for sel_q in selected_questions:
                self.millionaire_bank.mark_question_as_used(sel_q.get("question", ""))

        state = {
            "game_type": "millionaire",
            "status": "playing",
            "action_seq": 0,
            "last_event": None,
            "current_tier": 0,
            "current_prize": self.MILLIONAIRE_PRIZES[0],
            "current_prize_formatted": f"R$ {self.MILLIONAIRE_PRIZES[0]:,}".replace(",", "."),
            "prizes": self.MILLIONAIRE_PRIZES,
            "lifelines": {
                "cards": True,
                "audience": True,
                "skip": 1
            },
            "eliminated_options": [],
            "questions": selected_questions,
            "current_question": selected_questions[0],
            "winner": None,
            "prize_won": 0,
            "log": ["Show do Milhão iniciado! Valendo R$ 1.000 na primeira pergunta."],
        }
        return state

    async def _act_millionaire(self, state: Dict[str, Any], action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if state.get("status") == "finished":
            return {"success": False, "error": "O jogo já terminou. Inicie uma nova partida!"}

        if hasattr(self.service, "is_speaking") and self.service.is_speaking():
            return {"success": False, "error": "Aguarde o robô terminar de falar para responder!"}

        seq = self._next_seq(state)
        curr_tier = state["current_tier"]
        q = state["current_question"]
        correct_idx = q["correct"]
        prizes = state["prizes"]
        curr_val = prizes[curr_tier]
        curr_val_fmt = f"R$ {curr_val:,}".replace(",", ".")

        # AÇÃO 1: RESPONDER UMA ALTERNATIVA (answer)
        if action == "answer":
            chosen = int(payload.get("option_index", -1))
            if chosen < 0 or chosen > 3:
                return {"success": False, "error": "Alternativa inválida."}
            if chosen in state.get("eliminated_options", []):
                return {"success": False, "error": "Essa alternativa já foi eliminada!"}

            letter = ["A", "B", "C", "D"][chosen]
            chosen_txt = q["options"][chosen]

            # RESPOSTA CORRETA!
            if chosen == correct_idx:
                next_tier = curr_tier + 1
                state["prize_won"] = curr_val

                # ACERTOU O 1 MILHÃO!
                if next_tier >= len(prizes):
                    state["status"] = "finished"
                    state["winner"] = "user"
                    state["prize_won"] = 1000000
                    unlocked = await self._reward_play(
                        fun_gain=50,
                        bond_gain=15,
                        botcoins_gain=100,
                        achievement_id="millionaire_champ",
                        game_finished=True,
                        user_won=True
                    )
                    await self.service.send_to_robot({"action": "expression", "idle_type": 22, "emotion": "happy", "duration_ms": 4000}, fallback_emotion="happy")
                    speech = "Certa resposta! PARABÉNS! Você acertou a pergunta final e ganhou UM MILHÃO DE REAIS! Você é um verdadeiro gênio!"
                    state["log"].insert(0, f"🎉 CAMPEÃO DO SHOW DO MILHÃO! Resposta {letter} correta! Prêmio: R$ 1.000.000!")
                    evt = {"seq": seq, "action": "answer", "result": "correct", "chosen": chosen, "letter": letter, "won_million": True, "prize": 1000000}
                    state["last_event"] = evt
                    return {"success": True, "speech": speech, "unlocked": unlocked}

                # Avança para a próxima pergunta
                state["current_tier"] = next_tier
                next_val = prizes[next_tier]
                state["current_prize"] = next_val
                state["current_prize_formatted"] = f"R$ {next_val:,}".replace(",", ".")
                state["current_question"] = state["questions"][next_tier]
                state["eliminated_options"] = []

                unlocked = await self._reward_play(fun_gain=3, bond_gain=1, botcoins_gain=2)
                await self.service.send_to_robot({"action": "expression", "idle_type": 10, "emotion": "happy", "duration_ms": 2000}, fallback_emotion="happy")

                nxt_q = state["current_question"]
                speech = f"Certa resposta! Você garantiu {curr_val_fmt}! Próxima pergunta valendo {state['current_prize_formatted']}: {nxt_q['question']}. Alternativa A: {nxt_q['options'][0]}. B: {nxt_q['options'][1]}. C: {nxt_q['options'][2]}. D: {nxt_q['options'][3]}."
                state["log"].insert(0, f"✅ Certa resposta ({letter})! Ganhou {curr_val_fmt}. Próxima valendo {state['current_prize_formatted']}.")
                evt = {"seq": seq, "action": "answer", "result": "correct", "chosen": chosen, "letter": letter, "won_tier": curr_tier, "next_tier": next_tier}
                state["last_event"] = evt
                return {"success": True, "speech": speech, "unlocked": unlocked}

            # RESPOSTA ERRADA!
            else:
                correct_letter = ["A", "B", "C", "D"][correct_idx]
                correct_txt = q["options"][correct_idx]
                state["status"] = "finished"
                state["winner"] = "robot"

                # Se errar, perde metade do que acumulou
                lost_prize = state["prize_won"] // 2
                state["prize_won"] = lost_prize
                lost_fmt = f"R$ {lost_prize:,}".replace(",", ".")

                unlocked = await self._reward_play(fun_gain=2, bond_gain=1, game_finished=True, user_won=False)
                await self.service.send_to_robot({"action": "expression", "idle_type": 13, "emotion": "sad", "duration_ms": 3000}, fallback_emotion="sad")

                speech = f"Que pena, você errou! Você escolheu a letra {letter}, mas a resposta certa era a letra {correct_letter}: {correct_txt}. Você leva pra casa {lost_fmt}!"
                state["log"].insert(0, f"❌ Errou! Escolheu {letter}, mas a correta era {correct_letter} ({correct_txt}). Você ficou com {lost_fmt}.")
                evt = {"seq": seq, "action": "answer", "result": "wrong", "chosen": chosen, "letter": letter, "correct_letter": correct_letter, "correct_idx": correct_idx, "prize": lost_prize}
                state["last_event"] = evt
                return {"success": True, "speech": speech, "unlocked": unlocked}

        # AÇÃO 2: PARAR / DESISTIR (stop)
        elif action == "stop":
            stop_prize = state.get("prize_won", 0)
            if stop_prize == 0:
                stop_prize = 500
            stop_fmt = f"R$ {stop_prize:,}".replace(",", ".")
            state["status"] = "finished"
            state["winner"] = "user"
            state["prize_won"] = stop_prize

            coins_bonus = max(5, stop_prize // 20000)
            unlocked = await self._reward_play(fun_gain=10, bond_gain=3, botcoins_gain=coins_bonus, game_finished=True, user_won=True)
            await self.service.send_to_robot({"action": "expression", "idle_type": 20, "emotion": "happy", "duration_ms": 2500}, fallback_emotion="happy")

            speech = f"Parou, parou! Decisão inteligente! Você garantiu {stop_fmt} no bolso e não arriscou perder! Muito bem jogado!"
            state["log"].insert(0, f"🛑 Parou o jogo! Garantiu o prêmio de {stop_fmt}.")
            evt = {"seq": seq, "action": "stop", "prize": stop_prize}
            state["last_event"] = evt
            return {"success": True, "speech": speech, "unlocked": unlocked}

        # AÇÃO 3: AJUDA DAS CARTAS (use_cards)
        elif action == "use_cards":
            if not state["lifelines"].get("cards"):
                return {"success": False, "error": "Você já usou a ajuda das cartas!"}

            state["lifelines"]["cards"] = False
            num_to_eliminate = random.choice([1, 2, 2, 3])
            wrong_indices = [i for i in range(4) if i != correct_idx and i not in state.get("eliminated_options", [])]
            random.shuffle(wrong_indices)
            eliminated = wrong_indices[:num_to_eliminate]
            state["eliminated_options"].extend(eliminated)

            letters = [["A", "B", "C", "D"][i] for i in eliminated]
            letters_str = ", ".join(letters)

            speech = f"As cartas eliminaram {len(eliminated)} alternativas erradas: letra {letters_str}! Agora ficou bem mais fácil!"
            state["log"].insert(0, f"🃏 Cartas usadas! Eliminadas as opções: {letters_str}.")
            evt = {"seq": seq, "action": "use_cards", "eliminated": eliminated, "letters": letters}
            state["last_event"] = evt
            return {"success": True, "speech": speech}

        # AÇÃO 4: DICA DO ROBÔ / UNIVERSITÁRIOS (use_audience)
        elif action == "use_audience":
            if not state["lifelines"].get("audience"):
                return {"success": False, "error": "Você já usou a dica dos Universitários/Robô!"}

            state["lifelines"]["audience"] = False
            tip = q.get("tip", "Preste bastante atenção no enunciado!")
            correct_letter = ["A", "B", "C", "D"][correct_idx]

            speech = f"Minha dica de robô é a seguinte: {tip}. Tenho quase certeza que tem a ver com a letra {correct_letter}!"
            state["log"].insert(0, f'🤖 Dica do Robô: "{tip}"')
            evt = {"seq": seq, "action": "use_audience", "tip": tip, "suggested_letter": correct_letter}
            state["last_event"] = evt
            return {"success": True, "speech": speech}

        # AÇÃO 5: PULAR PERGUNTA (use_skip)
        elif action == "use_skip":
            skips = state["lifelines"].get("skip", 0)
            if skips <= 0:
                return {"success": False, "error": "Você não tem mais pulos disponíveis!"}

            state["lifelines"]["skip"] = skips - 1
            tier_cat = min(2, curr_tier // 5)
            tier_pool = self.millionaire_bank.get_tier_pool(self.MILLIONAIRE_QUESTIONS[tier_cat], tier_cat) if hasattr(self, "millionaire_bank") else self.MILLIONAIRE_QUESTIONS[tier_cat]
            pool = [item for item in tier_pool if item["question"] != q["question"]]
            new_q = random.choice(pool) if pool else q
            state["current_question"] = new_q
            state["eliminated_options"] = []

            speech = f"Pergunta pulada! Nova pergunta valendo {curr_val_fmt}: {new_q['question']}. A: {new_q['options'][0]}. B: {new_q['options'][1]}. C: {new_q['options'][2]}. D: {new_q['options'][3]}."
            state["log"].insert(0, f"⏭️ Pergunta pulada! Nova pergunta em jogo valendo {curr_val_fmt}.")
            evt = {"seq": seq, "action": "use_skip"}
            state["last_event"] = evt
            return {"success": True, "speech": speech}

        else:
            return {"success": False, "error": f"Ação desconhecida: {action}"}
