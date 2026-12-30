"""Offline checks. No production credential or network call."""
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import article_only as a


class GeneratedCopy(unittest.TestCase):
    def test_allowed_inline_source_and_site_link(self):
        a.check_generated_copy({'opening':'Start here.', 'body':'[Survey](https://example.org/study) and [Talk to us](/contact).'},
                               {'sources':[{'url':'https://example.org/study'}]}, {'conversion_path':'/contact'})

    def test_only_checked_destinations_and_no_raw_html(self):
        draft={'opening':'Start here.', 'body':'Some notes.'}
        for change in ({'body':'[Read](https://example.org/other)'}, {'body':'[Read][source]'},
                       {'body':'See www.example.org'}, {'opening':'https://example.org'},
                       {'body':'<b>Heading</b>'}, {'faq':[{'answer':'<i>Answer</i>'}]},
                       {'body':'![Image](/contact)'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                a.check_generated_copy({**draft,**change}, {}, {'conversion_path':'/contact'})


class CheckedWriter(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.now = datetime(2027, 1, 5, 10, 23, tzinfo=timezone.utc)
        self.policy = {'client':'perfecto', 'repository':a.REPO, 'site':a.SITE, 'blog_dir':'content/blog',
                       'deploy_method':'git', 'release_interval_days':7, 'scope':'local',
                       'market_terms':['peru'], 'blocked_terms':[], 'article_media':{'path':a.MEDIA}}
        self.query = 'how to explore local markets in peru?'
        self.post = 'content/blog/how-to-explore-local-markets-in-peru.md'
        self.old = self.root/'content/blog/first.md'
        self.old.parent.mkdir(parents=True)
        self.old.write_text('title: alpacas')
        self.git('init','-q')
        a.save_ledger(self.root, {'version':1, 'cycles':{}})
        self.git('add', '.')
        self.git('-c','user.name=test','-c','user.email=test@example.com','-c','commit.gpgsign=false',
                 'commit','-qm','fixture')
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ, {
            'TRC_TOPIC_DIGEST':a.topic(self.query), 'TRC_TOPIC_MONTH':'2027-01', 'GITHUB_REF':'refs/heads/main',
            'GITHUB_RUN_ATTEMPT':'1','GITHUB_RUN_ID':'123','GITHUB_OUTPUT':str(self.root/'output')}))
        self.m = {}
        for name in ('publication_permission','collect','research_packet','validate_packet','author','render_article',
                     'generate','ensure_media','urlopen'):
            self.m[name] = self.stack.enter_context(patch.object(a,name))
        self.m['collect'].return_value={'rows':[{'keys':[a.SITE,'  '+self.query.upper()+' '],
               'impressions':20,'position':18,'clicks':0}],'pages':[]}
        self.m['research_packet'].return_value = {'query':self.query,'publication_ready':True,
               'recommended_action':'new_article','image':self.policy['article_media']}
        self.m['author'].return_value = {'opening':'Start here.','title':'How to explore local markets in Peru?','description':'Field notes','body':'Local food'}
        self.m['render_article'].return_value = 'Market walks'
        self.m['generate'].return_value={'passed':True}
        def media(root,photo):
            path=root/('public'+a.MEDIA)
            path.parent.mkdir(parents=True)
            path.write_bytes(b'image')
            return photo
        self.m['ensure_media'].side_effect = media

    def git(self,*args):
        return subprocess.check_output(['git',*args],cwd=self.root,text=True)

    def create(self):
        return a.create(self.root,self.policy,self.now)

    def test_missing_stale_and_wrong_digest(self):
        for field,value in [('TRC_TOPIC_DIGEST',''),('TRC_TOPIC_MONTH','2026-12'),('GITHUB_RUN_ATTEMPT','2')]:
            with patch.dict(os.environ,{field:value}), self.assertRaises(ValueError):
                self.create()
        self.m['collect'].assert_not_called()
        with patch.dict(os.environ,{'TRC_TOPIC_DIGEST':a.topic(self.query[:-1])}):
            self.assertIn('Hold',self.create())
        self.m['research_packet'].assert_not_called()
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_legacy_resume_blocked(self):
        a.save_ledger(self.root,{'cycles':{'perfecto:2027-01':{'state':'claimed'}}})
        self.assertIn('Hold',self.create())
        self.m['collect'].assert_not_called()

    def test_research_cannot_fall_back_to_edits(self):
        self.m['research_packet'].return_value['recommended_action']='improve_existing'
        self.assertIn('Hold', self.create())
        self.m['author'].assert_not_called()
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_wrong_headline_held_before_any_writes(self):
        self.m['author'].return_value['title']='Other market walks'
        self.assertIn('Hold', self.create())
        self.m['ensure_media'].assert_not_called()
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_receipt_phrase_matches_whole_unicode_words_only(self):
        self.assertTrue(a.heading_matches('Guide — ¿Cómo visitar Cusco?', 'cómo visitar cusco'))
        self.assertFalse(a.heading_matches('Cómo visitar Cusco', 'como visitar cusco'))
        self.assertFalse(a.heading_matches('How to explore local markets in Peruvian towns', self.query))
        self.assertFalse(a.heading_matches('Visiting Cusco', 'visiting cusco'))

    def test_no_draft_on_editorial_rejection(self):
        self.m['generate'].return_value={'passed':False}
        with self.assertRaises(ValueError):
            self.create()
        self.m['ensure_media'].assert_not_called()
        self.assertEqual(self.git('status','--porcelain'),'')

    def test_no_overwrite(self):
        (self.root/self.post).write_text('Existing')
        self.assertIn('Hold',self.create())
        self.m['research_packet'].assert_not_called()
        self.assertEqual((self.root/self.post).read_text(),'Existing')

    def build(self):
        self.create()
        slug=Path(self.post).stem
        page=self.root/('out/blog/'+slug+'.html')
        page.parent.mkdir(parents=True)
        (self.root/'out/blog.html').write_text('<a href="/blog/'+slug+'">New</a>')
        (self.root/'out/sitemap.xml').write_text('<loc>'+a.SITE+'/blog/'+slug+'</loc>')
        image=self.root/('out'+a.MEDIA)
        image.parent.mkdir(parents=True)
        image.write_bytes(b'image')
        page.write_text('<img src="'+a.MEDIA+'"><title>How to explore local markets in Peru?</title><meta name="description" content="Field notes">'
                        '<link rel="canonical" href="'+a.SITE+'/blog/'+slug+'"><p>Start here.</p>')
        return page

    def test_build_and_exact_paths(self):
        page=self.build()
        a.release(self.root,self.policy,self.now,False)
        self.assertEqual(set(self.git('diff','--cached','--name-only').splitlines()),
                         {self.post,'ASSETS.md','public'+a.MEDIA,'seo/runner.json'})
        self.assertEqual(self.old.read_text(),'title: alpacas')
        self.assertNotIn(self.query,(self.root/'seo/runner.json').read_text())
        self.assertIn('Hold',self.create())
        response=self.m['urlopen'].return_value.__enter__.return_value
        response.status=200
        response.geturl.return_value=a.SITE+'/blog/'+page.stem
        response.read.return_value=page.read_bytes()
        a.release(self.root,self.policy,self.now,True)
        self.assertEqual(a.read_ledger(self.root)['cycles']['perfecto:2027-01']['state'],'complete')

    def test_missing_library_image_or_sitemap_entry_blocks(self):
        self.build()
        for name in ('out/blog.html','out/sitemap.xml','out'+a.MEDIA):
            path = self.root/name
            original = path.read_bytes()
            path.unlink()
            with self.assertRaises((ValueError, FileNotFoundError)):
                a.release(self.root,self.policy,self.now,False)
            self.assertEqual(self.git('diff','--cached','--name-only'),'')
            path.write_bytes(original)

    def test_unknown_staged_edit_blocks(self):
        self.build()
        self.old.write_text('Unexpected change')
        self.git('add', '.')
        with self.assertRaises(ValueError):
            a.release(self.root,self.policy,self.now,False)

    def test_bad_canonical_blocks(self):
        page=self.build()
        page.write_text(page.read_text().replace('/blog/','/wrong/'))
        with self.assertRaises(ValueError):
            a.release(self.root,self.policy,self.now,False)
        self.assertEqual(self.git('diff','--cached','--name-only'),'')

    def test_workflow_no_general_writer_or_direct_deploy(self):
        text=(Path(__file__).resolve().parents[2]/'.github/workflows/seo-autopilot.yml').read_text()
        active=text.split('  followup:\n')[0]
        for forbidden in ['wrangler','CLOUDFLARE_API_TOKEN','upload-artifact','cloud_writer.py prepare','cloud_writer.py claim',
                          'cloud_writer.py summary','cloud_writer.py report','cloud_writer.py finish']:
            self.assertNotIn(forbidden,active)
        for required in ["needs.monthly_topic.outputs.digest != ''","23 10 5 * *",
                         'https://trc-five-seo-review.jamil-3d5.workers.dev/monthly-topic']:
            self.assertIn(required,active)
        self.assertLess(active.index('article_only.py stage'),active.index('git push'))
        topic, content=active.split('  content:\n')
        self.assertIn("inputs.mode == 'inspect'", topic)
        self.assertIn("os.environ['REQUEST_MODE']=='inspect'", topic)
        self.assertIn("github.event_name == 'schedule' || inputs.mode == 'monthly'", content)
        self.assertNotIn("inputs.mode != 'followup'", content)
        self.assertIn("title!=' '.join(expected.split())", content)
