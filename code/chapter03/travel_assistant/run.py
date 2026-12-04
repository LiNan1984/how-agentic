"""继续对话、更新明确约束，并查看每轮真正提交的上下文。"""
import argparse
import asyncio
from datetime import datetime
import os
import json
import math
import re
from pathlib import Path
import tomllib
import uuid

from dotenv import load_dotenv

from harness import run_agent
from context import Archive, ContextBuilder, TaskState
from model_client import ChatCompletionsClient

ROOT = Path(__file__).resolve().parent


def user_update(text, state):
    command, _, value = text.partition(" ")
    fields = {"/walk": ("walk_km_per_day", "每日步行上限"),
              "/budget": ("budget_yuan", "总预算"),
              "/return": ("return_by", "第二天返回龙翔桥取行李的截止时间")}
    if command not in fields:
        if text.startswith("/"):
            raise ValueError("可用命令：/walk 数值、/budget 数值、/return HH:MM、/quit")
        return text
    field, label = fields[command]
    if command == "/return":
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
            raise ValueError("时间请填写 HH:MM，例如 16:00")
        confirmed = "第二天 " + value + " 前返回龙翔桥取行李"
    else:
        confirmed = float(value)
        if not math.isfinite(confirmed) or confirmed <= 0:
            raise ValueError("请填写大于 0 的数值")
    state.confirm(field, confirmed, text)
    return f"我确认将{label}改为 {value}，其余要求不变。请读取当前行程，修改后保存并回读。"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maps", action="store_true", help="通过高德 MCP 查询地点和步行路线")
    parser.add_argument("--mcp", action="store_true", help="通过 MCP 读取旅行资料")
    parser.add_argument("--discovery", action="store_true", help="先提供工具目录，再按需加载定义")
    parser.add_argument("--skill", action="store_true", help="启用按需加载行程指南")
    parser.add_argument("--task", help="替换 config.toml 中的任务")
    parser.add_argument("--once", action="store_true", help="完成首轮后退出")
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
    state = TaskState()
    if not args.task:
        for field, value in config.get("constraints", {}).items():
            state.confirm(field, value, "config.toml：默认任务已确认约束")
    (output / "state.json").write_text(json.dumps(state.values, ensure_ascii=False, indent=2), encoding="utf-8")
    archive = Archive(output / "archive")
    builder = ContextBuilder(state, archive, **config["context"])
    messages = []
    while True:
        try:
            answer = asyncio.run(run_agent(client, os.environ["BOOK_MODEL"], config,
                                           output, search_client, messages, builder))
        except Exception as exc:
            raise SystemExit(f"运行停止（{type(exc).__name__}）。检查预算、配置和本次 messages.json。") from None
        (output / "answer.md").write_text(answer, encoding="utf-8")
        print(answer)
        print("\n行程：", output / "itinerary.md")
        if args.once:
            break
        print("继续提问，或明确更新：/walk 5、/budget 1200、/return 16:00；/quit 退出。")
        while True:
            try:
                text = input("你：").strip()
            except (EOFError, KeyboardInterrupt):
                return
            if text == "/quit":
                return
            if not text:
                continue
            try:
                config["task"] = user_update(text, state)
            except ValueError as exc:
                print(exc)
                continue
            (output / "state.json").write_text(json.dumps(state.values, ensure_ascii=False, indent=2), encoding="utf-8")
            break


if __name__ == "__main__":
    main()
