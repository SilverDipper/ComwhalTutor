"""Development-time KCCI fetch. No third-party packages or user credentials."""
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
import hashlib, json, datetime, tempfile
ROOT=Path(__file__).resolve().parents[1]/'content'/'sources'
LIMIT=32*1024*1024

def check(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.netloc!='license.korcham.net':
        raise ValueError('Unexpected source host')
class OfficialOnly(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def digest(data):
    if len(data)>LIMIT or not data.startswith(b'%PDF-') or b'%%EOF' not in data[-2048:]:
        raise ValueError('PDF signature, length or EOF invalid')
    return hashlib.sha256(data).hexdigest()

def write_atomic(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as t:
        t.write(data)
    Path(t.name).replace(path)

def fetch(item,notice,cache,opener):
    url=item['url']
    check(url)
    if item['id'] not in ('syllabus-2027-2029','comparison-2'):
        raise ValueError('unknown document')
    out=cache/(item['id']+'.pdf')
    meta=out.with_suffix('.json')
    if out.exists() and meta.exists():
        old=json.loads(meta.read_text('utf8'))
        if digest(out.read_bytes())==old['sha256'] and old['url']==url:
            return 'cached'
        raise ValueError('existing file differs from recorded checksum')
    if out.exists():
        raise ValueError('untracked PDF preserved')
    with opener.open(Request(url,headers={'Referer':notice}),timeout=15) as res:
        check(res.geturl())
        data=res.read(LIMIT+1)
    info=dict(item,sha256=digest(data),bytes=len(data),checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),review='pending')
    write_atomic(meta,json.dumps(info,ensure_ascii=False,indent=2).encode())
    write_atomic(out,data)
    return 'saved'

def main():
    src=json.loads((ROOT/'official.json').read_text('utf8'))
    cache=ROOT/'cache'
    cache.mkdir(exist_ok=True)
    failures=0
    for item in src['attachments']:
        try:
            print(item['id'],fetch(item,src['notice'],cache,build_opener(OfficialOnly)))
        except Exception as e:
            failures+=1
            print(item['id'],'pending',str(e))
    return int(bool(failures))
if __name__=='__main__':
    raise SystemExit(main())
