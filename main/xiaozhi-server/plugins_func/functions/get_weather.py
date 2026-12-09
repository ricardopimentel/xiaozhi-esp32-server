import re
import httpx
from typing import TYPE_CHECKING, Optional
from config.logger import setup_logging
from plugins_func.register import register_function, ToolType, ActionResponse, Action

if TYPE_CHECKING:
    from core.connection import ConnectionHandler

TAG = __name__
logger = setup_logging()

GET_WEATHER_FUNCTION_DESC = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": (
            "Obtém a previsão do tempo atualizada e condições climáticas (temperatura atual, sensação térmica, "
            "probabilidade e volume de chuva, umidade, vento e previsão para os próximos dias). "
            "Se o usuário perguntar se vai chover ('vai chover?', 'será que chove hoje?') ou pedir a previsão do tempo "
            "sem especificar uma cidade, o local padrão é SEMPRE 'Paraíso do Tocantins'."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "Nome da cidade/município (ex: 'Paraíso do Tocantins', 'Palmas', 'Goiânia'). Se não informado pelo usuário, use 'Paraíso do Tocantins'.",
                },
            },
        },
    },
}

# Códigos WMO da OMM (Organização Meteorológica Mundial) mapeados para Português
WMO_CODE_MAP = {
    0: "Céu limpo",
    1: "Predominantemente limpo / Ensolarado",
    2: "Parcialmente nublado",
    3: "Nublado / Encoberto",
    45: "Nevoeiro",
    48: "Nevoeiro com formação de geada",
    51: "Garoa leve",
    53: "Garoa moderada",
    55: "Garoa densa",
    56: "Garoa congelante leve",
    57: "Garoa congelante densa",
    61: "Chuva fraca",
    63: "Chuva moderada",
    65: "Chuva forte",
    66: "Chuva congelante leve",
    67: "Chuva congelante forte",
    71: "Queda de neve leve",
    73: "Queda de neve moderada",
    75: "Queda de neve forte",
    77: "Grãos de neve",
    80: "Pancadas de chuva leves",
    81: "Pancadas de chuva moderadas",
    82: "Pancadas de chuva violentas",
    85: "Pancadas de neve leves",
    86: "Pancadas de neve fortes",
    95: "Tempestade com trovoadas",
    96: "Tempestade com granizo leve",
    99: "Tempestade com granizo forte",
}

# Coordenadas fixas de segurança para Paraíso do Tocantins
DEFAULT_CITY = "Paraíso do Tocantins"
DEFAULT_LAT = -10.1761
DEFAULT_LON = -48.8667


