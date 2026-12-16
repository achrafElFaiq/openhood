import uvicorn

if __name__ == "__main__":
    uvicorn.run("parcels.web:build_api", factory=True, reload=True)
