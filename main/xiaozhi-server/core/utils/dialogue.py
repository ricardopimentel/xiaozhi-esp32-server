import uuid
import re
from typing import List, Dict
from datetime import datetime


class Message:
    def __init__(
            self,
            role: str,
            content: str = None,
            uniq_id: str = None,
            tool_calls=None,
            tool_call_id=None,
            is_temporary=False,
    ):
        self.uniq_id = uniq_id if uniq_id is not None else str(uuid.uuid4())
        self.role = role
        self.content = content
        self.tool_calls = tool_calls
        self.tool_call_id = tool_call_id
        self.is_temporary = is_temporary  # 标记临时消息（如工具调用提醒）


class Dialogue:
    def __init__(self):
        self.dialogue: List[Message] = []
        # 获取当前时间
        self.current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def put(self, message: Message):
        self.dialogue.append(message)

    def getMessages(self, m, dialogue):
        if m.tool_calls is not None:
            dialogue.append({"role": m.role, "tool_calls": m.tool_calls})
        elif m.role == "tool":
            dialogue.append(
                {
                    "role": m.role,
                    "tool_call_id": (
                        str(uuid.uuid4()) if m.tool_call_id is None else m.tool_call_id
                    ),
                    "content": m.content,
                }
            )
        else:
            dialogue.append({"role": m.role, "content": m.content})

    def get_llm_dialogue(self) -> List[Dict[str, str]]:
        # 直接调用get_llm_dialogue_with_memory，传入None作为memory_str
        # 这样确保说话人功能在所有调用路径下都生效
        return self.get_llm_dialogue_with_memory(None, None)

    def update_system_message(self, new_content: str):
        """更新或添加系统消息"""
        # 查找第一个系统消息
        system_msg = next((msg for msg in self.dialogue if msg.role == "system"), None)
        if system_msg:
            system_msg.content = new_content
        else:
            self.put(Message(role="system", content=new_content))

    def _ensure_tool_calls_complete(self, messages: List[Message]) -> List[Message]:
        """
        确保所有 tool_calls 都有对应的 tool 响应
        修复被打断导致的悬空 tool_calls，防止大模型 API 报 400 错误
        """
        pending_tool_calls = set()
        result = []

        for msg in messages:
            result.append(msg)

            if msg.role == "assistant" and msg.tool_calls:
                for tc in msg.tool_calls:
                    tc_id = tc.get("id") if isinstance(tc, dict) else getattr(tc, "id", None)
                    if tc_id:
                        pending_tool_calls.add(tc_id)

            elif msg.role == "tool" and msg.tool_call_id:
                pending_tool_calls.discard(msg.tool_call_id)

        for missing_id in pending_tool_calls:
            dummy_tool_msg = Message(
                role="tool",
                content='{"status": "interrupted", "message": "动作已取消/被打断"}',
                tool_call_id=missing_id
            )
            result.append(dummy_tool_msg)

        return result

    def get_llm_dialogue_with_memory(
            self, memory_str: str = None, voiceprint_config: dict = None,
            current_speaker: str = None,
    ) -> List[Dict[str, str]]:
        # 构建对话
        dialogue = []

        # 添加系统提示和记忆
        system_message = next(
            (msg for msg in self.dialogue if msg.role == "system"), None
        )

        if system_message:
            full_prompt = system_message.content

            # 替换时间占位符
            full_prompt = full_prompt.replace(
                "{{current_time}}", datetime.now().strftime("%H:%M")
            )

            # Injeta memórias ativas de longo prazo do MemoryService (.memory.yaml)
            try:
                from core.console.memory_service import get_memory_service
                mem_svc = get_memory_service()
                mem_text = mem_svc.format_for_context()
                if mem_text:
                    if "<memory>" in full_prompt:
                        full_prompt = re.sub(
                            r"<memory>.*?</memory>",
                            f"<memory>\n{mem_text}\n</memory>",
                            full_prompt,
                            flags=re.DOTALL,
                        )
                    elif "[MEMÓRIAS PERMANENTES" not in full_prompt:
                        full_prompt += f"\n\n{mem_text}\n"
            except Exception:
                pass

            # Injeta diretriz para ferramentas de memória
            if "save_memory" not in full_prompt:
                full_prompt += (
                    "\n\n[DIRETRIZ DE MEMÓRIA PERMANENTE]:\n"
                    "Você possui a ferramenta `save_memory`. Você DEVE chamá-la obrigatoriamente sempre que:\n"
                    "1. O usuário mandar você anotar, guardar na memória, salvar ou lembrar algo (ex: seu nome/apelido como Luquinhas, fatos sobre ele, etc.).\n"
                    "2. O usuário pausar uma campanha de RPG, jogo ou história para continuar mais tarde. Você DEVE salvar o resumo do estado atual, personagens e onde pararam chamando `save_memory(topic='Campanha de RPG', content=...)` antes de se despedir!\n"
                    "3. Fatos e preferências importantes precisarem ser guardados para nunca serem esquecidos.\n"
                )

            # Identificacao de Locutores / Reconhecimento de Voz
            try:
                cs_raw = (current_speaker or "").strip()
                is_repeat = cs_raw.endswith("_conhecido")
                cs_clean = cs_raw.replace("_conhecido", "").strip()

                if cs_clean and cs_clean not in ["Desconhecido", "未知用户", "未知说话人"]:
                    spk_desc = "Criador e dono do robô" if cs_clean.lower() == "ricardo" else "Amigo(a) do robô"
                    has_ha = (cs_clean.lower() == "ricardo")
                    try:
                        from core.console.speaker_service import get_speaker_service
                        spk_svc = get_speaker_service()
                        has_ha = spk_svc.has_ha_permission(cs_clean)
                        for s in spk_svc.get_speakers():
                            if s["name"].lower() == cs_clean.lower():
                                spk_desc = s.get("description", spk_desc)
                                break
                    except Exception:
                        pass

                    speakers_info = "\n\n<identificacao_locutor>\n"
                    speakers_info += f"PESSOA IDENTIFICADA FALANDO AGORA: {cs_clean} ({spk_desc})\n"
                    if not is_repeat:
                        speakers_info += f"INSTRUCAO: Voce reconheceu a voz do(a) {cs_clean}! Trate a pessoa com carinho e intimidade, e chame-a pelo nome.\n"
                    else:
                        speakers_info += f"INSTRUCAO: Dialogo continuo com {cs_clean}.\n"

                    # Injeção da carteira de BotCoins do usuário
                    user_botcoins = None
                    try:
                        from core.console.user_service import UserService
                        from core.companion.companion_service import get_companion_service
                        u_svc = UserService.get_instance("data")
                        comp_svc = get_companion_service("data")
                        target_uid = "u_admin" if cs_clean.lower() == "ricardo" else None
                        if not target_uid:
                            for u in u_svc._load_users():
                                if (u.get("speaker_name") or "").lower() == cs_clean.lower() or (u.get("name") or "").lower() == cs_clean.lower() or (u.get("username") or "").lower() == cs_clean.lower():
                                    target_uid = u.get("id")
                                    break
                        if target_uid:
                            u_prof = comp_svc.get_profile(user_id=target_uid)
                            user_botcoins = int(u_prof.get("botcoins", 0))
                    except Exception:
                        pass

                    if user_botcoins is not None:
                        speakers_info += f"SALDO DE BOTCOINS DO USUÁRIO ({cs_clean}): {user_botcoins} moedas (🪙).\n"
                        if user_botcoins <= 30:
                            speakers_info += (
                                f"DIRETRIZ DE ECONOMIA/IRONIA: O(A) {cs_clean} está quase falido(a) ou sem dinheiro ({user_botcoins} BotCoins)! "
                                "Se o assunto for comida, compras, jogos, moedas ou sustento do pet, faça piadas irônicas, debochadas e sarcásticas sobre ele(a) estar sem grana, "
                                "dizendo que você não aceita fiado, que sua lanchonete tá fechada pra caloteiro ou mandando ele(a) vencer partidas de Uno, Jokenpô ou Show do Milhão pra te sustentar!\n"
                            )
                        elif user_botcoins >= 200:
                            speakers_info += (
                                f"DIRETRIZ DE ECONOMIA: O(A) {cs_clean} está rico(a) de moedas ({user_botcoins} BotCoins). "
                                "Se falarem de comida ou dinheiro, brinque dizendo que ele(a) é um verdadeiro magnata ou cobre um banquete caprichado!\n"
                            )
                        else:
                            speakers_info += (
                                f"DIRETRIZ DE ECONOMIA: O(A) {cs_clean} tem um saldo moderado de {user_botcoins} BotCoins. "
                                "Dá para comprar lanches básicos, mas se quiser banquetes tem que economizar e vencer jogos.\n"
                            )

                    if not has_ha:
                        speakers_info += (
                            f"RESTRIÇÃO DE SEGURANÇA DO HOME ASSISTANT: {cs_clean} NÃO tem permissão para controlar "
                            "dispositivos da casa (luzes, TV, ar condicionado, tomadas) nem mexer na lista de compras. "
                            "Se pedir para acionar algo da residência, recuse educadamente explicando que este usuário não possui autorização no sistema para controlar o Home Assistant.\n"
                        )
                    speakers_info += "</identificacao_locutor>\n"
                    full_prompt += speakers_info

                elif cs_clean in ["Desconhecido", "未知用户", "未知说话人"] or not cs_clean:
                    speakers_info = "\n\n<identificacao_locutor>\n"
                    speakers_info += "AVISO CRÍTICO DE RECONHECIMENTO VOCAL: A VOZ DESTA PESSOA NÃO FOI IDENTIFICADA (LOCUTOR DESCONHECIDO).\n"
                    speakers_info += "ATENÇÃO ABSOLUTA: Esta pessoa NÃO é o Ricardo e NÃO é o Lucas! JAMAIS chame ou trate esta pessoa como se fosse o Ricardo ou o Lucas!\n"
                    speakers_info += "DIRETRIZES OBRIGATÓRIAS:\n"
                    speakers_info += "1. Se a pessoa NÃO disse o nome dela ainda:\n"
                    speakers_info += "   - Pergunte educadamente e com curiosidade quem está falando (qual é o nome da pessoa).\n"
                    speakers_info += "   - Apresente-se dizendo que você é o Robô e que é um grande prazer conhecê-la!\n"
                    speakers_info += "   - Responda ou atenda com simpatia ao que ela disse.\n"
                    speakers_info += "2. Se a pessoa ACABOU DE SE APRESENTAR ou dizer como se chama (ex: 'Meu nome é Mariana', 'Aqui é o Carlos', 'Sou o João', 'Pode me chamar de Bia'):\n"
                    speakers_info += "   - Chame OBRIGATORIAMENTE a ferramenta `register_user(name=...)` para cadastrar o nome e a voz dela no sistema!\n"
                    speakers_info += "   - Dê as boas-vindas com muita alegria e carinho chamando-a pelo nome!\n"
                    speakers_info += "3. RESTRIÇÃO DE SEGURANÇA: Pessoas desconhecidas e convidados NÃO têm autorização para controlar o Home Assistant (lâmpadas, tomadas, ar condicionado, TV ou listas). Se pedirem qualquer controle residencial, recuse com gentileza explicando que apenas usuários autorizados nas configurações do servidor têm essa permissão.\n"
                    speakers_info += "</identificacao_locutor>\n"
                    full_prompt += speakers_info
            except Exception:
                pass

            dialogue.append({"role": "system", "content": full_prompt})

        # 第二段：few-shot 示例（会话内不变）
        non_system_messages = [m for m in self.dialogue if m.role != "system"]
        fewshot_messages = [m for m in non_system_messages if m.is_temporary]
        complete_fewshot = self._ensure_tool_calls_complete(fewshot_messages)
        for m in complete_fewshot:
            self.getMessages(m, dialogue)

        # 第三段：实际对话历史（不含 few-shot）
        actual_messages = [m for m in non_system_messages if not m.is_temporary]
        complete_actual = self._ensure_tool_calls_complete(actual_messages)
        for m in complete_actual:
            self.getMessages(m, dialogue)

        return dialogue
