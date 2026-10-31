
import yaml

with open("main/xiaozhi-server/config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

config["LLM"]["HomeAssistant"]["base_url"] = "http://homeassistant.local"

with open("main/xiaozhi-server/config.yaml", "w", encoding="utf-8") as f:
    yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

print("HA URL configured!")

