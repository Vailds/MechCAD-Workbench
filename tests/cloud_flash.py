"""Offline HTTP checks for the public Flash endpoint, with no real credentials."""
import io
import json
import os
import sys
import threading
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ.update(MECH_CLOUD='1',MECH_PUBLIC_HOST='cad.example',DEEPSEEK_API_KEY='test-only',
                  AI_DAILY_LIMIT='2',AI_SITE_DAILY_LIMIT='3',AI_ACCESS_CODES='')
import server

def fake(request,timeout):
    assert request.full_url=='https://api.deepseek.com/chat/completions'
    assert request.headers['Authorization']=='Bearer test-only'
    body=json.loads(request.data)
    assert body['model']=='deepseek-flash' and body['thinking']['type']=='disabled'
    assert body['messages'][1]['content'].endswith('轴套')
    return io.BytesIO(json.dumps({'choices':[{'message':{'content':'result = cq.Workplane("XY").box(1,2,3)'}}]}).encode())

def check():
    http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    def call(path='/flash',ip='192.0.2.1',**extra):
        conn=HTTPConnection('127.0.0.1',http.server_port,timeout=5)
        headers={'Host':'cad.example','Origin':'https://cad.example','Content-Type':'application/json',
                 'X-Forwarded-For':'198.51.100.5, '+ip}
        body=None if path=='/workspace-config' else json.dumps(dict({'prompt':'轴套'},**extra))
        conn.request('GET' if body is None else 'POST',path,body,headers)
        response=conn.getresponse()
        raw=response.read()
        assert b'test-only' not in raw
        return response.status,json.loads(raw) if raw.startswith(b'{') else {}
    try:
        with patch.object(server,'urlopen',side_effect=fake) as api:
            assert call('/workspace-config')[1]['aiAvailable']
            assert call('/ai')[0]==404
            assert call(prompt='')[0]==400
            assert call(url='https://example.org',key='ignored',model='ignored')[1]['remaining']==1
            assert call()[1]['remaining']==0
            assert call()[0]==429
            assert call(ip='192.0.2.2')[0]==200
            assert call(ip='192.0.2.3')[0]==429
            assert api.call_count==3
            server.AI_CODES={server.hashlib.sha256(code).digest() for code in (b'alice',b'bob')}
            server.quota=server.DailyQuota()
            assert call(accessCode='wrong')[0]==400
            for code in ('alice','bob'):
                assert call(accessCode=code)[1]['remaining']==1
            server.FLASH_KEY=''
            assert call()[0]==503
            assert not call('/workspace-config')[1]['aiAvailable']
            assert api.call_count==5
    finally:
        http.shutdown()
        http.server_close()

if __name__=='__main__':
    check()
