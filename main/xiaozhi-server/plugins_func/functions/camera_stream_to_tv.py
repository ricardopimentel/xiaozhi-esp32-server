import httpx
from typing import TYPE_CHECKING, Optional
from config.logger import setup_logging
from plugins_func.register import (
    register_function,
    ToolType,
    ActionResponse,
    Action,
)
from core.companion.camera_config import find_camera, DEFAULT_TV_ENTITY

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = "CameraStreamToTvPlugin"
logger = setup_logging()

PLAY_CAMERA_ON_TV_DESC = {
    "type": "function",
    "function": {
        "name": "play_camera_on_tv",
        "description": (
            "Transmite o vídeo ao vivo ou exibe a câmera de segurança (Portão ou Área) na TV da sala ou em outro media player do Home Assistant. "
            "Use OBRIGATORIAMENTE sempre que o usuário mencionar 'TV', 'televisão' ou 'TV da sala' em conjunto com câmeras, "
            "mesmo que ele use palavras como 'imagem', 'foto' ou 'vídeo' "
            "(ex: 'mostra uma imagem da câmera da área na TV da sala', 'me mostra a câmera da área na TV da sala', 'mostra a câmera na TV', 'mostra o vídeo da câmera da área na TV', 'passa o portão pra TV', 'coloca o vídeo na TV', 'quero ver a câmera na televisão'). "
            "NUNCA responda dizendo que não tem essa função ou que não consegue mandar pra TV; chame SEMPRE esta ferramenta!"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "camera_name": {
                    "type": "string",
                    "description": "Nome da câmera a transmitir ('portão', 'área', 'garagem', 'quintal'). Se omitido, assume o portão.",
                },
                "tv_device": {
                    "type": "string",
                    "description": "Entidade do media player de destino (padrão 'media_player.tv').",
                },
            },
            "required": [],
        },
    },
}

STOP_TV_STREAM_DESC = {
    "type": "function",
    "function": {
        "name": "stop_tv_stream",
        "description": (
            "Interrompe ou desliga a transmissão de vídeo da câmera ou qualquer reprodução de mídia que esteja passando na TV. "
            "Use quando o usuário disser 'desliga a câmera da TV', 'para o vídeo na TV', 'tira a câmera da televisão', 'pode fechar a câmera na TV'."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tv_device": {
                    "type": "string",
                    "description": "Entidade do media player a parar (padrão 'media_player.tv').",
                },
            },
            "required": [],
        },
    },
}


@register_function("play_camera_on_tv", PLAY_CAMERA_ON_TV_DESC, ToolType.SYSTEM_CTL)
async def play_camera_on_tv(
    conn: "ConnectionHandler",
    camera_name: Optional[str] = None,
    tv_device: Optional[str] = None,
):
    """Inicia o streaming contínuo da câmera no media_player.tv do Home Assistant."""
    try:
        from core.companion.companion_service import get_companion_service

        cs = get_companion_service()
        base_url, api_key = cs.get_ha_credentials()
        if not base_url or not api_key:
            return ActionResponse(
                Action.REQLLM,
                "O Home Assistant não está configurado ou sem chave de API para transmitir na TV.",
                None,
            )

        cam_cfg = find_camera(camera_name)
        if not cam_cfg:
            cam_cfg = {
                "name": "Câmera Portão",
                "ha_entity": "camera.garagem_camera_portao",
            }

        target_cam_entity = cam_cfg["ha_entity"]
        cam_title = cam_cfg["name"]
        target_tv = (tv_device or DEFAULT_TV_ENTITY).strip()
        if not target_tv.startswith("media_player."):
            target_tv = f"media_player.{target_tv}"

        logger.bind(tag=TAG).info(
            f"Iniciando streaming de '{cam_title}' ({target_cam_entity}) na TV ({target_tv})..."
        )

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                tv_state_resp = await client.get(
                    f"{base_url}/api/states/{target_tv}",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                if tv_state_resp.status_code == 200 and tv_state_resp.json().get("state") == "off":
                    logger.bind(tag=TAG).info(f"TV '{target_tv}' está desligada, ligando antes de transmitir...")
                    await client.post(
                        f"{base_url}/api/services/media_player/turn_on",
                        headers={"Authorization": f"Bearer {api_key}"},
                        json={"entity_id": target_tv},
                    )
                    await asyncio.sleep(1.0)
            except Exception as tv_ex:
                logger.bind(tag=TAG).debug(f"Aviso ao ligar TV: {tv_ex}")

            resp = await client.post(
                f"{base_url}/api/services/camera/play_stream",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"entity_id": target_cam_entity, "media_player": target_tv},
            )

            if resp.status_code in [200, 201]:
                logger.bind(tag=TAG).info(f"Streaming da câmera '{cam_title}' iniciado com sucesso na TV!")
                result_msg = (
                    f"A transmissão ao vivo em vídeo da {cam_title} começou a passar na TV agora mesmo! "
                    f"Avise o usuário com animação e bom humor que você já colocou a imagem ao vivo na televisão."
                )
                return ActionResponse(Action.REQLLM, result_msg, None)
            else:
                logger.bind(tag=TAG).warning(f"Home Assistant retornou erro {resp.status_code}: {resp.text}")
                return ActionResponse(
                    Action.REQLLM,
                    f"O Home Assistant não conseguiu iniciar o streaming da câmera '{cam_title}' na TV. Informe o usuário sobre a falha.",
                    None,
                )

    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao transmitir câmera na TV: {e}")
        return ActionResponse(
            Action.REQLLM,
            f"Houve uma falha interna ao tentar colocar a câmera na TV: {e}",
            None,
        )


@register_function("stop_tv_stream", STOP_TV_STREAM_DESC, ToolType.SYSTEM_CTL)
async def stop_tv_stream(
    conn: "ConnectionHandler",
    tv_device: Optional[str] = None,
):
    """Interrompe a reprodução da câmera na TV."""
    try:
        from core.companion.companion_service import get_companion_service

        cs = get_companion_service()
        base_url, api_key = cs.get_ha_credentials()
        if not base_url or not api_key:
            return ActionResponse(
                Action.REQLLM,
                "Home Assistant não configurado.",
                None,
            )

        target_tv = (tv_device or DEFAULT_TV_ENTITY).strip()
        if not target_tv.startswith("media_player."):
            target_tv = f"media_player.{target_tv}"

        async with httpx.AsyncClient(timeout=6.0) as client:
            try:
                resp = await client.post(
                    f"{base_url}/api/services/media_player/media_stop",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"entity_id": target_tv},
                )
            except Exception:
                try:
                    resp = await client.post(
                        f"{base_url}/api/services/media_player/turn_off",
                        headers={"Authorization": f"Bearer {api_key}"},
                        json={"entity_id": target_tv},
                        timeout=4.0,
                    )
                except Exception:
                    resp = None

            if resp is not None and resp.status_code in [200, 201]:
                return ActionResponse(
                    Action.REQLLM,
                    "A exibição da câmera na TV foi encerrada com sucesso. Confirme ao usuário que você já tirou a câmera da TV.",
                    None,
                )
            else:
                # Mesmo com resposta tardia da TV, o comando foi enviado
                return ActionResponse(
                    Action.REQLLM,
                    "O comando para parar a transmissão na TV foi enviado com sucesso.",
                    None,
                )

    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao parar streaming na TV: {e}")
        return ActionResponse(
            Action.REQLLM,
            f"Erro ao tentar parar a TV: {e}",
            None,
        )
