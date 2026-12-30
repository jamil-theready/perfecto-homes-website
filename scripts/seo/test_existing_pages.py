"""Offline Perfecto page decisions and publication boundaries."""
from contextlib import ExitStack
from datetime import datetime, timezone
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import article_only
import existing_pages as a


class Pages(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.now=datetime(2027,1,5,11,tzinfo=timezone.utc)
        self.path='/blog/exploring-peru'
        self.policy={'enabled':True,'client':'perfecto','repository':a.REPO,'site':a.SITE,
            'gsc':'sc-domain:perfectohomesrealestate.com','blog_dir':'content/blog','deploy_method':'git',
            'page_cooldown_days':56,'release_interval_days':7,'blocked_terms':['hatuchay'],
            'market_terms':['peru','cusco'],'scope':'Peru only',
            'adapters':{'internal_links':[{'target':'/communities/peru','anchor':'Sacred Valley'}],
                'metadata_pages':[{'adapter':'next-static-metadata','enabled':True,'path':a.SOURCE,'url':a.SITE+a.META}]}}
        self.page=self.root/a.source(self.path)
        self.page.parent.mkdir(parents=True)
        self.text='---\ntitle: "Peru"\n---\n<p>The Sacred Valley has legal restrictions.</p>\n\n<p>Explore the Sacred Valley from Cusco.</p>\n'
        self.page.write_text(self.text)
        self.meta=self.root/a.SOURCE
        self.meta.parent.mkdir(parents=True)
        self.meta.write_text('export const metadata: Metadata = {\n  title: "Sacred Valley Communities in Cusco, Peru",\n  description: "Get to know the Sacred Valley: Ollantaytambo, Urubamba and the towns we serve in Cusco, Peru. Living, investing and visiting in the Andes.",\n};\nconst untouched = 1;')
        self.git('init','-q')
        a.save_ledger(self.root,{'version':1,'cycles':{}})
        a.save_json(self.root/'seo/state.json',{'pages':{}})
        self.git('add','.')
        self.git('-c','user.name=local','-c','user.email=local@example.invalid','-c','commit.gpgsign=false','commit','-qm','fixture')
        self.pages=[self.path,a.META]
        self.data={'rows':[{'keys':[a.SITE+a.META,'private Cusco query']}],
                   'pages':[{'keys':[a.SITE+p],'impressions':25,'clicks':0,'position':12} for p in self.pages]}
        stack.enter_context(patch.dict(os.environ,dict(TRC_PAGE_TARGETS=json.dumps(self.pages),TRC_TOPIC_DIGEST='',
            TRC_TOPIC_MONTH='2027-01',TRC_MONTHLY_TOPIC='true',REQUEST_MODE='monthly',
            GITHUB_REF='refs/heads/main',GITHUB_RUN_ATTEMPT='1',GITHUB_RUN_ID='14',
            GITHUB_OUTPUT=str(self.root/'output'),ACTIONS_ID_TOKEN_REQUEST_URL='https://token.actions.githubusercontent.com/id',
            ACTIONS_ID_TOKEN_REQUEST_TOKEN='mock')))
        self.collect=stack.enter_context(patch.object(a,'collect',return_value=self.data))
        self.review=stack.enter_context(patch.object(a,'generate',return_value={'passed':True}))
        self.permission=stack.enter_context(patch.object(a,'publication_permission'))

    def git(self,*args):
        return subprocess.check_output(['git',*args],cwd=self.root,text=True)

    def create(self):
        return a.create(self.root,self.policy,self.now)

    def test_strict_enrollment_and_mutually_exclusive_lane(self):
        for value in ([], self.pages*2, [self.path]*2, ['/contact'], ['/peru/home'], ['//other'], ['/communities/pisac'],
                      ['/blog/..'], ['/blog/test?x=5'], ['/blog/a#b'], ['https://elsewhere/blog/peru']):
            with patch.dict(os.environ,TRC_PAGE_TARGETS=json.dumps(value)),self.assertRaises(ValueError):
                self.create()
        for k,v in [('TRC_TOPIC_DIGEST','a'*64),('GITHUB_RUN_ATTEMPT','2'),('TRC_TOPIC_MONTH','2026-12'),
                    ('GITHUB_REF','refs/heads/dev'),('TRC_MONTHLY_TOPIC','false'),('REQUEST_MODE','inspect')]:
            with patch.dict(os.environ,{k:v}),self.assertRaises(ValueError):
                self.create()
        self.collect.assert_not_called()

    def test_ledger_claim_in_either_lane_stops_everything(self):
        a.save_ledger(self.root,{'cycles':{'perfecto:2027-01':{'state':'claimed'}}})
        self.assertIn('Hold',self.create())
        self.collect.assert_not_called()

    def test_caps_and_source_identity(self):
        for row in self.data['pages']:
            row['impressions']=24
        self.assertIn('Hold',self.create())
        self.data['pages']=[{'keys':['https://other.invalid'+self.path],'impressions':1000}]
        self.assertIn('Hold',self.create())
        self.data['pages']*=1000
        with self.assertRaises(ValueError):
            self.create()
        self.review.assert_not_called()
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_cooldown_across_months_and_prior_article(self):
        for item in ({'kind':'existing-pages','date':'2026-12-01','paths':self.pages},
                     {'completed_at':'2026-12-31T12:00:00Z','slug':'another','sha256':'a'*64}):
            a.save_ledger(self.root,{'cycles':{'perfecto:2026-12':item}})
            self.assertIn('Hold',self.create())
        self.review.assert_not_called()

    def test_exact_approved_link_skips_consequential_paragraph(self):
        self.review.return_value={'passed':False}
        self.create()
        self.assertEqual(self.page.read_text(),self.text.replace('Explore the Sacred Valley','Explore the <a href="/communities/peru">Sacred Valley</a>'))
        self.assertEqual(self.git('diff','--name-only','--',a.SOURCE),'')
        self.assertTrue(self.review.call_args.kwargs['review'])
        self.assertNotIn('private Cusco',str(self.review.call_args))
        self.assertNotIn('private Cusco',(self.root/a.LEDGER).read_text())
        self.assertIn('Hold',self.create())
        with patch.object(article_only,'guard'),patch.object(article_only,'collect') as c:
            self.assertIn('Hold',article_only.create(self.root,self.policy,self.now))
            c.assert_not_called()

    def test_never_wrap_offers_hidden_markup_links_or_legal_copy(self):
        for text in ['Properties for sale in the Sacred Valley.', 'Ask a tax attorney in the Sacred Valley.',
                     'Visit the <a href="/contact">Sacred Valley</a>.','<script>\nSacred Valley\n</script>',
                     '~~~\nSacred Valley\n~~~','<p>New investment in Sacred Valley.</p>']:
            self.assertIsNone(a.link_edit('---\ntitle: x\n---\n'+text,self.policy))
        self.policy['adapters']['internal_links'][0]['target']='/contact'
        self.assertIsNone(a.link_edit(self.text,self.policy))

    def test_metadata_gate_requires_an_exact_enabled_record_and_market_query(self):
        self.data['pages']=self.data['pages'][1:]
        self.data['rows']=[]
        self.assertIn('Hold',self.create())
        self.data['rows']=[{'keys':[a.SITE+a.META,'Cusco']}]
        self.policy['adapters']['metadata_pages'][0]['enabled']=False
        self.assertIn('Hold',self.create())
        self.review.assert_not_called()

    def test_recheck_only_identical_decision(self):
        expected={'client':'perfecto','month':'2027-01','pages':self.pages}
        for data in (expected,{'client':'perfecto','held':True},{**expected,'pages':self.pages[::-1]}):
            with patch.object(a,'build_opener') as opener:
                opener.return_value.open.side_effect=[BytesIO(b'{"value":"mock-token"}'),BytesIO(json.dumps(data).encode())]
                if data==expected:
                    a.recheck(self.policy,self.now)
                    req=opener.return_value.open.call_args.args[0]
                    self.assertEqual(req.full_url,a.URL)
                    self.assertEqual(req.get_header('X-trc-existing-pages'),'1')
                else:
                    with self.assertRaises(ValueError):
                        a.recheck(self.policy,self.now)

    def build(self):
        self.create()
        fields=a.static_metadata(self.meta.read_text())
        self.assertTrue(self.meta.read_text().endswith('const untouched = 1;'))
        raw={self.path:'<div class="prose example"><a href="/communities/peru">Sacred Valley</a></div>',
             a.META:'<title>'+fields['title']+' | Perfecto Homes</title><meta name="description" content="'+fields['description'].replace('’','&#x2019;')+'"/>'}
        for path,body in raw.items():
            raw[path]='<link rel="canonical" href="'+a.SITE+path+'">'+body
            f=self.root/('out'+path+'.html')
            f.parent.mkdir(parents=True)
            f.write_text(raw[path])
        (self.root/'out/sitemap.xml').write_text(''.join('<loc>'+a.SITE+p+'</loc>' for p in self.pages))
        return raw

    def test_stage_and_proof_order_and_hash(self):
        raw=self.build()
        a.release(self.root,self.policy,self.now,False)
        self.assertEqual(set(self.git('diff','--cached','--name-only').splitlines()),{a.SOURCE,a.LEDGER,a.source(self.path)})
        with patch.object(a,'live',side_effect=raw.get):
            a.release(self.root,self.policy,self.now,True)
        proof=json.loads((self.root/'output').read_text().split('pages=')[1])
        self.assertEqual([x['path'] for x in proof],self.pages)
        self.assertEqual(list(proof[0]),['path','kind','target','anchor'])
        self.assertEqual(list(proof[1]),['path','kind','title','description'])
        self.assertEqual(proof[1]['description'],a.sha(a.static_metadata(self.meta.read_text())['description']))

    def test_unknown_staging_blocks_push(self):
        self.build()
        self.git('add','output')
        with self.assertRaises(ValueError):
            a.release(self.root,self.policy,self.now,False)

    def test_footer_alone_and_wrong_canonical_fail(self):
        raw=self.build()[self.path]
        for bad in (raw.replace('prose example','footer'),raw.replace(self.path,'/other'),raw+'<meta name="robots" content="noindex">'):
            with self.assertRaises(ValueError):
                a.proof(bad,self.path,{'links':self.policy['adapters']['internal_links']})

    def test_each_push_renews_and_inspection_is_read_only(self):
        text=(Path(__file__).resolve().parents[2]/'.github/workflows/seo-autopilot.yml').read_text()
        self.assertEqual(text.count('git push'),3)
        self.assertEqual(text.count('existing_pages.py recheck\n          git push'),3)
        self.assertIn("request.add_header('X-TRC-Existing-Pages','1')",text)
        self.assertIn("if pages else [env['ARTICLE_COMMIT'],env['ARTICLE_LEDGER']]",text)
