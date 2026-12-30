"""One guarded Perfecto release. Approved links or reviewed static metadata only."""
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from article_only import SITE, REPO, require, release_history
from article_research import REGULATED
from cloud_writer import collect, generate, read_json, save_json, validate_change, verify_html
from runner_control import cycle_id, publication_permission, read_ledger, save_ledger
from seo_adapters import apply_internal_link, apply_metadata, choose_metadata, safe_source, static_metadata

URL = 'https://trc-five-seo-review.jamil-3d5.workers.dev/monthly-topic'
META = '/communities/peru'
SOURCE = 'src/app/communities/peru/page.tsx'
LINKS = {'Sacred Valley':'/communities/peru', 'Cusco':'/communities/cusco'}
CHECK = 'seo-evidence/checked-pages.json'
LEDGER = 'seo/runner.json'
BLOG = re.compile(r'/blog/[a-z0-9]+(?:-[a-z0-9]+)*')
EXCLUDED = re.compile(r'[$€£%]|\b(?:offer|sale|title|attorney|residen[ct]|purchase|agreement|deed|listing|airport|investment|mortgage|propert|sickness|safety|health|medical|supply|market|demand|opportunit|forecast|lease|notary|sunarp|border|contact|guarantee|tax|credit|financ|right|rent|foreign|visas?|buy|sell|land|legal|loan)', re.I)


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def compact(obj):
    return json.dumps(obj, separators=(',',':'))


def source(path):
    if path == META:
        return SOURCE
    require(isinstance(path,str) and BLOG.fullmatch(path) and len(path)<=126)
    return 'content'+path+'.md'


def priorities():
    pages = json.loads(os.environ['TRC_PAGE_TARGETS'])
    require(isinstance(pages,list) and 1<=len(pages)<=3 and len(set(pages))==len(pages))
    for p in pages:
        source(p)
    return pages


