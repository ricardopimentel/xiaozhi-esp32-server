import re

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

old_tool = """            if r == "tool":
                contents.append(
                    {
                        "role": "user",
                        "parts": [{"text": f"Tool response: {str(m.get('content', ''))}"}]
                    }
                )
                continue"""

new_tool = """            if r == "tool":
                text = f"Tool response: {str(m.get('content', ''))}"
                if m is dialogue[-1]:
                    text += "\\n\\n[CRITICAL INSTRUCTION: You MUST respond in Brazilian Portuguese (PT-BR). Do NOT output any Chinese characters!]"
                contents.append(
                    {
                        "role": "user",
                        "parts": [{"text": text}]
                    }
                )
                continue"""

content = content.replace(old_tool, new_tool)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Patched gemini.py tool response!")
