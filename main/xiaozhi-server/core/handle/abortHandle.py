import json
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler
TAG = __name__


async def handleAbortMessage(conn: "ConnectionHandler", to_standby: bool = False):
    conn.logger.bind(tag=TAG).info(f"Abort message received (to_standby={to_standby})")
    # 设置成打断状态，会自动打断llm、tts任务
    conn.close_after_chat = False
    conn.client_abort = True
    conn.clear_queues()
    if to_standby:
        conn.server_standby = True
        conn.standby_after_tts_ts = time.time()
        conn.reset_audio_states()
        await conn.websocket.send(
            json.dumps({"type": "tts", "state": "standby", "session_id": conn.session_id})
        )
    else:
        # 打断客户端说话状态
        await conn.websocket.send(
            json.dumps({"type": "tts", "state": "stop", "session_id": conn.session_id})
        )
    conn.clearSpeakStatus()
    conn.logger.bind(tag=TAG).info("Abort message received-end")

