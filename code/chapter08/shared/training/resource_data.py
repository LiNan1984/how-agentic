"""Use the same fixed dataset files from the shared resource pack."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from materials import resource_path


def dataset_root():
    return resource_path('chapter08/datasets')
