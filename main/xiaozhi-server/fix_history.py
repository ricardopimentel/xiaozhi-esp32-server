file_path = 'core/providers/llm/gemini/gemini.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

old_tc = 'I called tool {tc[\'function\'][\'name\']} with arguments: {tc[\'function\'][\'arguments\']}.'
new_tc = '[SYSTEM NOTE: The assistant successfully executed the tool {tc["function"]["name"]} with arguments {tc["function"]["arguments"]} in a previous turn.]'

content = content.replace(old_tc, new_tc)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Fixed tool call history format!')
