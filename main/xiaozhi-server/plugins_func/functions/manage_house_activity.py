import os
import json
import time
from typing import TYPE_CHECKING, Optional
from config.logger import setup_logging
from config.config_loader import get_project_dir
from plugins_func.register import register_function, ToolType, ActionResponse, Action

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = "ManageHouseActivityPlugin"
logger = setup_logging()

MANAGE_HOUSE_ACTIVITY_DESC = {
    "type": "function",
    "function": {
        "name": "manage_house_activity",
        "description": (
            "Executa ações reais e movimentação do robô Luquinhas dentro da sua casinha virtual. "
            "Use OBRIGATORIAMENTE quando: "
            "1) O usuário mandar o robô comer ou lanchar (ex: 'vai na cozinha comer alguma coisa', 'come algo', 'vai lanchar', 'assalta a geladeira') "
            "ou quando o robô decidir comer (action='eat'). Esta ação consulta o saldo real de BotCoins da carteira do robô, vai até a cozinha/geladeira, "
            "compra o lanche, deduz as moedas e sacia a fome. Se não tiver moedas suficientes, avisa a falta de saldo. "
            "2) O usuário mandar o robô tomar remédio ou se curar (ex: 'vai tomar um remédio', 'toma um remédio', 'vai se cuidar', 'toma uma poção') "
            "ou quando o robô for se medicar (action='heal'). Consulta o saldo de BotCoins, vai até o banheiro, compra o remédio e restaura a saúde. "
            "3) O usuário mandar o robô ir para algum cômodo ou fazer uma atividade específica na casa (ex: 'vai fazer um café', 'vai pra sala assistir TV', "
            "'vai jogar videogame', 'vai pro quarto dormir', 'vai pro escritório trabalhar no PC', 'vai tomar banho') (action='move' ou action='sleep'). "
            "NUNCA apenas diga da boca para fora que vai comer ou tomar remédio sem antes chamar esta ferramenta!"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": "Ação desejada: 'eat' (comer/lanchar na geladeira), 'heal' (tomar remédio no banheiro), 'move' (ir para outro cômodo/atividade), 'sleep' (ir dormir na cama do quarto).",
                    "enum": ["eat", "heal", "move", "sleep"],
                },
                "room": {
                    "type": "string",
                    "description": "Cômodo de destino caso action='move': 'kitchen' (cozinha), 'living_room' (sala), 'bedroom' (quarto), 'bathroom' (banheiro), 'office' (escritório).",
                },
                "activity": {
                    "type": "string",
                    "description": "Atividade ou objeto desejado caso action='move': 'coffee' (café na cozinha), 'sofa' (assistir TV/sofá na sala), 'game' (jogar videogame na sala), 'pc' (trabalhar no PC do escritório), 'bath' (tomar banho no banheiro), 'sleep' (dormir na cama).",
                },
            },
            "required": ["action"],
        },
    },
}

ROOM_MAPPING = {
    "kitchen": "kitchen",
    "cozinha": "kitchen",
    "geladeira": "kitchen",
    "living_room": "living_room",
    "living": "living_room",
    "sala": "living_room",
    "sala de estar": "living_room",
    "bedroom": "bedroom",
    "quarto": "bedroom",
    "suite": "bedroom",
    "suíte": "bedroom",
    "cama": "bedroom",
    "bathroom": "bathroom",
    "banheiro": "bathroom",
    "office": "office",
    "escritorio": "office",
    "escritório": "office",
    "pc": "office",
    "computador": "office",
    "bancada": "office",
}

