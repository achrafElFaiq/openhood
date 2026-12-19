import os, asyncio, sys, uvicorn
from main import app
if __name__ == "__main__":
    if sys.argv[1] == "run": uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[2]))
    else: asyncio.run(uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=int(sys.argv[2]))).serve())
