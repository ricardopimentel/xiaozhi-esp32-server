
import sys

file_path = "core/providers/llm/gemini/gemini.py"
with open(file_path, "r", encoding="utf-8") as f:
    content = f.read()

part1 = content.split("@staticmethod\n    def _build_tools")[0]
part2 = "    def response(self" + content.split("    def response(self")[1]

new_func = """@staticmethod
    def _build_tools(funcs):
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

with open(file_path, "w", encoding="utf-8") as f:
    f.write(part1 + new_func + part2)
print("Patched correctly with split!")

