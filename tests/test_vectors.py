from session_helper import sign_in
import tempfile, unittest,os
from unittest.mock import patch
from fastapi.testclient import TestClient
import engine as e

class VectorTests(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,DESK_DATA=folder))
        import app
        e.initialize()
        self.client=self.enterContext(TestClient(app.app,headers={'X-Desk':'local'}))
        self.addCleanup(e.workspace.reset,sign_in(self.client))

    def test_compare(self):
        with patch('providers.httpx.post') as post,patch('engine.select_sentence') as local:
            res=self.client.post('/api/compare',json=dict(q='The same bill appeared twice',provider='OpenAI')).json()
            self.assertEqual(res['keyword']['sources'][0]['page'],34)
            self.assertEqual(res['hybrid']['sources'][0]['page'],2)
            self.assertEqual(e.snapshot()['events'],[])
            post.assert_not_called()
            local.assert_not_called()

    def test_index(self):
        with e.db() as c:
            c.execute('DROP TABLE embeddings')
            c.execute('DROP TABLE terms')
        e.initialize()
        with e.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM embeddings').fetchone()[0],45)
        tag=e.ingest((e.ROOT/'Sample_Hotel_Policies.pdf').read_bytes(),'demo.pdf')['id']
        for m in ['semantic','hybrid']:
            r=e.search('Where is bicycle storage?',tag,m)
            self.assertEqual(r[0]['page'],2)
            self.assertTrue(all(s['doc']==tag for s in r))
        self.assertEqual(self.client.delete('/api/document/'+tag).status_code,200)
        self.assertFalse(e.search('bicycle storage',tag,'semantic'))
        with e.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM embeddings').fetchone()[0],45)
            self.assertIsNone(c.execute("SELECT v FROM terms WHERE term='bicycle'").fetchone())

    def test_routes(self):
        for m in ['keyword','hybrid','semantic']:
            for q,route in [('Who gives UAT signoff?','answer'),('refund','review'),('xyzzy','review'),('Check ORD-1001','order')]:
                result=self.client.post('/api/chat',json=dict(q=q,method=m)).json()
                self.assertEqual(result['route'],route)
        self.assertEqual(self.client.post('/api/chat',json=dict(q='hi',method='bad')).status_code,422)
