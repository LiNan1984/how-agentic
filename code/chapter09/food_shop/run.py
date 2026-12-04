"""Open the interactive food-serving simulation."""
import sys
from pathlib import Path

shared = Path(__file__).resolve().parents[1] / 'shared'
sys.path.insert(0, str(shared))
from shop_server import main

if __name__ == '__main__':
    main()
