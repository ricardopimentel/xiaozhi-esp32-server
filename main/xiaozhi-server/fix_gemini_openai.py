
import yaml

with open("data/.config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

config["LLM"]["GeminiLLM"]["type"] = "openai"
config["LLM"]["GeminiLLM"]["base_url"] = "https://generativelanguage.googleapis.com/v1beta/openai/"

with open("data/.config.yaml", "w", encoding="utf-8") as f:
    yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

print("Changed GeminiLLM to openai compatibility mode!")

