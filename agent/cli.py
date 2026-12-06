"""命令行测试入口。

用法：
    python -m agent.cli "各品类销售额是多少？"
    python -m agent.cli             # 交互式输入问题
"""
import sys

from agent.agent import run_agent


def main() -> None:
    # Windows 下 stdin/stdout 默认 GBK，重配置为 UTF-8 避免中文报错
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    question = sys.argv[1] if len(sys.argv) > 1 else input("请输入问题：")

    result = run_agent(question)
    if "error" in result:
        print(f"❌ 失败：{result['error']}")
        return

    print(f"SQL：{result['sql']}")
    print(f"涉及表：{result['tables']}")
    print(f"结果列：{result['columns']}")
    print(f"结果数据：{result['rows']}")
    print(f"图表类型：{result['chart_type']}")
    print(f"\n解读：{result['answer']}")


if __name__ == "__main__":
    main()
