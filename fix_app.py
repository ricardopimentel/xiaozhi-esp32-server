
import sys
with open("main/xiaozhi-server/app.py", "r", encoding="utf-8") as f:
    content = f.read()
    
new_content = "import os\nos.add_dll_directory(os.getcwd())\n" + content

with open("main/xiaozhi-server/app.py", "w", encoding="utf-8") as f:
    f.write(new_content)

