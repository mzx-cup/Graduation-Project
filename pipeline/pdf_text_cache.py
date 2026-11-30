"""Native PDF text cache with per-page resume; never repair glyphs by guessing."""
import hashlib,json
from pathlib import Path
import pdfplumber
from backend.config import ROOT
from pipeline.acquisition import sha
F=ROOT/'data/raw_v3/s2/pdf_text'
PARSER='pdfplumber-'+pdfplumber.__version__+'-text-v1'
def extract(path,pages=None):
    h=sha(path);out=F/h;out.mkdir(parents=True,exist_ok=True);meta=out/'manifest.json'
    if meta.exists():
        m=json.loads(meta.read_text())
        if m['source_sha256']==h and m['parser']==PARSER and all((out/f'{i:04}.json').exists() for i in (pages or range(1,m['pages']+1))):return out
    with pdfplumber.open(path) as pdf:
        for i in (pages or range(1,len(pdf.pages)+1)):
            page=pdf.pages[i-1]
            file=out/f'{i:04}.json'
            if file.exists():continue
            text=page.extract_text() or ''
            file.write_text(json.dumps({'page':i,'text':text,'source_sha256':h,'source_file':str(path.relative_to(ROOT))},ensure_ascii=False,indent=2))
        m={'source_file':str(path.relative_to(ROOT)),'source_sha256':h,'pages':len(pdf.pages),'parser':PARSER,'coveredPages':sorted(int(p.stem) for p in out.glob('[0-9]*.json'))};meta.write_text(json.dumps(m,ensure_ascii=False,indent=2))
    return out
if __name__=='__main__':
    from pipeline.acquisition import load
    for r in load().values():
        if r['city']=='北京' and r['file'].endswith('.pdf') and r['status'] in ['downloaded','reused']:
            out=extract(ROOT/r['file']);print(out,flush=True)
