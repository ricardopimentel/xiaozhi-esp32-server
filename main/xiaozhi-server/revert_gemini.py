
import yaml

with open("data/.config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

config["LLM"]["GeminiLLM"]["type"] = "gemini"
if "base_url" in config["LLM"]["GeminiLLM"]:
    del config["LLM"]["GeminiLLM"]["base_url"]

with open("data/.config.yaml", "w", encoding="utf-8") as f:
    yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

print("Reverted to type: gemini!")

