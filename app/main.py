"""FastAPI 入口：/chat 与 /chat/stream（SSE），支持多轮对话 + 会话持久化。

启动：uvicorn app.main:app --reload --port 8000
"""
import json
import uuid

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agent.agent import run_agent, run_agent_stream
from memory.session_store import load_conversation, save_conversation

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
    conversation_id: str | None = None  # 会话 id，不传则新建会话


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@app.post("/chat")
def chat(req: ChatRequest):
    """同步接口：多轮对话 + 会话持久化。"""
    cid = req.conversation_id or uuid.uuid4().hex
    history = load_conversation(cid)          # 从 SQLite 加载历史
    result = run_agent(req.message, history=history)
    if "history" in result:
        save_conversation(cid, result["history"])  # 持久化保存
    return {"conversation_id": cid, **result}


@app.post("/chat/stream")
def chat_stream(req: ChatRequest):
    """SSE 流式接口：多轮 + 持久化。"""
    cid = req.conversation_id or uuid.uuid4().hex
    history = load_conversation(cid)

    def gen():
        yield _sse({"type": "meta", "conversation_id": cid})
        final_history = history
        for event in run_agent_stream(req.message, history=history):
            if "history" in event:
                final_history = event.pop("history")  # history 不推给前端，只在后端保存
            yield _sse(event)
        if final_history:
            save_conversation(cid, final_history)

    return StreamingResponse(gen(), media_type="text/event-stream")
