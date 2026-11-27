import os, uuid, hmac, json, io, re
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory, send_file, abort
from PIL import Image, ImageOps
from datetime import datetime, timezone
import requests
app=Flask(__name__,static_folder=None)
app.config['MAX_CONTENT_LENGTH']=24*1024*1024
root=Path(__file__).parent
url=os.environ.get('SUPABASE_URL','').rstrip('/')
key=os.environ.get('SUPABASE_KEY','')
Image.MAX_IMAGE_PIXELS=25000000

def call(method,path,**kwargs):
 if not url or not key: raise RuntimeError('Missing Supabase environment variables')
 headers={'apikey':key}; headers.update(kwargs.pop('headers',{}))
 if not key.startswith('sb_secret_'): headers['Authorization']='Bearer '+key
 r=requests.request(method,url+path,headers=headers,timeout=25,**kwargs)
 r.raise_for_status(); return r

def rest(method,table,**kw): return call(method,'/rest/v1/'+table,**kw)
def admin():
 p=os.environ.get('ADMIN_PASSWORD',''); return bool(p) and hmac.compare_digest(p.encode(),request.headers.get('X-Admin','').encode())
def remove_photos(names):
 for name in names:
  if re.fullmatch(r'[a-f0-9]{32}\.jpg',name):
   try: call('DELETE','/storage/v1/object/photos/'+name)
   except Exception: app.logger.warning('Photo cleanup failed')
@app.errorhandler(requests.RequestException)
@app.errorhandler(RuntimeError)
def upstream_error(e):
 app.logger.warning('Storage request failed: %s',type(e).__name__)
 return jsonify(error='저장소 연결에 실패했어요. 관리자에게 알려주세요.'),503
@app.get('/')
def home(): return send_from_directory(root,'index.html')
@app.get('/photos/<name>')
def photo(name):
 if not re.fullmatch(r'[a-f0-9]{32}\.jpg',name): abort(404)
 r=call('GET','/storage/v1/object/authenticated/photos/'+name)
 return send_file(io.BytesIO(r.content),mimetype='image/jpeg',max_age=300)
@app.get('/api/state')
def state():
 posts=rest('GET','posts',params={'select':'*','order':'created.desc','limit':1000}).json()
 intros=rest('GET','intros',params={'select':'event,body'}).json()
 return jsonify(posts=posts,intros={r['event']:r['body'] for r in intros})
@app.post('/api/posts')
def post():
 f=request.form; kind=f.get('kind'); event=f.get('event',''); name=f.get('name','').strip(); body=f.get('body','').strip(); files=[x for x in request.files.getlist('photo') if x.filename]
 if kind not in ('guest','photo') or event not in ('','1','2','3') or (kind=='guest' and (not name or not body or files)) or len(name)>30 or len(body)>1000 or len(files)>4 or (kind=='photo' and not files): return jsonify(error='입력 내용을 확인해 주세요.'),400
 prepared=[]
 try:
  for file in files:
   with Image.open(file.stream) as im:
    im=ImageOps.exif_transpose(im); im.thumbnail((1800,1800)); b=io.BytesIO(); im.convert('RGB').save(b,format='JPEG',quality=82); prepared.append((uuid.uuid4().hex+'.jpg',b.getvalue()))
 except Exception: return jsonify(error='정상적인 이미지 파일을 올려주세요.'),400
 saved=[]
 try:
  for fn,content in prepared:
   call('POST','/storage/v1/object/photos/'+fn,data=content,headers={'Content-Type':'image/jpeg'}); saved.append(fn)
  rest('POST','posts',json=dict(id=uuid.uuid4().hex,kind=kind,event=event,name=name if kind=='guest' else '',body=body,photo=json.dumps(saved),created=datetime.now(timezone.utc).isoformat()))
 except Exception:
  remove_photos(saved); raise
 return jsonify(ok=True)
@app.post('/api/intro/<event>')
def intro(event):
 if not admin(): abort(403)
 body=str((request.get_json(silent=True) or {}).get('body','')).strip()
 if event not in ('1','2','3') or len(body)>200: abort(400)
 rest('POST','intros',params={'on_conflict':'event'},json={'event':event,'body':body},headers={'Prefer':'resolution=merge-duplicates'})
 return jsonify(ok=True)
@app.delete('/api/posts/<id>')
def delete(id):
 if not admin(): abort(403)
 if not re.fullmatch(r'[a-f0-9]{32}',id): abort(400)
 rows=rest('DELETE','posts',params={'id':'eq.'+id},headers={'Prefer':'return=representation'}).json()
 for row in rows: remove_photos(json.loads(row['photo'] or '[]'))
 return jsonify(ok=True)
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5000)))
