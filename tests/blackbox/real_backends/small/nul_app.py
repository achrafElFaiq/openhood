"""One line that calls an LLM through LangChain, as the compliance assistant does."""
import os
from fastapi import FastAPI
from langchain_openai import ChatOpenAI
from openhood import openhood
app = FastAPI(); llm = ChatOpenAI(model="m", api_key="made-up", base_url=os.environ["SRV"] + "/v1", max_retries=0)
@app.get("/llm")
async def ask(): return {"t": (await llm.ainvoke("hello")).content}
openhood(app, port=int(os.environ["OH_PORT"]))
