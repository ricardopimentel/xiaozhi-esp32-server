
import re

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

pattern = re.compile(r"        for m in dialogue:.*?contents\.append\(\n                \{\n                    \"role\": role_map\.get\(r, \"user\"\),\n                    \"parts\": \[\{\"text\": str\(m\.get\(\"content\", \"\"\)\)\}\],\n                \}\n            \)", re.DOTALL)

new_logic = """        for m in dialogue:
            r = m["role"]
            if "tool_calls" in m or r == "tool":
                continue
            contents.append(
                {
                    "role": role_map.get(r, "user"),
                    "parts": [{"text": str(m.get("content", ""))}]
                }
            )"""

content = pattern.sub(new_logic, content)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Patched history 2!")

