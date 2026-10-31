
import os

file_path = r"core/providers/llm/gemini/gemini.py"

with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

# We need to recursively remove "minimum" and "maximum" from the schema or just parse the dict.
# But simpler: _build_tools receives funcs. We can modify funcs before returning.
# In `_build_tools`, wait, funcs is a List[Dict]. We can just do string replacement for a python filter.
# Actually, lets use python to rewrite the function.

new_func = """
    @staticmethod
    def _build_tools(funcs: List[Dict[str, Any]] | None):
        if not funcs:
            return None
        # Remove unsupported keys like "minimum", "maximum", "format" for gemini
        for f in funcs:
            if "parameters" in f and "properties" in f["parameters"]:
                for prop_name, prop in f["parameters"]["properties"].items():
                    prop.pop("minimum", None)
                    prop.pop("maximum", None)
                    prop.pop("format", None)
        return [
            genai.types.Tool(
                function_declarations=[
                    genai.types.FunctionDeclaration(
                        name=f["name"],
                        description=f["description"],
                        parameters=f["parameters"],
                    )
                    for f in funcs
                ]
            )
        ]
"""

# Let us replace the old _build_tools method
import re
pattern = re.compile(r"    @staticmethod\n    def _build_tools\(funcs: List\[Dict\[str, Any\]\] \| None\):\n        if not funcs:\n            return None\n        return \[\n            genai\.types\.Tool\(\n                function_declarations=\[\n                    genai\.types\.FunctionDeclaration\(\n                        name=f\[\"name\"\],\n                        description=f\[\"description\"\],\n                        parameters=f\[\"parameters\"\],\n                    \)\n                    for f in funcs\n                \]\n            \)\n        \]", re.MULTILINE)

content = pattern.sub(new_func.strip("\n"), content)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("gemini patched!")

