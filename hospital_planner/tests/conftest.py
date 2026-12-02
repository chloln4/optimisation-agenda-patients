import os
import sys

# Rend importables « src » et « exemples » depuis les tests
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
