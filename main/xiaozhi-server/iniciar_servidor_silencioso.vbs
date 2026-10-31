Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "D:\Documentos\Projetos\Robo\xiaozhi-esp32-server\main\xiaozhi-server"
WshShell.Run "cmd /c ""C:\Users\ifto\AppData\Local\Programs\Python\Python311\python.exe app.py >> server.log 2>&1""", 0, False
