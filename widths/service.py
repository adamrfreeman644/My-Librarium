import json, os, re, sqlite3, urllib.request, urllib.error, math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
DB=os.environ.get('WIDTH_DB','/data/widths.sqlite')
UP=os.environ.get('LIBRARIUM_API_BASE','http://librarium-api:8080/api/v1').rstrip('/')
UUID=r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
class Problem(Exception):
 def __init__(self,status,message): self.status=status; self.message=message

def width(value):
 if value is None:return None
 if isinstance(value,bool):raise Problem(400,'Enter a thickness in millimetres.')
 try: d=Decimal(str(value))
 except (InvalidOperation,ValueError): raise Problem(400,'Enter a thickness in millimetres.')
 if not d.is_finite() or d<Decimal('0.1') or d>300 or d!=d.quantize(Decimal('0.1')):raise Problem(400,'Enter 0.1–300 mm, to one decimal place.')
 return int(d*10)

def api(path,token):
 try:
  with urllib.request.urlopen(urllib.request.Request(UP+path,headers={'Authorization':token,'Accept':'application/json'}),timeout=8) as r:
   obj=json.load(r); return obj.get('data',obj) if isinstance(obj,dict) else obj
 except urllib.error.HTTPError as e: raise Problem(e.code if e.code in (400,401,403,404) else 502,'Library access or lookup failed.')
 except (OSError,ValueError):raise Problem(502,'Library service unavailable.')

def items(obj):
 if isinstance(obj,list):return obj
 if isinstance(obj,dict) and isinstance(obj.get('items'),list):return obj['items']
 raise Problem(502,'Unexpected library response.')

