import engine as e,json
root=e.ROOT
payload={name:e.asset(name+'.json') for name in ['articles','aliases','help','orders','followups']}
payload.update(stop=sorted(e.stop),sensitive=e.SENSITIVE.pattern)
import tempfile,os
from unittest.mock import patch
with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,DESK_DATA=tmp):
    e.initialize()
    with e.db() as c:payload.update(e.embeddings.export(c))
html=(root/'index.html').read_text(encoding='utf8').replace('/*SEED*/null',json.dumps(payload).replace('<','\\u003c')).replace('/*OFFLINE*/',(root/'offline.js').read_text(encoding='utf8'))
(root/'LaunchDesk_Demo.html').write_text(html,encoding='utf8')
