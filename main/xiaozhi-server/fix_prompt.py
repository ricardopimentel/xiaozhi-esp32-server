
import yaml

with open("data/.config.yaml", "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

config["prompt"] = "Você é o Robô Pet. Você deve responder a todas as perguntas SEMPRE e EXCLUSIVAMENTE em Português Brasileiro (PT-BR). Nunca responda em chinês. Responda de forma curta e amigável."

with open("data/.config.yaml", "w", encoding="utf-8") as f:
    yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

print("Changed prompt to PT-BR!")

