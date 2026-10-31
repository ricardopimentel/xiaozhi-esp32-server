file_path = 'core/providers/llm/gemini/gemini.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

old_json = '''                                    arguments=json.dumps(
                                        dict(fc.args), ensure_ascii=False
                                    ),'''

new_json = '''                                    arguments=json.dumps(
                                        type(fc.args).to_dict(fc.args) if hasattr(type(fc.args), "to_dict") else {k: dict(v) if hasattr(v, "items") else v for k, v in dict(fc.args).items()}, ensure_ascii=False
                                    ),'''

# Wait, a safer recursive dict conversion:
new_json = '''                                    arguments=json.dumps(
                                        type(fc).to_dict(fc).get("args", {}) if hasattr(type(fc), "to_dict") else dict(fc.args), ensure_ascii=False, default=lambda o: dict(o) if hasattr(o, "items") else str(o)
                                    ),'''

# Let's just use type(fc).to_dict(fc)["args"] which is a native dict for protobuf objects!
# Or we can just use protobuf json_format!
# Actually, the safest way without importing protobuf is:
new_json = '''                                    arguments=json.dumps(
                                        {k: (dict(v) if hasattr(v, "items") else (list(v) if hasattr(v, "__iter__") and not isinstance(v, str) else v)) for k, v in dict(fc.args).items()}, ensure_ascii=False, default=lambda o: dict(o) if hasattr(o, "items") else (list(o) if hasattr(o, "__iter__") else str(o))
                                    ),'''

content = content.replace(old_json, new_json)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Fixed MapComposite serialization in gemini.py!')
