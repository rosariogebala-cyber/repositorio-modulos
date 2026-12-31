"""Pruebas aisladas: no contactan producción ni envían solicitudes reales."""
import io
import json
import os
import sys
import uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import legal_requests as l

class Redis:
    online = True
    def __init__(self): self.rows = {}
    def redis(self, commands):
        cmd = commands[0]
        op = cmd[0]
        if op == 'HGET': return [self.rows.get(cmd[2])]
        if op == 'HSETNX':
            if cmd[2] in self.rows: return [0]
            self.rows[cmd[2]]=cmd[3];return [1]
        if op == 'HSET':
            self.rows[cmd[2]]=cmd[3];return [0]
        if op == 'HSCAN': return [['0',[v for pair in self.rows.items() for v in pair]]]
        raise AssertionError(cmd)

class Handler:
    def __init__(self, data, origin='https://www.lanzate.com.ar'):
        msg=json.dumps(data).encode()
        self.headers={'Content-Type':'application/json','Content-Length':str(len(msg)), 'Origin':origin}
        self.rfile=io.BytesIO(msg)
    def send_json(self, code, data): self.result=(code,data)
    def client_ip(self): return 'test'
    def same_origin(self): return self.headers['Origin']=='https://www.lanzate.com.ar'

def run(method, path, data, auth=False, origin='https://www.lanzate.com.ar', count=(1,1)):
    h=Handler(data,origin)
    l.dispatch(h,method,path,auth,record,lambda k,w: count,lambda s:'test')
    return h.result

os.environ.pop('VERCEL_ENV',None)
record=Redis()
data={'id':str(uuid.uuid4()),'tipo':'baja','nombre':'Prueba aislada','contacto':'test@example.invalid','referencia':'QA'}
assert run('GET',l.PANEL,{},False)[0]==401
assert run('POST',l.PUBLIC,data,origin='https://example.invalid')[0]==403
assert run('POST',l.PUBLIC,{})[0]==400
assert run('POST',l.PUBLIC,data,count=(7,1))[0]==429
res=run('POST',l.PUBLIC,data)
assert res[0]==200 and res[1]['codigo'].startswith('LZ-') and len(record.rows)==1
assert run('POST',l.PUBLIC,data)==res
assert run('POST',l.PUBLIC,{**data,'contacto':'otro@example.invalid'})[0]==409
assert run('PUT',l.PANEL,{'id':data['id'],'estado':'atendida'},False)[0]==401
assert run('GET',l.PANEL,{},True)[1]['solicitudes'][0]['estado']=='pendiente'
assert run('PUT',l.PANEL,{'id':data['id'],'estado':'atendida'},True)[0]==200
assert run('GET',l.PANEL,{},True)[1]['solicitudes'][0]['estado']=='atendida'
assert run('GET',l.PUBLIC,{})[0]==405
os.environ['VERCEL_ENV']='preview'
assert run('POST',l.PUBLIC,{**data,'id':str(uuid.uuid4())})[0]==503
print('OK: validación, origen, límites, idempotencia, autenticación, atención y aislamiento de preview.')