def guard(policy, now):
    require(policy['client']=='perfecto' and policy['repository']==REPO and policy['site']==SITE)
    require(policy['gsc']=='sc-domain:perfectohomesrealestate.com' and policy['blog_dir']=='content/blog')
    require(policy['deploy_method']=='git' and os.environ['GITHUB_REF']=='refs/heads/main')
    require(os.environ['GITHUB_RUN_ATTEMPT']=='1' and os.environ['TRC_TOPIC_MONTH']==now.strftime('%Y-%m'))
    require(now.day>=5 and re.fullmatch('[1-9][0-9]{0,19}', os.environ['GITHUB_RUN_ID']))
    require(os.environ['TRC_MONTHLY_TOPIC']=='true' and os.environ['REQUEST_MODE']=='monthly')
    publication_permission(policy)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def recheck(policy, now):
    """Renew the exact original selection after building, immediately before pushing."""
    guard(policy, now)
    plan = {'client':'perfecto','month':os.environ['TRC_TOPIC_MONTH']}
    digest = os.environ.get('TRC_TOPIC_DIGEST')
    if digest:
        require(not os.environ.get('TRC_PAGE_TARGETS') and re.fullmatch('[a-f0-9]{64}',digest))
        plan['digest'] = digest
    else:
        plan['pages'] = priorities()
    issuer = os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']
    parsed = urlsplit(issuer)
    require(parsed.scheme=='https' and (parsed.hostname or '').endswith('.actions.githubusercontent.com')
            and not parsed.username and parsed.port in (None,443))
    opener = build_opener(NoRedirect)
    def read(url, token, headers):
        req = Request(url,headers={'User-Agent':'TRC-SEO/1.0','Authorization':'Bearer '+token,**headers})
        with opener.open(req,timeout=20) as res:
            return json.load(res)
    auth = issuer+('&' if '?' in issuer else '?')+urlencode({'audience':URL})
    token = read(auth,os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN'],{})['value']
    require(read(URL,token,{'X-TRC-Existing-Pages':'1'}) == plan)
    return 'Current central decision confirmed.'


def link_edit(text, policy):
    """Reuse the enrolled adapter on one neutral paragraph. Leave its exact text intact."""
    start, body = text.split('\n---\n',1)
    require(start.startswith('---\n'))
    if re.search(r'(?im)^(?:draft|hidden|noindex):\s*true\b',start) or re.search(r'<(?:script|style|template|form|pre|code|textarea)\b|<!--',body,re.I):
        return None
    for rule in policy['adapters']['internal_links']:
        anchor, target = rule['anchor'], rule['target']
        if LINKS.get(anchor)!=target or target in body:
            continue
        fenced = False
        for line in re.finditer(r'^[^\n]+',body,re.M):
            part = line.group()
            if part.lstrip().startswith(('~~~','```')):
                fenced = not fenced
            if fenced or anchor not in part or EXCLUDED.search(part) or re.search(REGULATED,part,re.I):
                continue
            if not (re.fullmatch(r'<p>[^<>]+</p>',part) or re.fullmatch(r'[A-Za-z][^<>\[\]`]*',part)):
                continue
            if any(re.search(r'\b'+re.escape(word)+r'\b',part,re.I) for word in policy['blocked_terms']):
                continue
            prefix = start+'\n---\n'
            edited, links = apply_internal_link(prefix+part,[rule])
            if links:
                require(links==[{'anchor':anchor,'target':target}] and edited.startswith(prefix))
                return prefix+body[:line.start()]+edited[len(prefix):]+body[line.end():], {'links':links}
    return None


def metadata_edit(text, policy):
    # A single editorial variant. No generated text, retries or generic rewrites.
    old = static_metadata(text)
    if old != {'title':'Sacred Valley Communities in Cusco, Peru',
               'description':'Get to know the Sacred Valley: Ollantaytambo, Urubamba and the towns we serve in Cusco, Peru. Living, investing and visiting in the Andes.'}:
        return None
    fields = {'title':'Sacred Valley and Cusco Communities',
              'description':'Explore Ollantaytambo, Urubamba and the towns of Peru’s Sacred Valley. Get to know the communities we serve in Cusco and the Andes.'}
    validate_change(fields,policy,fields=('title','description'))
    review = generate({'scope':policy['scope'],'original_article':compact(old),'proposed':fields}, review=True)
    if review.get('passed') is not True:
        return None
    return apply_metadata(text,fields), fields


def editable(root, policy, path, evidence, state, today):
    spec = source(path)
    file = safe_source(root,spec)
    if not file.is_file() or file.resolve()!=file or file.stat().st_nlink!=1:
        return None
    if any(term.lower() in path.lower().replace('-', ' ') for term in policy['blocked_terms']):
        return None
    key = 'metadata:'+path if path==META else file.stem
    prior = state.get('pages',{}).get(key,{}).get('released')
    if prior and (today-date.fromisoformat(prior)).days < max(56, policy['page_cooldown_days']):
        return None
    rows = [r for r in evidence['pages'] if r['keys']==[SITE+path]]
    if len(rows)!=1 or rows[0].get('impressions',0)<25:
        return None
    text = file.read_text()
    if path==META:
        match = [m for m in policy['adapters']['metadata_pages'] if m.get('path')==SOURCE and m.get('url')==SITE+META]
        if len(match)!=1:
            return None
        filtered = {'pages':rows,'rows':[q for q in evidence['rows'] if q['keys'][0]==SITE+META]}
        limited = {**policy,'adapters':{'metadata_pages':match}}
        if not choose_metadata(root,filtered,limited,state,today):
            return None
        return metadata_edit(text,policy)
    return link_edit(text,policy)


def create(root, policy, now):
    guard(policy,now)
    require(not os.environ.get('TRC_TOPIC_DIGEST'))
    pages = priorities()
    ledger = read_ledger(root)
    month = cycle_id(policy,now)
    if month in ledger['cycles']:
        return 'Hold. Existing monthly claim or release.'
    state = release_history(root,ledger)
    today = now.date()
    previous = state.get('last_release')
    if previous and (today-date.fromisoformat(previous)).days < max(7,policy['release_interval_days']):
        return 'Hold. Release observation period.'
    data = collect(policy,today)
    require(len(data['rows'])<1000 and len(data['pages'])<1000)
    edits = []
    for path in pages:
        candidate = editable(root,policy,path,data,state,today)
        if candidate:
            updated, fields = candidate
            edits.append({'path':path,'fields':fields,'sha256':sha(updated),'updated':updated})
    if not edits:
        return 'Hold. No enrolled page passed demand, cooldown and editorial checks.'
    record = {'state':'source-checked','kind':'existing-pages','run_id':os.environ['GITHUB_RUN_ID'],
              'date':str(today),'paths':[e['path'] for e in edits]}
    for edit in edits:
        (root/source(edit['path'])).write_text(edit.pop('updated'))
    ledger['cycles'][month] = record
    save_ledger(root,ledger)
    save_json(root/CHECK, {'record':record,'edits':edits,'ledger':sha((root/LEDGER).read_text())})
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:
        print('checked=true',file=out)
    return 'Existing pages checked. Production build required.'


def normalized(value):
    return ' '.join(html.unescape(value).split())


def proof(text, path, fields):
    canonical = re.findall(r'<link\b[^>]*\brel="canonical"[^>]*>',text,re.I)
    require(len(canonical)==1 and ('href="'+SITE+path+'"') in canonical[0])
    require(not re.search(r'<meta\b[^>]*\b(?:noindex|nofollow|none)\b[^>]*(?:robots|googlebot)|<meta\b[^>]*(?:robots|googlebot)[^>]*\b(?:noindex|nofollow|none)\b',text,re.I))
    if path==META:
        require(verify_html(text,fields))
        title = re.findall(r'<title>([^<]*)</title>',text,re.I)
        desc = re.findall(r'<meta name="description" content="([^"]*)"',text,re.I)
        require(len(title)==len(desc)==1)
        title, desc = normalized(title[0]), normalized(desc[0])
        require(title==fields['title']+' | Perfecto Homes' and desc==fields['description'])
        return dict(path=path,kind='metadata',title=sha(title),description=sha(desc))
    prose = re.findall(r'<div class="prose [^"]*">(.*?)</div>',text,re.S)
    require(len(prose)==1 and verify_html(prose[0],fields))
    link, = fields['links']
    require(LINKS.get(link['anchor'])==link['target'])
    return dict(path=path,kind='link',target=link['target'],anchor=link['anchor'])


def live(path):
    url = SITE+path
    req = Request(url,headers={'User-Agent':'TRC-SEO/1.0','Cache-Control':'no-cache'})
    with build_opener(NoRedirect).open(req, timeout=10) as res:
        require(res.status==200 and res.geturl()==url and res.headers.get_content_type()=='text/html')
        require(not res.headers.get('x-trc-recovery') and not re.search(r'\b(?:noindex|nofollow|none)\b',res.headers.get('x-robots-tag',''),re.I))
        return res.read(2_000_000).decode()


def release(root, policy, now, verify):
    guard(policy,now)
    targets = priorities()
    staged = read_json(root/CHECK)
    record = staged['record']
    require(record==read_ledger(root)['cycles'][cycle_id(policy,now)] and record['run_id']==os.environ['GITHUB_RUN_ID'])
    require(record['paths']==[e['path'] for e in staged['edits']]==[p for p in targets if p in record['paths']])
    require(record['paths'] and staged['ledger']==sha((root/LEDGER).read_text()))
    names = [LEDGER]
    expected = []
    xml = (root/'out/sitemap.xml').read_text()
    for edit in staged['edits']:
        path = edit['path']
        names.append(source(path))
        require(sha((root/names[-1]).read_text())==edit['sha256'])
        item = proof((root/('out'+path+'.html')).read_text(),path,edit['fields'])
        for route in {path, item.get('target',path)}:
            require(xml.count('<loc>'+SITE+route+'</loc>')==1)
        expected.append(item)
    if not verify:
        subprocess.run(['git','add','--',*names],cwd=root,check=True)
        changed = subprocess.check_output(['git','diff','--cached','--name-status','--no-renames'],cwd=root,text=True)
        require(sorted(changed.splitlines())==sorted('M\t'+name for name in names))
        return 'Only the checked page sources and monthly record are staged.'
    for attempt in range(24):
        try:
            if [proof(live(e['path']),e['path'],e['fields']) for e in staged['edits']]==expected:
                with open(os.environ['GITHUB_OUTPUT'],'a') as out:
                    print('pages='+compact(expected),file=out)
                return 'Live pages matched. Independent deployment confirmation required.'
        except (OSError,ValueError):
            pass
        time.sleep(15)
    raise RuntimeError('Page verification failed')


if __name__=='__main__':
    root = Path.cwd()
    policy = read_json(root/'seo/policy.json')
    now = datetime.now(timezone.utc)
    try:
        job = sys.argv[1]
        if job=='recheck':
            print(recheck(policy,now))
        elif job=='create':
            print(create(root,policy,now))
        elif job in ('stage','verify'):
            print(release(root,policy,now,job=='verify'))
        else:
            raise ValueError()
    except Exception as error:
        raise SystemExit('Existing-page gate stopped ('+type(error).__name__+'). Check the release before retrying.') from None
