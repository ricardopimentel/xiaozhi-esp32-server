import time
import json
import uuid
import random
import asyncio
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler
from core.utils.dialogue import Message
from core.utils.util import audio_to_data
from core.providers.tts.dto.dto import SentenceType
from core.utils.wakeup_word import WakeupWordsConfig, process_wake_word
from core.handle.sendAudioHandle import sendAudioMessage, send_tts_message
from core.utils.util import remove_punctuation_and_length, opus_datas_to_wav_bytes
from core.providers.tools.device_mcp import MCPClient, send_mcp_initialize_message

TAG = __name__

WAKEUP_CONFIG = {
    "refresh_time": 10,
    "responses": [
        "Estou aqui, pode falar!",
        "Opa, estou te ouvindo!",
        "Diga, mestre!",
        "Pode falar, estou atento.",
        "Em que posso ajudar?",
        "Estou pronto, manda ver!",
        "Ouvindo com atenção, pode dizer.",
        "Prontinho, o que manda?",
    ],
}

# 创建全局的唤醒词配置管理器
wakeup_words_config = WakeupWordsConfig()

# 用于防止并发调用wakeupWordsResponse的锁
_wakeup_response_lock = asyncio.Lock()


async def handleHelloMessage(conn: "ConnectionHandler", msg_json):
    """处理hello消息"""
    audio_params = msg_json.get("audio_params")
    if audio_params:
        format = audio_params.get("format")
        conn.logger.bind(tag=TAG).debug(f"客户端音频格式: {format}")
        conn.audio_format = format
        conn.welcome_msg["audio_params"] = audio_params
    features = msg_json.get("features")
    if features:
        conn.logger.bind(tag=TAG).debug(f"客户端特性: {features}")
        conn.features = features
        if features.get("mcp"):
            conn.logger.bind(tag=TAG).debug("客户端支持MCP")
            conn.mcp_client = MCPClient()
            if hasattr(conn, "func_handler") and conn.func_handler:
                conn.func_handler.tool_manager.refresh_tools()
            if hasattr(conn, "_inject_tool_call_fewshot"):
                conn._inject_tool_call_fewshot()
        if features.get("aec"):
            conn.logger.bind(tag=TAG).debug("客户端启用了服务端AEC")
            conn.client_aec = True

    if "system_prompt" in msg_json and msg_json["system_prompt"]:
        conn.change_system_prompt(msg_json["system_prompt"])

    await conn.websocket.send(json.dumps(conn.welcome_msg))

    # The device waits for the server hello before processing MCP messages.
    if features and features.get("mcp"):
        asyncio.create_task(send_mcp_initialize_message(conn))

    # Se houver alguma fala proativa pendente gerada segundos antes, reproduz na mesa
    try:
        from core.console.proactive_service import get_proactive_service
        asyncio.create_task(get_proactive_service().deliver_pending_speech_if_any(conn))
    except Exception:
        pass


async def checkWakeupWords(conn: "ConnectionHandler", text):
    wakeup_list = conn.config.get("wakeup_words", [])
    _, filtered_text = remove_punctuation_and_length(text)
    wake_status, _ = process_wake_word(text, wakeup_list)
    is_wake = (wake_status == 'WAKE_ONLY') or any(filtered_text.lower() == str(w).lower() or filtered_text == str(w) for w in wakeup_list)

    if not is_wake:
        return False

    enable_wakeup_words_response_cache = conn.config.get(
        "enable_wakeup_words_response_cache", False
    )
    enable_greeting = conn.config.get("enable_greeting", False)

    # Se a resposta verbal de saudação estiver desativada (padrão):
    if not enable_greeting or not enable_wakeup_words_response_cache:
        conn.logger.bind(tag=TAG).info(
            f"Wake word detectada ('{text}'). Resposta de saudação desativada; mantendo o robô no modo escuta sem responder como comando."
        )
        conn.last_activity_time = time.time() * 1000
        conn.just_woken_up = False
        conn.client_have_voice = False
        conn.client_voice_stop = False
        conn.reset_audio_states()
        return True

    # 等待tts初始化，最多等待3秒
    start_time = time.time()
    while time.time() - start_time < 3:
        if conn.tts:
            break
        await asyncio.sleep(0.1)
    else:
        return False

    conn.just_woken_up = True
    await send_tts_message(conn, "start")

    # 获取当前音色
    voice = getattr(conn.tts, "voice", "default")
    if not voice:
        voice = "default"

    # 获取唤醒词回复配置
    response = wakeup_words_config.get_wakeup_response(voice)
    if not response or not response.get("file_path"):
        response = {
            "voice": "default",
            "file_path": "config/assets/wakeup_words_short.wav",
            "time": 0,
            "text": "Estou aqui!",
        }

    # 获取音频数据
    opus_packets = await audio_to_data(response.get("file_path"), use_cache=False)
    # 播放唤醒词回复
    conn.client_abort = False

    # 将唤醒词回复视为新会话，生成新的 sentence_id，确保流控器重置
    conn.sentence_id = str(uuid.uuid4().hex)

    conn.logger.bind(tag=TAG).info(f"播放唤醒词回复: {response.get('text')}")
    await sendAudioMessage(conn, SentenceType.FIRST, opus_packets, response.get("text"))
    await sendAudioMessage(conn, SentenceType.LAST, [], None)

    # 补充对话
    conn.dialogue.put(Message(role="assistant", content=response.get("text")))

    # 检查是否需要更新唤醒词回复
    if time.time() - response.get("time", 0) > WAKEUP_CONFIG["refresh_time"]:
        if not _wakeup_response_lock.locked():
            asyncio.create_task(wakeupWordsResponse(conn))
    return True


async def wakeupWordsResponse(conn: "ConnectionHandler"):
    if not conn.tts:
        return

    try:
        # 尝试获取锁，如果获取不到就返回
        if not await _wakeup_response_lock.acquire():
            return

        # 从预定义回复列表中随机选择一个回复
        result = random.choice(WAKEUP_CONFIG["responses"])
        if not result or len(result) == 0:
            return

        # 生成TTS音频
        tts_result = await asyncio.to_thread(conn.tts.to_tts, result)
        if not tts_result:
            return

        # 获取当前音色
        voice = getattr(conn.tts, "voice", "default")

        # 使用链接的sample_rate
        wav_bytes = opus_datas_to_wav_bytes(tts_result, sample_rate=conn.sample_rate)
        file_path = wakeup_words_config.generate_file_path(voice)
        with open(file_path, "wb") as f:
            f.write(wav_bytes)
        # 更新配置
        wakeup_words_config.update_wakeup_response(voice, file_path, result)
    finally:
        # 确保在任何情况下都释放锁
        if _wakeup_response_lock.locked():
            _wakeup_response_lock.release()
