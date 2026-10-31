
file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

old_logic = """        contents.append(
            {
                "role": role_map.get(r, "user"),
                "parts": [{"text": str(m.get("content", ""))}]
            }
        )"""

new_logic = """        # Append Portuguese instruction if it is the last user message
        is_last_user = (r == "user" and m is dialogue[-1])
        text = str(m.get("content", ""))
        if is_last_user:
            text += "\\n\\n[CRITICAL INSTRUCTION: You MUST respond in Brazilian Portuguese (PT-BR). Do NOT output any Chinese characters, as the TTS engine will crash.]"
            
        contents.append(
            {
                "role": role_map.get(r, "user"),
                "parts": [{"text": text}]
            }
        )"""

if "CRITICAL INSTRUCTION" not in content:
    content = content.replace(old_logic, new_logic)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    print("Patched gemini.py to force Portuguese!")
else:
    print("Already patched!")

