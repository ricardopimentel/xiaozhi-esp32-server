import time
import json
import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler
from core.utils.util import audio_to_data
from core.handle.abortHandle import handleAbortMessage
from core.handle.intentHandler import handle_user_intent
from core.utils.output_counter import check_device_output_limit
from core.handle.sendAudioHandle import send_stt_message, SentenceType
from core.utils.wakeup_word import process_wake_word

TAG = __name__


async def handleAudioMessage(conn: "ConnectionHandler", pcm_frame):
    # 当前片段是否有人说话
    have_voice = conn.vad.is_vad(conn, pcm_frame)
    # 服务端AEC功能需要实时触发打断
    if conn.client_aec and have_voice:
        if conn.client_is_speaking and conn.client_listen_mode != "manual":
            await handleAbortMessage(conn)
    # 设备长时间空闲检测，用于say goodbye
    await no_voice_close_connect(conn, have_voice)
    # 接收音频
    await conn.asr.receive_audio(conn, pcm_frame, have_voice)


async def resume_vad_detection(conn: "ConnectionHandler"):
    conn.just_woken_up = False


import re

_APPLIANCE_TARGETS = {
    "luz", "luzes", "lâmpada", "lampada", "lâmpadas", "lampadas",
    "pendente", "pendentes", "ventilador", "ar", "condicionado",
    "ar-condicionado", "tv", "televisão", "televisao", "tomada",
    "carregador", "portão", "portao", "churrasqueira", "cervejeira",
    "quarto", "cozinha", "sala", "área", "area", "frente", "meio",
    "fundo", "garagem", "banheiro", "alarme", "despertador", "timer",
    "cronômetro", "cronometro", "música", "musica", "som", "display",
    "led", "tela", "efeito",
}

_EXIT_PHRASES = (
    "vai dormir", "pode ir dormir", "pode dormir", "hora de dormir",
    "vá dormir", "va dormir", "falo pra você dormir", "falei pra você dormir",
    "mandei você dormir", "vai descansar", "pode descansar", "tirar uma soneca",
    "fica quieto", "ficar quieto", "fique quieto", "fica quietinho",
    "ficar quietinho", "cala a boca", "cale a boca", "fecha o bico",
    "fechar o bico", "faz silêncio", "faz silencio", "faça silêncio",
    "para de ouvir", "pare de ouvir", "parar de ouvir", "para de escutar",
    "pare de escutar", "parar de escutar", "fecha o modo ouvir",
    "fechar o modo ouvir", "fechar modo ouvir", "sai do modo ouvir",
    "sair do modo ouvir", "para de falar", "pare de falar", "parar de falar",
    "pode desligar", "desliga logo", "pode desconectar", "encerra a conversa",
    "encerrar conversa", "pode encerrar", "até mais", "ate mais",
    "até logo", "ate logo", "tchau tchau",
)

_EXIT_SINGLE_WORDS = {
    "desliga", "desligar", "desligue", "desconecta", "desconectar",
    "dormir", "dorme", "durma", "quieto", "quietinho", "silêncio",
    "silencio", "xiu", "encerra", "encerrar", "tchau", "tchauzinho", "adeus",
}

_WHISPER_NOISE_HALLUCINATIONS = {
    "legendas pela comunidade amara.org",
    "legendas pela comunidade",
    "inscreva-se no canal",
    "obrigado por assistir",
    "obrigada por assistir",
}


def _is_voice_exit_command(query: str) -> bool:
    if not query or query.startswith("[INICIATIVA PRÓPRIA"):
        return False
    norm = re.sub(r"[^\w\s-]", " ", query.lower()).strip()
    norm = re.sub(r"\s+", " ", norm)
    if not norm:
        return False

    words = set(norm.split())
    # Se menciona algum eletrodoméstico/dispositivo do Home Assistant ou timer, não é comando de desligar o robô
    if words & _APPLIANCE_TARGETS:
        return False

    for phrase in _EXIT_PHRASES:
        if phrase in norm:
            return True

    # Verifica palavras-chave de saída/sono/silêncio quando não acompanhadas de dispositivos
    if words & _EXIT_SINGLE_WORDS:
        return True

    if "boa noite" in norm and len(words) <= 6 and "?" not in query:
        return True

    return False


