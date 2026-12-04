"""Evaluate the food shop's learned policy under fixed physical conditions."""
import sys
from pathlib import Path

shared = Path(__file__).resolve().parents[1] / 'shared'
sys.path.insert(0, str(shared))
from run_eval_suite import main

if __name__ == '__main__':
    main()
