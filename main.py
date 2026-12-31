import os, json, sqlite3, hashlib, hmac, secrets, time, base64, re, urllib.request
from pathlib import Path
from contextlib import contextmanager

try:
 import psycopg
 from psycopg.rows import dict_row
except ImportError:
 psycopg = None
 dict_row = None
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent
DATABASE_URL = os.getenv('DATABASE_URL', '').strip()
DB = Path(os.getenv('DATABASE_PATH', str(BASE/'data'/'academy.db')))
USE_POSTGRES = DATABASE_URL.startswith(('postgres://', 'postgresql://'))
CURRICULUM = BASE/'data'/'curriculum.json'
# Vercel/serverless deployments must provide stable secrets explicitly.
if os.getenv('VERCEL') and not os.getenv('ACADEMY_SECRET'):
 raise RuntimeError('Set ACADEMY_SECRET in deployment environment variables.')
SECRET = os.getenv('ACADEMY_SECRET', 'LOCAL_ONLY_CHANGE_THIS_SECRET').encode()
ADMIN_EMAIL = os.getenv('ADMIN_EMAIL', 'admin@academy.local').lower()
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'ChangeMe123!')
app = FastAPI(title='Web3 Security Academy API', version='2.1.0')
app.mount('/static', StaticFiles(directory=str(BASE/'app'/'static')), name='static')

@app.middleware('http')
async def security_headers(request, call_next):
 response = await call_next(request)
 response.headers['X-Content-Type-Options'] = 'nosniff'
 response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
 response.headers['X-Frame-Options'] = 'DENY'
 response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
 return response

LABS = [
 {'id':'access-control','title':'Access Control Review','level':'Beginner','scenario':'একটি কাল্পনিক vault contract-এ withdraw() ফাংশন আছে। কোন প্রশ্নগুলো audit-এ আগে যাচাই করবে?','options':['শুধু UI-এর রং','কোন account call করতে পারে এবং ownership কীভাবে বদলায়','Token logo','Website-এর font'],'answer':1,'why':'Access-control audit-এ caller authorization, ownership transfer এবং privileged path যাচাই করা হয়।'},
 {'id':'reentrancy','title':'Reentrancy Reasoning','level':'Intermediate','scenario':'একটি demo contract external call করার পরে balance শূন্য করে। ঝুঁকির মূল কারণ কী?','options':['External interaction-এর আগে state update না করা','Variable-এর নাম','Event emit করা','Compiler-এর indentation'],'answer':0,'why':'Checks-Effects-Interactions pattern অনুসরণ করে external call-এর আগে state update করা উচিত।'},
 {'id':'oracle','title':'Oracle & Price Integrity','level':'Intermediate','scenario':'একটি lending app একটিমাত্র সহজে manipulate করা যায় এমন spot price ব্যবহার করে। কী review করবে?','options':['শুধু button size','Oracle source, freshness, deviation এবং fallback','Logo quality','CSS file'],'answer':1,'why':'Oracle security-তে source diversity, stale data, bounds এবং fallback গুরুত্বপূর্ণ।'},
 {'id':'signature','title':'Signature Verification','level':'Advanced','scenario':'একটি signed message-এ chainId ও nonce নেই। কোন ঝুঁকি বিবেচনা করবে?','options':['Replay across context/chains','Screen brightness','Gas price always zero','No risk by default'],'answer':0,'why':'Domain separation, chain binding, nonce ও expiry replay প্রতিরোধে সহায়তা করে।'},
 {'id':'upgrade','title':'Upgradeability Review','level':'Advanced','scenario':'Proxy contract-এ implementation বদলানোর ক্ষমতা আছে। প্রথমে কী যাচাই করবে?','options':['Upgrade authorization, storage layout, initialization','Only contract name','Explorer theme','Token decimals only'],'answer':0,'why':'Upgrade permission, storage collision এবং initializer safety গুরুত্বপূর্ণ audit area।'}
]

class Register(BaseModel):
 name: str = Field(min_length=2,max_length=60)
 email: str = Field(max_length=254)
 password: str = Field(min_length=10,max_length=128)
