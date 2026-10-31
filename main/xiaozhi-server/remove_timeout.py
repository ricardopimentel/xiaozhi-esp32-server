
import sys

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

content = content.replace("timeout=self.timeout,", "")

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Removed timeout!")

