import unicodedata
import httpx
from typing import TYPE_CHECKING, Optional, List, Dict, Any
from config.logger import setup_logging
from plugins_func.register import (
    register_function,
    ToolType,
    ActionResponse,
    Action,
)
from core.companion.camera_config import find_camera, CAMERAS_CONFIG

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = "HassShowCameraPlugin"
logger = setup_logging()


def _normalize(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text).encode("ASCII", "ignore").decode("utf-8")
    return text.lower().strip()


HASS_SHOW_CAMERA_DESC = {
    "type": "function",
    "function": {
        "name": "hass_show_camera",
        "description": (
            "Captura instantaneamente uma imagem da câmera de segurança (Portão ou Área) e exibe na telinha LCD da cabeça do robô e no app móvel. "
            "Use quando o usuário pedir para ver uma câmera na tela do robô, ver quem está no portão ou lá fora, como está a garagem, ou olhar uma câmera "
            "(ex: 'me mostra a câmera do portão', 'quem está no portão?', 'como está lá fora?', 'mostra a câmera da área', 'olha o portão pra mim', 'me mostra a câmera'). "
            "ATENÇÃO: Se o usuário pedir especificamente para ver ou passar o vídeo NA TV ('mostra a câmera na TV', 'passa o portão pra TV', 'coloca a câmera na TV'), "
            "NÃO use esta ferramenta; use a ferramenta `play_camera_on_tv`!"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "camera_name": {
                    "type": "string",
                    "description": "Nome ou localização da câmera (ex: 'portão', 'área', 'garagem', 'rua', 'frente', 'quintal'). Se omitido, assume o portão.",
                },
                "entity_id": {
                    "type": "string",
                    "description": "O entity_id exato da câmera no Home Assistant, se já conhecido (ex: 'camera.garagem_camera_portao').",
                },
            },
            "required": [],
        },
    },
}


@register_function("hass_show_camera", HASS_SHOW_CAMERA_DESC, ToolType.SYSTEM_CTL)
async def hass_show_camera(
    conn: "ConnectionHandler",
    camera_name: Optional[str] = None,
    entity_id: Optional[str] = None,
):
    logger.bind(tag=TAG).info(
        f"hass_show_camera chamado | camera_name={camera_name}, entity_id={entity_id}"
    )

    try:
        from core.companion.media_service import get_media_service
        from core.companion.companion_service import get_companion_service
        from core.utils.util import get_local_ip

        companion_svc = get_companion_service()
        media_svc = get_media_service()

        # 1. Tenta correspondência com as câmeras pré-configuradas com RTSP ultrarrápido
        cam_cfg = find_camera(query=camera_name, entity_id=entity_id)
        res = None
        target_title = None
        target_entity = None

        if cam_cfg and cam_cfg.get("rtsp_url"):
            target_title = cam_cfg["name"]
            target_entity = cam_cfg["ha_entity"]
            logger.bind(tag=TAG).info(f"Capturando frame ultrarrápido via RTSP direto para '{target_title}'...")
            res = await media_svc.capture_rtsp_camera_frame(cam_cfg["rtsp_url"], title=target_title)

        # 2. Se o RTSP direto falhar ou não estiver configurado, consulta e faz fallback via Home Assistant
        if not res:
            base_url, api_key = companion_svc.get_ha_credentials()
            if not base_url or not api_key:
                return ActionResponse(
                    Action.REQLLM,
                    "O Home Assistant não está configurado ou a chave de API não foi encontrada.",
                    None,
                )

            available_cameras: List[Dict[str, Any]] = []
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    r = await client.get(
                        f"{base_url}/api/states",
                        headers={"Authorization": f"Bearer {api_key}"},
                    )
                    if r.status_code == 200:
                        for state in r.json():
                            eid = state.get("entity_id", "")
                            if eid.startswith("camera."):
                                fname = state.get("attributes", {}).get("friendly_name", eid)
                                available_cameras.append({"entity_id": eid, "friendly_name": fname})
            except Exception as ex:
                logger.bind(tag=TAG).warning(f"Erro ao consultar câmeras via API do HA: {ex}")

            if not target_entity:
                target_entity = entity_id
                if target_entity and not target_entity.startswith("camera."):
                    target_entity = f"camera.{target_entity}"

            if not target_entity:
                norm_query = _normalize(camera_name or "")
                if norm_query:
                    for cam in available_cameras:
                        norm_fname = _normalize(cam["friendly_name"])
                        norm_eid = _normalize(cam["entity_id"])
                        if norm_query in norm_fname or norm_query in norm_eid or any(w in norm_fname for w in norm_query.split()):
                            target_entity = cam["entity_id"]
                            target_title = cam["friendly_name"]
                            break

                if not target_entity and available_cameras:
                    target_entity = available_cameras[0]["entity_id"]
                    target_title = available_cameras[0]["friendly_name"]

            if not target_title and target_entity:
                for cam in available_cameras:
                    if cam["entity_id"] == target_entity:
                        target_title = cam["friendly_name"]
                        break
                if not target_title:
                    target_title = target_entity.replace("camera.", "").replace("_", " ").title()

            logger.bind(tag=TAG).info(f"Fallback para captura via Home Assistant: {target_entity} ({target_title})")
            res = await media_svc.capture_home_assistant_camera(target_entity, title=target_title)

        if not res:
            return ActionResponse(
                Action.REQLLM,
                f"Tentei obter a imagem da câmera '{target_title or camera_name or 'segurança'}', mas o sinal está indisponível ou demorou para responder. Informe o usuário com gentileza.",
                None,
            )

        local_ip = get_local_ip()
        http_port = 8003
        if getattr(conn, "config", None) and isinstance(conn.config.get("server"), dict):
            http_port = conn.config["server"].get("http_port", 8003)
        full_url = f"http://{local_ip}:{http_port}{res['url']}"

        # 3. Envia para o display LCD da cabeça do robô (duração de 15 segundos)
        await companion_svc.send_to_robot(
            {
                "action": "show_image",
                "url": full_url,
                "title": target_title,
                "duration_ms": 15000,
            },
            fallback_emotion="happy",
        )

        # 4. Notifica o Companion App PWA via WebSocket
        await companion_svc.broadcast_ws(
            {
                "event": "media_display",
                "media": {
                    "type": "image",
                    "title": target_title,
                    "url": res["url"],
                    "full_url": full_url,
                    "extract": f"Câmera em tempo real: {target_title}",
                },
            }
        )

        result_prompt = (
            f"O frame ao vivo da câmera '{target_title}' foi capturado com sucesso e já está sendo exibido na tela LCD da sua cabeça e no aplicativo! "
            f"Diga ao usuário com entusiasmo que você colocou a imagem da câmera na sua telinha agora mesmo para ele ver."
        )
        return ActionResponse(Action.REQLLM, result_prompt, None)

    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro em hass_show_camera: {e}")
        return ActionResponse(
            Action.REQLLM,
            "Houve uma falha ao tentar buscar a imagem da câmera.",
            None,
        )
