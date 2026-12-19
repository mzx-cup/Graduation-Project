"""Validated research scopes for the approved 2013–2025 task-book window.

The formal and extended windows now coincide. Both keys remain readable for
older clients, but only the explicitly approved 2013–2025 window is accepted.
"""
import hashlib,json
from pathlib import Path
from .config import ROOT
CONFIG=ROOT/'config/research.json'
APPROVED_FORMAL_WINDOW=(2013,2025)

def load_research(path:Path=CONFIG):
    spec=json.loads(path.read_text(encoding='utf-8'));scopes=spec['researchScopes']
    if spec['defaultScope']!='formal':raise ValueError('Formal acceptance must remain the default')
    for key in ['formal','extended']:
        s=scopes[key]
        if not isinstance(s['startYear'],int) or not isinstance(s['endYear'],int) or s['startYear']>s['endYear']:raise ValueError('Invalid scope years')
    formal=scopes['formal'];extended=scopes['extended']
    if not formal.get('approved') or (formal['startYear'],formal['endYear'])!=APPROVED_FORMAL_WINDOW:
        raise ValueError('Formal window must match the approved 2013–2025 task-book scope')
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
