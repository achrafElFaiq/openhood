"""a WebSocket client: ping, then one chat message; prints what it received"""
import asyncio, json, sys, websockets
async def main(port):
    async with websockets.connect(f"ws://127.0.0.1:{port}/ws", additional_headers={"x-rid": "ws"}) as w:
        out = []; await w.send("ping"); out.append(await w.recv())
        await w.send("chat " + json.dumps({"message": "hello there", "report": "Solar panels store energy in batteries."})); out.append(json.loads(await asyncio.wait_for(w.recv(), 20)))
    print(json.dumps(out))
asyncio.run(main(sys.argv[1]))
