import re

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

pattern = re.compile(r"        for m in dialogue:\n            r = m\[\"role\"\]\n            if \"tool_calls\" in m or r == \"tool\":\n                continue\n            contents\.append\(\n                \{\n                    \"role\": role_map\.get\(r, \"user\"\),\n                    \"parts\": \[\{\"text\": str\(m\.get\(\"content\", \"\"\)\)\}\]\n                \}\n            \)", re.DOTALL)

new_logic = """        for m in dialogue:
            r = m["role"]

            if r == "assistant" and "tool_calls" in m:
                tc = m["tool_calls"][0]
                contents.append(
                    {
                        "role": "model",
                        "parts": [{"text": f"I called tool {tc['function']['name']} with arguments: {tc['function']['arguments']}."}]
                    }
                )
                continue

            if r == "tool":
                contents.append(
                    {
                        "role": "user",
                        "parts": [{"text": f"Tool response: {str(m.get('content', ''))}"}]
                    }
                )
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

print("Patched history to convert tools to text!")
