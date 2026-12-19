import os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import accounts,engine

class Isolation(unittest.TestCase):
 def setUp(self):
    folder=self.enterContext(tempfile.TemporaryDirectory())
    self.enterContext(patch.dict(os.environ,DESK_DATA=folder,DESK_PROVIDER_USERS=""))
    import app
    accounts.setup()
    self.client=lambda:self.enterContext(TestClient(app.app,headers={'X-Desk':'local'}))
    self.admin=self.client()
    self.credentials=dict(name='owner',password='private-example',title='Hotel A')
    self.assertEqual(self.admin.post('/account/register',json=self.credentials).status_code,200)
    self.key=self.admin.get('/session').json()['spaces'][0]['id']
    self.admin.headers['X-Workspace']=self.key

 def test_revocation(self):
    self.assertEqual(self.admin.post('/api/chat',json=dict(q='Who gives UAT signoff?',provider='OpenAI')).status_code,403)
    other=self.client()
    self.assertEqual(other.get('/api/state').status_code,401)
    token=self.admin.post('/api/invite').json()['token']
    self.assertEqual(other.post('/account/register',json=dict(name='agent',password='another-example',invite=token)).status_code,200)
    other.headers['X-Workspace']=self.key
    self.assertEqual(other.get('/api/state').status_code,200)
    self.assertEqual(other.post('/spaces',json={'invite':token}).status_code,400)
    for route in ['upload','invite','remove']:
        self.assertEqual(other.post('/api/'+route).status_code,403)
    self.assertEqual(other.get('/api/team').status_code,403)
    self.assertEqual(other.post('/api/chat',json=dict(q='Who gives UAT signoff?',provider='OpenAI')).status_code,403)
    self.admin.post('/api/remove',json=dict(name='agent'))
    self.assertEqual(other.get('/api/state').status_code,403)
    self.assertTrue(self.admin.get('/api/team').json()['log'])

 def test_boundaries(self):
    self.admin.post('/api/chat',json=dict(q='I need a refund'))
    self.admin.post('/api/upload',files={'file':('private.pdf',(engine.ROOT/'Sample_Hotel_Policies.pdf').read_bytes())})
    space=self.admin.post('/spaces',json=dict(title='Hotel B')).json()['id']
    self.admin.headers['X-Workspace']=space
    state=self.admin.get('/api/state').json()
    self.assertFalse(state['events'])
    self.assertEqual(len(state['docs']),2)
    self.assertEqual(self.admin.post('/api/event/1',json={'action':'resolve','text':'done'}).status_code,409)
    self.admin.headers['X-Workspace']=self.key
    self.assertEqual(len(self.admin.get('/api/state').json()['docs']),3)
    self.admin.post('/logout')
    self.assertEqual(self.admin.get('/api/state').status_code,401)
    self.assertEqual(self.admin.post('/account/login',json=self.credentials).status_code,200)
    self.assertEqual(len(self.admin.get('/api/state').json()['events']),1)
