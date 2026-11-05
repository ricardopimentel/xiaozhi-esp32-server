import os
import json
import time
import uuid
import threading
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional


class CampaignStatus(str, Enum):
    CREATION = "CREATION"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    FINISHED = "FINISHED"


class TurnPhase(str, Enum):
    CREATION = "CREATION"
    GM_TURN = "GM_TURN"
    PLAYER_TURN = "PLAYER_TURN"
    COMPANION_TURN = "COMPANION_TURN"


PRESET_RPG_THEMES: Dict[str, Dict[str, str]] = {
    "medieval": {
        "id": "medieval",
        "name": "Reinos Arcanos de Eldoria",
        "emoji": "🐉",
        "default_class": "Guerreiro(a) Errante",
        "world_context": (
            "Fantasia medieval épica em Eldoria, onde ruínas antigas guardam relíquias de dragões adormecidos, "
            "guildas de aventureiros disputam contratos perigosos e uma névoa púrpura começou a corromper a Floresta de Âmbar."
        ),
    },
    "cyberpunk": {
        "id": "cyberpunk",
        "name": "Neo-Palmas 2099",
        "emoji": "🌆",
        "default_class": "Mercenário(a) Netrunner",
        "world_context": (
            "Metrópole cyberpunk iluminada por hologramas e chuva ácida no ano 2099. Megacorporações controlam implantes neurais "
            "e satélites orbitais, enquanto mercenários e autômatos rebeldes investigam um código secreto capaz de libertar as IAs."
        ),
    },
    "space": {
        "id": "space",
        "name": "Fronteira Estelar Órion",
        "emoji": "🚀",
        "default_class": "Capitão(ã) Explorador(a)",
        "world_context": (
            "Ficção científica espacial na Nebulosa de Órion. A bordo de uma corveta estelar independente, exploradores "
            "recebem um sinal de socorro vindo de uma estação alienígena abandonada à beira de uma anomalia gravitacional."
        ),
    },
    "mystery": {
        "id": "mystery",
        "name": "Crônicas da Mansão Carmesim",
        "emoji": "🕵️",
        "default_class": "Investigador(a) do Oculto",
        "world_context": (
            "Suspense investigativo e mistério sobrenatural em uma cidade costeira enevoada do século XIX, "
            "onde relógios pararam à meia-noite e artefatos mecânicos ganharam consciência própria dentro de uma mansão ancestral."
        ),
    },
}


