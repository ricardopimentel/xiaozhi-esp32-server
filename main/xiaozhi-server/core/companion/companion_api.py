import os
import json
import asyncio
from aiohttp import web, WSMsgType
from config.logger import setup_logging
from config.config_loader import get_project_dir
from core.companion.companion_service import get_companion_service
from core.companion.game_engine import CompanionGameEngine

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
        self._telemetry_task = None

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
            ("POST", "/api/app/game/start", self.handle_post_game_start),
            ("POST", "/api/app/game/action", self.handle_post_game_action),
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

    async def _telemetry_loop(self):
        while True:
            try:
                await asyncio.sleep(4)
                if self.service.ws_clients:
                    await self.service.broadcast_ws({
                        "event": "telemetry",
                        "robot": self.service.get_robot_live_state(),
                        "routine": self.service.get_current_routine(),
                    })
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
        self.service.ws_clients.add(ws)
        self.start_telemetry_loop()

        try:
            active_games = {
                k: self.game_engine._public_state(v)
                for k, v in self.game_engine.sessions.items()
            }
            await ws.send_str(json.dumps({
                "event": "init",
                "data": self.service.build_full_snapshot(),
                "active_games": active_games,
            }, ensure_ascii=False))

            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        payload = json.loads(msg.data)
                        cmd = payload.get("cmd")
                        if cmd == "ping":
                            await ws.send_str(json.dumps({"event": "pong"}))
                        elif cmd == "pet":
                            await self.service.handle_pet()
                    except Exception:
                        pass
                elif msg.type == WSMsgType.ERROR:
                    break
        finally:
            self.service.ws_clients.discard(ws)
        return ws

    async def handle_get_state(self, request: web.Request) -> web.Response:
        active_games = {
            k: self.game_engine._public_state(v)
            for k, v in self.game_engine.sessions.items()
        }
        snap = self.service.build_full_snapshot()
        snap["active_games"] = active_games
        return self._json({"success": True, **snap})

    async def _read_body(self, request: web.Request) -> dict:
        try:
            return await request.json()
        except Exception:
            return {}

    async def handle_post_feed(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        res = await self.service.handle_feed(str(body.get("food_id", "burger")))
        return self._json(res)

    async def handle_post_heal(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        res = await self.service.handle_heal(str(body.get("med_id", "pill")))
        return self._json(res)

    async def handle_post_pet(self, request: web.Request) -> web.Response:
        res = await self.service.handle_pet()
        return self._json(res)

    async def handle_post_accessory(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        res = await self.service.handle_accessory(int(body.get("accessory_id", 0)))
        return self._json(res)

    async def handle_post_puppet(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        res = await self.service.handle_puppet(
            reaction_id=str(body.get("reaction_id", "")),
            custom_speech=str(body.get("speech", "")),
        )
        return self._json(res)

    async def handle_post_dance(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        res = await self.service.handle_dance_party(bool(body.get("sync_ha_lights", False)))
        return self._json(res)

    async def handle_post_pomodoro(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        res = await self.service.handle_pomodoro(
            active=bool(body.get("active", True)),
            duration_min=int(body.get("duration_min", 25)),
        )
        return self._json(res)

    async def handle_post_profile(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        name = str(body.get("pet_name", "")).strip()
        if not name:
            return self._json({"success": False, "error": "Nome inválido."})
        profile = self.service.get_profile()
        profile["pet_name"] = name[:24]
        self.service.save_profile(profile)
        snap = self.service.build_full_snapshot()
        await self.service.broadcast_ws({"event": "state_update", "data": snap})
        return self._json({"success": True, "data": snap})

    async def handle_post_game_start(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        res = await self.game_engine.start_game(str(body.get("game_type", "snakes_ladders")))
        return self._json(res)

    async def handle_post_game_action(self, request: web.Request) -> web.Response:
        body = await self._read_body(request)
        game_type = str(body.get("game_type", ""))
        action = str(body.get("action", ""))
        payload = body.get("payload") if isinstance(body.get("payload"), dict) else body
        res = await self.game_engine.handle_action(game_type, action, payload)
        return self._json(res)
