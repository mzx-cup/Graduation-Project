"""Validated dual research scopes. Historical approval never changes formal defaults."""
import hashlib,json
from pathlib import Path
from .config import ROOT
CONFIG=ROOT/'config/research.json'

def load_research(path:Path=CONFIG):
    spec=json.loads(path.read_text(encoding='utf-8'));scopes=spec['researchScopes']
    if spec['defaultScope']!='formal':raise ValueError('Formal acceptance must remain the default')
    for key in ['formal','extended']:
        s=scopes[key]
        if not isinstance(s['startYear'],int) or not isinstance(s['endYear'],int) or s['startYear']>s['endYear']:raise ValueError('Invalid scope years')
    formal=scopes['formal'];extended=scopes['extended']
    if (formal['startYear'],formal['endYear'])!=(2020,2025):raise ValueError('Formal window requires separate approved migration')
    if extended['startYear']>formal['startYear'] or extended['endYear']<formal['endYear']:raise ValueError('Extended window must contain formal window')
    if (spec['startYear'],spec['endYear'])!=(formal['startYear'],formal['endYear']):raise ValueError('Legacy/formal range mismatch')
    if len(spec['coreIndicators'])!=14 or len(set(spec['coreIndicators']))!=14:raise ValueError('Expected 14 distinct raw indicators')
    spec['configHash']=hashlib.sha256(path.read_bytes()).hexdigest();return spec

def research_scope(name='formal'):
    if name not in ['formal','extended']:raise ValueError('Unknown research scope')
    return load_research()['researchScopes'][name]

def scope_metadata():
    s=load_research()
    return {k:s[k] for k in ['configVersion','configHash','defaultScope','researchScopes','comparisonStages','targetRows','minimumCompleteness','coreIndicators','eligibility']}
