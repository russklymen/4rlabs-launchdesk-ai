import os
import tempfile
import unittest
from unittest.mock import patch
import engine

class ProviderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.dict(os.environ, DESK_DATA=temp.name, DESK_MODEL='',
            OPENAI_API_KEY='test-secret', ANTHROPIC_API_KEY='test-secret',
            DESK_OPENAI_MODEL='a', DESK_CLAUDE_MODEL='b'))
        self.post = self.enterContext(patch('providers.httpx.post'))
        engine.initialize()
        self.q = 'Who gives UAT signoff?'

    def answer(self, number):
        self.post.return_value.json.return_value = dict(status='completed', usage=dict(output_tokens=1),
            output=[dict(type='message',content=[dict(type='output_text',text=number)])])
        return engine.chat(self.q,provider='OpenAI')

    def test_openai(self):
        r = self.answer('1')
        self.assertEqual(r['route'],'answer')
        self.assertTrue(r['sources'][0]['text'].startswith(r['reply']))
        self.assertFalse(self.post.call_args.kwargs['json']['store'])
        self.assertNotIn('test-secret',str(engine.snapshot()))

    def test_claude(self):
        self.post.return_value.json.return_value = dict(stop_reason='end_turn',
            content=[dict(type='text',text='2')],usage=dict(output_tokens=1))
        self.assertEqual(engine.providers.select('Claude',self.q,'First. Second.')[0],'Second.')
        self.assertIn('x-api-key',self.post.call_args.kwargs['headers'])

    def test_review(self):
        for value in ('0','-1','999','Invented','1 or 2'):
            self.assertEqual(self.answer(value)['route'],'review')
        self.post.side_effect=TimeoutError()
        self.assertEqual(self.answer('1')['route'],'review')

    def test_local(self):
        engine.chat(self.q)
        for q in ['I need a refund','Check ORD-1001','zzzz']:
            engine.chat(q,provider='OpenAI')
        doc=engine.ingest((engine.ROOT/'Sample_Hotel_Policies.pdf').read_bytes(),'Example.pdf')
        r=engine.chat('Where is bicycle storage?',doc['id'],provider='Claude')
        self.assertEqual(r['reason'],'PDF kept local')
        self.post.assert_not_called()
