"""FastAPI 入口：/chat 与 /chat/stream（SSE）。

启动：uvicorn app.main:app --reload --port 8000
"""
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agent.agent import run_agent, run_agent_stream

app = FastAPI(title="Text-to-SQL 数据分析 Agent")

# 允许前端跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@app.post("/chat")
def chat(req: ChatRequest):
    """同步接口（调试用），返回完整结果。"""
    return run_agent(req.message)


@app.post("/chat/stream")
def chat_stream(req: ChatRequest):
    """SSE 流式接口：逐条推送 schema → plan → sql → result → answer。"""

    def gen():
        for event in run_agent_stream(req.message):
            yield _sse(event)

    return StreamingResponse(gen(), media_type="text/event-stream")