def database():
 db=sqlite3.connect(DB,timeout=5)
 db.execute('CREATE TABLE IF NOT EXISTS edition_widths(edition_id TEXT PRIMARY KEY,book_id TEXT NOT NULL,width_tenths INTEGER NOT NULL CHECK(width_tenths BETWEEN 1 AND 3000),updated_by TEXT NOT NULL,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
 db.execute("CREATE TABLE IF NOT EXISTS edition_support(edition_id TEXT PRIMARY KEY,book_id TEXT NOT NULL,sprayed_edges INTEGER CHECK(sprayed_edges IN (0,1) OR sprayed_edges IS NULL),page_block_tenths INTEGER CHECK(page_block_tenths BETWEEN 1 AND 3000 OR page_block_tenths IS NULL),gap_tenths INTEGER CHECK(gap_tenths BETWEEN 0 AND 3000 OR gap_tenths IS NULL),updated_by TEXT NOT NULL,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
 return db

class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def reply(self,status,data):
  raw=json.dumps(data,separators=(',',':')).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def run(self,write=False):
  try:
   token=self.headers.get('Authorization','')
   if not token.startswith('Bearer ') or len(token)>8192:raise Problem(401,'Sign in to My Library.')
   path=urlsplit(self.path).path
   batch=re.fullmatch('/width-api/('+UUID+')/inventory',path) if not write else None
   if batch:
    lib=batch.group(1);me=api('/auth/me',token)
    if not isinstance(me,dict) or not me.get('id'):raise Problem(401,'Sign in to My Library.')
    library=api('/libraries/'+lib,token)
    if not isinstance(library,dict) or library.get('id')!=lib:raise Problem(403,'Library access required.')
    copies=[];offset=0;total=None
    while True:
     page=api('/libraries/'+lib+'/inventory?limit=500&offset='+str(offset),token)
     if not isinstance(page,dict) or not isinstance(page.get('total'),int) or page['total']<0 or page['total']>10000:raise Problem(502,'Invalid inventory.')
     if total is None:total=page['total']
     if page['total']!=total:raise Problem(409,'Inventory changed. Try again.')
     rows=items(page)
     if any(not isinstance(c,dict) or c.get('library_id')!=lib or not c.get('id') or not c.get('book_id') for c in rows):raise Problem(502,'Inventory did not match library.')
     copies.extend(rows);offset+=len(rows)
     if offset==total:break
     if not rows or offset>total:raise Problem(502,'Incomplete inventory.')
    if len({c['id'] for c in copies})!=total:raise Problem(502,'Duplicate inventory rows.')
    with database() as db:
     stored={(e,b):w for e,b,w in db.execute('SELECT edition_id,book_id,width_tenths FROM edition_widths')}
    result={c['id']:stored.get((c.get('edition_id'),c['book_id'])) for c in copies}
    self.reply(200,{'width_tenths':result});return
   m=re.fullmatch('/width-api/('+UUID+')/('+UUID+')'+('/('+UUID+')' if write else ''),path)
   if not m:raise Problem(404,'Unknown measurement route.')
   lib,book=m.group(1,2);me=api('/auth/me',token)
   if not isinstance(me,dict) or not me.get('id'):raise Problem(401,'Sign in to My Library.')
   library=api('/libraries/'+lib,token)
   if not isinstance(library,dict) or library.get('id')!=lib:raise Problem(403,'Library access required.')
   scoped='/libraries/'+lib+'/books/'+book
   owned=api(scoped,token)
   if not isinstance(owned,dict) or owned.get('id')!=book:raise Problem(404,'Book not found in the library.')
   editions=items(api(scoped+'/editions',token))
   allowed={str(e['id']):e for e in editions if isinstance(e,dict) and e.get('id') and e.get('format') in ('paperback','hardcover','mass_market_paperback','spiral_bound','board_book','physical','other')}
   if not write:
    with database() as db:
     rows=db.execute('SELECT edition_id,width_tenths FROM edition_widths WHERE book_id=?',(book,)).fetchall()
     extra=db.execute('SELECT edition_id,sprayed_edges,page_block_tenths,gap_tenths FROM edition_support WHERE book_id=?',(book,)).fetchall()
    out={'widths':{k:v/10 for k,v in rows if k in allowed}}
    support={k:{'sprayed_edges':None if sp is None else bool(sp),'page_block_mm':None if w is None else w/10,'gap_mm':None if h is None else h/10} for k,sp,w,h in extra if k in allowed}
    if support:out['support']=support
    self.reply(200,out);return
   eid=m.group(3)
   if eid not in allowed:raise Problem(404,'Physical edition not found.')
   canwrite=bool(me.get('is_instance_admin') is True or library.get('owner_id')==me['id'])
   if not canwrite:
    member=items(api('/libraries/'+lib+'/members',token))
    canwrite=any(x.get('user_id')==me['id'] and x.get('role') in ('library_owner','library_editor','owner','editor') for x in member if isinstance(x,dict))
   if not canwrite:raise Problem(403,'Library editor access required.')
   if self.headers.get_content_type()!='application/json':raise Problem(415,'JSON required.')
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=1024:raise Problem(400,'Invalid request size.')
   data=json.loads(self.rfile.read(n));
   if not isinstance(data,dict) or 'width_mm' not in data or set(data)-{'width_mm','support'}:raise Problem(400,'Expected width_mm and optional support measurements.')
   support=None
   if 'support' in data:
    x=data['support']
    if not isinstance(x,dict) or set(x)!={'sprayed_edges','page_block_mm','gap_mm'} or (x['sprayed_edges'] is not None and not isinstance(x['sprayed_edges'],bool)):raise Problem(400,'Invalid support measurements.')
    if value_is_zero:= (type(x['gap_mm']) in (int,float) and x['gap_mm']==0):gap=0
    else:gap=width(x['gap_mm'])
    support=(x['sprayed_edges'],width(x['page_block_mm']),gap)
   value=width(data['width_mm'])
   with database() as db:
    if value is None:db.execute('DELETE FROM edition_widths WHERE edition_id=? AND book_id=?',(eid,book))
    else:db.execute('INSERT INTO edition_widths(edition_id,book_id,width_tenths,updated_by) VALUES(?,?,?,?) ON CONFLICT(edition_id) DO UPDATE SET width_tenths=excluded.width_tenths,updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP WHERE edition_widths.book_id=excluded.book_id',(eid,book,value,me['id']))
    if support is not None:
     db.execute('INSERT INTO edition_support(edition_id,book_id,sprayed_edges,page_block_tenths,gap_tenths,updated_by) VALUES(?,?,?,?,?,?) ON CONFLICT(edition_id) DO UPDATE SET sprayed_edges=excluded.sprayed_edges,page_block_tenths=excluded.page_block_tenths,gap_tenths=excluded.gap_tenths,updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP WHERE edition_support.book_id=excluded.book_id',(eid,book,*support,me['id']))
   self.reply(200,{'edition_id':eid,'width_mm':None if value is None else value/10})
  except Problem as e:self.reply(e.status,{'error':e.message})
  except (ValueError,TypeError,InvalidOperation):self.reply(400,{'error':'Invalid measurement.'})
  except Exception:self.reply(500,{'error':'Measurement service could not complete the request.'})
 def do_GET(self):self.run()
 def do_PUT(self):self.run(True)

if __name__=='__main__':
 os.umask(0o077)
 with database():pass
 ThreadingHTTPServer(('0.0.0.0',8081),Handler).serve_forever()
