import os
import json
import time
from typing import TYPE_CHECKING
from config.logger import setup_logging
from config.config_loader import get_project_dir
from plugins_func.register import register_function, ToolType, ActionResponse, Action

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = "ManageBotCoinsPlugin"
logger = setup_logging()

GET_BOT_FINANCES_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "get_bot_finances",
        "description": (
            "Consulta o extrato financeiro detalhado e a carteira de BotCoins do robô Luquinhas. "
            "Retorna o saldo real e exato de BotCoins na carteira do robô, o histórico de mesadas recebidas "
            "(com quem doou, valor e data/hora), o saldo de BotCoins do usuário atual e o extrato detalhado "
            "com os últimos gastos que o robô realizou na casinha (lanches/comidas na geladeira ou remédios/curativos no banheiro). "
            "Use OBRIGATORIAMENTE quando perguntarem sobre BotCoins, carteira do robô, quanto o robô tem de dinheiro, "
            "no que ele gastou, quem deu a mesada para ele, ou quando pedirem o extrato financeiro."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
}


@register_function("get_bot_finances", GET_BOT_FINANCES_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def get_bot_finances(conn: "ConnectionHandler"):
    """Consulta o extrato financeiro do robô e quem deu mesada."""
    try:
        from core.companion.companion_service import get_companion_service
        from core.console.user_service import UserService

        data_dir = os.path.join(get_project_dir(), "data")
        comp_svc = get_companion_service(data_dir)
        hm = getattr(comp_svc, "house_manager", None)

        bot_wallet = 0
        expenses_log = []

        if hm and getattr(hm, "state", None):
            bot_wallet = int(hm.state.get("bot_wallet", 0))
            expenses_log = hm.state.get("bot_expense_log", [])
        else:
            h_path = os.path.join(data_dir, "companion_house.json")
            if os.path.exists(h_path):
                with open(h_path, "r", encoding="utf-8") as f:
                    h_data = json.load(f)
                    bot_wallet = int(h_data.get("bot_wallet", 0))
                    expenses_log = h_data.get("bot_expense_log", [])

        # Identifica usuário atual
        speaker = getattr(conn, "current_speaker", "") or "Ricardo"
        speaker_clean = speaker.replace("_conhecido", "").strip() or "Ricardo"
        user_botcoins = 0

        target_uid = "u_admin" if speaker_clean.lower() == "ricardo" else None
        u_svc = UserService.get_instance(data_dir)
        if not target_uid:
            for u in u_svc._load_users():
                if (u.get("speaker_name") or "").lower() == speaker_clean.lower() or (u.get("name") or "").lower() == speaker_clean.lower() or (u.get("username") or "").lower() == speaker_clean.lower():
                    target_uid = u.get("id")
                    break

        if target_uid:
            u_prof = comp_svc.get_profile(user_id=target_uid)
            user_botcoins = int(u_prof.get("botcoins", 0))

        # Separa mesadas e despesas
        allowances = []
        recent_expenses = []
        for item in expenses_log:
            if item.get("type") == "deposit":
                if len(allowances) < 5:
                    allowances.append(item)
            elif item.get("type") == "expense":
                if len(recent_expenses) < 8:
                    recent_expenses.append(item)

        lines = [
            f"=== EXTRATO DE BOTCOINS DO ROBÔ LUQUINHAS ===",
            f"• Saldo atual na carteira do robô: {bot_wallet} BotCoins (🪙)",
            f"• Saldo do usuário ({speaker_clean}): {user_botcoins} BotCoins (🪙)",
        ]

        if allowances:
            lines.append("\n=== HISTÓRICO DE MESADAS RECEBIDAS PELO ROBÔ ===")
            for a in allowances:
                donor = a.get("donor_name") or "usuário"
                amt = a.get("amount", 0)
                ts = a.get("timestamp", time.time())
                date_str = time.strftime("%d/%m/%Y às %H:%M", time.localtime(ts))
                lines.append(f"  - {amt} BotCoins dados por {donor} ({date_str})")
        else:
            lines.append("\n• Nenhuma mesada recente registrada.")

        if recent_expenses:
            lines.append("\n=== ÚLTIMOS GASTOS AUTÔNOMOS DO ROBÔ NA CASA ===")
            for e in recent_expenses:
                title = e.get("title", "Gasto")
                amt = abs(e.get("amount", 0))
                desc = e.get("description", "")
                ts = e.get("timestamp", time.time())
                date_str = time.strftime("%d/%m às %H:%M", time.localtime(ts))
                lines.append(f"  - {title}: -{amt} BotCoins [{date_str}] ({desc})")
        else:
            lines.append("\n• O robô ainda não realizou nenhum gasto autônomo recente.")

        lines.append(
            "\nDIRETRIZ DE RESPOSTA AO USUÁRIO: Use esses dados exatos para responder ao usuário com naturalidade e bom humor. "
            f"Confirme que você tem exatamente {bot_wallet} BotCoins, mencione quem te deu a mesada e liste os lanches ou itens comprados. "
            "Não invente valores como '189 mil', são 189 moedas reais!"
        )

        return ActionResponse(Action.REQLLM, "\n".join(lines), None)

    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao consultar finanças do robô: {e}")
        return ActionResponse(Action.REQLLM, f"Erro ao acessar dados de BotCoins: {e}", None)
