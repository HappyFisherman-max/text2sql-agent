"""下载 Spider 数据集到 data/spider/。

Spider（https://github.com/taoyds/spider）是 Text-to-SQL 经典 benchmark。
clone 后目录结构：data/（dev.json、tables.json）+ database/（各库 sqlite）。
"""
import subprocess
from pathlib import Path

SPIDER_DIR = Path(__file__).resolve().parent.parent / "data" / "spider"


def main() -> None:
    if (SPIDER_DIR / "data" / "dev.json").exists():
        print("Spider 数据集已存在")
        return
    SPIDER_DIR.parent.mkdir(parents=True, exist_ok=True)
    print("正在 clone Spider 数据集（首次下载需要几分钟）...")
    subprocess.run(
        ["git", "clone", "--depth", "1",
         "https://github.com/taoyds/spider.git", str(SPIDER_DIR)],
        check=True,
    )
    print(f"完成：{SPIDER_DIR}")


if __name__ == "__main__":
    main()
