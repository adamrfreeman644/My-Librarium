import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

spec=importlib.util.spec_from_file_location('width_service',Path(__file__).resolve().parents[1]/'widths'/'service.py')
service=importlib.util.module_from_spec(spec);spec.loader.exec_module(service)
LIB='11111111-1111-1111-1111-111111111111'
BOOK='22222222-2222-2222-2222-222222222222'
EDITION='33333333-3333-3333-3333-333333333333'
WRONG='44444444-4444-4444-4444-444444444444'
COPY='55555555-5555-5555-5555-555555555555'

class WidthTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.role='editor'
        self.authenticated=True
        self.scope=True
        self.db=patch.object(service,'DB',str(Path(self.tmp.name)/'widths.sqlite'));self.db.start();self.addCleanup(self.db.stop)
        self.api=patch.object(service,'api',self.fake_api);self.api.start();self.addCleanup(self.api.stop)
        self.server=service.ThreadingHTTPServer(('127.0.0.1',0),service.Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)
        self.url='http://127.0.0.1:'+str(self.server.server_port)+'/width-api/'+LIB

    def fake_api(self,path,token):
        if token!='Bearer fixture' or not self.authenticated:raise service.Problem(401,'Unauthorized')
        if path=='/auth/me':return {'id':'user'}
        if path=='/libraries/'+LIB:return {'id':LIB if self.scope else WRONG,'owner_id':'owner'}
        if path=='/libraries/'+LIB+'/members':return [{'user_id':'user','role':self.role}]
        if path=='/libraries/'+LIB+'/books/'+BOOK:return {'id':BOOK}
        if path=='/libraries/'+LIB+'/books/'+BOOK+'/editions':return [{'id':EDITION,'format':'hardcover'},{'id':WRONG,'format':'ebook'}]
        if path=='/libraries/'+LIB+'/inventory?limit=500&offset=0':return {'total':1,'items':[{'id':COPY,'library_id':LIB,'book_id':BOOK,'edition_id':EDITION}]}
        raise AssertionError(path)

    def request(self,tail='',data=None,token='Bearer fixture'):
        req=Request(self.url+tail,data=None if data is None else json.dumps(data).encode(),method='GET' if data is None else 'PUT',headers={'Authorization':token,'Content-Type':'application/json'})
        try:
            with urlopen(req,timeout=2) as response:return response.status,json.load(response)
        except HTTPError as e:return e.code,json.load(e)

    def test_roundtrip_support_and_inventory(self):
        status,_=self.request('/'+BOOK+'/'+EDITION,{'width_mm':25.5,'support':{'sprayed_edges':True,'page_block_mm':20.0,'gap_mm':0}})
        self.assertEqual(status,200)
        _,value=self.request('/'+BOOK)
        self.assertEqual(value['widths'][EDITION],25.5)
        self.assertEqual(value['support'][EDITION]['gap_mm'],0)
        self.assertEqual(self.request('/inventory')[1]['width_tenths'][COPY],255)
    def test_rejects_unauthenticated_and_wrong_library(self):
        self.assertEqual(self.request('/'+BOOK,token='')[0],401)
        self.scope=False
        self.assertEqual(self.request('/'+BOOK)[0],403)
    def test_rejects_readonly_and_nonphysical_edition(self):
        self.role='viewer'
        self.assertEqual(self.request('/'+BOOK+'/'+EDITION,{'width_mm':25})[0],403)
        self.assertEqual(self.request('/'+BOOK+'/'+WRONG,{'width_mm':25})[0],404)
    def test_rejects_invalid_width(self):
        for width in (False,0,301,12.345):
            self.assertEqual(self.request('/'+BOOK+'/'+EDITION,{'width_mm':width})[0],400)
    def test_width_parser(self):
        self.assertEqual(service.width('0.1'),1)
        self.assertEqual(service.width('300'),3000)
        self.assertIsNone(service.width(None))

if __name__=='__main__': unittest.main()
