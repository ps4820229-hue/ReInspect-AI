#!/usr/bin/env python3
"""Non-visual structural checks; every rendered page still needs visual review."""
import argparse
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--directory',type=Path,default=ROOT.parent/'FINAL-RELEASE')
    p.add_argument('--output',type=Path,default=ROOT/'.runtime-cross-platform/docs/pdf-validation.json')
    args=p.parse_args()
    results=[]
    for filename,count in [('ReInspect-Technical-Documentation.pdf',8),('ReInspect-Installation-Guide.pdf',6)]:
        path=args.directory/filename
        xml=subprocess.check_output(['/usr/bin/pdftotext','-bbox-layout',str(path),'-'],text=True)
        tree=ET.fromstring(xml)
        pages=tree.findall('.//{*}page')
        assert len(pages)==count,(filename,len(pages))
        texts=[]
        for i,page in enumerate(pages,1):
            words=page.findall('.//{*}word')
            text=' '.join(w.text or '' for w in words)
            assert len(text)>600,(filename,i,'unexpectedly sparse page')
            assert all(float(w.get('xMin'))>=45 and float(w.get('xMax'))<=float(page.get('width'))-40 for w in words),(filename,i,'horizontal bounds')
            assert all(float(w.get('yMin'))>=35 and float(w.get('yMax'))<=float(page.get('height'))-30 for w in words),(filename,i,'vertical bounds')
            texts.append(text)
        text=' '.join(texts)
        assert '/home/' not in text
        assert 'BEGIN PRIVATE KEY' not in text and 'Bearer ' not in text
        assert not re.search(r'10\.206\.\d+\.\d+',text)
        results.append({'file':filename,'pages':len(pages),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'page_bounds':'passed','private_paths_and_token_markers':'absent'})
    args.output.parent.mkdir(parents=True,exist_ok=True)
    result={'structural_checks':'passed','visual_review_required':True,'documents':results}
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))

if __name__=='__main__': main()
