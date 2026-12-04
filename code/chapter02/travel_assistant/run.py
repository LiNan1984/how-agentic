"""同一入口运行基础、MCP、Skill 或组合版旅行助手。"""
import argparse
import asyncio
from datetime import datetime
import os
from pathlib import Path
import tomllib
import uuid

from dotenv import load_dotenv

from harness import run_agent
from model_client import ChatCompletionsClient

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps", action="store_true", help="通过高德 MCP 查询地点和步行路线")
    parser.add_argument("--mcp", action="store_true", help="通过 MCP 读取旅行资料")
    parser.add_argument("--discovery", action="store_true", help="先提供工具目录，再按需加载定义")
    parser.add_argument("--skill", action="store_true", help="启用按需加载行程指南")
    parser.add_argument("--task", help="替换 config.toml 中的任务")
    parser.add_argument("--config", type=Path, default=ROOT / "config.toml")
    args = parser.parse_args()
    config = tomllib.loads(args.config.read_text(encoding="utf-8"))
    for key in ("max_calls", "max_tools", "max_searches"):
        if type(config[key]) is not int or config[key] < 1:
            raise SystemExit(f"{key} 必须为正整数")
    config["plugins"]["mcp"] = config["plugins"]["mcp"] or args.mcp
    config["plugins"]["skill"] = config["plugins"]["skill"] or args.skill
    config["plugins"]["discovery"] = config["plugins"].get("discovery", False) or args.discovery
    config["plugins"]["maps"] = args.maps
    config["task"] = args.task or config["task"]
    load_dotenv(ROOT / ".env", override=False)
    required = ("BOOK_BASE_URL", "BOOK_API_KEY", "BOOK_MODEL")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise SystemExit("请在本目录 .env 中配置：" + ", ".join(missing))
    if config["plugins"]["mcp"] or args.maps:
        from importlib.util import find_spec
        if find_spec("mcp") is None:
            raise SystemExit("请先执行 uv sync --locked --extra mcp")
    search_client = None
    if os.getenv("TAVILY_API_KEY"):
        from tavily import TavilyClient
        search_client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    else:
        print("未配置搜索密钥：可以读写本地资料，但无法查询网页。")
    output = ROOT / config["output_dir"] / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6])
    output.mkdir(parents=True, exist_ok=False)
    print("本次输出：", output)
    client = ChatCompletionsClient(os.environ["BOOK_API_KEY"], os.environ["BOOK_BASE_URL"])
    try:
        answer = asyncio.run(run_agent(client, os.environ["BOOK_MODEL"], config, output, search_client))
    except Exception as exc:
        # 不打印服务原始报文，避免回显请求数据。
        raise SystemExit(f"运行停止（{type(exc).__name__}）。检查配置和本次 messages.json。") from None
    (output / "answer.md").write_text(answer, encoding="utf-8")
    print(answer)
    print("\n请打开 itinerary.md，核对实际保存的行程。")


if __name__ == "__main__":
    main()
