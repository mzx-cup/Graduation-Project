"""Generate TypeScript declarations from the local FastAPI schema."""
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from backend.app import app  # noqa: E402

schema = root / ".runtime/openapi.json"
schema.parent.mkdir(exist_ok=True)
schema.write_text(json.dumps(app.openapi()), encoding="utf8")
subprocess.run(["node", "node_modules/openapi-typescript/bin/cli.js", str(schema),
                "-o", "src/generated/api.d.ts", *sys.argv[1:]], cwd=root, check=True)
