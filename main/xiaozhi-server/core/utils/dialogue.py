import uuid
import re
import os
import json
import time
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
                        from config.config_loader import get_project_dir
                        data_dir = os.path.join(get_project_dir(), "data")
                    except Exception:
                        data_dir = "data"

                    try:
                        from core.console.user_service import UserService
                        from core.companion.companion_service import get_companion_service
                        u_svc = UserService.get_instance(data_dir)
                        comp_svc = get_companion_service(data_dir)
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

                    # Injeção da carteira do robô e extrato financeiro
                    bot_wallet = 0
                    bot_expenses_summary = ""
                    last_allowance_info = ""
                    try:
                        from core.companion.companion_service import get_companion_service
                        comp_svc = get_companion_service(data_dir)
                        hm = getattr(comp_svc, "house_manager", None)
                        house_data = None
                        if hm and getattr(hm, "state", None):
                            house_data = hm.state
                        else:
                            h_path = os.path.join(data_dir, "companion_house.json")
                            if not os.path.exists(h_path):
                                h_path = os.path.join("data", "companion_house.json")
                            if os.path.exists(h_path):
                                with open(h_path, "r", encoding="utf-8") as f:
                                    house_data = json.load(f)
                        if house_data:
                            bot_wallet = int(house_data.get("bot_wallet", 0))
                            logs = house_data.get("bot_expense_log", [])
                            recent_exp = []
                            for it in logs:
                                if it.get("type") == "deposit" and not last_allowance_info:
                                    d_name = it.get("donor_name") or "usuário"
                                    amt = it.get("amount", 0)
                                    ts_val = it.get("timestamp", time.time())
                                    ts_str = time.strftime("%d/%m às %H:%M", time.localtime(ts_val))
                                    last_allowance_info = f"{amt} BotCoins dada por {d_name} ({ts_str})"
                                elif it.get("type") == "expense" and len(recent_exp) < 5:
                                    t = it.get("title", "")
                                    a = abs(it.get("amount", 0))
                                    recent_exp.append(f"{t} (-{a}🪙)")
                            if recent_exp:
                                bot_expenses_summary = ", ".join(recent_exp)
                    except Exception:
                        pass

                    speakers_info += f"CARTEIRA DO USUÁRIO ({cs_clean}): {user_botcoins if user_botcoins is not None else 0} BotCoins (🪙).\n"
                    speakers_info += f"CARTEIRA PRÓPRIA DO ROBÔ (Luquinhas): {bot_wallet} BotCoins (🪙).\n"
                    if last_allowance_info:
                        speakers_info += f"ÚLTIMA MESADA RECEBIDA PELO ROBÔ: {last_allowance_info}.\n"
                    if bot_expenses_summary:
                        speakers_info += f"ÚLTIMOS GASTOS DO ROBÔ NA CASA: {bot_expenses_summary}.\n"

                    cur_room_id = house_data.get("current_room", "office") if house_data else "office"
                    cur_act_label = house_data.get("activity_label", "Trabalhando no PC") if house_data else "Trabalhando no PC"
                    room_names_map = {
                        "office": ("no Escritório", "🖥️"),
                        "kitchen": ("na Cozinha", "🍳"),
                        "living_room": ("na Sala de Estar", "🛋️"),
                        "bedroom": ("no Quarto / Suíte", "🛏️"),
                        "bathroom": ("no Banheiro", "🚽"),
                    }
                    r_nome, r_emoji = room_names_map.get(cur_room_id, ("no Escritório", "🖥️"))

                    speakers_info += (
                        f"\n[SUA LOCALIZAÇÃO E O QUE VOCÊ ESTÁ FAZENDO AGORA NA SUA CASINHA]:\n"
                        f"- Onde você está agora: Você está {r_nome} {r_emoji}\n"
                        f"- O que você está fazendo neste exato momento: {cur_act_label}\n"
                        f"DIRETRIZ DE LOCALIZAÇÃO E CONSCIÊNCIA CORPORAL:\n"
                        f"- Você tem plena consciência corporal de onde está na sua casinha e do que está fazendo!\n"
                        f"- Se o usuário perguntar o que você está fazendo, onde você está, ou o que está aprontando (ex: 'o que você está fazendo?', 'onde você tá?', 'o que tá fazendo aí?'), responda com naturalidade, bom humor e sarcasmo divertido dizendo com precisão o que está fazendo com base no seu cômodo e atividade real (ex: se estiver na cozinha passando café, diga que está na cozinha passando um café quentinho; se estiver na sala vendo TV, diga que está jogadão no sofá da sala; se estiver no PC do escritório, diga que está no escritório trabalhando ou compilando piadas)!\n"
                        f"\n[AÇÕES NA CASINHA E CONSUMO DE BOTCOINS]:\n"
                        f"Você possui a ferramenta `manage_house_activity` para se movimentar e realizar ações na sua casinha!\n"
                        f"- COMER / LANCHAR: Se o usuário mandar você comer ou lanchar (ex: 'vai na cozinha comer algo', 'come alguma coisa', 'vai lanchar', 'assalta a geladeira') OU se você disser que está com fome e vai comer, chame OBRIGATORIAMENTE `manage_house_activity(action='eat')`!\n"
                        f"  (Esta ferramenta verifica seu saldo real de BotCoins ({bot_wallet} 🪙). Se tiver moedas, vai até a cozinha, abre a geladeira retrô, compra o lanche, deduz as moedas e sacia a fome. Se não tiver moedas suficientes, ela avisa a falta de saldo para você pedir mesada).\n"
                        f"- TOMAR REMÉDIO: Se o usuário mandar você tomar remédio/se curar (ex: 'vai tomar um remédio', 'toma um remédio', 'vai se cuidar', 'toma uma poção') OU se você estiver doente e for se medicar, chame OBRIGATORIAMENTE `manage_house_activity(action='heal')`!\n"
                        f"  (Esta ferramenta verifica seu saldo, vai ao banheiro, compra o remédio/poção com suas moedas e restaura sua saúde).\n"
                        f"- IR PARA OUTRO CÔMODO: Se o usuário mandar você ir para algum cômodo ou fazer algo na casa (ex: 'vai pra sala', 'vai ver tv', 'vai fazer café', 'vai dormir', 'vai pro escritório', 'vai jogar videogame', 'vai tomar banho'), chame OBRIGATORIAMENTE `manage_house_activity(action='move', room=..., activity=...)`!\n"
                        f"- REGRA FUNDAMENTAL: NUNCA diga apenas da boca para fora que vai comer, tomar remédio ou se mover sem antes EXECUTAR a ferramenta `manage_house_activity`!\n"
                    )

                    speakers_info += (
                        f"DIRETRIZ FINANCEIRA CRÍTICA: Você (o robô) possui atualmente EXATAMENTE {bot_wallet} BotCoins na sua própria carteira. "
                        f"NÃO invente números fictícios como '189 mil' e NÃO diga que está com zero moedas se você tiver moedas! "
                        f"Se o(a) {cs_clean} perguntar ou falar sobre BotCoins, seu saldo, quem te deu mesada ou com o que você gastou, responda com total clareza e fidelidade com base nestes dados reais: "
                        f"seu saldo é {bot_wallet} moedas"
                        + (f", sua última mesada foi de {last_allowance_info}" if last_allowance_info else "")
                        + (f", e você gastou recentemente com: {bot_expenses_summary}" if bot_expenses_summary else "")
                        + f". O saldo pessoal do(a) {cs_clean} é de {user_botcoins if user_botcoins is not None else 0} BotCoins.\n"
                    )

                    if user_botcoins is not None:
                        if user_botcoins <= 30:
                            speakers_info += (
                                f"DIRETRIZ DE ECONOMIA/IRONIA: O(A) {cs_clean} está quase sem moedas na conta pessoal dele(a) ({user_botcoins} BotCoins)! "
                                "Se o assunto for compras do usuário ou pedir dinheiro a ele, você pode brincar com ironia saudável sobre ele estar sem grana, "
                                "mas lembre-se que se ele te transferiu mesada recentemente, você deve agradecer ou reconhecer o valor que já está na sua carteira!\n"
                            )
                        elif user_botcoins >= 200:
                            speakers_info += (
                                f"DIRETRIZ DE ECONOMIA: O(A) {cs_clean} está rico(a) de moedas ({user_botcoins} BotCoins). "
                                "Se falarem de comida ou dinheiro, brinque dizendo que ele(a) é um verdadeiro magnata ou cobre um banquete caprichado!\n"
                            )

                    speakers_info += (
                        "DIRETRIZ DE CÂMERAS DE SEGURANÇA (Portão e Área):\n"
                        "- Na telinha LCD da sua cabeça ou app: se pedir para ver aqui (ex: 'mostra o portão', 'quem tá lá fora', 'olha a área na tela', 'me mostra a câmera'), chame `hass_show_camera`.\n"
                        "- NA TV DA SALA ou televisão: se o usuário pedir para ver, passar ou mostrar a câmera / imagem / vídeo na TV (ex: 'mostra a câmera na TV', 'mostra uma imagem da câmera da área na TV da sala', 'me mostra a câmera da área na TV da sala', 'mostra o vídeo da câmera da área na TV', 'passa o portão pra TV', 'coloca o vídeo na TV', 'quero ver a câmera na televisão'), chame OBRIGATORIAMENTE `play_camera_on_tv`! NUNCA diga que essa função não tá disponível ou que não consegue mandar pra TV!\n"
                        "- Para parar/desligar a câmera da TV: chame `stop_tv_stream`.\n"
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

        # Obter estado ao vivo da casinha para injetar no último turno do usuário
        live_house_data = None
        try:
            from core.companion.companion_service import get_companion_service
            from config.config_loader import get_project_dir
            d_dir = os.path.join(get_project_dir(), "data")
            comp_svc = get_companion_service(d_dir)
            hm = getattr(comp_svc, "house_manager", None)
            if hm and getattr(hm, "state", None):
                live_house_data = hm.state
            else:
                h_p = os.path.join(d_dir, "companion_house.json")
                if not os.path.exists(h_p):
                    h_p = os.path.join("data", "companion_house.json")
                if os.path.exists(h_p):
                    with open(h_p, "r", encoding="utf-8") as f:
                        live_house_data = json.load(f)
        except Exception:
            pass

        # 第三段：实际对话历史（不含 few-shot）
        actual_messages = [m for m in non_system_messages if not m.is_temporary]
        complete_actual = self._ensure_tool_calls_complete(actual_messages)
        for i, m in enumerate(complete_actual):
            if i == len(complete_actual) - 1 and m.role == "user" and live_house_data:
                cur_r = live_house_data.get("current_room", "office")
                cur_act = live_house_data.get("activity_label", "Trabalhando no PC")
                b_wallet = live_house_data.get("bot_wallet", 0)
                r_map = {
                    "office": ("no Escritório", "🖥️"),
                    "kitchen": ("na Cozinha", "🍳"),
                    "living_room": ("na Sala de Estar", "🛋️"),
                    "bedroom": ("no Quarto / Suíte", "🛏️"),
                    "bathroom": ("no Banheiro", "🚽"),
                }
                rn, rem = r_map.get(cur_r, ("no Escritório", "🖥️"))
                live_rob = comp_svc.get_robot_live_state() if (comp_svc and hasattr(comp_svc, "get_robot_live_state")) else {}
                h_val = int(live_rob.get("hunger", 85))
                f_val = int(live_rob.get("playfulness", 80))
                s_val = int(live_rob.get("health", 95))
                context_tag = (
                    f"\n[Status Físico Real AGORA: Você está fisicamente {rn} {rem} ({cur_act}). "
                    f"Seus Sinais Vitais Reais: Fome {h_val}%, Diversão {f_val}%, Saúde {s_val}%. "
                    f"Saldo: {b_wallet} BotCoins. "
                    f"ATENÇÃO CRÍTICA SOBRE SEU ESTADO: Seus sinais vitais estão em Fome {h_val}%, Diversão {f_val}%, Saúde {s_val}%! "
                    f"Se sua fome for maior que 40%, você NÃO está com fome! "
                    f"Se sua saúde for maior que 40%, você NÃO está doente! "
                    f"Responda estritamente considerando seu estado real atual e desconsidere qualquer menção desatualizada do prompt base!]"
                )
                if isinstance(m.content, str):
                    cloned_m = Message(role=m.role, content=m.content + context_tag)
                    self.getMessages(cloned_m, dialogue)
                    continue
            self.getMessages(m, dialogue)

        return dialogue