async def fetch_weather_open_meteo(location: str, default_location: str = "Paraíso do Tocantins") -> str:
    """Busca dados de previsão meteorológica completos via Open-Meteo"""
    norm_loc = (location or "").strip().lower()
    
    # Identifica se é Paraíso do Tocantins ou sinônimos de localização local
    has_cjk = bool(re.search(r"[\u4e00-\u9fff]", norm_loc))
    is_paraiso = (
        not norm_loc
        or has_cjk
        or "guangzhou" in norm_loc
        or "paraiso" in norm_loc
        or "paraíso" in norm_loc
        or norm_loc in ["aqui", "casa", "local", "minha cidade", "minha casa", "hoje", "tempo", "clima"]
    )
    
    lat = DEFAULT_LAT
    lon = DEFAULT_LON
    loc_display = "Paraíso do Tocantins - TO, Brasil"

    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=4.0)) as client:
        # Se for outra cidade, faz geocodificação
        if not is_paraiso:
            try:
                geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={location}&count=1&language=pt&format=json"
                r_geo = await client.get(geo_url)
                if r_geo.status_code == 200:
                    geo_data = r_geo.json()
                    results = geo_data.get("results")
                    if results and len(results) > 0:
                        res = results[0]
                        lat = res.get("latitude", DEFAULT_LAT)
                        lon = res.get("longitude", DEFAULT_LON)
                        c_name = res.get("name", location)
                        c_admin = res.get("admin1", "")
                        c_country = res.get("country", "")
                        loc_display = f"{c_name}" + (f" - {c_admin}" if c_admin else "") + (f", {c_country}" if c_country else "")
                    else:
                        logger.bind(tag=TAG).warning(f"Cidade '{location}' não encontrada no Open-Meteo, usando padrão '{default_location}'")
                        loc_display = f"{default_location} - TO, Brasil"
                        lat = DEFAULT_LAT
                        lon = DEFAULT_LON
            except Exception as e:
                logger.bind(tag=TAG).error(f"Erro na geocodificação de '{location}': {e}")
                loc_display = f"{default_location} - TO, Brasil"
                lat = DEFAULT_LAT
                lon = DEFAULT_LON

        # Consulta previsão do tempo
        forecast_url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,weather_code,wind_speed_10m,is_day"
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max"
            "&timezone=auto&forecast_days=7"
        )
        
        r_w = await client.get(forecast_url)
        if r_w.status_code != 200:
            return f"Não foi possível obter a previsão do tempo para {loc_display} no momento (código HTTP {r_w.status_code})."
        
        w_data = r_w.json()
        cur = w_data.get("current", {})
        daily = w_data.get("daily", {})

        cur_desc = WMO_CODE_MAP.get(cur.get("weather_code", -1), "Tempo estável")
        cur_temp = cur.get("temperature_2m", "--")
        cur_app = cur.get("apparent_temperature", cur_temp)
        cur_hum = cur.get("relative_humidity_2m", "--")
        cur_wind = cur.get("wind_speed_10m", "--")
        cur_precip = cur.get("precipitation", 0)

        lines = [f"Previsão do tempo para {loc_display}:"]
        lines.append(f"Momento atual: {cur_desc}, temperatura de {cur_temp}°C (sensação térmica de {cur_app}°C), umidade relativa em {cur_hum}% e vento a {cur_wind} km/h.")
        
        if cur_precip and cur_precip > 0:
            lines.append(f"Atenção: No momento já está chovendo ({cur_precip} mm).")

        # Dados diários
        dates = daily.get("time", [])
        codes = daily.get("weather_code", [])
        t_max = daily.get("temperature_2m_max", [])
        t_min = daily.get("temperature_2m_min", [])
        rain_prob = daily.get("precipitation_probability_max", [])
        rain_sum = daily.get("precipitation_sum", [])

        if dates:
            lines.append("\nPrevisão detalhada:")
            for i in range(min(5, len(dates))):
                d = dates[i]
                cond = WMO_CODE_MAP.get(codes[i], "Variável") if i < len(codes) else "Variável"
                mx = t_max[i] if i < len(t_max) else "--"
                mn = t_min[i] if i < len(t_min) else "--"
                prob = rain_prob[i] if i < len(rain_prob) else 0
                psum = rain_sum[i] if i < len(rain_sum) else 0
                
                label = "Hoje" if i == 0 else ("Amanhã" if i == 1 else d)
                lines.append(
                    f"- {label} ({d}): {cond}. Máxima de {mx}°C, mínima de {mn}°C. Chance de chuva: {prob}% (volume estimado: {psum} mm)."
                )

        cur_wcode = cur.get("weather_code", 0)
        is_day_val = cur.get("is_day", 1)
        
        # Categoriza condition para UI
        if cur_wcode in [95, 96, 99]:
            condition = "storm"
        elif cur_wcode in [51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82]:
            condition = "rain"
        elif cur_wcode in [71, 73, 75, 77, 85, 86]:
            condition = "snow"
        elif cur_wcode in [3, 45, 48]:
            condition = "cloudy"
        elif cur_wcode == 2:
            condition = "partly_cloudy"
        else:
            condition = "clear" if is_day_val else "night"

        try:
            t_val = int(round(float(cur_temp)))
        except Exception:
            t_val = 28
            
        try:
            t_min_val = int(round(float(t_min[0]))) if t_min else 22
        except Exception:
            t_min_val = 22

        try:
            t_max_val = int(round(float(t_max[0]))) if t_max else 34
        except Exception:
            t_max_val = 34

        try:
            hum_val = int(round(float(cur_hum)))
        except Exception:
            hum_val = 60

        try:
            prob_val = int(round(float(rain_prob[0]))) if rain_prob else 0
        except Exception:
            prob_val = 0

        import unicodedata
        def _clean_city_label(raw_name: str, paraiso_flag: bool) -> str:
            if paraiso_flag or not raw_name:
                return "Paraiso do Tocantins"
            nfkd = unicodedata.normalize('NFKD', raw_name)
            ascii_str = ''.join([c for c in nfkd if not unicodedata.combining(c)])
            ascii_str = re.sub(r'^(em|de|na|no|cidade de|municipio de)\s+', '', ascii_str, flags=re.IGNORECASE).strip()
            ascii_str = re.split(r'[,-]', ascii_str)[0].strip()
            if not ascii_str:
                return "Paraiso do Tocantins"
            ascii_str = ascii_str.title()
            if len(ascii_str) > 24:
                ascii_str = ascii_str[:24].strip()
            return ascii_str

        city_short = _clean_city_label(location, is_paraiso)

        weather_dict = {
            "condition": condition,
            "condition_text": cur_desc,
            "city": city_short,
            "loc_display": loc_display,
            "temp": t_val,
            "feels_like": int(round(float(cur_app))) if isinstance(cur_app, (int, float)) else t_val,
            "temp_min": t_min_val,
            "temp_max": t_max_val,
            "humidity": hum_val,
            "wind": int(round(float(cur_wind))) if isinstance(cur_wind, (int, float)) else 10,
            "rain_prob": prob_val,
            "is_day": int(is_day_val)
        }

        return "\n".join(lines), weather_dict


