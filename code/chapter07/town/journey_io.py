"""Read saved journeys for the mechanism experiments."""
import json
from pathlib import Path


def load_journey(value):
    path = Path(value)
    if not path.is_dir():
        path = Path(__file__).resolve().parent / 'runs' / value
    path = path.resolve()
    file = path / 'state.json'
    if not file.is_file():
        raise ValueError('没有找到旅程。请提供旅程编号，或解压后含 state.json 的目录。')
    return path, json.loads(file.read_text(encoding='utf-8'))
