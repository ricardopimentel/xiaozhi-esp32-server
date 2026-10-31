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
    is_paraiso = (
        not norm_loc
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
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,weather_code,wind_speed_10m"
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

        return "\n".join(lines)


@register_function("get_weather", GET_WEATHER_FUNCTION_DESC, ToolType.SYSTEM_CTL)
async def get_weather(conn: "ConnectionHandler", location: str = None, lang: str = "pt_BR"):
    from core.utils.cache.manager import cache_manager, CacheType

    weather_config = conn.config.get("plugins", {}).get("get_weather", {}) if hasattr(conn, "config") else {}
    default_location = weather_config.get("default_location", DEFAULT_CITY)

    # Se localização não for fornecida ou for genérica, usa a padrão
    if not location or location.strip().lower() in ["", "aqui", "casa", "local", "minha cidade", "minha casa", "hoje", "tempo", "clima"]:
        location = default_location

    cache_key = f"weather_{location.strip().lower()}"
    cached_report = cache_manager.get(CacheType.WEATHER, cache_key)
    if cached_report:
        logger.bind(tag=TAG).debug(f"Retornando previsão do tempo em cache para '{location}'")
        return ActionResponse(Action.REQLLM, cached_report, None)

    try:
        report = await fetch_weather_open_meteo(location, default_location=default_location)
        # Salva em cache por 30 minutos (1800 segundos)
        cache_manager.set(CacheType.WEATHER, cache_key, report, ttl=1800)
        return ActionResponse(Action.REQLLM, report, None)
    except Exception as e:
        logger.bind(tag=TAG).error(f"Erro ao obter previsão do tempo: {e}")
        return ActionResponse(Action.REQLLM, f"Não foi possível obter a previsão do tempo para {location} devido a uma falha na conexão.", None)
