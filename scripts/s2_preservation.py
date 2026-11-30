"""Verify pre-S2 originals and live SQL snapshot; report only, no database writes."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.s0_baseline import database_state,digest
from backend.database import engine
backup=ROOT/Path((ROOT/'.runtime/s2-backup-path.txt').read_text().strip())
old=json.loads((backup/'database.json').read_text());current,_=database_state(engine)
files=json.loads((backup/'files.json').read_text());protected=[r for r in files if r['path'].startswith(('data/','public/')) or r['path'] in ['docs/V2_PLAN.md','docs/V3_PLAN.md']]
changed=[r['path'] for r in protected if not (ROOT/r['path']).exists() or digest(ROOT/r['path'])!=r['sha256']]
r={'backup':str(backup.relative_to(ROOT)),'liveDatabaseMatchesAllOriginalRows':current['tableHashes']==old['tableHashes'],'counts':current['counts'],'protectedFiles':len(protected),'changedProtectedFiles':changed}
(ROOT/'outputs/v3/s2/preservation.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));assert r['liveDatabaseMatchesAllOriginalRows'] and not changed,r;print(json.dumps(r,ensure_ascii=False))
