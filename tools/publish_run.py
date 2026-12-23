"""Show a saved run on the web page: python tools/publish_run.py benchmarks/<run>.json"""

import json
import sys
from pathlib import Path

run = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["run"]
text = json.dumps(run, ensure_ascii=False, indent=1)
target = Path(__file__).parents[1] / "docs" / "trace.js"
target.write_text(
    f"// Written by tools/publish_run.py from {sys.argv[1]}. Not edited.\nglobalThis.TRACE = {text};\n", "utf-8"
)