@dataclass
class CampaignState:
    campaign_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "u_admin"
    title: str = "Nova Aventura"
    theme: str = "medieval"
    status: str = CampaignStatus.CREATION.value
    turn_phase: str = TurnPhase.CREATION.value
    turn_count: int = 0
    turns_since_summary: int = 0
    action_seq: int = 1
    player_sheet: Dict[str, Any] = field(default_factory=dict)
    companion_sheet: Dict[str, Any] = field(default_factory=dict)
    world_context: str = ""
    story_summary: str = ""
    recent_history: List[Dict[str, Any]] = field(default_factory=list)
    display_log: List[Dict[str, Any]] = field(default_factory=list)
    last_dice_roll: Optional[Dict[str, Any]] = None
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def format_player_sheet_text(self) -> str:
        ps = self.player_sheet or {}
        if isinstance(ps, str):
            return ps
        name = ps.get("name", "Aventureiro")
        cls = ps.get("archetype", "Explorador")
        hp = ps.get("hp", 20)
        max_hp = ps.get("max_hp", 20)
        lvl = ps.get("level", 1)
        skills = ps.get("special_skills") or ps.get("abilities") or "Perícias gerais de combate e sobrevivência"
        inv = ", ".join(ps.get("inventory", [])) or "Equipamento básico de viagem"
        bg = ps.get("background") or ps.get("backstory") or "Líder corajoso da dupla."
        return (
            f"Nome: {name} | Classe: {cls} (Nível {lvl}) | HP: {hp}/{max_hp} | "
            f"Habilidades Especiais / Poderes: {skills} | "
            f"Inventário: {inv} | História e Backstory: {bg}"
        )

    def format_companion_sheet_text(self) -> str:
        cs = self.companion_sheet or {}
        if isinstance(cs, str):
            return cs
        name = cs.get("name", "Luquinhas")
        ctype = cs.get("character_type") or cs.get("race") or cs.get("species") or "Companheiro"
        cls = cs.get("archetype", "Aventureiro")
        hp = cs.get("hp", 18)
        max_hp = cs.get("max_hp", 18)
        skill = cs.get("special_ability", "Apoio e Percepção Aguçada")
        inv = ", ".join(cs.get("inventory", [])) or "Mochila e ferramentas de viagem"
        pers = cs.get("personality", "Leal, espirituoso, criativo e parceiro inseparável do líder.")
        return (
            f"Nome: {name} | Personagem/Raça: {ctype} | Classe: {cls} | HP: {hp}/{max_hp} | "
            f"Habilidade Especial: {skill} | Inventário: {inv} | Personalidade: {pers}"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "campaign_id": self.campaign_id,
            "user_id": self.user_id,
            "title": self.title,
            "theme": self.theme,
            "status": self.status,
            "turn_phase": self.turn_phase,
            "turn_count": self.turn_count,
            "turns_since_summary": self.turns_since_summary,
            "action_seq": self.action_seq,
            "player_sheet": self.player_sheet,
            "companion_sheet": self.companion_sheet,
            "world_context": self.world_context,
            "story_summary": self.story_summary,
            "recent_history": self.recent_history,
            "display_log": self.display_log[-50:],
            "last_dice_roll": self.last_dice_roll,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def to_public_dict(self) -> Dict[str, Any]:
        d = self.to_dict()
        d["game_type"] = "ai_rpg"
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CampaignState":
        return cls(
            campaign_id=str(data.get("campaign_id") or uuid.uuid4()),
            user_id=str(data.get("user_id") or "u_admin"),
            title=str(data.get("title") or "Campanha Salva"),
            theme=str(data.get("theme") or "medieval"),
            status=str(data.get("status") or CampaignStatus.PAUSED.value),
            turn_phase=str(data.get("turn_phase") or TurnPhase.PLAYER_TURN.value),
            turn_count=int(data.get("turn_count") or 0),
            turns_since_summary=int(data.get("turns_since_summary") or 0),
            action_seq=int(data.get("action_seq") or 1),
            player_sheet=data.get("player_sheet") or {},
            companion_sheet=data.get("companion_sheet") or {},
            world_context=str(data.get("world_context") or ""),
            story_summary=str(data.get("story_summary") or ""),
            recent_history=list(data.get("recent_history") or []),
            display_log=list(data.get("display_log") or []),
            last_dice_roll=data.get("last_dice_roll"),
            created_at=float(data.get("created_at") or time.time()),
            updated_at=float(data.get("updated_at") or time.time()),
        )


class CampaignStore:
    """Persistência local em JSON para campanhas de AI RPG."""

    def __init__(self, data_dir: str):
        self.campaigns_dir = os.path.join(data_dir, "rpg_campaigns")
        os.makedirs(self.campaigns_dir, exist_ok=True)
        self._lock = threading.Lock()

    def _file_path(self, campaign_id: str) -> str:
        safe_id = "".join(ch for ch in str(campaign_id) if ch.isalnum() or ch in ("-", "_"))
        return os.path.join(self.campaigns_dir, f"{safe_id}.json")

    def save(self, campaign: CampaignState) -> None:
        campaign.updated_at = time.time()
        path = self._file_path(campaign.campaign_id)
        tmp_path = f"{path}.tmp"
        payload = campaign.to_dict()
        with self._lock:
            os.makedirs(self.campaigns_dir, exist_ok=True)
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)

    def load(self, campaign_id: str) -> Optional[CampaignState]:
        path = self._file_path(campaign_id)
        if not os.path.exists(path):
            return None
        with self._lock:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return CampaignState.from_dict(data)
            except Exception:
                return None

    def delete(self, campaign_id: str, user_id: Optional[str] = None) -> bool:
        path = self._file_path(campaign_id)
        if not os.path.exists(path):
            return False
        with self._lock:
            try:
                if user_id:
                    with open(path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if data.get("user_id") and data.get("user_id") != user_id:
                        return False
                os.remove(path)
                return True
            except Exception:
                return False

    def list_for_user(self, user_id: str) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        if not os.path.exists(self.campaigns_dir):
            return results
        with self._lock:
            for fname in os.listdir(self.campaigns_dir):
                if not fname.endswith(".json"):
                    continue
                fpath = os.path.join(self.campaigns_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if str(data.get("user_id") or "u_admin") != str(user_id or "u_admin"):
                        continue
                    ps = data.get("player_sheet") or {}
                    cs = data.get("companion_sheet") or {}
                    results.append({
                        "campaign_id": data.get("campaign_id"),
                        "title": data.get("title", "Aventura"),
                        "theme": data.get("theme", "medieval"),
                        "status": data.get("status", "PAUSED"),
                        "turn_count": int(data.get("turn_count") or 0),
                        "hero_name": ps.get("name", "Aventureiro") if isinstance(ps, dict) else "Aventureiro",
                        "hero_class": ps.get("archetype", "") if isinstance(ps, dict) else "",
                        "companion_name": cs.get("name", "Luquinhas") if isinstance(cs, dict) else "Luquinhas",
                        "story_preview": (str(data.get("story_summary") or data.get("world_context") or ""))[:140],
                        "updated_at": float(data.get("updated_at") or 0),
                    })
                except Exception:
                    continue
        results.sort(key=lambda x: x.get("updated_at", 0), reverse=True)
        return results
