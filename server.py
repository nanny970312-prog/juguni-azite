from flask import Flask, request, jsonify, send_from_directory, abort
import sqlite3, os, uuid, hmac
from pathlib import Path
from PIL import Image
from datetime import datetime, timezone
app=Flask(__name__,static_folder=None); app.config['MAX_CONTENT_LENGTH']=24*1024*1024
root=Path(__file__).parent; data=Path(os.environ.get('DATA_DIR',root/'data')); data.mkdir(parents=True,exist_ok=True); photos=data/'photos'; photos.mkdir(exist_ok=True)
def db():
 c=sqlite3.connect(data/'azite.db'); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS posts(id TEXT PRIMARY KEY, kind TEXT, event TEXT, name TEXT, body TEXT, photo TEXT, created TEXT); CREATE TABLE IF NOT EXISTS intros(event TEXT PRIMARY KEY, body TEXT);')
def admin():
 key=os.environ.get('ADMIN_PASSWORD',''); return bool(key) and hmac.compare_digest(key,request.headers.get('X-Admin',''))
@app.get('/')
def home(): return send_from_directory(root,'index.html')
@app.get('/photos/<name>')
def photo(name): return send_from_directory(photos,name)
@app.get('/api/state')
def state():
 with db() as c: return jsonify(posts=[dict(r) for r in c.execute('SELECT * FROM posts ORDER BY created DESC')],intros={r['event']:r['body'] for r in c.execute('SELECT * FROM intros')})
@app.post('/api/posts')
def post():
 f=request.form; kind=f.get('kind'); event=f.get('event',''); name=f.get('name','').strip(); body=f.get('body','').strip(); files=request.files.getlist('photo'); files=[x for x in files if x.filename]
 if kind not in ('guest','photo') or event not in ('','1','2','3') or (kind=='guest' and (not name or not body or files)) or len(name)>30 or len(body)>1000 or len(files)>4 or (kind=='photo' and not files) or (not body and not files): return jsonify(error='입력 내용을 확인해 주세요.'),400
 saved=[]
 try:
  for file in files:
   im=Image.open(file.stream); im.verify(); file.stream.seek(0); im=Image.open(file.stream); im.thumbnail((1800,1800)); from PIL import ImageOps; im=ImageOps.exif_transpose(im).convert('RGB'); fn=uuid.uuid4().hex+'.jpg'; im.save(photos/fn,quality=86); saved.append(fn)
 except Exception:
  for fn in saved: (photos/fn).unlink(missing_ok=True)
  return jsonify(error='JPG, PNG 등 정상적인 이미지 파일을 올려주세요.'),400
 import json
 with db() as c: c.execute('INSERT INTO posts VALUES(?,?,?,?,?,?,?)',(uuid.uuid4().hex,kind,event,name,body,json.dumps(saved),datetime.now(timezone.utc).isoformat()))
 return jsonify(ok=True)
@app.post('/api/intro/<event>')
def intro(event):
 if not admin(): abort(403)
 body=str(request.json.get('body','')).strip()
 if event not in ('1','2','3') or len(body)>200: abort(400)
 with db() as c: c.execute('INSERT OR REPLACE INTO intros VALUES(?,?)',(event,body))
 return jsonify(ok=True)
@app.delete('/api/posts/<id>')
def delete(id):
 if not admin(): abort(403)
 import json
 with db() as c:
  r=c.execute('SELECT photo FROM posts WHERE id=?',(id,)).fetchone(); c.execute('DELETE FROM posts WHERE id=?',(id,))
 if r:
  for fn in json.loads(r['photo']): (photos/fn).unlink(missing_ok=True)
 return jsonify(ok=True)
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5000)))
