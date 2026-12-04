"""Render a reviewed experimental edit using the existing local film tools."""
import argparse
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description='确认后使用已有素材导出新版本；不调用模型 API')
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='New directory for the edit')
    parser.add_argument('--approve', action='store_true', help='You have reviewed and accepted this plan')
    args = parser.parse_args()
    if not args.approve:
        parser.error('请先检查计划，确认后添加 --approve')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'film_studio'))
    from gudang_timeline import render
    from gudang_score_timeline import build
    args.output.mkdir(parents=True, exist_ok=False)
    render(args.plan, args.output/'silent.mp4', args.output/'timeline-evidence.json')
    build(args.plan, args.output/'silent.mp4', args.output/'story.mp4')
    print(args.output/'story.mp4')


if __name__ == '__main__':
    main()
