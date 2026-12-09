import json
import os
import unicodedata
from typing import Optional, Dict, Any

CAMERAS_CONFIG = {
    "portao": {
        "id": "portao",
        "name": "Câmera Portão",
        "aliases": ["portao", "portão", "garagem", "rua", "frente", "entrada", "portaozinho"],
        "rtsp_url": "",
        "ha_entity": "camera.garagem_camera_portao",
    },
    "area": {
        "id": "area",
        "name": "Câmera da Área",
        "aliases": ["area", "área", "quintal", "fundos", "piscina", "churrasqueira", "fundo"],
        "rtsp_url": "",
        "ha_entity": "camera.camera_da_area",
    },
}

# Carrega URLs RTSP locais (com credenciais) de data/.cameras.json, ignorado pelo Git
_CAMERAS_SECRET_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", ".cameras.json")
)
if os.path.exists(_CAMERAS_SECRET_PATH):
    try:
        with open(_CAMERAS_SECRET_PATH, "r", encoding="utf-8") as _f:
            _local_cams = json.load(_f)
        for _cam_id, _cam_data in _local_cams.items():
            if _cam_id in CAMERAS_CONFIG and isinstance(_cam_data, dict):
                CAMERAS_CONFIG[_cam_id].update(_cam_data)
            elif isinstance(_cam_data, dict):
                CAMERAS_CONFIG[_cam_id] = _cam_data
    except Exception:
        pass

DEFAULT_TV_ENTITY = "media_player.tv"


def _normalize(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text).encode("ASCII", "ignore").decode("utf-8")
    return text.lower().strip()


def find_camera(query: Optional[str] = None, entity_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Encontra uma câmera configurada pelo nome falado, alias ou entity_id."""
    if entity_id:
        clean_eid = entity_id if entity_id.startswith("camera.") else f"camera.{entity_id}"
        for cam in CAMERAS_CONFIG.values():
            if cam["ha_entity"] == clean_eid:
                return cam

    norm_q = _normalize(query or "")
    if norm_q:
        for cam in CAMERAS_CONFIG.values():
            if _normalize(cam["name"]) in norm_q or norm_q in _normalize(cam["name"]):
                return cam
            for alias in cam["aliases"]:
                if alias in norm_q or norm_q in alias or any(w in norm_q.split() for w in alias.split()):
                    return cam

    # Padrão: se mencionar apenas "câmera" genérica ou nada, retorna o portão como principal
    return CAMERAS_CONFIG.get("portao")
