import os
import sys

# make `import app` work when running `python -m pytest tests` from the repo root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