async def startToChat(conn: "ConnectionHandler", text):
    # 检查输入是否是JSON格式（包含说话人信息）
    speaker_name = None
    actual_text = text

    try:
        # 尝试解析JSON格式的输入
        if text.strip().startswith("{") and text.strip().endswith("}"):
            data = json.loads(text)
            if "speaker" in data and "content" in data:
                speaker_name = data["speaker"]
                actual_content = data["content"]
                conn.logger.bind(tag=TAG).info(f"解析到说话人信息: {speaker_name}")

                # 仅在该说话人首次出现时保留 {"speaker":...} JSON，让模型自然称呼一次；
                # 后续轮降为纯文本，避免每轮重复出现名字诱导模型反复称呼
                if speaker_name not in conn.introduced_speakers:
                    conn.introduced_speakers.add(speaker_name)
                    actual_text = text
                else:
                    actual_text = actual_content
    except (json.JSONDecodeError, KeyError):
        # 如果解析失败，继续使用原始文本
        pass

    # 保存说话人信息到连接对象
    if speaker_name:
        conn.current_speaker = speaker_name
    else:
        conn.current_speaker = None

    clean_query = actual_content if 'actual_content' in locals() else text

    # Filtra alucinações clássicas do Whisper em ruído de fundo
    norm_check = str(clean_query or "").strip().lower().rstrip(".!?,")
    if norm_check in _WHISPER_NOISE_HALLUCINATIONS:
        conn.logger.bind(tag=TAG).info(f"Alucinação de ruído do Whisper ignorada: '{clean_query}'")
        conn.reset_audio_states()
        return

    # Verifica se a fala contém uma palavra de ativação (wake word)
    wakeup_list = conn.config.get("wakeup_words", [])
    wake_status, clean_command = process_wake_word(clean_query, wakeup_list)

    if wake_status == 'WAKE_ONLY':
        conn.logger.bind(tag=TAG).info(
            f"Wake word detectada sem comando ({clean_query.strip()}). Mantendo o robô no modo escuta sem responder como comando."
        )
        conn.server_standby = False
        conn.last_activity_time = time.time() * 1000
        conn.last_voice_activity_time = time.time() * 1000
        conn.just_woken_up = False
        conn.client_have_voice = False
        conn.client_voice_stop = False
        conn.reset_audio_states()
        return

    elif wake_status == 'COMMAND':
        conn.logger.bind(tag=TAG).info(
            f"Wake word identificada com comando na mesma fala: '{clean_query.strip()}' -> Comando: '{clean_command}'"
        )
        conn.server_standby = False
        conn.last_activity_time = time.time() * 1000
        conn.last_voice_activity_time = time.time() * 1000
        conn.just_woken_up = False
        clean_query = clean_command
        if speaker_name and speaker_name not in conn.introduced_speakers:
            actual_text = json.dumps({"speaker": speaker_name, "content": clean_command}, ensure_ascii=False)
        else:
            actual_text = clean_command

    elif getattr(conn, "server_standby", False):
        # Em modo Standby Inteligente (conexão mantida viva na mesa para Proatividade),
        # ignora ruídos ou falas soltas no ambiente que não contenham a wake word ("Hi, Jason").
        conn.logger.bind(tag=TAG).info(
            f"Fala/ruído ignorado em modo Standby Inteligente (sem wake word): '{clean_query.strip()}'"
        )
        conn.reset_audio_states()
        return

    conn.last_activity_time = time.time() * 1000
    conn.last_voice_activity_time = time.time() * 1000
    if clean_query:
        conn.last_user_query = str(clean_query).strip()

    # Detecta deterministicamente comandos para desligar, dormir, ficar quieto ou parar de ouvir
    if _is_voice_exit_command(str(clean_query)):
        conn.close_after_chat = True
        conn.logger.bind(tag=TAG).info(
            f"Comando de voz de encerramento/dormir/silêncio detectado ('{clean_query.strip()}'). Modo ouvir será fechado após a resposta."
        )
        exit_instruction = (
            "\n[SISTEMA: O usuário mandou você parar de ouvir / dormir / ficar quieto / desligar. "
            "Responda com apenas 1 frase curta de despedida no seu estilo e encerre a conversa.]"
        )
        if actual_text.strip().startswith("{") and actual_text.strip().endswith("}"):
            try:
                parsed = json.loads(actual_text)
                parsed["content"] = str(parsed.get("content", "")) + exit_instruction
                actual_text = json.dumps(parsed, ensure_ascii=False)
            except Exception:
                actual_text = str(actual_text) + exit_instruction
        else:
            actual_text = str(actual_text) + exit_instruction

    if conn.need_bind:
        await check_bind_device(conn)
        return

    # 如果当日的输出字数大于限定的字数
    if conn.max_output_size > 0:
        if check_device_output_limit(
            conn.headers.get("device-id"), conn.max_output_size
        ):
            await max_out_size(conn)
            return

    # manual 模式下不打断正在播放的内容
    if conn.client_is_speaking and conn.client_listen_mode != "manual":
        await handleAbortMessage(conn)

    # Interceptador AI RPG: se houver uma campanha ativa em andamento, roteia a fala transcrita para o RPGSessionManager
    if not _is_voice_exit_command(str(clean_query)):
        try:
            from core.companion.companion_service import get_companion_service
            comp_svc = get_companion_service()
            rpg_mgr = getattr(comp_svc, "rpg_manager", None)
            if rpg_mgr and rpg_mgr.has_active_session():
                owner_uid = rpg_mgr.get_active_Owner_uid() or "u_admin"
                await send_stt_message(conn, clean_query if clean_query else actual_text)
                conn.client_abort = False
                conn.logger.bind(tag=TAG).info(f"[AI RPG] Fala capturada para o turno do jogador: '{clean_query}'")
                asyncio.create_task(
                    rpg_mgr.handle_player_input(
                        owner_uid,
                        str(clean_query if clean_query else actual_text),
                        source="voice",
                    )
                )
                return
        except Exception as rpg_err:
            conn.logger.bind(tag=TAG).warning(f"[AI RPG] Erro ao rotear fala para o RPG: {rpg_err}")

    # 首先进行意图分析，使用实际文本内容
    intent_handled = await handle_user_intent(conn, actual_text)

    if intent_handled:
        # 如果意图已被处理，不再进行聊天
        return

    # 意图未被处理，继续常规聊天流程，使用实际文本内容
    await send_stt_message(conn, clean_query if clean_query else actual_text)

    # 准备开始新会话
    conn.client_abort = False

    conn.executor.submit(conn.chat, actual_text)


