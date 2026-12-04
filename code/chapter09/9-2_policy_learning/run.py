"""Fine-tune the policy served to the food shop; no separate toy model."""
import sys
from pathlib import Path

shared = Path(__file__).resolve().parents[1] / 'shared'
sys.path.insert(0, str(shared))
from train_local import main

if __name__ == '__main__':
    main()
