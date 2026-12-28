import uvicorn

from weather.server import WeatherServer

server = WeatherServer(region="alps")
app = server.app

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