class Login(BaseModel): email: str; password: str
class LessonUpdate(BaseModel):
 title: str=Field(min_length=2,max_length=160); explanation: str=Field(min_length=10,max_length=12000)
 practice: str=Field(max_length=5000); project: str=Field(max_length=5000)
class PasswordChange(BaseModel): current_password: str; new_password: str=Field(min_length=10,max_length=128)
class RoleUpdate(BaseModel): role: str
class LabAnswer(BaseModel): answer: int=Field(ge=0,le=20)
class TutorQuestion(BaseModel): question: str=Field(min_length=3,max_length=2000)


class SQLConnection:
 def __init__(self, raw, postgres=False): self.raw=raw; self.postgres=postgres
 def execute(self, sql, params=()):
  if self.postgres: sql=sql.replace('?', '%s')
  return self.raw.execute(sql, params)

@contextmanager
def conn():
 """Use managed PostgreSQL in production; SQLite remains for local development."""
 if USE_POSTGRES:
  if psycopg is None:
   raise RuntimeError('PostgreSQL configured but psycopg is not installed.')
  c=psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)
 else:
  DB.parent.mkdir(parents=True,exist_ok=True)
  c=sqlite3.connect(DB, timeout=20)
  c.row_factory=sqlite3.Row
 try:
  if not USE_POSTGRES:
   c.execute('PRAGMA foreign_keys=ON')
   c.execute('PRAGMA busy_timeout=20000')
  yield SQLConnection(c, USE_POSTGRES)
  c.commit()
 except Exception:
  c.rollback()
  raise
 finally:
  c.close()
def hash_pw(pw,salt=None):
 salt=salt or secrets.token_bytes(16); return salt.hex()+':'+hashlib.pbkdf2_hmac('sha256',pw.encode(),salt,310000).hex()
def verify_pw(pw,stored):
 try:
  salt,digest=stored.split(':'); actual=hashlib.pbkdf2_hmac('sha256',pw.encode(),bytes.fromhex(salt),310000).hex(); return hmac.compare_digest(actual,digest)
 except Exception:return False
def make_token(u):
 with conn() as c: row=c.execute('SELECT password_hash FROM users WHERE id=?',(u['id'],)).fetchone()
 if not row: raise HTTPException(401,'Account not found')
 password_version=hashlib.sha256(row['password_hash'].encode()).hexdigest()[:16]
 payload=f"{u['id']}:{u['role']}:{int(time.time())+86400}:{password_version}"
 sig=hmac.new(SECRET,payload.encode(),hashlib.sha256).hexdigest()
 return base64.urlsafe_b64encode((payload+':'+sig).encode()).decode().rstrip('=')
def current_user(authorization:Optional[str]=Header(default=None)):
 if not authorization or not authorization.startswith('Bearer '):raise HTTPException(401,'Login required')
 try:
  raw=base64.urlsafe_b64decode(authorization[7:]+'='*(-len(authorization[7:])%4)).decode(); uid,role,exp,password_version,sig=raw.split(':'); payload=f'{uid}:{role}:{exp}:{password_version}'
  if not hmac.compare_digest(sig,hmac.new(SECRET,payload.encode(),hashlib.sha256).hexdigest()) or int(exp)<=time.time():raise ValueError()
  with conn() as c:u=c.execute('SELECT id,name,email,role,password_hash FROM users WHERE id=?',(int(uid),)).fetchone()
  if not u or u['role']!=role or not hmac.compare_digest(password_version,hashlib.sha256(u['password_hash'].encode()).hexdigest()[:16]):raise ValueError()
  return dict(u)
 except Exception:raise HTTPException(401,'Invalid or expired session')
def admin_only(u=Depends(current_user)):
 if u['role']!='admin':raise HTTPException(403,'Admin access required')
 return u
def curriculum():
 d=json.loads(CURRICULUM.read_text(encoding='utf-8'))
 with conn() as c: rows=c.execute('SELECT * FROM lesson_overrides').fetchall()
 overrides={r['lesson_id']:dict(r) for r in rows}
 for l in d['lessons']:
  if l['id'] in overrides:
   for k in ('title','explanation','practice','project'):
    if overrides[l['id']][k] is not None:l[k]=overrides[l['id']][k]
 return d
