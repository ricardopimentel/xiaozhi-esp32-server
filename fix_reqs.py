
with open("main/xiaozhi-server/requirements.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()
    
with open("main/xiaozhi-server/requirements.txt", "w", encoding="utf-8") as f:
    for line in lines:
        if line.startswith("torch==") or line.startswith("torchaudio==") or line.startswith("numpy=="):
            f.write(line.split("==")[0] + "\n")
        else:
            f.write(line)

