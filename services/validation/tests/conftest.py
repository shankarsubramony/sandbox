import sys
from pathlib import Path

VALIDATION_APP_ROOT = Path(__file__).resolve().parents[1]
if str(VALIDATION_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(VALIDATION_APP_ROOT))

for module_name in list(sys.modules):
    if module_name == "app" or module_name.startswith("app."):
        del sys.modules[module_name]
