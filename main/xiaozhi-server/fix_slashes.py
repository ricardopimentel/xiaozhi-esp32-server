file_path = 'core/providers/llm/gemini/gemini.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('text += "\\\\n\\\\n[CRITICAL INSTRUCTION: You MUST respond in Brazilian Portuguese (PT-BR). Do NOT output any Chinese characters!]"', 'text += "\\n\\n[CRITICAL INSTRUCTION: You MUST respond in Brazilian Portuguese (PT-BR). Do NOT output any Chinese characters!]"')

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Fixed backslashes in gemini.py!')
