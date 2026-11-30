"""Read-only comparison against the pre-S1 backup; never edits the live DB."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.s0_baseline import database_state,digest
from backend.database import engine
backup=ROOT/'backups/v3_s0/20261126-121400'
original=json.loads((backup/'database.json').read_text());current,_=database_state(engine)
files=json.loads((backup/'files.json').read_text())
protected=[r for r in files if r['path'].startswith(('data/','public/')) or r['path'] in ['docs/V2_PLAN.md','docs/V3_PLAN.md']]
changed=[r['path'] for r in protected if not (ROOT/r['path']).exists() or digest(ROOT/r['path'])!=r['sha256']]
report={'backup':str(backup.relative_to(ROOT)),'databaseMatchesAllOriginalRows':current['tableHashes']==original['tableHashes'],'counts':current['counts'],'protectedFiles':len(protected),'changedProtectedFiles':changed}
(ROOT/'outputs/v3/s1/preservation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
assert report['databaseMatchesAllOriginalRows'] and not changed,report
print(json.dumps(report,ensure_ascii=False))
