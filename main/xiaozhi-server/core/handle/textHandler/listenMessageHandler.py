import time
import uuid
import asyncio
from typing import Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

from core.utils.dialogue import Message
from core.providers.asr.dto.dto import InterfaceType
from core.handle.receiveAudioHandle import startToChat
from core.handle.reportHandle import enqueue_asr_report
from core.handle.sendAudioHandle import send_stt_message, send_tts_message
from core.handle.textMessageHandler import TextMessageHandler
from core.handle.textMessageType import TextMessageType
from core.utils.util import remove_punctuation_and_length
from core.utils.wakeup_word import process_wake_word
from core.providers.tts.dto.dto import ContentType, TTSMessageDTO, SentenceType


TAG = __name__

class ListenTextMessageHandler(TextMessageHandler):
    """Listen消息处理器"""

    @property
    def message_type(self) -> TextMessageType:
        return TextMessageType.LISTEN

    async def handle(self, conn: "ConnectionHandler", msg_json: Dict[str, Any]) -> None:
        if "mode" in msg_json:
            conn.client_listen_mode = msg_json["mode"]
            conn.logger.bind(tag=TAG).debug(
                f"客户端拾音模式：{conn.client_listen_mode}"
            )
        if "system_prompt" in msg_json and msg_json["system_prompt"]:
            conn.change_system_prompt(msg_json["system_prompt"])
        if msg_json["state"] == "start":
            # Dispositivo entrou no modo ouvir (botão BOOT, wake word ou pós-fala):
            # limpa estados anteriores e garante que a escuta esteja 100% ativa
            conn.server_standby = False
            conn.standby_after_tts_ts = 0
            conn.client_abort = False
            conn.close_after_chat = False
            conn.just_woken_up = False
            conn.last_activity_time = time.time() * 1000
            conn.last_voice_activity_time = time.time() * 1000
            conn.reset_audio_states()
            conn.logger.bind(tag=TAG).info(
                "Modo ouvir ativado no dispositivo (state=start). Pronto para captar e processar fala."
            )
            # Notifica imediatamente o Companion e HouseManager para limpar imagem no LCD e voltar ao Escritório
            try:
                from core.companion.companion_service import get_companion_service
                comp = get_companion_service()
                if comp and comp.house_manager:
                    asyncio.create_task(comp.house_manager.on_user_voice_interaction())
            except Exception as e:
                conn.logger.bind(tag=TAG).debug(f"Erro ao sincronizar voice_interaction no companion: {e}")
            # Envia pacote de emoção de escuta para o websocket do robô para exibir imediatamente os olhos no LCD
            try:
                import json
                asyncio.create_task(conn.websocket.send(json.dumps({"type": "llm", "emotion": "listening", "text": ""})))
            except Exception:
                pass
        elif msg_json["state"] == "stop":
            # No modo 'auto' ou 'realtime', receber 'stop' significa que o usuário apertou o botão BOOT
            # para fechar o modo ouvir e voltar para Standby (não deve enviar silêncio residual ao ASR!)
            if conn.client_listen_mode != "manual":
                conn.logger.bind(tag=TAG).info(
                    "Usuário encerrou o modo ouvir pelo botão (Standby). Limpando filas e parando escuta."
                )
                conn.server_standby = True
                conn.standby_after_tts_ts = 0
                conn.close_after_chat = False
                if getattr(conn, "client_is_speaking", False):
                    conn.client_abort = True
                conn.clear_queues()
                conn.clearSpeakStatus()
                conn.reset_audio_states()
                conn.client_abort = False
                return

            # Modo manual (push-to-talk): processa o áudio gravado se houver voz real
            if conn.asr is None:
                return

            conn.client_voice_stop = True
            if conn.asr.interface_type == InterfaceType.STREAM:
                asyncio.create_task(conn.asr._send_stop_request())
            else:
                if len(conn.asr_audio) > 0 and getattr(conn, "client_have_voice", False):
                    asr_audio_task = conn.asr_audio.copy()
                    conn.reset_audio_states()
                    pcm_bytes = b"".join(asr_audio_task)
                    if len(pcm_bytes) > 1920 * 10:
                        await conn.asr.handle_voice_stop(conn, [pcm_bytes])
                else:
                    conn.server_standby = True
                    conn.reset_audio_states()
        elif msg_json["state"] == "detect":
            conn.server_standby = False
            conn.client_abort = False
            conn.client_have_voice = False
            conn.reset_audio_states()
            if "text" in msg_json:
                conn.last_activity_time = time.time() * 1000
                conn.last_voice_activity_time = time.time() * 1000
                original_text = msg_json["text"]  # 保留原始文本
                filtered_len, filtered_text = remove_punctuation_and_length(
                    original_text
                )

                # 检查是否是设备呼叫指令 [device_call]
                if original_text.startswith("[device_call]"):
                    # 提取 tag 后的文本
                    call_text = original_text[len("[device_call]"):].strip()
                    conn.logger.bind(tag=TAG).info(f"收到设备呼叫指令: {call_text}")

                    # Se for notificação de alarme tocando, não aciona o LLM para não desligar o alarme automaticamente
                    if any(w in call_text.lower() for w in ["despertador", "alarme"]):
                        conn.logger.bind(tag=TAG).info("Notificação de alarme tocando; mantendo o alarme tocando no robô até o usuário interagir.")
                        return

                    try:
                        from core.console.proactive_service import get_proactive_service
                        proactive_svc = get_proactive_service()
                        cfg = proactive_svc.get_config()

                        event_type = "device_call"
                        tag_map = {
                            "[PROACTIVE:SHOCK]": "shock",
                            "[PROACTIVE:HEAT]": "heat_ha",
                            "[PROACTIVE:COLD]": "cold_ha",
                            "[PROACTIVE:LIGHTS_OFF]": "lights_off",
                            "[PROACTIVE:LIGHTS_ON]": "lights_on",
                            "[PROACTIVE:NEEDS]": "pet_needs",
                            "[PROACTIVE:CHAT]": "spontaneous_chat",
                        }
                        for prefix, mapped_type in tag_map.items():
                            if call_text.startswith(prefix):
                                event_type = mapped_type
                                call_text = call_text[len(prefix):].strip()
                                break

                        # Verifica se a categoria específica está habilitada
                        allowed = proactive_svc.can_trigger(event_type, cfg)
                        if event_type in ["heat_ha", "cold_ha"] and not cfg.get("ha_bridge_enabled", True):
                            allowed = False
                        elif event_type in ["shock", "lights_off", "lights_on", "pet_needs"] and not cfg.get("sensor_triggers_enabled", True):
                            allowed = False
                        elif event_type == "spontaneous_chat" and not cfg.get("spontaneous_chat_enabled", True):
                            allowed = False

                        if not allowed:
                            conn.logger.bind(tag=TAG).info(
                                f"Evento proativo '{event_type}' ignorado (jogo ativo, desativado, horário de silêncio ou em cooldown)."
                            )
                            await conn.close()
                            return

                        conn.just_woken_up = True
                        conn.close_after_chat = False
                        asyncio.create_task(
                            proactive_svc.trigger_proactive_event(
                                event_type=event_type,
                                custom_detail=call_text,
                                conn_override=conn,
                            )
                        )
                        return
                    except Exception as pe:
                        conn.logger.bind(tag=TAG).error(f"Erro ao processar device_call via ProactiveService: {pe}")
                        conn.just_woken_up = True
                        conn.close_after_chat = False
                        enqueue_asr_report(conn, call_text, [])
                        await startToChat(conn, call_text)
                        return

                # 识别是否是唤醒词
                wakeup_list = conn.config.get("wakeup_words", [])
                wake_status, clean_cmd = process_wake_word(original_text, wakeup_list)
                is_wakeup_words = (wake_status == 'WAKE_ONLY') or any(filtered_text.lower() == str(w).lower() or filtered_text == str(w) for w in wakeup_list)
                # 是否开启唤醒词回复
                if is_wakeup_words:
                    # Wake word detectada no dispositivo: apenas prepara a conexão para escutar o comando real do usuário
                    conn.logger.bind(tag=TAG).info(f"Wake word recebida via detect: '{original_text}'. Robô pronto para ouvir comando.")
                    conn.just_woken_up = False
                    conn.client_have_voice = False
                    conn.client_voice_stop = False
                    conn.client_is_speaking = False
                    return
                elif wake_status == 'COMMAND':
                    # Wake word com comando na mesma mensagem
                    enqueue_asr_report(conn, clean_cmd, [])
                    await startToChat(conn, clean_cmd)
                else:
                    conn.just_woken_up = False
                    enqueue_asr_report(conn, original_text, [])
                    await startToChat(conn, original_text)