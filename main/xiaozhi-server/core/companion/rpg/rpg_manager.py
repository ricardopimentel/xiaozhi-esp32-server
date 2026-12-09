import re
import time
import random
import asyncio
from typing import Dict, Any, Optional, List
from config.logger import setup_logging
from .models import (
    CampaignState,
    CampaignStatus,
    TurnPhase,
    CampaignStore,
    PRESET_RPG_THEMES,
)
from .llm_clients import GroqMasterClient, GeminiCompanionClient

TAG = "RPGSessionManager"
logger = setup_logging()

ROLL_D20_PATTERN = re.compile(r"<\s*ROLL_D20(?:\s*:[^>]*)?\s*>", re.IGNORECASE)

VOICE_PASS_PHRASES = (
    "passo a vez",
    "passar a vez",
    "passa a vez",
    "sua vez luquinhas",
    "vai luquinhas",
    "joga por mim",
    "aja luquinhas",
    "turno do robo",
    "turno do robô",
)

VOICE_QUIT_PHRASES = (
    "salvar e sair",
    "salva e sai",
    "pausar jogo",
    "pausar aventura",
    "pausar campanha",
    "encerrar rpg",
    "sair do rpg",
)


class RPGSessionManager:
    """Orquestrador central do jogo AI RPG (Mestre Groq + Companheiro Gemini + ESP32 + PWA)."""

    def __init__(self, companion_service, data_dir: str):
        self.service = companion_service
        self.data_dir = data_dir
        self.store = CampaignStore(data_dir)
        self.groq_master = GroqMasterClient(data_dir)
        self.gemini_companion = GeminiCompanionClient(data_dir, fallback_groq=self.groq_master)
        self.active_sessions: Dict[str, CampaignState] = {}
        self._locks: Dict[str, asyncio.Lock] = {}
        self._summarizing_ids: set = set()
        self.last_rpg_activity_time: float = 0.0

    def _get_lock(self, user_id: str) -> asyncio.Lock:
        uid = user_id or "u_admin"
        if uid not in self._locks:
            self._locks[uid] = asyncio.Lock()
        return self._locks[uid]

    def has_active_session(self, user_id: Optional[str] = None) -> bool:
        if user_id:
            sess = self.active_sessions.get(user_id)
            return bool(sess and sess.status == CampaignStatus.ACTIVE.value)
        return any(s.status == CampaignStatus.ACTIVE.value for s in self.active_sessions.values())

    def get_active_Owner_uid(self) -> Optional[str]:
        for uid, sess in self.active_sessions.items():
            if sess.status == CampaignStatus.ACTIVE.value:
                return uid
        return None

    def get_state_for_user(self, user_id: str) -> Dict[str, Any]:
        uid = user_id or "u_admin"
        active = self.active_sessions.get(uid)
        return {
            "active_campaign": active.to_public_dict() if active else None,
            "saved_campaigns": self.store.list_for_user(uid),
            "themes": list(PRESET_RPG_THEMES.values()),
        }

    async def _broadcast_rpg_state(self, user_id: str, extra: Optional[Dict[str, Any]] = None):
        uid = user_id or "u_admin"
        active = self.active_sessions.get(uid)
        payload: Dict[str, Any] = {
            "event": "rpg_update",
            "user_id": uid,
            "active_campaign": active.to_public_dict() if active else None,
            "saved_campaigns": self.store.list_for_user(uid),
        }
        if extra:
            payload.update(extra)
        await self.service.send_to_user_ws(uid, payload)

    def _build_master_messages(
        self,
        campaign: CampaignState,
        allow_dice: bool = True,
        extra_instruction: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        sys_prompt = self.groq_master.build_gm_system_prompt(campaign, allow_dice=allow_dice)
        msgs: List[Dict[str, str]] = [{"role": "system", "content": sys_prompt}]

        for item in campaign.recent_history[-10:]:
            spk = item.get("speaker")
            spk_name = item.get("speaker_name") or spk
            content = str(item.get("content") or "").strip()
            if not content:
                continue
            if spk == "gm":
                msgs.append({"role": "assistant", "content": content})
            elif spk == "companion":
                msgs.append({"role": "user", "content": f"[Companheiro {spk_name}]: {content}"})
            elif spk == "player":
                msgs.append({"role": "user", "content": f"[Jogador {spk_name}]: {content}"})
            else:
                msgs.append({"role": "user", "content": f"[Sistema]: {content}"})

        if extra_instruction:
            msgs.append({"role": "user", "content": f"[INSTRUÇÃO DO SISTEMA]: {extra_instruction}"})

        return msgs

    async def start_new_campaign(
        self,
        user_id: str,
        speaker_name: str,
        theme_id: str = "medieval",
        title: str = "",
        custom_world: str = "",
        hero_name: str = "",
        hero_class: str = "",
        hero_backstory: str = "",
        hero_skills: str = "",
    ) -> Dict[str, Any]:
        uid = user_id or "u_admin"
        lock = self._get_lock(uid)
        async with lock:
            self.last_rpg_activity_time = time.time()
            preset = PRESET_RPG_THEMES.get(theme_id) or PRESET_RPG_THEMES["medieval"]
            world_ctx = (custom_world or "").strip() or preset["world_context"]
            clean_hero = (hero_name or speaker_name or "Aventureiro").strip()[:32]
            clean_class = (hero_class or preset["default_class"]).strip()[:40]
            clean_bg = (hero_backstory or "Líder destemido em busca de glória e descobertas.").strip()[:3000]
            clean_skills = (hero_skills or "Perícias de combate, percepção tática e sobrevivência.").strip()[:1500]
            camp_title = (title or f"{preset['emoji']} {preset['name']}").strip()[:60]

            prof = self.service.get_profile(user_id=uid)
            pet_name = str(prof.get("pet_name") or "Luquinhas").strip()

            player_sheet = {
                "name": clean_hero,
                "archetype": clean_class,
                "level": 1,
                "hp": 20,
                "max_hp": 20,
                "special_skills": clean_skills,
                "inventory": ["Mochila de Viagem", "Cantil", "Insígnia de Líder"],
                "background": clean_bg,
            }

            campaign = CampaignState(
                user_id=uid,
                title=camp_title,
                theme=theme_id,
                status=CampaignStatus.CREATION.value,
                turn_phase=TurnPhase.CREATION.value,
                player_sheet=player_sheet,
                world_context=world_ctx,
            )
            self.active_sessions[uid] = campaign
            await self._broadcast_rpg_state(uid, {"status_hint": f"Gerando ficha de {pet_name} via Gemini..."})

            # Gemini cria a ficha personalizada do companheiro (raça/classe livres: elfo, animal, humano, etc.)
            comp_sheet = await self.gemini_companion.generate_companion_sheet(
                pet_name=pet_name,
                world_context=world_ctx,
                player_sheet=player_sheet,
                theme=theme_id,
            )
            campaign.companion_sheet = comp_sheet
            campaign.status = CampaignStatus.ACTIVE.value
            campaign.turn_phase = TurnPhase.GM_TURN.value
            campaign.action_seq += 1
            await self._broadcast_rpg_state(uid, {"status_hint": "O Mestre está preparando a cena inicial..."})

            # Incrementa estatísticas de partidas jogadas
            prof["counters"]["games_played"] = int(prof["counters"].get("games_played", 0)) + 1
            self.service.save_profile(prof, user_id=uid)
            self.service._update_cached_robot_state(fun_gain=8, bond_gain=2)

            # 1. O Mestre introduz a cena no App/crônica
            gm_intro_text = await self._execute_gm_turn(
                campaign=campaign,
                allow_dice=False,
                actor_label=clean_hero,
                extra_instruction=(
                    "Inicie a campanha apresentando o cenário inicial de forma atmosférica e vibrante. "
                    f"Apresente {clean_hero} e seu companheiro {pet_name} diante de um primeiro desafio ou mistério imediato, "
                    "e pergunte o que farão agora."
                ),
                return_narration=True,
            )

            # Transita diretamente para o turno do Jogador humano (Luquinhas é NPC silencioso)
            campaign.turn_phase = TurnPhase.PLAYER_TURN.value
            campaign.action_seq += 1
            self.store.save(campaign)
            await self._broadcast_rpg_state(uid, {"status_hint": f"Sua vez de agir, {clean_hero}!"})

            return {
                "success": True,
                **self.get_state_for_user(uid),
            }

    async def load_campaign(self, user_id: str, campaign_id: str) -> Dict[str, Any]:
        uid = user_id or "u_admin"
        lock = self._get_lock(uid)
        async with lock:
            self.last_rpg_activity_time = time.time()
            loaded = self.store.load(campaign_id)
            if not loaded:
                return {"success": False, "error": "Campanha salva não encontrada."}

            loaded.status = CampaignStatus.ACTIVE.value
            loaded.turn_phase = TurnPhase.GM_TURN.value
            loaded.action_seq += 1
            self.active_sessions[uid] = loaded

            await self._broadcast_rpg_state(uid, {"status_hint": "O Mestre está recapitulando sua jornada..."})

            hero_label = (loaded.player_sheet or {}).get("name", "Aventureiro")
            gm_recap = await self._execute_gm_turn(
                campaign=loaded,
                allow_dice=False,
                actor_label=hero_label,
                extra_instruction=(
                    "Inicie a sessão resumindo dramaticamente onde os aventureiros pararam "
                    "com base no resumo e histórico recente, e pergunte o que farão agora."
                ),
                return_narration=True,
            )

            # Transita diretamente para o turno do Jogador humano (Luquinhas é NPC silencioso)
            loaded.turn_phase = TurnPhase.PLAYER_TURN.value
            loaded.action_seq += 1
            self.store.save(loaded)
            await self._broadcast_rpg_state(uid, {"status_hint": f"Sua vez de agir, {hero_label}!"})

            return {
                "success": True,
                **self.get_state_for_user(uid),
            }

    def _is_companion_called(self, text: str, comp_name: str) -> bool:
        """Verifica se o jogador se dirigiu DIRETAMENTE ao Luquinhas (ele é NPC sem vez própria)."""
        if not text:
            return False
        clean = text.lower().strip()
        comp = (comp_name or "Luquinhas").lower().strip()

        # 1. Nome do companheiro explicitamente citado (ex: "luquinhas", "luquinha", ou nome da ficha)
        base_name = comp.rstrip("s")
        if re.search(rf"\b{re.escape(base_name)}(?:s)?\b", clean):
            return True

        # 2. Referência direta ao robô ou ao companheiro em vocativo/pergunta direta
        direct_npc_calls = [
            r"\brob[oô]\b",
            r"\bcompanheiro\s*[,:]",
            r"\b(?:ei|fala|pergunto\s+(?:ao?|para)|chamo\s+o?|peço\s+ajuda\s+ao?)\s+companheiro\b",
            r"\bcom\s+o\s+companheiro\b",
        ]
        for pat in direct_npc_calls:
            if re.search(pat, clean):
                return True

        return False

    async def handle_player_input(
        self,
        user_id: str,
        text: str,
        source: str = "app",
    ) -> Dict[str, Any]:
        uid = user_id or "u_admin"
        clean_text = (text or "").strip()
        if not clean_text:
            return {"success": False, "error": "Digite ou fale uma ação para o seu personagem."}

        norm_lower = re.sub(r"\s+", " ", clean_text.lower())
        if any(p in norm_lower for p in VOICE_QUIT_PHRASES):
            return await self.save_and_quit(uid)

        # Frases explícitas em que o jogador pede a ajuda ou opinião do companheiro por voz
        ask_companion_phrases = (
            "sua vez luquinhas",
            "vai luquinhas",
            "aja luquinhas",
            "fala luquinhas",
            "ajuda luquinhas",
            "sua vez robo",
            "sua vez robô",
            "fala robo",
            "fala robô",
            "ajuda robo",
            "ajuda robô",
        )
        if any(p in norm_lower for p in ask_companion_phrases):
            return await self.handle_pass_turn(uid)

        # Se o jogador disser "passo a vez" ou "não faço nada", ele apenas aguarda sem agir (Luquinhas NÃO fala!)
        pass_action_phrases = (
            "passo a vez",
            "passar a vez",
            "passa a vez",
            "não faço nada",
            "nao faco nada",
            "fico parado",
            "apenas observo",
            "passo meu turno",
            "passar o turno",
        )
        if any(p == norm_lower or norm_lower.startswith(p) for p in pass_action_phrases):
            clean_text = "Passo a minha vez. Fico apenas observando a situação sem tomar nenhuma ação imediata."

        lock = self._get_lock(uid)
        async with lock:
            self.last_rpg_activity_time = time.time()
            campaign = self.active_sessions.get(uid)
            if not campaign or campaign.status != CampaignStatus.ACTIVE.value:
                return {"success": False, "error": "Nenhuma campanha ativa no momento."}

            if campaign.turn_phase != TurnPhase.PLAYER_TURN.value:
                return {"success": False, "error": "Aguarde a narração atual terminar antes de agir."}

            # Interrompe fala residual se o jogador já tomou sua decisão
            self.service.clear_speech_queue()

            player_name = (campaign.player_sheet or {}).get("name", "Jogador")
            comp_name = (campaign.companion_sheet or {}).get("name", "Luquinhas")
            now_ms = int(time.time() * 1000)
            entry = {
                "role": "user",
                "speaker": "player",
                "speaker_name": player_name,
                "content": clean_text,
                "source": source,
                "timestamp": now_ms,
            }
            campaign.recent_history.append(entry)
            campaign.display_log.append(entry)

            # Verifica se o jogador se dirigiu ou pediu ajuda explicitamente ao Luquinhas
            called_companion = self._is_companion_called(clean_text, comp_name)

            if called_companion:
                # O Jogador chamou o Luquinhas para pedir informação, ajuda na luta ou fuga
                campaign.turn_phase = TurnPhase.COMPANION_TURN.value
                campaign.action_seq += 1
                await self._broadcast_rpg_state(uid, {"status_hint": f"{comp_name} está respondendo ao seu chamado..."})

                # Luquinhas fala em 1ª pessoa no alto-falante com sua voz de companheiro
                comp_action = await self._execute_companion_turn(campaign, player_action=clean_text)

                # Mestre narra o desfecho da ação conjunta
                campaign.turn_phase = TurnPhase.GM_TURN.value
                campaign.action_seq += 1
                await self._broadcast_rpg_state(uid, {"status_hint": "O Mestre está avaliando as consequências..."})

                await self._execute_gm_turn(
                    campaign=campaign,
                    allow_dice=True,
                    actor_label=f"{player_name} & {comp_name}",
                )
            else:
                # Luquinhas NÃO foi chamado: fica apenas ouvindo atentamente sem interromper o turno!
                campaign.turn_phase = TurnPhase.GM_TURN.value
                campaign.action_seq += 1
                await self._broadcast_rpg_state(uid, {"status_hint": "O Mestre está narrando os acontecimentos..."})

                await self._execute_gm_turn(
                    campaign=campaign,
                    allow_dice=True,
                    actor_label=player_name,
                )

            # Transita estritamente de volta para PLAYER_TURN para a próxima rodada
            campaign.turn_phase = TurnPhase.PLAYER_TURN.value
            campaign.action_seq += 1
            self.store.save(campaign)
            await self._broadcast_rpg_state(uid, {"status_hint": f"Sua vez de agir, {player_name}!"})

            return {
                "success": True,
                **self.get_state_for_user(uid),
            }

    async def handle_pass_turn(self, user_id: str) -> Dict[str, Any]:
        """O jogador pede para o Luquinhas tomar a iniciativa nesta rodada."""
        uid = user_id or "u_admin"
        lock = self._get_lock(uid)
        async with lock:
            self.last_rpg_activity_time = time.time()
            campaign = self.active_sessions.get(uid)
            if not campaign or campaign.status != CampaignStatus.ACTIVE.value:
                return {"success": False, "error": "Nenhuma campanha ativa no momento."}

            if campaign.turn_phase != TurnPhase.PLAYER_TURN.value:
                return {"success": False, "error": "Só é possível passar a vez no seu turno."}

            self.service.clear_speech_queue()

            player_name = (campaign.player_sheet or {}).get("name", "Jogador")
            comp_name = (campaign.companion_sheet or {}).get("name", "Luquinhas")
            now_ms = int(time.time() * 1000)

            # Registra que o jogador pediu a ajuda/iniciativa do companheiro
            pass_entry = {
                "role": "user",
                "speaker": "player",
                "speaker_name": player_name,
                "content": f"[Pediu a ajuda e conselho de {comp_name} nesta situação]",
                "source": "app",
                "timestamp": now_ms,
            }
            campaign.recent_history.append(pass_entry)
            campaign.display_log.append(pass_entry)

            campaign.turn_phase = TurnPhase.COMPANION_TURN.value
            campaign.action_seq += 1
            await self._broadcast_rpg_state(uid, {"status_hint": f"{comp_name} está preparando uma resposta para você..."})

            comp_action = await self._execute_companion_turn(campaign, player_action="")

            campaign.turn_phase = TurnPhase.GM_TURN.value
            campaign.action_seq += 1
            await self._broadcast_rpg_state(uid, {"status_hint": "O Mestre está avaliando o apoio de Luquinhas..."})

            await self._execute_gm_turn(
                campaign=campaign,
                allow_dice=True,
                actor_label=comp_name,
            )

            campaign.turn_phase = TurnPhase.PLAYER_TURN.value
            campaign.action_seq += 1
            self.store.save(campaign)
            await self._broadcast_rpg_state(uid, {"status_hint": f"Sua vez de agir, {player_name}!"})

            return {
                "success": True,
                **self.get_state_for_user(uid),
            }

    async def _execute_companion_turn(self, campaign: CampaignState, player_action: str = "") -> str:
        """Executa o turno do robô acompanhante (Luquinhas via Gemini) com sua voz normal no robô."""
        uid = campaign.user_id or "u_admin"
        comp_name = (campaign.companion_sheet or {}).get("name", "Luquinhas")

        comp_action_text = await self.gemini_companion.generate_companion_turn(campaign, player_action=player_action)
        now_ms = int(time.time() * 1000)
        comp_entry = {
            "role": "user",
            "speaker": "companion",
            "speaker_name": comp_name,
            "content": comp_action_text,
            "timestamp": now_ms,
        }
        campaign.recent_history.append(comp_entry)
        campaign.display_log.append(comp_entry)
        campaign.action_seq += 1
        await self._broadcast_rpg_state(uid, {"status_hint": f"{comp_name} está falando no robô..."})

        # Luquinhas fala pelo robô com a SUA VOZ NORMAL e aguarda concluir
        await self.service.speak_rpg_speech(comp_action_text, voice_role="companion", wait_finish=True)
        return comp_action_text

    async def _execute_companion_intro(self, campaign: CampaignState, gm_intro: str = "") -> None:
        """Luquinhas dá as boas-vindas animado no robô ao iniciar/continuar a campanha."""
        uid = campaign.user_id or "u_admin"
        comp_name = (campaign.companion_sheet or {}).get("name", "Luquinhas")
        try:
            intro_text = await self.gemini_companion.generate_companion_intro(campaign, gm_intro=gm_intro)
            now_ms = int(time.time() * 1000)
            comp_entry = {
                "role": "user",
                "speaker": "companion",
                "speaker_name": comp_name,
                "content": intro_text,
                "timestamp": now_ms,
            }
            campaign.recent_history.append(comp_entry)
            campaign.display_log.append(comp_entry)
            campaign.action_seq += 1
            await self._broadcast_rpg_state(uid, {"status_hint": f"{comp_name} está pronto no robô!"})
            await self.service.speak_rpg_speech(intro_text, voice_role="companion", wait_finish=True)
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro na introdução de {comp_name}: {e}")

    async def _execute_gm_turn(
        self,
        campaign: CampaignState,
        allow_dice: bool = True,
        actor_label: str = "Aventureiro",
        extra_instruction: Optional[str] = None,
        return_narration: bool = False,
    ) -> Optional[str]:
        uid = campaign.user_id or "u_admin"
        messages = self._build_master_messages(
            campaign,
            allow_dice=allow_dice,
            extra_instruction=extra_instruction,
        )

        raw_gm = await self.groq_master.chat_completion(
            messages=messages,
            temperature=0.75,
            max_tokens=900,
            preserve_roll_tag=allow_dice,
        )

        final_narration = raw_gm
        rolled_value: Optional[int] = None

        # Checa tag <ROLL_D20> via Regex (máximo 1 rolagem por turno para impedir loops)
        match = ROLL_D20_PATTERN.search(raw_gm) if allow_dice else None
        if match:
            pre_suspense = raw_gm[: match.start()].strip()
            rolled_value = random.randint(1, 20)
            campaign.action_seq += 1
            roll_info = {
                "seq": campaign.action_seq,
                "result": rolled_value,
                "sides": 20,
                "actor": actor_label,
                "pre_text": pre_suspense,
                "timestamp": int(time.time() * 1000),
            }
            campaign.last_dice_roll = roll_info

            dice_entry = {
                "role": "system",
                "speaker": "dice",
                "speaker_name": "Dado D20",
                "content": (
                    f"{pre_suspense + ' — ' if pre_suspense else ''}Rolagem de D20 ({actor_label}): tirou {rolled_value}!"
                ),
                "dice_result": rolled_value,
                "timestamp": roll_info["timestamp"],
            }
            campaign.display_log.append(dice_entry)

            # Atualiza contador de dados rolados no perfil
            prof = self.service.get_profile(user_id=uid)
            prof["counters"]["dice_rolls"] = int(prof["counters"].get("dice_rolls", 0)) + 1
            self.service.unlock_achievement(prof, "dice_roller")
            self.service.save_profile(prof, user_id=uid)

            # Dispara animação sincronizada do D20 no LCD físico do ESP32 e no App
            await self.service.send_rpg_dice_anim(rolled_value, duration_ms=3600)
            await self.service.broadcast_ws({
                "event": "rpg_dice_roll",
                "user_id": uid,
                "roll": roll_info,
                "active_campaign": campaign.to_public_dict(),
            })

            # Aguarda o dado girar e cravar no número sorteado antes de revelar o desfecho
            await asyncio.sleep(3.5)

            followup_messages = list(messages)
            followup_messages.append({
                "role": "assistant",
                "content": f"{pre_suspense} <ROLL_D20>".strip(),
            })
            outcome_tier = (
                "SUCESSO CRÍTICO LENDÁRIO!" if rolled_value == 20
                else ("FALHA CRÍTICA DESASTROSA!" if rolled_value == 1 else "")
            )
            followup_messages.append({
                "role": "user",
                "content": (
                    f"[SISTEMA]: O resultado do dado D20 foi {rolled_value} de 20. {outcome_tier} "
                    "Continue e conclua a narração das consequências sem pedir outro dado."
                ),
            })

            post_narration = await self.groq_master.chat_completion(
                messages=followup_messages,
                temperature=0.75,
                max_tokens=850,
                preserve_roll_tag=False,
            )

            if pre_suspense and pre_suspense.lower()[:25] not in post_narration.lower():
                final_narration = f"{pre_suspense} {post_narration}".strip()
            else:
                final_narration = post_narration.strip()
        else:
            final_narration = ROLL_D20_PATTERN.sub("", raw_gm).strip()

        now_ms = int(time.time() * 1000)
        gm_entry = {
            "role": "assistant",
            "speaker": "gm",
            "speaker_name": "Mestre",
            "content": final_narration,
            "dice_result": rolled_value,
            "timestamp": now_ms,
        }
        campaign.recent_history.append(gm_entry)
        campaign.display_log.append(gm_entry)

        # Mantém histórico recente enxuto em RAM (janela deslizante)
        if len(campaign.recent_history) > 16:
            campaign.recent_history = campaign.recent_history[-16:]

        campaign.turn_count += 1
        campaign.turns_since_summary += 1

        # O Mestre fala no alto-falante físico do robô com o sprite do Mestre (dm_face) no LCD
        await self.service.send_rpg_ui("dm_face")
        await self._broadcast_rpg_state(uid, {"status_hint": "O Mestre está narrando no robô..."})
        await self.service.speak_rpg_speech(final_narration, voice_role="gm", user_id=uid, wait_finish=True)

        # Após o Mestre concluir sua fala, o robô restaura o rosto normal (idle_bot)
        await self.service.send_rpg_ui("idle_bot")

        # Sempre transita estritamente para PLAYER_TURN após o Mestre narrar
        campaign.turn_phase = TurnPhase.PLAYER_TURN.value
        campaign.action_seq += 1
        self.store.save(campaign)
        hero_label = (campaign.player_sheet or {}).get("name", "Aventureiro")
        await self._broadcast_rpg_state(uid, {"status_hint": f"Sua vez de agir, {hero_label}!"})

        # Gatilho de sumarização assíncrona a cada 6 turnos completos
        if campaign.turns_since_summary >= 6:
            campaign.turns_since_summary = 0
            self.store.save(campaign)
            asyncio.create_task(self._background_summarize(campaign.campaign_id, uid))

        if return_narration:
            return final_narration

    async def _speak_gm_and_restore_bot_ui(self, narration_text: str, user_id: Optional[str] = None) -> None:
        try:
            await self.service.speak_rpg_speech(narration_text, voice_role="gm", user_id=user_id, wait_finish=False)
        except Exception as e:
            logger.bind(tag=TAG).warning(f"Erro ao reproduzir voz do Mestre: {e}")
        finally:
            await self.service.send_rpg_ui("idle_bot")

    async def _background_summarize(self, campaign_id: str, user_id: str) -> None:
        if campaign_id in self._summarizing_ids:
            return
        self._summarizing_ids.add(campaign_id)
        try:
            campaign = self.active_sessions.get(user_id) or self.store.load(campaign_id)
            if not campaign:
                return
            history_snapshot = list(campaign.recent_history)
            if len(history_snapshot) < 4:
                return

            new_summary = await self.gemini_companion.summarize_campaign(
                current_summary=campaign.story_summary,
                recent_history=history_snapshot,
                player_sheet=campaign.player_sheet,
                companion_sheet=campaign.companion_sheet,
            )
            if new_summary:
                campaign.story_summary = new_summary
                # Poda o histórico recente mantendo as últimas 6 mensagens vivas para continuidade imediata
                if len(campaign.recent_history) > 6:
                    campaign.recent_history = campaign.recent_history[-6:]
                self.store.save(campaign)
                logger.bind(tag=TAG).info(f"[AI RPG] Campanha {campaign_id[:8]} sumarizada com sucesso.")
                if user_id in self.active_sessions:
                    await self._broadcast_rpg_state(user_id)
        except Exception as e:
            logger.bind(tag=TAG).warning(f"[AI RPG] Falha na sumarização em background: {e}")
        finally:
            self._summarizing_ids.discard(campaign_id)

    async def save_and_quit(self, user_id: str) -> Dict[str, Any]:
        uid = user_id or "u_admin"
        lock = self._get_lock(uid)
        async with lock:
            campaign = self.active_sessions.pop(uid, None)
            if campaign:
                campaign.status = CampaignStatus.PAUSED.value
                campaign.turn_phase = TurnPhase.PLAYER_TURN.value
                self.store.save(campaign)

            self.service.clear_speech_queue()
            await self.service.send_rpg_ui("idle_bot")
            await self._broadcast_rpg_state(uid)
            return {
                "success": True,
                "paused": True,
                **self.get_state_for_user(uid),
            }

    async def delete_campaign(self, user_id: str, campaign_id: str) -> Dict[str, Any]:
        uid = user_id or "u_admin"
        lock = self._get_lock(uid)
        async with lock:
            active = self.active_sessions.get(uid)
            if active and active.campaign_id == campaign_id:
                self.active_sessions.pop(uid, None)
                await self.service.send_rpg_ui("idle_bot")
            deleted = self.store.delete(campaign_id, user_id=uid)
            await self._broadcast_rpg_state(uid)
            return {
                "success": deleted,
                **self.get_state_for_user(uid),
            }
