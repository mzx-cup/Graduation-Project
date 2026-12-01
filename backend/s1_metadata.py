"""S1 configuration/review metadata; no fake historical database publication."""
import hashlib,json
from .config import ROOT
from .research import scope_metadata

def metadata():
    result=scope_metadata();result['publicationMode']='V2 formal snapshot preserved; S1/S2 audits and panels are offline evidence'
    for filename,key in [('scope_audit.json','audit'),('historical_review_summary.json','historyReview'),('pilot_summary.json','pilot')]:
        file=ROOT/'data/manifests'/filename
        if file.exists():
            value=json.loads(file.read_text(encoding='utf-8'));result[key]={'status':'current' if value.get('configHash')==result['configHash'] else 'stale_configuration','result':value}
        else:result[key]={'status':'not_run','result':None}
    # The historical ledger is validated by content hash, not just a constant 112.
    ledger=ROOT/'data/manifests/historical_review_112.csv'
    if result['historyReview']['result'] and ledger.exists():
        result['historyReview']['ledgerIntegrity']=hashlib.sha256(ledger.read_bytes()).hexdigest()==result['historyReview']['result']['ledgerSha256']
    file=ROOT/'data/processed/v3/s2/quality.json'
    if file.exists():
        value=json.loads(file.read_text(encoding='utf-8'))
        result['s2']={'status':'current' if value.get('configHash')==result['configHash'] else 'stale_configuration','result':value}
        for name,hashkey in [('municipal_panel_2013_2025.csv','municipalPanelSha256'),('municipal_availability.csv','availabilitySha256')]:
            path=file.parent/name
            result['s2'][hashkey+'Integrity']=path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()==value.get(hashkey)
    return result
