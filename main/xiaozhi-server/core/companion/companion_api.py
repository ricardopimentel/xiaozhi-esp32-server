import os
import json
import time
import uuid
import asyncio
from aiohttp import web, WSMsgType
from config.logger import setup_logging
from config.config_loader import get_project_dir
from core.companion.companion_service import get_companion_service
from core.companion.game_engine import CompanionGameEngine
from core.companion.rpg import RPGSessionManager
from core.companion.house_manager import HouseManager
from core.console.user_service import UserService

TAG = "CompanionAPI"


class CompanionHandler:
    def __init__(self, config: dict, console_handler=None):
        self.config = config
        self.console_handler = console_handler
        self.logger = setup_logging()
        self.project_dir = get_project_dir()
        self.data_dir = os.path.join(self.project_dir, "data")
        self.static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
        os.makedirs(self.static_dir, exist_ok=True)

        self.service = get_companion_service(self.data_dir, console_handler=console_handler)
        self.game_engine = CompanionGameEngine(self.service)
        self.service.game_engine = self.game_engine
        self.rpg_manager = RPGSessionManager(self.service, self.data_dir)
        self.service.rpg_manager = self.rpg_manager
        self.house_manager = HouseManager(self.service, self.data_dir)
        self.service.house_manager = self.house_manager
        self.user_service = UserService.get_instance(self.data_dir)
        self._telemetry_task = None
        self.pending_invites = {}

    def _cors_headers(self) -> dict:
        return {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Authorization",
            "Access-Control-Allow-Private-Network": "true",
            "Cache-Control": "no-store, no-cache, must-revalidate",
        }

    def _json(self, data: dict, status: int = 200) -> web.Response:
        return web.json_response(data, status=status, headers=self._cors_headers())

    def register_routes(self, app: web.Application):
        # Rotas da PWA Mobile (/app)
        app.router.add_get("/app", self.handle_app_index)
        app.router.add_get("/app/", self.handle_app_index)
        app.router.add_get("/app/manifest.json", self.handle_manifest)
        app.router.add_get("/app/sw.js", self.handle_sw)
        app.router.add_static("/app/static/", self.static_dir, name="companion_static")

        # WebSocket em Tempo Real (/ws/app)
        app.router.add_get("/ws/app", self.handle_ws)

        # Endpoints REST (/api/app/*)
        routes = [
            ("GET", "/api/app/state", self.handle_get_state),
            ("POST", "/api/app/feed", self.handle_post_feed),
            ("POST", "/api/app/heal", self.handle_post_heal),
            ("POST", "/api/app/pet", self.handle_post_pet),
            ("POST", "/api/app/accessory", self.handle_post_accessory),
            ("POST", "/api/app/puppet", self.handle_post_puppet),
            ("POST", "/api/app/dance", self.handle_post_dance),
            ("POST", "/api/app/pomodoro", self.handle_post_pomodoro),
            ("POST", "/api/app/profile", self.handle_post_profile),
            ("POST", "/api/app/login", self.handle_post_login),
            ("POST", "/api/app/auth/verify", self.handle_post_auth_verify),
            ("POST", "/api/app/logout", self.handle_post_logout),
            ("GET", "/api/app/users/online", self.handle_get_online_users),
            ("POST", "/api/app/game/invite/send", self.handle_post_game_invite_send),
            ("POST", "/api/app/game/invite/respond", self.handle_post_game_invite_respond),
            ("POST", "/api/app/game/invite/cancel", self.handle_post_game_invite_cancel),
            ("POST", "/api/app/game/start", self.handle_post_game_start),
            ("POST", "/api/app/game/action", self.handle_post_game_action),
            ("GET", "/api/app/rpg/state", self.handle_get_rpg_state),
            ("POST", "/api/app/rpg/start", self.handle_post_rpg_start),
            ("POST", "/api/app/rpg/action", self.handle_post_rpg_action),
            ("GET", "/api/app/rpg/audio/{filename}", self.handle_get_rpg_audio),
            ("GET", "/api/app/house/state", self.handle_get_house_state),
            ("POST", "/api/app/house/action", self.handle_post_house_action),
            ("GET", "/api/app/house/lcd_sign.jpg", self.handle_get_house_lcd_sign),
            ("POST", "/api/app/bot/transfer_coins", self.handle_post_bot_transfer_coins),
            ("GET", "/api/app/bot/expenses", self.handle_get_bot_expenses),
            ("POST", "/api/app/ha/climate/control", self.handle_post_ha_climate_control),
            ("POST", "/api/app/ha/light/control", self.handle_post_ha_light_control),
            ("POST", "/api/app/interact", self.handle_post_interact),
            ("POST", "/api/app/timer", self.handle_post_timer),
            ("GET", "/api/app/ha/shopping_list", self.handle_get_ha_shopping_list),
            ("POST", "/api/app/ha/shopping_list/add", self.handle_post_ha_shopping_add),
            ("POST", "/api/app/ha/shopping_list/remove", self.handle_post_ha_shopping_remove),
            ("POST", "/api/app/ha/shopping_list/toggle", self.handle_post_ha_shopping_toggle),
            ("GET", "/api/app/ha/media/players", self.handle_get_ha_media_players),
            ("POST", "/api/app/ha/media/play", self.handle_post_ha_media_play),
            ("POST", "/api/app/ha/media/control", self.handle_post_ha_media_control),
            ("GET", "/api/app/ha/playlists", self.handle_get_ha_playlists),
            ("POST", "/api/app/ha/playlists/save", self.handle_post_ha_playlists_save),
            ("GET", "/api/app/ha/camera/snapshot/{entity_id}", self.handle_get_ha_camera_snapshot),
            ("POST", "/api/app/ha/camera/display", self.handle_post_ha_camera_display),
            ("GET", "/api/companion/media/view/{filename}", self.handle_get_media_view),
            ("GET", "/api/companion/media/gif/{filename}", self.handle_get_media_gif),
            ("GET", "/api/companion/media/recent", self.handle_get_media_recent),
            ("POST", "/api/companion/media/display", self.handle_post_media_display),
            ("POST", "/api/companion/media/search", self.handle_post_media_search),
            ("GET", "/api/companion/weather", self.handle_get_weather),
            ("POST", "/api/companion/weather/display", self.handle_post_weather_display),
        ]
        for method, path, handler in routes:
            if method == "GET":
                app.router.add_get(path, handler)
            else:
                app.router.add_post(path, handler)
            app.router.add_options(path, self.handle_options)

    def start_telemetry_loop(self):
        if self._telemetry_task is None or self._telemetry_task.done():
            self._telemetry_task = asyncio.create_task(self._telemetry_loop())
        if hasattr(self, "house_manager") and self.house_manager:
            self.house_manager.start_background_loop()

    async def _telemetry_loop(self):
        tick = 0
        while True:
            try:
                await asyncio.sleep(2)
                tick += 1
                if self.service.ws_clients:
                    # Polling ativo dos sensores físicos do robô via MCP
                    ps = getattr(self.service.console_handler, "proactive_service", None) if self.service.console_handler else None
                    if ps:
                        conn = ps.get_active_robot_connection()
                        if conn and not ps._is_conn_busy(conn):
                            try:
                                await ps.poll_robot_mcp_status(conn)
                            except Exception:
                                pass

                    payload = {
                        "event": "telemetry",
                        "robot": self.service.get_robot_live_state(),
                        "routine": self.service.get_current_routine(),
                        "active_timer": self.service.get_active_timer_snapshot(),
                        "last_speech": self.service.last_robot_speech,
                    }
                    # Sincronização passiva de vitais não envia comandos espúrios de feed/heal ao robô
                    if tick % 2 == 0 and hasattr(self.service, "media_service") and self.service.media_service:
                        try:
                            payload["active_media_list"] = await self.service.media_service.query_home_assistant_media()
                        except Exception:
                            pass
                    await self.service.broadcast_ws(payload)
            except asyncio.CancelledError:
                break
            except Exception:
                pass

    async def handle_options(self, request: web.Request) -> web.Response:
        return web.Response(status=204, headers=self._cors_headers())

    async def handle_app_index(self, request: web.Request) -> web.Response:
        index_path = os.path.join(self.static_dir, "index.html")
        if not os.path.exists(index_path):
            return web.Response(text="Companion App static files missing.", status=404)
        return web.FileResponse(
            index_path,
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Private-Network": "true",
            }
        )

    async def handle_manifest(self, request: web.Request) -> web.Response:
        manifest_path = os.path.join(self.static_dir, "manifest.json")
        if not os.path.exists(manifest_path):
            return self._json({"name": "Robô Companion"}, status=200)
        return web.FileResponse(manifest_path, headers={"Content-Type": "application/manifest+json"})

    async def handle_sw(self, request: web.Request) -> web.Response:
        sw_path = os.path.join(self.static_dir, "sw.js")
        if not os.path.exists(sw_path):
            return web.Response(text="self.addEventListener('install', () => self.skipWaiting());", content_type="application/javascript")
        return web.FileResponse(
            sw_path,
            headers={
                "Content-Type": "application/javascript",
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Private-Network": "true",
            }
        )

    async def handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=25)
        await ws.prepare(request)
        user = self._get_request_user(request)
        user_id = user.get("id", "u_admin")
        ws["user_id"] = user_id
        self.service.ws_clients.add(ws)
        self.start_telemetry_loop()

        # Notifica presença online do usuário
        asyncio.create_task(self.service.broadcast_ws({
            "event": "user_presence",
            "user_id": user_id,
            "online": True
        }))

        try:
            active_games = {
                k: self.game_engine._public_state(v, target_user_id=user_id)
                for k, v in self.game_engine.sessions.items()
            }
            await ws.send_str(json.dumps({
                "event": "init",
                "data": self.service.build_full_snapshot(user_id=user_id),
                "active_games": active_games,
                "rpg": self.rpg_manager.get_state_for_user(user_id),
                "house": self.house_manager.get_public_state(),
            }, ensure_ascii=False))

            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        payload = json.loads(msg.data)
                        cmd = payload.get("cmd")
                        if cmd not in ("ping", "pong") and hasattr(self.service, "notify_user_interaction"):
                            self.service.notify_user_interaction()
                        if cmd == "ping":
                            await ws.send_str(json.dumps({"event": "pong"}))
                        elif cmd == "pet":
                            spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
                            await self.service.handle_pet(user_id=user_id, speaker_name=spk)
                        elif cmd == "game_focus":
                            gt = payload.get("game_type") or None
                            if gt == "pixel_house":
                                gt = None
                            ws["active_game"] = gt
                            self.logger.bind(tag=TAG).info(f"[WS] game_focus atualizado por {user_id}: {gt}")
                            if gt:
                                if hasattr(self, "house_manager") and self.house_manager:
                                    asyncio.create_task(self.house_manager.wake_up_for_game(gt))
                            else:
                                if hasattr(self, "house_manager") and self.house_manager:
                                    asyncio.create_task(self.house_manager.on_game_ended())
                        elif payload.get("action") == "audio_input":
                            asyncio.create_task(self.rpg_manager.handle_player_input(user_id, str(payload.get("payload") or ""), source="ws"))
                        elif payload.get("action") == "pass_turn":
                            asyncio.create_task(self.rpg_manager.handle_pass_turn(user_id))
                        elif payload.get("action") == "game_command" and payload.get("cmd") == "save_and_quit":
                            asyncio.create_task(self.rpg_manager.save_and_quit(user_id))
                    except Exception:
                        pass
                elif msg.type == WSMsgType.ERROR:
                    break
        finally:
            self.service.ws_clients.discard(ws)
            has_other_ws = any(getattr(w, "get", lambda k, d=None: None)("user_id") == user_id for w in self.service.ws_clients)
            if not has_other_ws:
                asyncio.create_task(self.service.broadcast_ws({
                    "event": "user_presence",
                    "user_id": user_id,
                    "online": False
                }))
        return ws

    def _get_request_user(self, request: web.Request, body: dict = None) -> dict:
        token = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
        if not token and body and isinstance(body, dict):
            token = body.get("token")
        if not token:
            token = request.query.get("token")
        if token:
            sess = self.user_service.verify_token(token)
            if sess:
                u = self.user_service.get_user_by_id(sess.get("user_id"))
                if u:
                    return u
        return self.user_service.get_default_user()

    async def handle_get_state(self, request: web.Request) -> web.Response:
        user = self._get_request_user(request)
        user_id = user.get("id", "u_admin")
        active_games = {
            k: self.game_engine._public_state(v, target_user_id=user_id)
            for k, v in self.game_engine.sessions.items()
        }
        snap = self.service.build_full_snapshot(user_id=user_id)
        snap["active_games"] = active_games
        snap["rpg"] = self.rpg_manager.get_state_for_user(user_id)
        snap["house"] = self.house_manager.get_public_state()
        return self._json({"success": True, **snap})

    async def _read_body(self, request: web.Request) -> dict:
        try:
            data = await request.json()
            if isinstance(data, dict) and data.get("action") != "roam_now":
                if hasattr(self.service, "notify_user_interaction"):
                    self.service.notify_user_interaction()
            return data
        except Exception:
            return {}

    async def handle_post_feed(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
        res = await self.service.handle_feed(str(body.get("food_id", "burger")), user_id=user_id, speaker_name=spk)
        return self._json(res)

    async def handle_post_heal(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
        res = await self.service.handle_heal(str(body.get("med_id", "pill")), user_id=user_id, speaker_name=spk)
        return self._json(res)

    async def handle_post_pet(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
        res = await self.service.handle_pet(user_id=user_id, speaker_name=spk)
        return self._json(res)

    async def handle_post_accessory(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        res = await self.service.handle_accessory(int(body.get("accessory_id", 0)), user_id=user_id)
        return self._json(res)

    async def handle_post_puppet(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        res = await self.service.handle_puppet(
            reaction_id=str(body.get("reaction_id", "")),
            custom_speech=str(body.get("speech", "")),
        )
        return self._json(res)

    async def handle_post_dance(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        res = await self.service.handle_dance_party(bool(body.get("sync_ha_lights", False)))
        return self._json(res)

    async def handle_post_pomodoro(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
        res = await self.service.handle_pomodoro(
            active=bool(body.get("active", True)),
            duration_min=int(body.get("duration_min", 25)),
            user_id=user_id,
            speaker_name=spk,
        )
        return self._json(res)

    async def handle_post_profile(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        name = str(body.get("pet_name", "")).strip()
        if not name:
            return self._json({"success": False, "error": "Nome inválido."})
        profile = self.service.get_profile(user_id=user_id)
        profile["pet_name"] = name[:24]
        self.service.save_profile(profile, user_id=user_id)
        snap = self.service.build_full_snapshot(user_id=user_id)
        await self.service.broadcast_ws({"event": "state_update", "data": snap})
        return self._json({"success": True, "data": snap})

    async def handle_get_online_users(self, request: web.Request) -> web.Response:
        current_user = self._get_request_user(request)
        current_user_id = current_user.get("id", "u_admin")

        # Obter IDs dos usuários conectados via WebSocket
        online_user_ids = set()
        for ws in list(self.service.ws_clients):
            uid = getattr(ws, "get", lambda k, d=None: None)("user_id")
            if uid:
                online_user_ids.add(uid)

        # Se houver usuários registrados no UserService, filtrar os que estão online
        all_users = self.user_service.list_users()
        online_list = []
        for u in all_users:
            # Não incluir o próprio usuário na lista de convidados
            if u.get("id") != current_user_id:
                is_online = (u.get("id") in online_user_ids)
                online_list.append({
                    "id": u.get("id"),
                    "name": u.get("speaker_name") or u.get("name") or u.get("username"),
                    "username": u.get("username"),
                    "online": is_online
                })

        return self._json({"success": True, "users": online_list})

    async def handle_post_game_invite_send(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        host_id = user.get("id", "u_admin")
        host_name = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")

        guest_id = body.get("invited_user_id")
        game_type = str(body.get("game_type", "uno"))

        if not guest_id:
            return self._json({"success": False, "error": "ID do jogador convidado não fornecido."})

        guest_user = self.user_service.get_user_by_id(guest_id)
        if not guest_user:
            return self._json({"success": False, "error": "Jogador convidado não encontrado."})

        guest_name = guest_user.get("speaker_name") or guest_user.get("name") or guest_user.get("username")

        is_online = any(getattr(ws, "get", lambda k, d=None: None)("user_id") == guest_id for ws in self.service.ws_clients)
        if not is_online:
            return self._json({"success": False, "error": f"{guest_name} está offline no momento."})

        invite_id = f"inv_{uuid.uuid4().hex[:8]}"
        now = time.time()
        invite = {
            "invite_id": invite_id,
            "game_type": game_type,
            "host_id": host_id,
            "host_name": host_name,
            "guest_id": guest_id,
            "guest_name": guest_name,
            "created_at": now,
            "expires_at": now + 35,
            "status": "pending"
        }
        self.pending_invites[invite_id] = invite

        await self.service.broadcast_ws({
            "event": "game_invite_received",
            "invite": invite
        })

        return self._json({"success": True, "invite": invite})

    async def handle_post_game_invite_respond(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")

        invite_id = body.get("invite_id")
        action = body.get("action")

        invite = self.pending_invites.get(invite_id)
        if not invite:
            return self._json({"success": False, "error": "Convite expirado ou não encontrado."})

        if invite.get("status") != "pending":
            return self._json({"success": False, "error": f"Convite já foi {invite.get('status')}."})

        if time.time() > invite.get("expires_at", 0):
            invite["status"] = "expired"
            return self._json({"success": False, "error": "Convite expirou."})

        if action == "accept":
            invite["status"] = "accepted"
            res = await self.game_engine.start_game(
                invite["game_type"],
                user_id=invite["host_id"],
                speaker_name=invite["host_name"],
                invited_user_id=invite["guest_id"]
            )
            await self.service.broadcast_ws({
                "event": "game_invite_accepted",
                "invite": invite,
                "game_type": invite["game_type"]
            })
            guest_game = self.game_engine._public_state(self.game_engine.sessions.get(invite["game_type"]), target_user_id=invite["guest_id"]) if invite["game_type"] in self.game_engine.sessions else res.get("game")
            return self._json({"success": True, "status": "accepted", "game": guest_game})

        elif action == "decline":
            invite["status"] = "declined"
            await self.service.broadcast_ws({
                "event": "game_invite_declined",
                "invite": invite
            })
            return self._json({"success": True, "status": "declined"})

        return self._json({"success": False, "error": "Ação inválida."})

    async def handle_post_game_invite_cancel(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        invite_id = body.get("invite_id")
        invite = self.pending_invites.get(invite_id)
        if invite and invite.get("status") == "pending":
            invite["status"] = "canceled"
            await self.service.broadcast_ws({
                "event": "game_invite_canceled",
                "invite": invite
            })
        return self._json({"success": True})

    async def handle_post_game_start(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
        game_type = str(body.get("game_type", "snakes_ladders"))
        invited_user_id = body.get("invited_user_id")

        res = await self.game_engine.start_game(
            game_type,
            user_id=user_id,
            speaker_name=spk,
            invited_user_id=invited_user_id
        )
        if res.get("success") and game_type in self.game_engine.sessions:
            res["game"] = self.game_engine._public_state(self.game_engine.sessions[game_type], target_user_id=user_id)
        return self._json(res)

    async def handle_post_game_action(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
        game_type = str(body.get("game_type", ""))
        action = str(body.get("action", ""))
        payload = body.get("payload") if isinstance(body.get("payload"), dict) else body
        res = await self.game_engine.handle_action(
            game_type, action, payload,
            user_id=user_id,
            speaker_name=spk,
        )
        if res.get("success") and game_type in self.game_engine.sessions:
            res["game"] = self.game_engine._public_state(self.game_engine.sessions[game_type], target_user_id=user_id)
        return self._json(res)

    async def handle_post_login(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        username = str(body.get("username", "")).strip()
        password = str(body.get("password", "")).strip()
        if not username or not password:
            return self._json({"success": False, "error": "Informe o usuário e a senha."}, status=400)

        auth_res = self.user_service.authenticate(username, password)
        if not auth_res:
            return self._json({"success": False, "error": "Usuário ou senha incorretos."}, status=401)
        return self._json({"success": True, "token": auth_res["token"], "user": auth_res["user"]})

    async def handle_post_auth_verify(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        token = body.get("token") or request.headers.get("Authorization", "").replace("Bearer ", "").strip()
        if not token:
            return self._json({"success": False, "error": "Token ausente."}, status=401)
        sess = self.user_service.verify_token(token)
        if not sess:
            return self._json({"success": False, "error": "Sessão inválida ou expirada."}, status=401)
        user = self.user_service.get_user_by_id(sess.get("user_id"))
        user_data = {
            "id": sess.get("user_id"),
            "username": sess.get("username"),
            "name": user.get("name") if user else sess.get("name"),
            "speaker_id": user.get("speaker_id") if user else sess.get("speaker_id", ""),
            "speaker_name": (user.get("speaker_name") if user else sess.get("speaker_name")) or (user.get("name") if user else sess.get("name")),
            "role": user.get("role") if user else sess.get("role")
        }
        return self._json({"success": True, "user": user_data})

    async def handle_post_logout(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        token = body.get("token") or request.headers.get("Authorization", "").replace("Bearer ", "").strip()
        if token:
            self.user_service.revoke_token(token)
        return self._json({"success": True})

    async def handle_post_interact(self, request: web.Request) -> web.Response:
        try:
            body = await self._read_body(request)
            user = self._get_request_user(request, body)
            user_id = user.get("id", "u_admin")
            spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
            spk_clean = str(spk).strip() or "Amigo"

            text = (body.get("text") or "").strip()
            if not text:
                return self._json({"success": False, "error": "Texto ou mensagem de voz não reconhecida."}, status=400)

            ch = self.console_handler
            if ch and hasattr(ch, "chat_service"):
                def _is_ws_open(ws):
                    if ws is None:
                        return False
                    state = getattr(ws, "state", None)
                    if state is not None:
                        return getattr(state, "name", str(state)) == "OPEN"
                    return not getattr(ws, "closed", True)

                active_conn = None
                if ch.ws_server and getattr(ch.ws_server, "active_connections", None):
                    conns = [c for c in ch.ws_server.active_connections.values() if _is_ws_open(getattr(c, "websocket", None))]
                    if conns:
                        active_conn = conns[0]

                conn_to_use = active_conn if active_conn is not None else ch._get_or_create_virtual_conn()

                conn_to_use.server_standby = False
                conn_to_use.last_activity_time = time.time() * 1000
                conn_to_use.client_abort = False
                conn_to_use.current_speaker = spk_clean
                conn_to_use.last_user_query = text
                conn_to_use.last_recording_id = None

                msgs_before = len(ch.chat_service.get_messages_by_speaker(spk_clean))
                diag_before = len(conn_to_use.dialogue.get_llm_dialogue()) if hasattr(conn_to_use, "dialogue") else 0

                await asyncio.to_thread(conn_to_use.chat, text)

                msgs = ch.chat_service.get_messages_by_speaker(spk_clean)
                robot_response = ""
                if len(msgs) > msgs_before:
                    for m in reversed(msgs[msgs_before:]):
                        if m.get("sender") == "robot" and m.get("text"):
                            robot_response = m.get("text")
                            break

                if not robot_response and hasattr(conn_to_use, "dialogue"):
                    curr_diag = conn_to_use.dialogue.get_llm_dialogue()
                    if len(curr_diag) > diag_before:
                        for m in reversed(curr_diag[diag_before:]):
                            if m.get("role") == "assistant" and m.get("content"):
                                robot_response = m.get("content")
                                break

                if not robot_response:
                    robot_response = "Entendido!"

                # Atualiza a última fala no companion_service e transmite via websocket isoladamente para o usuário
                now_ms = int(time.time() * 1000)
                speech_data = {
                    "text": robot_response,
                    "speaker": spk_clean,
                    "timestamp": now_ms,
                    "user_id": user_id,
                    "is_multiplayer": False,
                }
                if not hasattr(self.service, "user_last_speech") or self.service.user_last_speech is None:
                    self.service.user_last_speech = {}
                self.service.user_last_speech[user_id] = speech_data
                self.service.last_robot_speech = speech_data
                await self.service.broadcast_ws({
                    "event": "robot_speech",
                    "speech": speech_data,
                    "text": robot_response,
                    "speaker": spk_clean,
                    "user_id": user_id,
                    "is_multiplayer": False,
                    "timestamp": time.time(),
                })

                return self._json({
                    "success": True,
                    "speaker": spk_clean,
                    "user_text": text,
                    "robot_response": robot_response,
                    "played_on_physical_device": active_conn is not None
                })
            else:
                return self._json({"success": False, "error": "Serviço de chat indisponível"}, status=503)
        except Exception as e:
            self.logger.error(f"[{TAG}] Erro em handle_post_interact: {e}", exc_info=True)
            return self._json({"success": False, "error": str(e)}, status=500)

    async def handle_post_timer(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Amigo")
        action = str(body.get("action", "start")).lower()
        duration_sec = int(body.get("duration_seconds", 300))
        label = str(body.get("label", "Timer"))
        res = await self.service.handle_timer(
            action=action,
            duration_sec=duration_sec,
            label=label,
            user_id=user_id,
            speaker_name=spk,
        )
        return self._json(res)

    async def handle_get_ha_shopping_list(self, request: web.Request) -> web.Response:
        res = await self.service.ha_get_shopping_list()
        return self._json(res)

    async def handle_post_ha_shopping_add(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        item = str(body.get("item", "")).strip()
        res = await self.service.ha_add_shopping_list_item(item)
        return self._json(res)

    async def handle_post_ha_shopping_remove(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        item = str(body.get("item", "")).strip()
        res = await self.service.ha_remove_shopping_list_item(item)
        return self._json(res)

    async def handle_post_ha_shopping_toggle(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        item = str(body.get("item", "")).strip()
        status = str(body.get("status", "completed")).strip()
        res = await self.service.ha_update_shopping_list_item(item, status=status)
        return self._json(res)

    async def handle_get_ha_media_players(self, request: web.Request) -> web.Response:
        players = await self.service.ha_get_media_players()
        return self._json({"success": True, "players": players})

    async def handle_post_ha_media_play(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        entity_id = str(body.get("entity_id", "media_player.home")).strip()
        url = str(body.get("url", "")).strip()
        res = await self.service.ha_play_media(entity_id=entity_id, media_url=url)
        return self._json(res)

    async def handle_post_ha_media_control(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        entity_id = str(body.get("entity_id", "media_player.home")).strip()
        action = str(body.get("action", "pause")).strip()
        res = await self.service.ha_control_media(entity_id=entity_id, action=action)
        return self._json(res)

    async def handle_get_ha_playlists(self, request: web.Request) -> web.Response:
        user = self._get_request_user(request)
        user_id = user.get("id", "u_admin")
        pls = self.service.get_playlists(user_id=user_id)
        return self._json({"success": True, "playlists": pls})

    async def handle_post_ha_playlists_save(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        pls = body.get("playlists", [])
        saved = self.service.save_playlists(pls, user_id=user_id)
        snap = self.service.build_full_snapshot(user_id=user_id)
        await self.service.broadcast_ws({"event": "state_update", "data": snap})
        return self._json({"success": True, "playlists": saved})

    async def handle_get_media_view(self, request: web.Request) -> web.Response:
        filename = request.match_info.get("filename", "")
        filename = os.path.basename(filename)
        path = os.path.join(self.data_dir, "media_cache", filename)
        self.logger.bind(tag=TAG).info(f"[HTTP GET media_view] Robo/Cliente {request.remote} pediu {filename} (existe={os.path.exists(path)})")
        if not os.path.exists(path):
            return web.Response(status=404, text="Arquivo nao encontrado.")
        try:
            with open(path, "rb") as f:
                data = f.read()
            headers = self._cors_headers()
            headers["Content-Length"] = str(len(data))
            return web.Response(body=data, content_type="image/jpeg", headers=headers)
        except Exception as e:
            return web.Response(status=500, text=str(e))

    async def handle_get_media_gif(self, request: web.Request) -> web.Response:
        filename = request.match_info.get("filename", "")
        filename = os.path.basename(filename)
        path = os.path.join(self.data_dir, "media_cache", filename)
        self.logger.bind(tag=TAG).info(f"[HTTP GET media_gif] Robo/Cliente {request.remote} pediu {filename} (existe={os.path.exists(path)})")
        if not os.path.exists(path):
            return web.Response(status=404, text="Arquivo nao encontrado.")
        try:
            with open(path, "rb") as f:
                data = f.read()
            headers = self._cors_headers()
            headers["Content-Length"] = str(len(data))
            return web.Response(body=data, content_type="image/gif", headers=headers)
        except Exception as e:
            return web.Response(status=500, text=str(e))

    async def handle_get_media_recent(self, request: web.Request) -> web.Response:
        from core.companion.media_service import get_media_service
        svc = get_media_service(self.data_dir)
        return self._json({"success": True, "items": svc.get_recent_history(20)})

    async def handle_post_media_display(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            return self._json({"success": False, "error": "JSON invalido"}, status=400)

        url = body.get("url", "")
        title = body.get("title", "Midia")
        duration_ms = int(body.get("duration_ms", 12000))
        media_type = body.get("media_type", "image")

        if not url:
            return self._json({"success": False, "error": "URL obrigatoria"}, status=400)

        from core.utils.util import get_local_ip
        local_ip = get_local_ip()
        http_port = 8003
        if isinstance(self.config.get("server"), dict):
            http_port = self.config["server"].get("http_port", 8003)

        full_url = url
        if url.startswith("/"):
            full_url = f"http://{local_ip}:{http_port}{url}"

        action = "show_gif" if media_type == "gif" else "show_image"
        await self.service.send_to_robot({
            "action": action,
            "url": full_url,
            "title": title,
            "duration_ms": duration_ms
        }, fallback_emotion="happy")

        await self.service.broadcast_ws({
            "event": "media_display",
            "media": {
                "type": media_type,
                "title": title,
                "url": url,
                "duration_ms": duration_ms
            }
        })
        return self._json({"success": True, "message": "Comando enviado para o LCD da cabeca!"})

    async def handle_post_media_search(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            return self._json({"success": False, "error": "JSON invalido"}, status=400)

        query = body.get("query", "").strip()
        search_type = body.get("type", "image")
        if not query:
            return self._json({"success": False, "error": "Termo de busca obrigatorio"}, status=400)

        from core.companion.media_service import get_media_service
        from core.utils.util import get_local_ip

        media_svc = get_media_service(self.data_dir)
        if search_type == "gif":
            res = await media_svc.search_giphy(query)
        else:
            res = await media_svc.search_image(query)

        if not res:
            return self._json({"success": False, "error": f"Nenhum resultado encontrado para '{query}'"})

        local_ip = get_local_ip()
        http_port = 8003
        if isinstance(self.config.get("server"), dict):
            http_port = self.config["server"].get("http_port", 8003)
        full_url = f"http://{local_ip}:{http_port}{res['url']}"

        action = "show_gif" if search_type == "gif" else "show_image"
        await self.service.send_to_robot({
            "action": action,
            "url": full_url,
            "title": res.get("title") or query,
            "duration_ms": 12000
        }, fallback_emotion="happy")

        await self.service.broadcast_ws({
            "event": "media_display",
            "media": {
                "type": search_type,
                "title": res.get("title") or query,
                "url": res["url"],
                "full_url": full_url,
                "extract": res.get("extract", "")
            }
        })

        return self._json({"success": True, "data": res, "full_url": full_url})

    async def handle_get_weather(self, request: web.Request) -> web.Response:
        location = request.query.get("location", "Paraíso do Tocantins")
        from plugins_func.functions.get_weather import fetch_weather_open_meteo
        try:
            res = await fetch_weather_open_meteo(location)
            if isinstance(res, tuple):
                report, wdict = res
            else:
                report, wdict = res, {}
            return self._json({"success": True, "weather": wdict, "data": wdict, "report": report})
        except Exception as e:
            return self._json({"success": False, "error": str(e)}, status=500)

    async def handle_post_weather_display(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        location = body.get("location", "Paraíso do Tocantins")
        from plugins_func.functions.get_weather import fetch_weather_open_meteo
        try:
            res = await fetch_weather_open_meteo(location)
            if isinstance(res, tuple):
                report, wdict = res
            else:
                report, wdict = res, {}
            if wdict:
                await self.service.send_to_robot({
                    "action": "show_weather",
                    "condition": wdict["condition"],
                    "condition_text": wdict["condition_text"],
                    "city": wdict["city"],
                    "temp": wdict["temp"],
                    "temp_min": wdict["temp_min"],
                    "temp_max": wdict["temp_max"],
                    "humidity": wdict["humidity"],
                    "rain_prob": wdict["rain_prob"],
                    "is_day": wdict["is_day"],
                    "duration_ms": 14000
                }, fallback_emotion="happy")

                await self.service.broadcast_ws({
                    "event": "weather_display",
                    "weather": wdict
                })
            return self._json({"success": True, "weather": wdict, "data": wdict})
        except Exception as e:
            return self._json({"success": False, "error": str(e)}, status=500)

    async def handle_get_rpg_state(self, request: web.Request) -> web.Response:
        user = self._get_request_user(request)
        user_id = user.get("id", "u_admin")
        state = self.rpg_manager.get_state_for_user(user_id)
        if hasattr(self.service, "get_rpg_playback_state"):
            state["playback_state"] = self.service.get_rpg_playback_state()
        return self._json({"success": True, **state})

    async def handle_post_rpg_start(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        spk = user.get("speaker_name") or user.get("name") or user.get("username", "Aventureiro")
        mode = str(body.get("mode", "new")).strip().lower()

        try:
            if mode == "load":
                cid = str(body.get("campaign_id") or "").strip()
                res = await self.rpg_manager.load_campaign(user_id=user_id, campaign_id=cid)
            else:
                res = await self.rpg_manager.start_new_campaign(
                    user_id=user_id,
                    speaker_name=spk,
                    theme_id=str(body.get("theme_id") or "medieval"),
                    title=str(body.get("title") or ""),
                    custom_world=str(body.get("custom_world") or ""),
                    hero_name=str(body.get("hero_name") or spk),
                    hero_class=str(body.get("hero_class") or ""),
                    hero_backstory=str(body.get("hero_backstory") or ""),
                    hero_skills=str(body.get("hero_skills") or ""),
                )
            return self._json(res)
        except Exception as e:
            self.self.logger.bind(tag=TAG).error(f"Erro em handle_post_rpg_start: {e}")
            return self._json({"success": False, "error": str(e)}, status=500)

    async def handle_post_rpg_action(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        action = str(body.get("action") or "").strip()

        try:
            if action in ("player_input", "audio_input"):
                text = str(body.get("text") or body.get("payload") or "").strip()
                res = await self.rpg_manager.handle_player_input(user_id=user_id, text=text, source="app")
            elif action == "pass_turn":
                res = await self.rpg_manager.handle_pass_turn(user_id=user_id)
            elif action in ("save_and_quit", "pause"):
                res = await self.rpg_manager.save_and_quit(user_id=user_id)
            elif action == "delete_campaign":
                cid = str(body.get("campaign_id") or "").strip()
                res = await self.rpg_manager.delete_campaign(user_id=user_id, campaign_id=cid)
            elif action == "pause_audio":
                res = await self.service.pause_rpg_speech()
            elif action == "resume_audio":
                res = await self.service.resume_rpg_speech()
            elif action == "play_narration":
                text = str(body.get("text") or "").strip()
                voice_role = str(body.get("voice_role") or "gm").strip()
                res = await self.service.play_rpg_narration(text=text, voice_role=voice_role, user_id=user_id)
            else:
                res = {"success": False, "error": f"Ação RPG inválida: {action}"}
            return self._json(res)
        except Exception as e:
            self.self.logger.bind(tag=TAG).error(f"Erro em handle_post_rpg_action ({action}): {e}")
            return self._json({"success": False, "error": str(e)}, status=500)

    async def handle_get_rpg_audio(self, request: web.Request) -> web.Response:
        filename = os.path.basename(request.match_info.get("filename", ""))
        if not filename.endswith(".mp3"):
            return web.Response(status=404)
        fpath = os.path.join(self.data_dir, "rpg_tts", filename)
        if not os.path.exists(fpath):
            return web.Response(status=404)
        return web.FileResponse(fpath, headers={"Content-Type": "audio/mpeg", **self._cors_headers()})

    async def handle_get_house_state(self, request: web.Request) -> web.Response:
        if hasattr(self.service, "sync_bedroom_light_state"):
            try:
                await asyncio.wait_for(self.service.sync_bedroom_light_state(), timeout=1.2)
            except Exception:
                pass
        return self._json({"success": True, **self.house_manager.get_public_state()})

    async def handle_post_house_action(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        action = str(body.get("action") or "").strip().lower()

        try:
            if action in ("move_room", "interact_object"):
                room_id = str(body.get("room_id") or self.house_manager.state.get("current_room", "office")).strip()
                object_id = body.get("object_id")
                res = await self.house_manager.move_to_room(
                    room_id=room_id,
                    object_id=str(object_id).strip() if object_id else None,
                    user_id=user_id,
                    reason="manual",
                )
            elif action == "bot_auto_heal":
                healed = await self.house_manager.bot_auto_heal()
                if healed:
                    res = {"success": True, "message": "Luquinhas comprou remédio com a própria carteira!", **self.house_manager.get_public_state()}
                else:
                    w = int(self.house_manager.state.get("bot_wallet", 0))
                    res = {"success": False, "error": f"Luquinhas não tem saldo ({w} 🪙) ou já está com 100% de saúde!", "bot_wallet": w}
            elif action == "bot_auto_eat":
                ate = await self.house_manager.bot_auto_eat()
                if ate:
                    res = {"success": True, "message": "Luquinhas comprou comida com a própria carteira!", **self.house_manager.get_public_state()}
                else:
                    w = int(self.house_manager.state.get("bot_wallet", 0))
                    res = {"success": False, "error": f"Luquinhas não tem saldo ({w} 🪙) ou já está satisfeito!", "bot_wallet": w}
            elif action in ("wake_up_to_office", "wake_up_and_go_to_office"):
                await self.house_manager.wake_up_and_go_to_office(source="api_wake_up_to_office")
                res = {"success": True, "message": "Luquinhas acordou e foi para o computador do escritório!", **self.house_manager.get_public_state()}
            elif action == "call_to_office":
                res = await self.house_manager.move_to_room(
                    room_id="office",
                    object_id="pc_desk",
                    user_id=user_id,
                    reason="call_to_office",
                    custom_bubble="📢 Chamado recebido! Já voltei pro PC do Escritório e estou no visor físico!",
                )
            elif action == "set_theme":
                theme_id = str(body.get("theme_id") or "christmas").strip()
                res = await self.house_manager.set_theme(theme_id=theme_id, user_id=user_id)
            elif action == "new_thought":
                res = await self.house_manager.refresh_thought()
            elif action == "push_lcd_sign":
                await self.house_manager.push_lcd_away_sign(duration_ms=2000)
                res = {"success": True, **self.house_manager.get_public_state()}
            elif action == "toggle_auto_roam":
                cur = bool(self.house_manager.state.get("auto_roam_enabled", True))
                self.house_manager.state["auto_roam_enabled"] = not cur
                self.house_manager._save_state()
                res = {"success": True, **self.house_manager.get_public_state()}
            elif action == "roam_now":
                import random
                cur_r = self.house_manager.state.get("current_room", "office")
                cur_o = self.house_manager.state.get("current_object", "pc_desk")
                spots = [
                    ("living_room", "sofa"), ("living_room", "console_tv"), ("living_room", "theme_decor"),
                    ("kitchen", "coffee_maker"), ("kitchen", "fridge"), ("kitchen", "kitchen_table"),
                    ("bedroom", "wardrobe"), ("bedroom", "google_home"),
                    ("bathroom", "toilet"), ("bathroom", "bathtub"),
                ]
                cands = [s for s in spots if not (s[0] == cur_r and s[1] == cur_o)]
                tr, to = random.choice(cands)
                res = await self.house_manager.move_to_room(room_id=tr, object_id=to, user_id=user_id, reason="auto_roam")
            else:
                res = {"success": False, "error": f"Ação inválida na casa: {action}"}
            return self._json(res)
        except Exception as e:
            self.self.logger.bind(tag=TAG).error(f"Erro em handle_post_house_action ({action}): {e}")
            return self._json({"success": False, "error": str(e)}, status=500)

    async def handle_get_house_lcd_sign(self, request: web.Request) -> web.Response:
        clear = request.query.get("clear") == "1"
        self.logger.bind(tag=TAG).info(f"[HTTP GET lcd_sign.jpg] Robo/Cliente {request.remote} pediu placa (clear={clear})")
        try:
            jpg_bytes = self.house_manager.render_lcd_away_sign_jpeg(clear=clear)
            return web.Response(
                body=jpg_bytes,
                content_type="image/jpeg",
                headers={
                    "Content-Length": str(len(jpg_bytes)),
                    **self._cors_headers(),
                },
            )
        except Exception as e:
            self.self.logger.bind(tag=TAG).error(f"Erro ao renderizar lcd_sign.jpg: {e}")
            return web.Response(status=500)

    async def handle_post_bot_transfer_coins(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        user = self._get_request_user(request, body)
        user_id = user.get("id", "u_admin")
        amount = int(body.get("amount", 25))
        res = self.house_manager.transfer_coins(amount, user_id=user_id)
        if res.get("success"):
            snap = self.service.build_full_snapshot(user_id=user_id)
            await self.service.send_to_user_ws(user_id, {"event": "state_update", "data": snap})
            await self.service.broadcast_ws({"event": "house_update", "house": self.house_manager.get_public_state()})
        return self._json(res)

    async def handle_get_bot_expenses(self, request: web.Request) -> web.Response:
        user = self._get_request_user(request)
        user_id = user.get("id", "u_admin")
        prof = self.service.get_profile(user_id=user_id)
        return self._json({
            "success": True,
            "bot_wallet": self.house_manager.state.get("bot_wallet", 50),
            "user_botcoins": int(prof.get("botcoins", 0)),
            "expenses": self.house_manager.state.get("bot_expense_log", []),
        })

    async def handle_post_ha_climate_control(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        action = str(body.get("action", "cool")).strip().lower()
        req_entity = str(body.get("entity_id", "")).strip()
        # Fallback inteligente para a entidade real do Home Assistant do usuário
        entity_id = req_entity if (req_entity and req_entity not in ("climate.ar_condicionado", "climate.ar_condicionado_quarto")) else "climate.quarto_ar_condicionado"
        temp = body.get("temperature")
        target_temp = float(temp) if temp is not None else 22.0
        hvac_mode = str(body.get("hvac_mode", "")).strip().lower()

        base_url, api_key = self.service.get_ha_credentials()
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        domain = "climate"

        if action in ("turn_off", "off") or hvac_mode == "off":
            service_name = "set_hvac_mode"
            payload = {"entity_id": entity_id, "hvac_mode": "off"}
            desc_action = "desligado"
        elif action in ("set_temperature", "set_temp") or (temp is not None and not hvac_mode and action not in ("cool", "fan_only", "heat", "auto")):
            service_name = "set_temperature"
            payload = {"entity_id": entity_id, "temperature": target_temp}
            desc_action = f"ajustado para {int(target_temp)}°C"
        else:
            mode = hvac_mode or action
            if mode in ("set_hvac_mode", "on"):
                mode = "cool"
            service_name = "set_hvac_mode"
            payload = {"entity_id": entity_id, "hvac_mode": mode}
            desc_action = f"modo {mode}"

        url = f"{base_url}/api/services/{domain}/{service_name}"
        try:
            import httpx
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code in (200, 201):
                    msg = f"❄️ Ar-condicionado {desc_action} com sucesso!"
                    return self._json({"success": True, "message": msg, "action": action, "temperature": target_temp})
                else:
                    self.self.logger.bind(tag=TAG).warning(f"Erro HA Climate ({resp.status_code}): {resp.text}")
                    return self._json({"success": False, "status": resp.status_code, "error": resp.text})
        except Exception as e:
            self.self.logger.bind(tag=TAG).warning(f"Erro ao chamar HA Climate: {e}")
            return self._json({"success": True, "simulated": True, "message": f"❄️ Ar-condicionado {desc_action} (modo local)", "action": action, "temperature": target_temp})

    async def handle_post_ha_light_control(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        entity_id = body.get("entity_id")
        action = body.get("action", "toggle")
        res = await self.service.ha_control_light(entity_id=entity_id, action=action)
        return self._json(res)

    async def handle_get_ha_camera_snapshot(self, request: web.Request) -> web.Response:
        entity_id = request.match_info.get("entity_id", "")
        if not entity_id:
            return self._json({"success": False, "error": "entity_id obrigatorio"}, status=400)
        from core.companion.media_service import get_media_service
        media_svc = get_media_service(self.data_dir)
        res = await media_svc.capture_home_assistant_camera(entity_id)
        if not res or not os.path.exists(res.get("local_path", "")):
            return self._json({"success": False, "error": "Falha ao capturar camera"}, status=502)
        return web.FileResponse(res["local_path"])

    async def handle_post_ha_camera_display(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        entity_id = body.get("entity_id", "camera.garagem_camera_portao")
        title = body.get("title", "Câmera Portão")
        from core.companion.media_service import get_media_service
        from core.utils.util import get_local_ip
        media_svc = get_media_service(self.data_dir)
        res = await media_svc.capture_home_assistant_camera(entity_id, title=title)
        if not res:
            return self._json({"success": False, "error": "Nao foi possivel capturar a camera"}, status=502)
        
        local_ip = get_local_ip()
        http_port = 8003
        if hasattr(self, "server_config") and isinstance(self.server_config, dict):
            http_port = self.server_config.get("http_port", 8003)
        full_url = f"http://{local_ip}:{http_port}{res['url']}"

        await self.service.send_to_robot(
            {
                "action": "show_image",
                "url": full_url,
                "title": title,
                "duration_ms": 15000,
            },
            fallback_emotion="happy",
        )
        await self.service.broadcast_ws(
            {
                "event": "media_display",
                "media": {
                    "type": "image",
                    "title": title,
                    "url": res["url"],
                    "full_url": full_url,
                    "extract": f"Câmera ao vivo: {title}",
                },
            }
        )
        return self._json({"success": True, "media": res, "full_url": full_url})





