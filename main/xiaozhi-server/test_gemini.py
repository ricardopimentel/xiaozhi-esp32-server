
import asyncio
from core.providers.llm.gemini.gemini import GeminiLLM
from config.settings import load_config
import yaml

async def test():
    with open("data/.config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)["LLM"]["GeminiLLM"]
    
    llm = GeminiLLM(cfg, None)
    async for chunk in llm.response("test", "Oi, robô"):
        print(chunk)

asyncio.run(test())

