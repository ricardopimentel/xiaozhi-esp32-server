
import re

file_path = "core/utils/util.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# Replace all Chinese hardcoded fallbacks
content = content.replace("??,???????,????????????", "Mestre, a API do Google atingiu o limite de cota gratuita ou estou sem rede.")
content = content.replace("???????,????????????", "Vamos tentar de novo depois. Verifique a cota da API.")

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("Translated errors to PT-BR!")

