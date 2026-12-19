from session_helper import sign_in
import json,os,tempfile,unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import engine as e

class ConversationTests(unittest.TestCase):
    def setUp(self):
        path=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ,DESK_DATA=path,DESK_PROVIDER_USERS='tester',DESK_MODEL='',OPENAI_API_KEY='mock',
            ANTHROPIC_API_KEY='mock',DESK_OPENAI_MODEL='test',DESK_CLAUDE_MODEL='test'))
        import app
        e.initialize()
        self.client=self.enterContext(TestClient(app.app,headers={'X-Desk':'local'}))
        self.addCleanup(e.workspace.reset,sign_in(self.client))
        self.mock=self.enterContext(patch('providers.httpx.stream'))

    def turn(self,q,thread='a',**kwargs):
        response=self.client.post('/api/stream',json=dict(q=q,thread=thread,**kwargs))
        self.assertEqual(response.status_code,200)
        frames=[json.loads(x) for x in response.text.splitlines()]
        self.assertEqual(frames[-1]['type'],'done')
        result=e.snapshot()['events'][0]
        self.assertEqual(result['id'],frames[-1]['id'])
        value=''
        for item in frames:
            if item['type']=='reset':value=''
            if item['type']=='delta':value+=item['text']
        self.assertEqual(value,result['reply'])
        return result

    def test_orders(self):
        self.turn('Check ORD-1001')
        self.turn('Check ORD-1002','b')
        e.initialize()
        self.assertIn('2027-01-15',self.turn('When does it renew?',provider='Claude')['reply'])
        self.assertIn('paused',self.turn('Is it active?','b')['reply'])
        self.assertIn('Pro',self.turn('Which plan is it?')['reply'])
        self.assertEqual(self.turn('When does it renew?','empty')['route'],'review')
        self.mock.assert_not_called()

    def test_document(self):
        self.turn('Who gives UAT signoff?')
        self.assertIn('section 36',self.turn('Show me the source')['reply'])
        self.assertIn('critical tests',self.turn('What must pass first?')['reply'])
        self.assertEqual(self.turn('Show me the source',scope='help')['route'],'review')
        self.assertEqual(self.turn('Show the full passage')['route'],'review')

    def test_pdf_removed(self):
        tag=e.ingest((e.ROOT/'Sample_Hotel_Policies.pdf').read_bytes(),'Policies.pdf')['id']
        self.turn('Where is bicycle storage?',scope=tag,provider='OpenAI')
        self.assertIn('page 2',self.turn('Show me the source',provider='OpenAI')['reply'])
        self.client.delete('/api/document/'+tag)
        self.assertEqual(self.turn('Show the full passage')['route'],'review')
        self.mock.assert_not_called()

    def feed(self,*events):
        self.mock.return_value.__enter__.return_value.iter_lines.return_value=['data: '+json.dumps(x) for x in events]
    def test_openai(self):
        q='Who gives UAT signoff?'
        passage=e.decide(q)['reply']
        self.feed({'type':'response.output_text.delta','delta':passage[:8]},
                  {'type':'response.output_text.delta','delta':passage[8:]},
                  {'type':'response.completed','response':{'status':'completed'}})
        self.turn('Check ORD-1001')
        self.assertEqual(self.turn(q,provider='OpenAI')['reply'],passage)
        self.assertNotIn('ORD-1001',str(self.mock.call_args.kwargs['json']))

    def test_claude(self):
        q='Who gives UAT signoff?'
        passage=e.decide(q)['reply']
        self.feed({'type':'content_block_delta','delta':{'type':'text_delta','text':passage}},
                  {'type':'message_delta','delta':{'stop_reason':'end_turn'}},{'type':'message_stop'})
        self.assertEqual(self.turn(q,provider='Claude')['reply'],passage)

    def test_failure(self):
        for value in ['Obtain written','Made up text','']:
            self.feed({'type':'response.output_text.delta','delta':value})
            reply=self.turn('Who gives UAT signoff?',provider='OpenAI')
            self.assertEqual(reply['route'],'review')
            self.assertNotIn('Obtain written',reply['reply'])
        self.mock.reset_mock()
        self.assertEqual(self.turn('I need a refund',provider='Claude')['route'],'review')
        self.mock.assert_not_called()

    def test_disconnect(self):
        import conversation
        stream=conversation.run('Who gives UAT signoff?','',False,'','keyword','test')
        next(stream)
        self.assertEqual(next(stream)['type'],'delta')
        stream.close()
        self.assertEqual(e.snapshot()['events'],[])