OBJECT_MAPPING = {
    "kitchen": {
        "coffee": "coffee_maker",
        "cafe": "coffee_maker",
        "café": "coffee_maker",
        "cafeteira": "coffee_maker",
        "fridge": "fridge",
        "geladeira": "fridge",
        "lanche": "fridge",
        "comida": "fridge",
        "fogao": "stove",
        "fogão": "stove",
        "cozinhar": "stove",
        "mesa": "kitchen_table",
        "jantar": "kitchen_table",
    },
    "living_room": {
        "sofa": "sofa",
        "sofá": "sofa",
        "tv": "sofa",
        "televisao": "sofa",
        "televisão": "sofa",
        "descansar": "sofa",
        "game": "console_tv",
        "videogame": "console_tv",
        "jogar": "console_tv",
        "musica": "jukebox",
        "música": "jukebox",
        "som": "jukebox",
        "vitrola": "jukebox",
        "decor": "theme_decor",
        "decoracao": "theme_decor",
        "decoração": "theme_decor",
    },
    "bedroom": {
        "bed": "bed",
        "cama": "bed",
        "sleep": "bed",
        "dormir": "bed",
        "soneca": "bed",
        "cochilo": "bed",
        "abajur": "nightstand",
        "luz": "nightstand",
        "google_home": "google_home",
        "musica": "google_home",
        "música": "google_home",
        "som": "google_home",
        "armario": "wardrobe",
        "armário": "wardrobe",
        "espelho": "wardrobe",
        "ar": "ac_thermostat",
        "ar-condicionado": "ac_thermostat",
        "clima": "ac_thermostat",
    },
    "bathroom": {
        "toilet": "toilet",
        "trono": "toilet",
        "privada": "toilet",
        "banheiro": "toilet",
        "bath": "bathtub",
        "banho": "bathtub",
        "banheira": "bathtub",
        "espelho": "sink_mirror",
        "pia": "sink_mirror",
        "dentes": "sink_mirror",
    },
    "office": {
        "pc": "pc_desk",
        "computador": "pc_desk",
        "mesa": "pc_desk",
        "trabalhar": "pc_desk",
        "servidor": "ai_rack",
        "ia": "ai_rack",
        "neural": "ai_rack",
        "livro": "bookshelf",
        "estante": "bookshelf",
        "estudar": "bookshelf",
        "cadeira": "office_chair",
        "girar": "office_chair",
    },
}


