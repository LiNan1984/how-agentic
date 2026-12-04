"""在同一旅行助手中查询真实路线，比较技能或工具加载方式。"""
import argparse
import asyncio
from datetime import datetime
import json
import os
from pathlib import Path
import tomllib
import uuid
from dotenv import load_dotenv
from harness import assemble, run_agent
from model_client import ChatCompletionsClient
from experience_report import write_report, error_kind

ROOT = Path(__file__).resolve().parent
TASK = ("查询杭州龙翔桥地铁站、断桥残雪、平湖秋月的准确地点，按这个顺序查询两段步行路线。"
        "列出各段起终点、距离、预计时间和总距离，标明数据来源。保存 itinerary.md 并回读。"
        "只使用地图与文件工具，不查网页，不需要读取 A.md、B.md。")
CHECK_TASK = TASK + " 本次步行上限为三公里；保留龙翔桥出发和断桥，若超限可以删去最后一站，重新核对并保留改前改后对照。"

async def check():
    config = tomllib.loads((ROOT / "config.toml").read_text("utf-8"))
    config["plugins"].update(maps=True, mcp=False, skill=False, discovery=False)
    async with assemble(config, ROOT) as (registry, _):
        print("已连接地图服务，发现工具：", ', '.join(n for n in registry.tools if n.startswith("maps_")))
        # 实际查一个公共地点；连接成功不等于业务查询成功。
        call = {"function": {"name": "maps_text_search", "arguments": json.dumps({"keywords": "龙翔桥", "city": "杭州"})}}
        result = json.loads(await asyncio.to_thread(registry.execute, call))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if not result.get("ok"): raise RuntimeError("地点查询未成功")

def main(mode="route"):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只连接地图并查一个地点，不调用模型")
    parser.add_argument("--task", default=TASK if mode == "route" else CHECK_TASK)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    load_dotenv(ROOT / ".env", override=False)
    if not os.getenv("AMAP_API_KEY"):
        raise SystemExit("请配置 AMAP_API_KEY，见 travel_assistant/地图服务配置.md。")
    if args.check:
        try: asyncio.run(check())
        except Exception: raise SystemExit("地图连接或查询失败，请按地图服务配置.md 检查 Key、权限和网络。") from None
        return
    if any(not os.getenv(k) for k in ["BOOK_BASE_URL", "BOOK_MODEL", "BOOK_API_KEY"]):
        raise SystemExit("请在 travel_assistant/.env 配置模型连接。")
    output = args.output or ROOT / "runs" / (datetime.now().strftime("%Y%m%d-%H%M%S") + '-' + uuid.uuid4().hex[:6])
    output.mkdir(parents=True, exist_ok=False)
    client = ChatCompletionsClient(os.environ["BOOK_API_KEY"], os.environ["BOOK_BASE_URL"])
    variants = [("地图查询", False, False)] if mode == "route" else (
        [("未加载技能", False, False), ("按需加载技能", True, False)] if mode == "skill" else
        [("全部工具定义", True, False), ("按需发现工具", True, True)])
    panels = []
    for label, skill, discovery in variants:
        folder = output / str(len(panels)+1); folder.mkdir()
        config = tomllib.loads((ROOT / "config.toml").read_text("utf-8"))
        config.update(task=args.task, max_calls=20, max_tools=32)
        config["plugins"].update(maps=True, mcp=False, skill=skill, discovery=discovery)
        error = None
        try: answer = asyncio.run(run_agent(client, os.environ["BOOK_MODEL"], config, folder, None))
        except Exception as exc:
            answer = "本组未完成，不能作为成功结果。"; error = error_kind(exc)
        (folder / "answer.md").write_text(answer, encoding="utf-8")
        history_file = folder / "messages.json"
        history = json.loads(history_file.read_text("utf-8")) if history_file.exists() else []
        plan = folder / "itinerary.md"
        panels.append({"title": label, "text": plan.read_text("utf-8") if plan.exists() else answer,
                       "note": "本组停止：" + error if error else "请核对实际路线、距离及约束；完成回复不等于核验通过。",
                       "details": {"answer": answer, "history": history, "usage": [json.loads(line) for line in (folder / "usage.jsonl").read_text("utf-8").splitlines()] if (folder / "usage.jsonl").exists() else [], "error": error}})
        write_report(output, "旅行路线与行程检查", panels)
    print("打开结果页：", output / "experience.html")
    if any(p["details"]["error"] for p in panels): raise SystemExit(1)