@register_function("get_weather", GET_WEATHER_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def get_weather(conn: "ConnectionHandler", location: str = None, lang: str = "pt_BR", show_on_screen: bool = True):
    from core.utils.cache.manager import cache_manager, CacheType

    weather_config = conn.config.get("plugins", {}).get("get_weather", {}) if hasattr(conn, "config") else {}
    default_location = weather_config.get("default_location", DEFAULT_CITY)
    if not default_location or re.search(r"[\u4e00-\u9fff]", str(default_location)) or "guangzhou" in str(default_location).lower():
        default_location = DEFAULT_CITY

    # Se localização não for fornecida, contiver caracteres CJK ('广州') ou for genérica, usa Paraíso do Tocantins
    if (
        not location
        or re.search(r"[\u4e00-\u9fff]", str(location))
        or location.strip().lower() in ["", "guangzhou", "aqui", "casa", "local", "minha cidade", "minha casa", "hoje", "tempo", "clima"]
    ):
        location = default_location

    cache_key = f"weather_{location.strip().lower()}"
    cached = cache_manager.get(CacheType.WEATHER, cache_key)
    report = None
    weather_dict = None

    if cached:
        if isinstance(cached, tuple) and len(cached) == 2:
            report, weather_dict = cached
        else:
            report = cached
        logger.bind(tag=TAG).debug(f"Retornando previsão do tempo em cache para '{location}'")
    else:
        try:
            res = await fetch_weather_open_meteo(location, default_location=default_location)
            if isinstance(res, tuple):
                report, weather_dict = res
            else:
                report = res
            cache_manager.set(CacheType.WEATHER, cache_key, (report, weather_dict), ttl=1800)
        except Exception as e:
            logger.bind(tag=TAG).error(f"Erro ao obter previsão do tempo: {e}")
            return ActionResponse(Action.REQLLM, f"Não foi possível obter a previsão do tempo para {location} devido a uma falha na conexão.", None)

    # Dispara o Card Meteorológico Visual com Céu Animado para a Cabeça LCD e App Companion (apenas quando solicitado pelo usuário!)
    if weather_dict and show_on_screen:
        try:
            from core.companion.companion_service import get_companion_service
            companion_svc = get_companion_service()
            await companion_svc.send_to_robot({
                "action": "show_weather",
                "condition": weather_dict["condition"],
                "condition_text": weather_dict["condition_text"],
                "city": weather_dict["city"],
                "temp": weather_dict["temp"],
                "temp_min": weather_dict["temp_min"],
                "temp_max": weather_dict["temp_max"],
                "humidity": weather_dict["humidity"],
                "rain_prob": weather_dict["rain_prob"],
                "is_day": weather_dict["is_day"],
                "duration_ms": 14000
            }, fallback_emotion="happy")

            await companion_svc.broadcast_ws({
                "event": "weather_display",
                "weather": weather_dict
            })
        except Exception as ex:
            logger.bind(tag=TAG).debug(f"Erro ao enviar visualização de clima para display: {ex}")

    return ActionResponse(Action.REQLLM, report, None)
