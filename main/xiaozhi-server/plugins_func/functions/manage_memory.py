from typing import TYPE_CHECKING
from config.logger import setup_logging
from plugins_func.register import register_function, ToolType, ActionResponse, Action

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = "ManageMemoryPlugin"
logger = setup_logging()

SAVE_MEMORY_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "save_memory",
        "description": (
            "Guarda, anota ou atualiza uma informação, fato, lembrete, nome ou estado importante na memória permanente de longo prazo do robô. "
            "Use OBRIGATORIAMENTE quando o usuário disser 'anote isso', 'guarde na memória', 'lembre-se de...', ao definir o nome do robô (ex: Luquinhas), "
            "ao pausar jogos ou campanhas de RPG (para salvar o progresso atual e poder retomar mais tarde), ao receber fatos sobre preferências, pessoas ou promessas. "
            "Essa informação fica salva no arquivo de memórias e persiste para sempre entre conversas e reinicializações."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "Tópico ou assunto curto da memória (ex: 'Nome do Robô', 'Campanha de RPG', 'Identidade do Dono', 'Preferência Musical', 'Lembrete').",
                },
                "content": {
                    "type": "string",
                    "description": "O conteúdo completo, detalhado e explicativo que o robô deve memorizar e guardar para sempre.",
                },
            },
            "required": ["topic", "content"],
        },
    },
}

GET_MEMORIES_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "get_memories",
        "description": (
            "Consulta as memórias salvas na memória permanente do robô caso o usuário pergunte o que você tem guardado na memória "
            "ou o que você lembra sobre um assunto específico."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Termo de busca opcional para filtrar memórias, ou deixe vazio para listar todas.",
                }
            },
        },
    },
}

FORGET_MEMORY_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "forget_memory",
        "description": "Apaga ou remove uma memória permanente do robô caso o usuário peça para esquecer ou descartar algo anteriormente anotado.",
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "O tópico ou título da memória a ser esquecida e removida.",
                }
            },
            "required": ["topic"],
        },
    },
}


@register_function("save_memory", SAVE_MEMORY_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def save_memory(conn: "ConnectionHandler", topic: str, content: str):
    """Salva ou atualiza uma memória permanente no arquivo .memory.yaml"""
    try:
        from core.console.memory_service import get_memory_service

        mem_svc = get_memory_service()
        clean_topic = (topic or "Geral").strip()
        clean_content = (content or "").strip()

        if not clean_content:
            return ActionResponse(
                Action.REQLLM,
                "Conteúdo da memória não foi fornecido. Por favor, forneça o que deve ser lembrado.",
                None,
            )

        item = mem_svc.add_or_update_by_topic(clean_topic, clean_content)
        logger.bind(tag=TAG).info(
            f"Memória salva pelo robô com sucesso: [{clean_topic}] -> {clean_content[:50]}..."
        )

        return ActionResponse(
            Action.REQLLM,
            f"Memória registrada com sucesso no arquivo permanente! Tópico: '{clean_topic}'. Conteúdo: '{clean_content}'. Responda ao usuário com entusiasmo, carinho e naturalidade confirmando que você anotou e guardou isso na sua memória permanente.",
            None,
        )
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao salvar memória: {e}")
        return ActionResponse(
            Action.REQLLM,
            f"Erro interno ao gravar memória: {e}",
            None,
        )


@register_function("get_memories", GET_MEMORIES_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def get_memories(conn: "ConnectionHandler", query: str = ""):
    """Consulta memórias salvas"""
    try:
        from core.console.memory_service import get_memory_service

        mem_svc = get_memory_service()
        results = mem_svc.search(query)

        if not results:
            return ActionResponse(
                Action.REQLLM,
                "Nenhuma memória encontrada para essa busca na sua memória permanente.",
                None,
            )

        summary = ["Memórias guardadas na sua memória permanente:"]
        for m in results:
            summary.append(f"- {m.get('topic')}: {m.get('content')}")

        return ActionResponse(
            Action.REQLLM,
            "\n".join(summary),
            None,
        )
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao consultar memórias: {e}")
        return ActionResponse(Action.REQLLM, f"Erro ao consultar memórias: {e}", None)


@register_function("forget_memory", FORGET_MEMORY_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def forget_memory(conn: "ConnectionHandler", topic: str):
    """Remove uma memória permanente"""
    try:
        from core.console.memory_service import get_memory_service

        mem_svc = get_memory_service()
        clean_topic = (topic or "").strip()
        deleted = mem_svc.delete_by_topic(clean_topic)

        if deleted:
            logger.bind(tag=TAG).info(f"Memória '{clean_topic}' esquecida com sucesso.")
            return ActionResponse(
                Action.REQLLM,
                f"A memória sobre '{clean_topic}' foi esquecida e removida com sucesso. Confirme ao usuário com carinho que você já esqueceu essa informação.",
                None,
            )
        else:
            return ActionResponse(
                Action.REQLLM,
                f"Não foi encontrada nenhuma memória com o tópico '{clean_topic}' para ser apagada.",
                None,
            )
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao esquecer memória: {e}")
        return ActionResponse(Action.REQLLM, f"Erro ao esquecer memória: {e}", None)
