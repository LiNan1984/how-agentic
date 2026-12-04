"""Run the same observation/action adapter used by the food shop."""
import sys
from pathlib import Path

shared = Path(__file__).resolve().parents[1] / 'shared'
sys.path.insert(0, str(shared))
from audit_scene import main

if __name__ == '__main__':
    main()
