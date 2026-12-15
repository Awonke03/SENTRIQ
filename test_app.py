import io
import unittest
from app import app, demo, analyse

class SentriqTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
    def test_home(self):
        self.assertEqual(self.client.get('/').status_code, 200)
    def test_health(self):
        self.assertEqual(self.client.get('/api/health').json['status'], 'ok')
    def test_demo(self):
        d=self.client.get('/api/demo').json
        self.assertEqual(len(d['transactions']),320)
        self.assertAlmostEqual(sum(a['incoming'] for a in d['accounts']),d['total'])
        self.assertAlmostEqual(sum(a['outgoing'] for a in d['accounts']),d['total'])
        self.assertTrue(all(0<=a['risk']<=100 for a in d['accounts']))
    def upload(self, text):
        return self.client.post('/api/import',data={'file':(io.BytesIO(text.encode()),'test.csv')})
    def test_import(self):
        r=self.upload('id,from,to,amount,time\nT1,A,B,100,2026-01-01T00:00:00Z\n')
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json['total'],100)
    def test_invalid(self):
        self.assertEqual(self.upload('id,from,to,amount,time\nT1,A,B,-100,2026-01-01T00:00:00Z\n').status_code,400)
    def test_duplicate(self):
        row='T1,A,B,100,2026-01-01T00:00:00Z\n'
        self.assertEqual(self.upload('id,from,to,amount,time\n'+row+row).status_code,400)

if __name__=='__main__': unittest.main()
