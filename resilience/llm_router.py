"""多模型路由 + 热备。

- 多模型路由：复杂任务（SQL 生成/规划/审查）用强模型，简单任务（分类/摘要/解读）用便宜模型，省成本
- 热备：主力模型调用失败（超时/限流/500）自动切备用模型，保证可用性

模型通过 OpenAI 兼容接口接入，换任何兼容模型（DeepSeek/Qwen/GPT）都只改 .env。
"""
import config

# Langfuse 配了 key 就用 langfuse 包装（自动记录 LLM 调用），否则普通 OpenAI
if config.LANGFUSE_PUBLIC_KEY:
    from langfuse.openai import OpenAI
else:
    from openai import OpenAI


class LLMRouter:
    def __init__(self):
        self.primary = OpenAI(
            api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL
        )
        self.primary_model = config.DEEPSEEK_MODEL
        self.simple_model = config.SIMPLE_MODEL

        # 备用模型（热备，未配置 BACKUP_API_KEY 则无热备）
        self.backup = None
        self.backup_model = None
        if config.BACKUP_API_KEY:
            self.backup = OpenAI(
                api_key=config.BACKUP_API_KEY, base_url=config.BACKUP_BASE_URL
            )
            self.backup_model = config.BACKUP_MODEL

    def chat(self, messages: list, complexity: str = "complex", **kwargs):
        """多模型路由 + 热备。

        参数:
            messages: OpenAI 格式的消息列表
            complexity: "simple" 用便宜模型 / "complex" 用强模型
            **kwargs: 透传给 chat.completions.create（temperature、response_format 等）

        返回:
            和 client.chat.completions.create 相同的响应对象（resp.choices[0].message）
        """
        model = self.simple_model if complexity == "simple" else self.primary_model

        try:
            return self.primary.chat.completions.create(
                model=model, messages=messages, **kwargs
            )
        except Exception as e:  # noqa: BLE001
            # 热备：主力挂了切备用，备用也挂了才抛异常
            if self.backup is not None:
                return self.backup.chat.completions.create(
                    model=self.backup_model, messages=messages, **kwargs
                )
            raise


# 全局单例，agent 层统一从这里调 LLM
router = LLMRouter()
