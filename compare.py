import json, tempfile,os
from unittest.mock import patch
import engine as e
from evaluate import score

def run():
    with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ,DESK_DATA=folder):
        e.initialize()
        groups={'development':json.loads((e.ROOT/'tests/cases.json').read_text()),
                'secondary':[dict(target=t,q=q) for t,q in json.loads((e.ROOT/'tests/holdout.json').read_text())]}
        out={}
        for group,cases in groups.items():
            out[group]={}
            for method in ['keyword','semantic','hybrid']:
                metrics,log=score(cases,.30,method)
                out[group][method]=dict(metrics=metrics,results=log)
                print(group,method,metrics)
        (e.ROOT/'comparison.json').write_text(json.dumps(out,indent=2))

if __name__=='__main__':run()
