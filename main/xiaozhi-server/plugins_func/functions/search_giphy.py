from config.logger import setup_logging
from plugins_func.register import (
    register_function,
    ToolType,
    ActionResponse,
    Action,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = "SearchGiphyPlugin"
logger = setup_logging()

SEARCH_GIPHY_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "search_giphy",
        "description": (
            "Pesquisa um GIF animado ou meme divertido no Giphy e exibe em loop na tela LCD da cabeça do robô. "
            "Use quando o usuário pedir um GIF, animação, meme, reação cômica, dancinha ou comemoração "
            "(ex: 'mostra um GIF de gato dançando', 'mostra um meme comemorando', 'manda um GIF de risada', 'mostra uma explosão')."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tag": {
                    "type": "string",
                    "description": "Tema, emoção ou palavra-chave do GIF/meme (ex: 'cat dance', 'mind blown', 'celebration', 'facepalm', 'happy dance')",
                }
            },
            "required": ["tag"],
        },
    },
}


@register_function("search_giphy", SEARCH_GIPHY_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def search_giphy(conn: "ConnectionHandler", tag: str = None):
    logger.bind(tag=TAG).info(f"search_giphy chamado | tag={tag}")
    if not tag:
        return ActionResponse(Action.REQLLM, "Por favor, informe qual GIF você gostaria de ver.", None)

    try:
        from core.companion.media_service import get_media_service
        from core.companion.companion_service import get_companion_service
        from core.utils.util import get_local_ip

        media_svc = get_media_service()
        res = await media_svc.search_giphy(tag)
        if not res:
            return ActionResponse(
                Action.REQLLM,
                f"Procurei por GIFs de '{tag}', mas não achei nenhum meme legal no momento. Avise o usuário com bom humor.",
                None,
            )

        local_ip = get_local_ip()
        http_port = 8003
        if getattr(conn, "config", None) and isinstance(conn.config.get("server"), dict):
            http_port = conn.config["server"].get("http_port", 8003)
        full_url = f"http://{local_ip}:{http_port}{res['url']}"

        # 1. Envia comando para a tela LCD da cabeça do robô
        companion_svc = get_companion_service()
        await companion_svc.send_to_robot(
            {
                "action": "show_gif",
                "url": full_url,
                "title": res.get("title") or tag,
                "duration_ms": 10000,
            },
            fallback_emotion="happy",
        )

        # 2. Envia para o Companion App PWA via WebSocket
        await companion_svc.broadcast_ws(
            {
                "event": "media_display",
                "media": {
                    "type": "gif",
                    "title": res.get("title") or tag,
                    "url": res["url"],
                    "full_url": full_url,
                    "mp4_url": res.get("mp4_url", ""),
                },
            }
        )

        result_prompt = (
            f"O GIF animado de '{res.get('title') or tag}' está passando agora na tela LCD da sua cabeça! "
            f"Faça uma piadinha ou comentário descontraído combinando com a animação que você está exibindo."
        )
        return ActionResponse(Action.REQLLM, result_prompt, None)
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao executar search_giphy: {e}")
        return ActionResponse(Action.REQLLM, f"Ocorreu um erro ao buscar o GIF de {tag}.", None)