def audit(uid,action,detail=''):
 with conn() as c:c.execute('INSERT INTO audit_logs(user_id,action,detail) VALUES(?,?,?)',(uid,action,detail[:500]))
def init_db():
 with conn() as c:
  if USE_POSTGRES:
   c.execute('''CREATE TABLE IF NOT EXISTS users(id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'student',created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
   c.execute('''CREATE TABLE IF NOT EXISTS progress(user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,lesson_id TEXT NOT NULL,completed INTEGER DEFAULT 0,score INTEGER,updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(user_id,lesson_id))''')
   c.execute('''CREATE TABLE IF NOT EXISTS lesson_overrides(lesson_id TEXT PRIMARY KEY,title TEXT,explanation TEXT,practice TEXT,project TEXT)''')
   c.execute('''CREATE TABLE IF NOT EXISTS lab_attempts(id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,lab_id TEXT NOT NULL,correct INTEGER NOT NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
   c.execute('''CREATE TABLE IF NOT EXISTS audit_logs(id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,user_id BIGINT REFERENCES users(id) ON DELETE SET NULL,action TEXT NOT NULL,detail TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
  else:
   c.execute('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'student',created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
   c.execute('''CREATE TABLE IF NOT EXISTS progress(user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,lesson_id TEXT NOT NULL,completed INTEGER DEFAULT 0,score INTEGER,updated_at TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(user_id,lesson_id))''')
   c.execute('''CREATE TABLE IF NOT EXISTS lesson_overrides(lesson_id TEXT PRIMARY KEY,title TEXT,explanation TEXT,practice TEXT,project TEXT)''')
   c.execute('''CREATE TABLE IF NOT EXISTS lab_attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,lab_id TEXT NOT NULL,correct INTEGER NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
   c.execute('''CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,action TEXT NOT NULL,detail TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
init_db()

@app.get('/')
def home():return FileResponse(BASE/'app'/'static'/'index.html')
@app.get('/api/health')
def health():
 try:
  with conn() as c:
   c.execute('SELECT 1').fetchone()
  lesson_count=len(json.loads(CURRICULUM.read_text(encoding='utf-8')).get('lessons',[]))
  return {'status':'ok','version':'2.1.0','service':'Web3 Security Academy','database':'connected','database_engine':'postgresql' if USE_POSTGRES else 'sqlite-local','lessons':lesson_count}
 except Exception:
  raise HTTPException(503,'Service health check failed')
@app.get('/api/public/curriculum')
def public_curriculum():
    """Read-only public curriculum; learner progress stays in the browser."""
    d = curriculum()
    for lesson in d['lessons']:
        lesson['progress'] = {'completed': False, 'score': None}
    return d

@app.get('/api/public/labs')
def public_labs():
    """Public defensive practice labs. Answers are not returned to clients."""
    return [{k: v for k, v in lab.items() if k not in ('answer', 'why')} for lab in LABS]

@app.post('/api/public/labs/{lab_id}/submit')
def public_submit_lab(lab_id: str, b: LabAnswer):
    lab = next((x for x in LABS if x['id'] == lab_id), None)
    if not lab:
        raise HTTPException(404, 'Lab not found')
    correct = b.answer == lab['answer']
    return {'correct': correct, 'explanation': lab['why']}

@app.post('/api/public/tutor')
def public_tutor(b: TutorQuestion):
    """Public learning assistant endpoint; no account is required."""
    key = os.getenv('AI_API_KEY')
    base = os.getenv('AI_BASE_URL', 'https://api.openai.com/v1/chat/completions')
    model = os.getenv('AI_MODEL', 'gpt-4o-mini')
    if key:
        try:
            payload = json.dumps({'model': model, 'messages': [
                {'role': 'system', 'content': 'You are a Web3 security educator. Answer in clear Bengali. Keep guidance legal and defensive, limited to owned or explicitly authorized environments.'},
                {'role': 'user', 'content': b.question}
            ]}).encode()
            req = urllib.request.Request(base, data=payload, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=25) as res:
                answer = json.loads(res.read())['choices'][0]['message']['content']
            return {'answer': answer, 'mode': 'AI provider'}
        except Exception:
            pass
    q = b.question.lower()
    snippets = [('reentrancy', 'Reentrancy কমাতে Checks-Effects-Interactions pattern অনুসরণ করো এবং adversarial test যোগ করো।'), ('oracle', 'Oracle audit-এ source, freshness, decimals, deviation bounds এবং fallback যাচাই করো।'), ('access', 'Access-control audit-এ least privilege, role transfer, revoke path এবং initializer পরীক্ষা করো।'), ('solidity', 'Solidity security-তে compiler version pin, access control, input validation, unit ও fuzz tests গুরুত্বপূর্ণ।')]
    answer = next((v for k, v in snippets if k in q), 'প্রথমে threat model লিখো, assets ও trust boundaries চিহ্নিত করো, তারপর code review, unit test ও fuzz test চালাও। শুধু নিজের বা অনুমোদিত test environment-এ practice করবে।')
    return {'answer': answer, 'mode': 'built-in tutor'}

@app.post('/api/register')
def register(b:Register):
 email=b.email.strip().lower()
 if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise HTTPException(400,'Valid email required')
 try:
  with conn() as c:cur=c.execute('INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?) RETURNING id',(b.name.strip(),email,hash_pw(b.password),'student'));u={'id':cur.fetchone()['id'],'name':b.name.strip(),'email':email,'role':'student'}
 except Exception as e:
  if isinstance(e, sqlite3.IntegrityError) or (USE_POSTGRES and getattr(e, 'sqlstate', None)=='23505'):
   raise HTTPException(409,'Email already registered')
  raise
 audit(u['id'],'register');return {'token':make_token(u),'user':u}
@app.post('/api/login')
def login(b:Login):
 with conn() as c:u=c.execute('SELECT * FROM users WHERE email=?',(b.email.strip().lower(),)).fetchone()
 if not u or not verify_pw(b.password,u['password_hash']):raise HTTPException(401,'Email or password incorrect')
 user={'id':u['id'],'name':u['name'],'email':u['email'],'role':u['role']};audit(u['id'],'login');return {'token':make_token(user),'user':user}
@app.get('/api/me')
def me(u=Depends(current_user)):return {k:u[k] for k in ('id','name','email','role')}
@app.post('/api/account/password')
def change_password(b:PasswordChange,u=Depends(current_user)):
 with conn() as c:r=c.execute('SELECT password_hash FROM users WHERE id=?',(u['id'],)).fetchone()
 if not verify_pw(b.current_password,r['password_hash']):raise HTTPException(400,'Current password is incorrect')
 with conn() as c:c.execute('UPDATE users SET password_hash=? WHERE id=?',(hash_pw(b.new_password),u['id']))
 audit(u['id'],'password_changed');return {'ok':True,'message':'Password updated. Please login again.'}
@app.get('/api/curriculum')
def get_curriculum(u=Depends(current_user)):
 d=curriculum()
 with conn() as c:rows=c.execute('SELECT lesson_id,completed,score FROM progress WHERE user_id=?',(u['id'],)).fetchall()
 p={r['lesson_id']:{'completed':r['completed'],'score':r['score']} for r in rows}
 for l in d['lessons']:l['progress']=p.get(l['id'],{'completed':0,'score':None})
 return d
@app.post('/api/progress/{lesson_id}')
def save_progress(lesson_id:str,b:dict,u=Depends(current_user)):
 if lesson_id not in {x['id'] for x in curriculum()['lessons']}:raise HTTPException(404,'Lesson not found')
 score=b.get('score')
 if score is not None and (not isinstance(score,int) or not 0<=score<=100):raise HTTPException(400,'Invalid score')
 done=1 if b.get('completed') else 0
 with conn() as c:c.execute('''INSERT INTO progress(user_id,lesson_id,completed,score) VALUES(?,?,?,?) ON CONFLICT(user_id,lesson_id) DO UPDATE SET completed=CASE WHEN progress.completed > excluded.completed THEN progress.completed ELSE excluded.completed END,score=COALESCE(excluded.score,progress.score),updated_at=CURRENT_TIMESTAMP''',(u['id'],lesson_id,done,score))
 audit(u['id'],'lesson_progress',lesson_id);return {'ok':True}
@app.get('/api/leaderboard')
def leaderboard(u=Depends(current_user)):
 with conn() as c:rows=c.execute('''SELECT u.name,COUNT(CASE WHEN p.completed=1 THEN 1 END) completed,COALESCE(AVG(p.score),0) avg_score FROM users u LEFT JOIN progress p ON p.user_id=u.id WHERE u.role='student' GROUP BY u.id ORDER BY completed DESC,avg_score DESC,u.name LIMIT 50''').fetchall()
 return [{'rank':i+1,'name':r['name'],'completed':r['completed'],'points':r['completed']*10+round(r['avg_score']),'avg_score':round(r['avg_score'])} for i,r in enumerate(rows)]
@app.get('/api/analytics')
def analytics(u=Depends(current_user)):
 with conn() as c:
  row=c.execute('SELECT COUNT(*) done,COALESCE(AVG(score),0) avg FROM progress WHERE user_id=? AND completed=1',(u['id'],)).fetchone()
  total=len(curriculum()['lessons']);scores=c.execute('SELECT score FROM progress WHERE user_id=? AND score IS NOT NULL',(u['id'],)).fetchall()
 return {'completed':row['done'],'total':total,'percent':round(row['done']/total*100) if total else 0,'average_score':round(row['avg']),'attempts':len(scores)}
@app.get('/api/certificate')
def certificate(u=Depends(current_user)):
 with conn() as c:r=c.execute('SELECT COUNT(*) n FROM progress WHERE user_id=? AND completed=1',(u['id'],)).fetchone()
 total=len(curriculum()['lessons']);percent=round(r['n']/total*100)
 if percent<80:raise HTTPException(403,f'Certificate unlocks at 80% completion. Current: {percent}%')
 return {'eligible':True,'name':u['name'],'course':'Web3 Security Academy','completion':percent,'issued_at':time.strftime('%Y-%m-%d'),'certificate_id':'W3SA-'+hashlib.sha256(f"{u['id']}:{r['n']}".encode()).hexdigest()[:10].upper()}
@app.get('/api/labs')
def labs(u=Depends(current_user)):
 with conn() as c:rows=c.execute('SELECT lab_id,MAX(created_at) last_attempt,MAX(correct) passed FROM lab_attempts WHERE user_id=? GROUP BY lab_id',(u['id'],)).fetchall()
 state={r['lab_id']:dict(r) for r in rows}
 return [{k:v for k,v in lab.items() if k not in ('answer','why')}|{'status':state.get(lab['id'],{}).get('passed',0)} for lab in LABS]
@app.post('/api/labs/{lab_id}/submit')
def submit_lab(lab_id:str,b:LabAnswer,u=Depends(current_user)):
 lab=next((x for x in LABS if x['id']==lab_id),None)
 if not lab:raise HTTPException(404,'Lab not found')
 ok=int(b.answer==lab['answer'])
 with conn() as c:c.execute('INSERT INTO lab_attempts(user_id,lab_id,correct) VALUES(?,?,?)',(u['id'],lab_id,ok))
 audit(u['id'],'lab_attempt',lab_id);return {'correct':bool(ok),'explanation':lab['why']}
@app.post('/api/tutor')
def tutor(b:TutorQuestion,u=Depends(current_user)):
 key=os.getenv('AI_API_KEY');base=os.getenv('AI_BASE_URL','https://api.openai.com/v1/chat/completions');model=os.getenv('AI_MODEL','gpt-4o-mini')
 if key:
  try:
   payload=json.dumps({'model':model,'messages':[{'role':'system','content':'You are a Web3 security educator. Answer in clear Bengali. Keep all guidance legal, defensive and limited to owned or explicitly authorized environments. Never help steal assets, exploit real targets, evade detection, or obtain private keys.'},{'role':'user','content':b.question}]}).encode()
   req=urllib.request.Request(base,data=payload,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=25) as res:answer=json.loads(res.read())['choices'][0]['message']['content']
   return {'answer':answer,'mode':'AI provider'}
  except Exception:return {'answer':'AI provider এখন সাড়া দিচ্ছে না। API key, base URL ও network যাচাই করো। প্রশ্নটি আবার চেষ্টা করো।','mode':'fallback'}
 q=b.question.lower(); snippets=[('reentrancy','Reentrancy কমাতে Checks-Effects-Interactions pattern ব্যবহার করো: আগে permission/check, তারপর state update, শেষে external interaction। প্রয়োজনে OpenZeppelin ReentrancyGuard এবং adversarial test যোগ করো।'),('oracle','Oracle audit-এ source, update frequency, stale timestamp, decimals, deviation bounds, fallback এবং manipulation resistance যাচাই করো।'),('access','Access control audit-এ owner/admin role, least privilege, role transfer, revoke path, initializer এবং privileged external call পরীক্ষা করো।'),('solidity','Solidity security শেখার সময় compiler version pin করো, checked arithmetic, access control, input validation, event এবং unit/fuzz tests বোঝো।')]
 answer=next((v for k,v in snippets if k in q),'ভালো প্রশ্ন! প্রথমে threat model লিখো, assets ও trust boundaries চিহ্নিত করো, attacker capability নির্ধারণ করো, তারপর code review, unit test ও fuzz test চালাও। শুধু নিজের বা অনুমোদিত test environment-এ practice করবে। আরও নির্দিষ্ট উত্তর পেতে vulnerability বা code snippet-এর নাম দাও।')
 return {'answer':answer,'mode':'built-in tutor'}
@app.get('/api/admin/users')
def admin_users(u=Depends(admin_only)):
 with conn() as c:rows=c.execute('''SELECT u.id,u.name,u.email,u.role,u.created_at,COALESCE(SUM(CASE WHEN p.completed=1 THEN 1 ELSE 0 END),0) completed FROM users u LEFT JOIN progress p ON p.user_id=u.id GROUP BY u.id ORDER BY u.id DESC''').fetchall()
 return [dict(r) for r in rows]
@app.patch('/api/admin/users/{user_id}/role')
def update_role(user_id:int,b:RoleUpdate,u=Depends(admin_only)):
 if b.role not in ('student','admin'):raise HTTPException(400,'Role must be student or admin')
 if user_id==u['id']:raise HTTPException(400,'You cannot change your own role')
 with conn() as c:cur=c.execute("UPDATE users SET role=? WHERE id=?",(b.role,user_id))
 if not cur.rowcount:raise HTTPException(404,'User not found')
 audit(u['id'],'role_changed',f'{user_id}:{b.role}');return {'ok':True}
@app.put('/api/admin/lessons/{lesson_id}')
def update_lesson(lesson_id:str,b:LessonUpdate,u=Depends(admin_only)):
 if lesson_id not in {x['id'] for x in curriculum()['lessons']}:raise HTTPException(404,'Lesson not found')
 with conn() as c:c.execute('''INSERT INTO lesson_overrides(lesson_id,title,explanation,practice,project) VALUES(?,?,?,?,?) ON CONFLICT(lesson_id) DO UPDATE SET title=excluded.title,explanation=excluded.explanation,practice=excluded.practice,project=excluded.project''',(lesson_id,b.title,b.explanation,b.practice,b.project))
 audit(u['id'],'lesson_updated',lesson_id);return {'ok':True}
@app.get('/api/admin/stats')
def admin_stats(u=Depends(admin_only)):
 with conn() as c:
  users=c.execute('SELECT COUNT(*) n FROM users').fetchone()['n'];done=c.execute('SELECT COUNT(*) n FROM progress WHERE completed=1').fetchone()['n'];labs=c.execute('SELECT COUNT(*) n FROM lab_attempts').fetchone()['n'];logs=c.execute('SELECT COUNT(*) n FROM audit_logs').fetchone()['n']
 return {'users':users,'completed_lessons':done,'lessons':len(curriculum()['lessons']),'lab_attempts':labs,'audit_events':logs}
@app.get('/api/admin/audit-logs')
def audit_logs(u=Depends(admin_only)):
 with conn() as c:rows=c.execute('SELECT a.*,u.email FROM audit_logs a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 100').fetchall()
 return [dict(r) for r in rows]
