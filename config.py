"""集中读取配置，避免散落硬编码。

复用项目一（web2026_04/agent/config.py）的模式：
- 用 python-dotenv 从项目根目录 .env 加载
- 外部服务（Langfuse）为空时由上层代码自动退化，保证无 key 也能跑
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# 无论从哪个目录启动，都定位到项目根目录的 .env
_ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(_ENV_PATH)

# ===== DeepSeek（OpenAI 兼容接口）=====
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# ===== 多模型路由 + 热备（可选）=====
# 简单任务（分类/摘要/解读）用便宜/快的模型，留空则同 DEEPSEEK_MODEL
SIMPLE_MODEL = os.getenv("SIMPLE_MODEL", DEEPSEEK_MODEL)
# 备用模型（热备：主力挂了自动切换，留空则无热备）
BACKUP_API_KEY = os.getenv("BACKUP_API_KEY", "")
BACKUP_BASE_URL = os.getenv("BACKUP_BASE_URL", "")
BACKUP_MODEL = os.getenv("BACKUP_MODEL", "")

# ===== Qdrant（向量库，云端）=====
QDRANT_URL = os.getenv("QDRANT_URL", "")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "")

# ===== Neo4j（图库，本地 Docker :7687）=====
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

# ===== 阿里 DashScope（text-embedding-v3）=====
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")

# ===== Langfuse（可观测性，留空则上层自动退化）=====
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "http://localhost:3000")

# ===== 业务数据库（SQLite，默认演示库；评测时单独指定 Spider 库）=====
DB_PATH = os.getenv("DB_PATH", str(Path(__file__).resolve().parent / "data" / "demo.db"))
