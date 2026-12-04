"""用 GiGPO 训练退货智能体。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'shared'))
from launch import main

if __name__ == '__main__':
    main('returns')
