
import asyncio
import websockets
import json
import sys

async def main():
    uri = "ws://localhost:8000/xiaozhi/v1/"
    headers = {
        "Device-Id": "11:22:33:44:55:66",
        "Client-Id": "client-123"
    }
    try:
        async with websockets.connect(uri, extra_headers=headers) as websocket:
            hello_msg = {
                "type": "hello",
                "version": 1,
                "transport": "websocket",
                "audio_params": {
                    "format": "opus",
                    "sample_rate": 16000,
                    "channels": 1,
                    "frame_duration": 60
                },
                "features": {
                    "mcp": True,
                    "aec": True
                }
            }
            await websocket.send(json.dumps(hello_msg))
            response = await websocket.recv()
            print("Received from server:", response)
            
            # send text
            text_msg = {
                "type": "listen",
                "state": "start"
            }
            await websocket.send(json.dumps(text_msg))
            response2 = await websocket.recv()
            print("Received from server 2:", response2)
    except Exception as e:
        print("Error:", e)

asyncio.run(main())

