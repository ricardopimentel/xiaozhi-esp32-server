from typing import TYPE_CHECKING
import time
from config.logger import setup_logging
from plugins_func.register import register_function, ToolType, ActionResponse, Action

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = "ManageSpeakerPlugin"
logger = setup_logging()

REGISTER_USER_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "register_user",
        "description": (
            "Cadastra uma nova pessoa ou visitante no sistema do robô associando seu nome à voz detectada. "
            "Use OBRIGATORIAMENTE quando uma pessoa desconhecida se apresentar e disser como se chama "
            "(ex: 'Meu nome é Mariana', 'Aqui é o Carlos', 'Sou a Patrícia', 'Pode me chamar de João') "
            "ou quando pedirem para registrar um novo usuário/amigo. "
            "A pessoa é registrada com perfil de visitante/convidada (sem acesso ao Home Assistant) e sua voz é salva."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "O primeiro nome ou apelido da pessoa a ser cadastrada (ex: 'Mariana', 'Carlos').",
                },
                "description": {
                    "type": "string",
                    "description": "Descrição opcional de quem é a pessoa (ex: 'Amiga do Ricardo', 'Visitante', 'Convidado(a)').",
                },
            },
            "required": ["name"],
        },
    },
}


@register_function("register_user", REGISTER_USER_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def register_user(conn: "ConnectionHandler", name: str, description: str = ""):
    """Cadastra um novo usuário no banco de locutores e associa à gravação recente."""
    try:
        from core.console.speaker_service import get_speaker_service
        spk_service = get_speaker_service()

        clean_name = (name or "").strip()
        if not clean_name:
            return ActionResponse(
                Action.REQLLM,
                "Nome da pessoa não fornecido. Por favor, pergunte novamente como ela se chama.",
                None,
            )

        # Não permite sobrescrever a identidade do dono (Ricardo)
        if clean_name.lower() == "ricardo":
            return ActionResponse(
                Action.REQLLM,
                "O nome Ricardo é reservado exclusivamente para o criador e dono do robô.",
                None,
            )

        clean_desc = (description or "Amigo(a) do robô / Convidado(a)").strip()
        last_rec_id = getattr(conn, "last_recording_id", None)

        ok, msg = spk_service.assign_recording_to_speaker(
            recording_id=last_rec_id,
            speaker_name=clean_name,
            speaker_description=clean_desc,
            has_ha_access=False
        )

        # Se houver gravação anterior recente (< 90 segundos) marcada como Desconhecido nesta conversa, associa também
        try:
            index = spk_service._load_recordings_index()
            now_ts = int(time.time() * 1000)
            for item in index[:5]:
                if item["id"] != last_rec_id and item.get("identified_speaker") == "Desconhecido":
                    if now_ts - item.get("timestamp", 0) < 90000:
                        spk_service.assign_recording_to_speaker(
                            recording_id=item["id"],
                            speaker_name=clean_name,
                            speaker_description=clean_desc,
                            has_ha_access=False
                        )
                        break
        except Exception:
            pass

        # Atualiza a conexão para que as próximas respostas saibam que é ela
        conn.current_speaker = clean_name
        logger.bind(tag=TAG).info(
            f"Novo usuário cadastrado com sucesso: {clean_name} ({clean_desc}). Rec_id: {last_rec_id}"
        )

        return ActionResponse(
            Action.REQLLM,
            f"O usuário '{clean_name}' foi cadastrado com sucesso no sistema (perfil de visitante, sem acesso ao Home Assistant)! "
            f"A voz dele(a) foi memorizada. Agora dê as boas-vindas com entusiasmo, carinho e simpatia, chamando {clean_name} pelo nome!",
            None,
        )
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao executar register_user: {e}")
        return ActionResponse(
            Action.REQLLM,
            f"Erro ao cadastrar usuário: {e}",
            None,
        )
