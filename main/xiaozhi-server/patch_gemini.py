
import sys

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

import re

# We can replace the whole _build_tools function up to the next method.
# The next method is `def response(`.

new_func = """    def _build_tools(funcs):
        if not funcs:
            return None
        
        # Remove unsupported keys
        for f in funcs:
            if "function" in f and "parameters" in f["function"]:
                if "properties" in f["function"]["parameters"]:
                    for prop in f["function"]["parameters"]["properties"].values():
                        prop.pop("minimum", None)
                        prop.pop("maximum", None)
                        prop.pop("format", None)
                        
        return [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name=f["function"]["name"],
                        description=f["function"]["description"],
                        parameters=f["function"]["parameters"],
                    )
                    for f in funcs
                ]
            )
        ]
"""

content = re.sub(r"    def _build_tools\(.*?\):\n.*?\]\n        \]", new_func, content, flags=re.DOTALL)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("Patched correctly!")

