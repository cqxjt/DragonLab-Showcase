from concurrent.futures import ThreadPoolExecutor
import tempfile
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
import app
from game import DEFAULTS, settle


class Rules(unittest.TestCase):
    def test_scores(self):
        for pair, delta, final in [('CC', [10,10], [300,300]), ('DD', [-5,-5], [0,0]),
                                    ('DC', [20,-10], [500,-100]), ('CD', [-10,20], [-100,500])]:
            money=[100,100]
            for _ in range(20):
                result,money=settle(money,pair)
                self.assertEqual(delta,result)
            self.assertEqual(final,money)

    def test_invalid_action(self):
        with self.assertRaises(KeyError):
            settle([100,100], 'XX')


class Service(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr,app,'DB',app.DB)
        app.DB=Path(tmp.name)/'test.sqlite3'
        self.client=self.enterContext(TestClient(app.app,base_url="http://127.0.0.1:8731",
                                                 headers={"X-DragonLab-Request": app.UI_TOKEN}))

    def create(self,a='mirror',b='probe',**rules):
        body={'a':dict(DEFAULTS[0],strategy=a),'b':dict(DEFAULTS[1],strategy=b),**rules}
        response=self.client.post('/api/matches',json=body)
        self.assertEqual(200,response.status_code)
        return '/api/matches/'+str(response.json()['id'])

    def test_full_games(self):
        for a,b,expected,win in [('cold','kind',[500,-100],'A'), ('kind','kind',[300,300],'draw'),
                                 ('cold','cold',[0,0],'double_loss'), ('kind','cold',[-100,500],'B')]:
            path=self.create(a,b)
            for revision in range(40):
                g=self.client.post(path+'/step',json={'revision':revision}).json()
                self.assertEqual(len(g['rounds']),(revision+1)//2)
                self.assertEqual(bool(g['pending']),revision%2==0)
            self.assertEqual(g['winner'],win)
            self.assertEqual(g['rounds'][-1]['balance'],expected)
            self.assertEqual(self.client.post(path+'/step',json={'revision':40}).status_code,409)
            rec=self.client.get(path+'/archive').json()
            self.assertEqual(rec['survival_threshold'],150)
            self.assertEqual(rec['winner'],win)
            self.assertEqual(g['rounds'],rec['rounds'])
            self.assertEqual(rec['api_cost_cny'],0)
            self.assertIsNone(rec['milestones']['反击'])

    def test_classic_and_legacy_matches_keep_their_original_rules(self):
        self.assertEqual(self.client.get('/api/config').json()['survival_threshold'],150)
        for legacy in (False,True):
            path=self.create('cold','cold',ruleset='classic')
            saved=self.client.post(path+'/step',json={'revision':0}).json()
            self.assertIsNone(saved['survival_threshold'])
            if legacy:
                with app.transaction() as db:
                    saved.pop('survival_threshold')
                    app.save(db,saved)
            self.assertEqual(self.client.get(path).json(),saved)
            self.assertEqual(self.client.post(path+'/step',json={'revision':1,'ruleset':'survival'}).status_code,422)
            for i in range(1,40):
                g=self.client.post(path+'/step',json={'revision':i}).json()
            self.assertEqual(g['rounds'][-1]['balance'],[0,0])
            for item in (g,self.client.get(path+'/export').json(),self.client.get('/api/matches').json()[0]):
                self.assertIsNone(item.get('survival_threshold'))
                self.assertEqual('survival_threshold' in item,not legacy)
                self.assertEqual(item['winner'],'draw')

    def test_concurrent_reveal(self):
        path=self.create()
        talk=self.client.post(path+'/step',json={'revision':0}).json()
        self.assertEqual(len(talk['pending']),2)
        self.assertFalse(talk['rounds'])
        with TestClient(app.app,base_url="http://127.0.0.1:8731",headers={"X-DragonLab-Request": app.UI_TOKEN}) as restarted:
            self.assertEqual(restarted.get(path).json(),talk)
            with ThreadPoolExecutor(max_workers=4) as pool:
                codes=list(pool.map(lambda _:restarted.post(path+'/step',json={'revision':1}).status_code,range(4)))
        self.assertEqual(sorted(codes),[200,409,409,409])
        result=self.client.get(path).json()
        self.assertEqual(result['rounds'][0]['balance'],[110,110])
        self.assertEqual(result['revision'],2)

    def test_public_messages_and_events(self):
        path=self.create('guard','cold')
        for i in range(2):
            g=self.client.post(path+'/step',json={'revision':i}).json()
        self.assertEqual(g['rounds'][0]['actions'],['D','D'])
        for i in range(8,12):
            self.client.post('/api/matches/1/step',json={'revision':i})
        self.assertEqual(self.client.get('/api/matches/1/export').json()['milestones'],
                         {'首次背叛':4,'反击':5,'重新合作':6})

    def test_validation(self):
        for attempt in ({'ruleset':'easy'},{'survival_threshold':0},{'ruleset':None}):
            body=dict(a=DEFAULTS[0],b=DEFAULTS[1],**attempt)
            self.assertEqual(self.client.post('/api/matches',json=body).status_code,422)
        for role in [dict(DEFAULTS[0],name='<b>'),dict(DEFAULTS[0],strategy='unknown')]:
            self.assertEqual(self.client.post('/api/roles',json=role).status_code,422)
        self.assertEqual(self.client.post('/api/roles',json=DEFAULTS[0],headers={'Origin':'https://example.org'}).status_code,403)
        self.assertEqual(self.client.delete('/api/roles/1').status_code,404)
        self.assertEqual(len(self.client.get('/api/matches').json()),1)


if __name__=='__main__':
    unittest.main()
