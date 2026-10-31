
import sys

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

import re

# We will replace the whole contents appending logic in _generate
old_logic = """        for m in dialogue:
            r = m["role"]

            if r == "assistant" and "tool_calls" in m:
                tc = m["tool_calls"][0]
                contents.append(
                    {
                        "role": "model",
                        "parts": [
                            {
                                "function_call": {
                                    "name": tc["function"]["name"],
                                    "args": json.loads(tc["function"]["arguments"]),
                                }
                            }
                        ],
                    }
                )
                continue

            if r == "tool":
                contents.append(
                    {
                        "role": "model",
                        "parts": [{"text": str(m.get("content", ""))}]
                    }
                )
                continue

            contents.append(
                {
                    "role": role_map.get(r, "user"),
                    "parts": [{"text": str(m.get("content", ""))}]
                }
            )"""

new_logic = """        for m in dialogue:
            r = m["role"]

            if r == "assistant" and "tool_calls" in m:
                # Skip tool calls in history to avoid thought_signature errors in Gemini 3.8+
                continue

            if r == "tool":
                # Skip tool responses in history if we skip the tool calls
                continue

            contents.append(
                {
                    "role": role_map.get(r, "user"),
                    "parts": [{"text": str(m.get("content", ""))}]
                }
            )"""

content = content.replace(old_logic, new_logic)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("Patched history logic!")

