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

TAG = "SearchImagePlugin"
logger = setup_logging()

SEARCH_IMAGE_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "search_image",
        "description": (
            "Pesquisa uma imagem, foto ou ilustração na internet e exibe na tela LCD colorida da cabeça do robô. "
            "Use SEMPRE que o usuário pedir para ver uma foto, imagem, animal, lugar, objeto, pessoa ou conceito visual "
            "(ex: 'me mostra uma foto da Torre Eiffel', 'como é um axolote', 'mostra uma capivara', 'quero ver um Porsche', 'me mostra o planeta Marte')."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Termo de busca da imagem (ex: 'Torre Eiffel Paris', 'Capivara', 'Planeta Marte', 'Pikachu')",
                }
            },
            "required": ["query"],
        },
    },
}


@register_function("search_image", SEARCH_IMAGE_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def search_image(conn: "ConnectionHandler", query: str = None):
    logger.bind(tag=TAG).info(f"search_image chamado | query={query}")
    if not query:
        return ActionResponse(Action.REQLLM, "Por favor, informe o que você deseja visualizar.", None)

    try:
        from core.companion.media_service import get_media_service
        from core.companion.companion_service import get_companion_service
        from core.utils.util import get_local_ip

        media_svc = get_media_service()
        res = await media_svc.search_image(query)
        if not res:
            return ActionResponse(
                Action.REQLLM,
                f"Tentei pesquisar imagens sobre '{query}', mas não encontrei nenhuma foto disponível no momento. Comunique com simpatia.",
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
                "action": "show_image",
                "url": full_url,
                "title": res.get("title") or query,
                "duration_ms": 14000,
            },
            fallback_emotion="happy",
        )

        # 2. Envia para o Companion App PWA via WebSocket
        await companion_svc.broadcast_ws(
            {
                "event": "media_display",
                "media": {
                    "type": "image",
                    "title": res.get("title") or query,
                    "url": res["url"],
                    "full_url": full_url,
                    "extract": res.get("extract", ""),
                },
            }
        )

        extract_info = f" Contexto adicional: {res['extract']}" if res.get("extract") else ""
        result_prompt = (
            f"A imagem de '{res.get('title') or query}' foi encontrada e está sendo exibida agora mesmo na tela LCD da sua cabeça! "
            f"Diga que você já colocou a foto na sua tela para ele ver e comente brevemente sobre ela com entusiasmo.{extract_info}"
        )
        return ActionResponse(Action.REQLLM, result_prompt, None)
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao executar search_image: {e}")
        return ActionResponse(Action.REQLLM, f"Ocorreu um erro ao carregar a imagem de {query}.", None)