async def no_voice_close_connect(conn: "ConnectionHandler", have_voice):
    if have_voice:
        if not getattr(conn, "server_standby", False):
            now_ms = time.time() * 1000
            conn.last_activity_time = now_ms
            conn.last_voice_activity_time = now_ms
        return
    # Usa last_voice_activity_time para que o polling MCP de sensores (a cada 15s) não impeça o timeout de Standby
    last_voice_ts = getattr(conn, "last_voice_activity_time", 0.0) or conn.last_activity_time
    if last_voice_ts > 0.0:
        no_voice_time = time.time() * 1000 - last_voice_ts

        # Se a Vida Própria / Proatividade estiver ativa, entra em Standby Inteligente após 40s
        # mantendo o WebSocket conectado para o robô poder puxar assunto na mesa a qualquer momento!
        try:
            from core.console.proactive_service import get_proactive_service
            if get_proactive_service().get_config().get("enabled", True):
                if no_voice_time > 40000:
                    if not getattr(conn, "server_standby", False):
                        conn.server_standby = True
                        conn.reset_audio_states()
                        conn.logger.bind(tag=TAG).info(
                            "Robô entrou em Standby Inteligente na mesa (conexão mantida viva para Proatividade; aguardando wake word ou evento)."
                        )
                        try:
                            await send_tts_message(conn, "standby", None)
                        except Exception:
                            pass
                    conn.last_voice_activity_time = time.time() * 1000 - 40000
                return
        except Exception:
            pass

        close_connection_no_voice_time = int(
            conn.config.get("close_connection_no_voice_time", 120)
        )
        if (
            not conn.close_after_chat
            and no_voice_time > 1000 * close_connection_no_voice_time
        ):
            conn.close_after_chat = True
            conn.client_abort = False
            end_prompt = conn.config.get("end_prompt", {})
            if end_prompt and end_prompt.get("enable", True) is False:
                conn.logger.bind(tag=TAG).info("结束对话，无需发送结束提示语")
                await conn.close()
                return
            prompt = end_prompt.get("prompt")
            if not prompt:
                prompt = "Termine brevemente esta conversa de forma amigável e descontraída em português do Brasil, dizendo que vai descansar um pouco mas estará por aqui se precisar."
            await startToChat(conn, prompt)


async def max_out_size(conn: "ConnectionHandler"):
    # 播放超出最大输出字数的提示
    conn.client_abort = False
    text = "不好意思，我现在有点事情要忙，明天这个时候我们再聊，约好了哦！明天不见不散，拜拜！"
    await send_stt_message(conn, text)
    file_path = "config/assets/max_output_size.wav"
    opus_packets = await audio_to_data(file_path)
    conn.tts.tts_audio_queue.put((SentenceType.LAST, opus_packets, text))
    conn.close_after_chat = True


async def check_bind_device(conn: "ConnectionHandler"):
    if conn.bind_code:
        # 确保bind_code是6位数字
        if len(conn.bind_code) != 6:
            conn.logger.bind(tag=TAG).error(f"无效的绑定码格式: {conn.bind_code}")
            text = "绑定码格式错误，请检查配置。"
            await send_stt_message(conn, text)
            return

        text = f"请登录控制面板，输入{conn.bind_code}，绑定设备。"
        await send_stt_message(conn, text)

        # 播放提示音
        music_path = "config/assets/bind_code.wav"
        opus_packets = await audio_to_data(music_path)
        conn.tts.tts_audio_queue.put((SentenceType.FIRST, opus_packets, text))

        # 逐个播放数字
        for i in range(6):  # 确保只播放6位数字
            try:
                digit = conn.bind_code[i]
                num_path = f"config/assets/bind_code/{digit}.wav"
                num_packets = await audio_to_data(num_path)
                conn.tts.tts_audio_queue.put((SentenceType.MIDDLE, num_packets, None))
            except Exception as e:
                conn.logger.bind(tag=TAG).error(f"播放数字音频失败: {e}")
                continue
        conn.tts.tts_audio_queue.put((SentenceType.LAST, [], None))
    else:
        # 播放未绑定提示
        conn.client_abort = False
        text = f"没有找到该设备的版本信息，请正确配置 OTA地址，然后重新编译固件。"
        await send_stt_message(conn, text)
        music_path = "config/assets/bind_not_found.wav"
        opus_packets = await audio_to_data(music_path)
        conn.tts.tts_audio_queue.put((SentenceType.LAST, opus_packets, text))
