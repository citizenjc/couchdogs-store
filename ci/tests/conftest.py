import sys
from pathlib import Path

# ci/ holds the scripts under test (index.py, lint.py, source.py); vendor/
# holds the runner's modules they import.
CI = Path(__file__).resolve().parent.parent
REPO = CI.parent
sys.path.insert(0, str(CI))
