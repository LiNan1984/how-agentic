"""计算器工具使用与 GRPO 训练。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'shared'))
from launch import main

if __name__ == '__main__':
    main('calculator')
