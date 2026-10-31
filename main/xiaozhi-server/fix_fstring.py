file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

bad_line = 'f"[SYSTEM NOTE: The assistant successfully executed the tool {tc["function"]["name"]} with arguments {tc["function"]["arguments"]} in a previous turn.]"'
good_line = 'f"[SYSTEM NOTE: The assistant successfully executed the tool {tc[\'function\'][\'name\']} with arguments {tc[\'function\'][\'arguments\']} in a previous turn.]"'

content = content.replace(bad_line, good_line)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Fixed f-string quotes!")
