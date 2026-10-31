
import yaml

with open("data/.config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

config["LLM"]["GeminiLLM"]["model_name"] = "gemini-3.8-flash"

with open("data/.config.yaml", "w", encoding="utf-8") as f:
    yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

print("Changed model to gemini-3.8-flash!")

