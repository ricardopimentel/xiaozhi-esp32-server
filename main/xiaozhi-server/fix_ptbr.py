
import re

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

pattern = re.compile(r"            contents\.append\(\n                \{\n                    \"role\": role_map\.get\(r, \"user\"\),\n                    \"parts\": \[\{\"text\": str\(m\.get\(\"content\", \"\"\)\)\}\]\n                \}\n            \)", re.DOTALL)

new_logic = """            text = str(m.get("content", ""))
            if r == "user" and m is dialogue[-1]:
                text += "\\n\\n[CRITICAL INSTRUCTION: You MUST respond in Brazilian Portuguese (PT-BR). Do NOT output any Chinese characters!]"
            
            contents.append(
                {
                    "role": role_map.get(r, "user"),
                    "parts": [{"text": text}]
                }
            )"""

content = pattern.sub(new_logic, content)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Patched gemini.py!")

