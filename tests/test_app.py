from session_helper import sign_in
import tempfile,os,unittest,json
from unittest.mock import patch
from fastapi.testclient import TestClient
from pathlib import Path
import engine as e
import evaluate
class DeskTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,DESK_DATA=self.tmp.name,DESK_MODEL='')
        self.env.start()
        import app
        e.initialize()
        self.c=TestClient(app.app,headers={'X-Desk':'local'})
        self.addCleanup(e.workspace.reset,sign_in(self.c))
    def tearDown(self):
        self.c.close();self.env.stop();self.tmp.cleanup()
    def ask(self,q,**kw):
        r=self.c.post('/api/chat',json=dict(q=q,**kw))
        self.assertEqual(r.status_code,200)
        return r.json()
    def upload(self):
        return self.c.post('/api/upload',files={'file':('Test.pdf',(e.ROOT/'Sample_Hotel_Policies.pdf').read_bytes(),'application/pdf')}).json()
    def test_home(self):
        self.assertIn('LaunchDesk',self.c.get('/').text)
        self.assertEqual(len(self.c.get('/api/state').json()['docs']),2)
    def test_answer(self):
        a=self.ask('Who gives UAT signoff?')
        self.assertEqual(a['sources'][0]['page'],36)
        self.assertEqual(a['reply'],a['sources'][0]['text'])
    def test_pdf(self):
        r=self.upload()
        self.assertFalse(r['duplicate'])
        self.assertTrue(self.upload()['duplicate'])
        for q,page,word in [('Where is bicycle storage?',2,'blue room'),('When does the airport shuttle leave?',1,'07:30')]:
            x=self.ask(q,scope=r['id'])
            self.assertEqual(x['sources'][0]['page'],page)
            self.assertIn(word,x['reply'])
            self.assertNotIn('PALM HOUSE',x['reply'])
        self.assertEqual(self.c.delete('/api/document/'+r['id']).status_code,200)
        self.assertEqual(self.ask('Where is bicycle storage?')['route'],'review')
        self.assertEqual(self.c.delete('/api/document/hotel').status_code,404)
    def test_bad_pdf(self):
        self.assertEqual(self.c.post('/api/upload',files={'file':('not.pdf',b'bad')}).status_code,400)
    def test_lookup(self):
        self.assertIn('Pro',self.ask('Check ORD-1001')['reply'])
        self.assertEqual(self.ask('Check ORD-9999')['route'],'review')
        self.assertEqual(self.ask('Refund ORD-1001')['route'],'review')
    def test_handoff(self):
        a=self.ask('I need a refund')
        self.assertEqual(a['route'],'review')
        path=f"/api/event/{a['id']}"
        body=dict(action='resolve',text='Staff checked this')
        self.assertEqual(self.c.post(path,json=body).status_code,200)
        self.assertEqual(self.c.post(path,json=body).status_code,409)
        e.initialize()
        self.assertEqual(self.c.get('/api/state').json()['events'][0]['review'],body['text'])
    def test_feedback(self):
        a=self.ask('Who gives UAT signoff?')
        for action in ['down','review']:
            self.assertEqual(self.c.post('/api/event/'+str(a['id']),json=dict(action=action)).status_code,200)
        row=e.snapshot()['events'][0]
        self.assertEqual((row['feedback'],row['route']),(-1,'review'))
    def test_manual(self):
        self.assertEqual(self.ask('Who gives UAT signoff?',manual=True)['route'],'review')
        self.assertEqual(self.ask('Which planet is hottest?')['route'],'review')
    def test_model(self):
        q='Who gives UAT signoff?'
        original=e.decide(q)['reply']
        with patch('engine.http.client.HTTPConnection') as fake:
            reply=fake.return_value.getresponse.return_value
            reply.status=200
            reply.read.return_value=json.dumps(dict(response=original)).encode()
            self.assertEqual(e.decide(q,model='stub')['reply'],original)
            reply.read.return_value=b'{"response":"Made up answer"}'
            self.assertEqual(e.decide(q,model='stub')['route'],'review')
            reply.status=503
            self.assertEqual(e.decide(q,model='stub')['route'],'review')
    def test_gate(self):
        cases=json.loads((e.ROOT/'tests/cases.json').read_text())
        def valid(r):return r['correct']>=89 and r['wrong_suggestions']==0
        self.assertTrue(valid(evaluate.score(cases,.30)[0]))
        self.assertFalse(valid(evaluate.score(cases,2)[0]))
    def test_origin(self):
        self.assertEqual(self.c.post('/api/chat',headers={'X-Desk':'wrong'},json={'q':'Hello'}).status_code,403)