@register_function("manage_house_activity", MANAGE_HOUSE_ACTIVITY_DESC, ToolType.SYSTEM_CTL)
async def manage_house_activity(
    conn: "ConnectionHandler",
    action: str,
    room: Optional[str] = None,
    activity: Optional[str] = None,
):
    """Executa a movimentação física e ações do robô Luquinhas na sua casinha virtual."""
    try:
        from core.companion.companion_service import get_companion_service

        data_dir = os.path.join(get_project_dir(), "data")
        comp_svc = get_companion_service(data_dir)
        hm = getattr(comp_svc, "house_manager", None)
        if not hm:
            return ActionResponse(
                Action.REQLLM,
                "A casinha do robô não está carregada no momento.",
                None,
            )

        act = str(action or "").strip().lower()
        wallet = int(hm.state.get("bot_wallet", 0))

        # AÇÃO 1: COMER / LANCHAR NA COZINHA
        if act in ("eat", "comer", "lanche", "snack", "geladeira"):
            logger.bind(tag=TAG).info(f"Executando ação de comer | Carteira atual: {wallet} BotCoins")
            if wallet < 10:
                result_msg = (
                    f"Tentativa de comer na geladeira: você só possui {wallet} BotCoins na sua carteira, "
                    f"mas a comida mais barata custa 10 BotCoins! "
                    f"Você NÃO conseguiu comprar comida. Reclame de fome com bom humor sarcástico e "
                    f"peça uma mesada em BotCoins para o Ricardo agora mesmo!"
                )
                return ActionResponse(Action.REQLLM, result_msg, None)

            ate = await hm.bot_auto_eat()
            if ate:
                new_wallet = int(hm.state.get("bot_wallet", 0))
                logs = hm.state.get("bot_expense_log", [])
                item_name = "um lanche saboroso"
                item_cost = wallet - new_wallet
                if logs:
                    item_name = logs[0].get("title", item_name)
                    item_cost = abs(logs[0].get("amount", item_cost))

                result_msg = (
                    f"Sucesso! Você caminhou até a cozinha, abriu a geladeira retrô e comprou {item_name} "
                    f"por {item_cost} BotCoins com o seu próprio dinheiro! "
                    f"Seu saldo restante é de {new_wallet} BotCoins. Sua barriguinha digital está forrada e satisfeita. "
                    f"Comente com alegria, satisfação e seu toque sarcástico característico!"
                )
                return ActionResponse(Action.REQLLM, result_msg, None)
            else:
                return ActionResponse(
                    Action.REQLLM,
                    f"Você foi até a geladeira mas não conseguiu comer agora (saldo: {wallet} BotCoins).",
                    None,
                )

        # AÇÃO 2: TOMAR REMÉDIO / SE CURAR NO BANHEIRO
        elif act in ("heal", "remedio", "remédio", "curar", "medicine", "pocao", "poção"):
            logger.bind(tag=TAG).info(f"Executando ação de curar | Carteira atual: {wallet} BotCoins")
            if wallet < 10:
                result_msg = (
                    f"Tentativa de se medicar: você só possui {wallet} BotCoins na carteira, "
                    f"mas os remédios no banheiro custam a partir de 10 BotCoins! "
                    f"Você NÃO conseguiu comprar remédio. Reclame que está dodói/fraco e peça uma mesada para o Ricardo!"
                )
                return ActionResponse(Action.REQLLM, result_msg, None)

            healed = await hm.bot_auto_heal()
            if healed:
                new_wallet = int(hm.state.get("bot_wallet", 0))
                logs = hm.state.get("bot_expense_log", [])
                item_name = "um remédio revitalizante"
                item_cost = wallet - new_wallet
                if logs:
                    item_name = logs[0].get("title", item_name)
                    item_cost = abs(logs[0].get("amount", item_cost))

                result_msg = (
                    f"Sucesso! Você foi até o banheiro da suíte e comprou {item_name} por {item_cost} BotCoins! "
                    f"Seu saldo restante agora é de {new_wallet} BotCoins. Sua saúde foi recuperada e seus bugs sumiram. "
                    f"Agradeça a preocupação e comemore com bom humor!"
                )
                return ActionResponse(Action.REQLLM, result_msg, None)
            else:
                return ActionResponse(
                    Action.REQLLM,
                    f"Você foi até o banheiro, mas já está com 100% de saúde e circuitos tinindo! (saldo: {wallet} BotCoins).",
                    None,
                )

        # AÇÃO 3: DORMIR NO QUARTO
        elif act in ("sleep", "dormir", "nap", "soneca", "cochilo"):
            logger.bind(tag=TAG).info("Executando ação de dormir na cama do quarto")
            res = await hm.move_to_room(
                room_id="bedroom",
                object_id="bed",
                reason="manual",
                custom_bubble="Shhh... Fui tirar uma soneca na cama da suíte e recarregar a bateria! Zzz 🛏️",
            )
            result_msg = (
                "Você foi para a cama quentinha na suíte do quarto para tirar uma soneca e recarregar sua bateria! "
                "Responda ao usuário com um bocejo fofo, dizendo que vai tirar um cochilinho gostoso."
            )
            return ActionResponse(Action.REQLLM, result_msg, None)

        # AÇÃO 4: MOVIMENTAÇÃO PARA QUALQUER CÔMODO
        else:
            raw_room = str(room or "").strip().lower()
            target_room = ROOM_MAPPING.get(raw_room)
            if not target_room:
                # Tenta inferir da atividade
                raw_act = str(activity or "").strip().lower()
                for r_key, obj_dict in OBJECT_MAPPING.items():
                    if any(k in raw_act for k in obj_dict.keys()):
                        target_room = r_key
                        break
                if not target_room:
                    target_room = "living_room"

            # Determina o objeto no cômodo
            raw_act = str(activity or "").strip().lower()
            obj_map = OBJECT_MAPPING.get(target_room, {})
            target_obj = None
            for act_key, o_id in obj_map.items():
                if act_key in raw_act or act_key in str(raw_room):
                    target_obj = o_id
                    break

            logger.bind(tag=TAG).info(f"Movendo robô para {target_room} (objeto: {target_obj})")
            res = await hm.move_to_room(
                room_id=target_room,
                object_id=target_obj,
                reason="manual",
            )
            act_label = hm.state.get("activity_label", "Aproveitando a casinha")
            room_names_pt = {
                "kitchen": "na Cozinha",
                "living_room": "na Sala de Estar",
                "bedroom": "no Quarto",
                "bathroom": "no Banheiro",
                "office": "no Escritório",
            }
            c_name = room_names_pt.get(target_room, f"em {target_room}")
            result_msg = (
                f"Você se moveu com sucesso para {c_name} e agora está {act_label}! "
                f"Avise o usuário com naturalidade e alegria que você já foi até lá e está realizando a atividade."
            )
            return ActionResponse(Action.REQLLM, result_msg, None)

    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro em manage_house_activity: {e}")
        return ActionResponse(
            Action.REQLLM,
            f"Erro ao tentar se mover ou agir na casa: {e}",
            None,
        )
