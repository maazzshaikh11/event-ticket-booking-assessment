"""Event ticket API. Monetary values are stored as integer cents; writes use SQLite transactions."""
import base64, hashlib, hmac, json, os, secrets, socket, sqlite3, threading, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

ROOT=Path(__file__).resolve().parent

def connect(path):
    c=sqlite3.connect(path, timeout=10, isolation_level=None); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c

def init_db(path):
    from contextlib import closing
    with closing(connect(path)) as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT NOT NULL UNIQUE,password TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'user');
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,code TEXT NOT NULL UNIQUE,name TEXT NOT NULL,venue TEXT NOT NULL,category TEXT NOT NULL,starts_at TEXT NOT NULL,price_cents INTEGER NOT NULL,seats_available INTEGER NOT NULL,deleted INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id),event_id INTEGER NOT NULL REFERENCES events(id),tickets INTEGER NOT NULL,total_cents INTEGER NOT NULL,booked_at TEXT NOT NULL,status TEXT NOT NULL);''')
        c.execute("CREATE TABLE IF NOT EXISTS ticket_sections(id INTEGER PRIMARY KEY,event_id INTEGER NOT NULL REFERENCES events(id),name TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',price_cents INTEGER NOT NULL CHECK(price_cents>=0),seats_available INTEGER NOT NULL CHECK(seats_available>=0),sort_order INTEGER NOT NULL,UNIQUE(event_id,name))")
        columns={r['name'] for r in c.execute('PRAGMA table_info(bookings)')}
        if 'section_id' not in columns: c.execute('ALTER TABLE bookings ADD COLUMN section_id INTEGER REFERENCES ticket_sections(id)')
        if 'section_name' not in columns: c.execute('ALTER TABLE bookings ADD COLUMN section_name TEXT')
        c.execute('CREATE TABLE IF NOT EXISTS booking_sections(booking_id INTEGER NOT NULL REFERENCES bookings(id),section_id INTEGER NOT NULL REFERENCES ticket_sections(id),tickets INTEGER NOT NULL CHECK(tickets>0),PRIMARY KEY(booking_id,section_id))')

def password_hash(password, salt=None):
    salt=salt or secrets.token_hex(16); digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),260000).hex(); return salt+'$'+digest

def create_admin(path,email,password):
    from contextlib import closing
    with closing(connect(path)) as c: c.execute('INSERT INTO users(email,password,role) VALUES(?,?,?)',(email.strip().lower(),password_hash(password),'admin'))

def now(): return datetime.now(timezone.utc)
def parse_date(value):
    try:
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        if d.tzinfo is None: raise ValueError()
        return d.astimezone(timezone.utc)
    except (ValueError,TypeError,AttributeError): raise ValueError('Date must be an ISO 8601 timestamp with timezone')
def b64(b): return base64.urlsafe_b64encode(b).rstrip(b'=').decode()
def make_token(user,secret):
    header=b64(b'{"alg":"HS256","typ":"JWT"}'); payload=b64(json.dumps({'sub':user['id'],'exp':int(time.time())+86400},separators=(',',':')).encode()); body=header+'.'+payload
    return body+'.'+b64(hmac.new(secret.encode(),body.encode(),hashlib.sha256).digest())
def token_user(auth,secret,c):
    try:
        token=auth.removeprefix('Bearer '); a,b,s=token.split('.'); body=a+'.'+b
        if not auth.startswith('Bearer ') or not hmac.compare_digest(s,b64(hmac.new(secret.encode(),body.encode(),hashlib.sha256).digest())): return None
        p=json.loads(base64.urlsafe_b64decode(b+'='*(-len(b)%4)))
        if int(p['exp'])<=time.time(): return None
        return c.execute('SELECT id,email,role FROM users WHERE id=?',(p['sub'],)).fetchone()
    except (ValueError,KeyError,TypeError): return None
class Error(Exception):
    def __init__(self,status,message): self.status=status; self.message=message

def positive_int(value,name,allow_zero=False):
    if type(value) is not int or value < (0 if allow_zero else 1): raise Error(400,f'{name} must be a whole number of at least {0 if allow_zero else 1}')
    return value

def cents(value):
    from decimal import Decimal, InvalidOperation
    try:
        if isinstance(value,bool): raise ValueError()
        n=Decimal(str(value))
        if not n.is_finite() or n<0 or n.as_tuple().exponent < -2 or n>100000000: raise ValueError()
        return int(n*100)
    except (InvalidOperation,ValueError): raise Error(400,'Price must be a non-negative amount with at most two decimal places')
def event_json(row):
    x=dict(row); x['price']=x.pop('price_cents')/100; x.pop('deleted',None); return x

def sections_json(c,eid):
    return [dict(id=r['id'],name=r['name'],description=r['description'],price=r['price_cents']/100,seats_available=r['seats_available']) for r in c.execute('SELECT * FROM ticket_sections WHERE event_id=? ORDER BY sort_order,id',(eid,))]

def sync_event_inventory(c,eid):
    c.execute("UPDATE events SET seats_available=(SELECT COALESCE(SUM(seats_available),0) FROM ticket_sections WHERE event_id=?), price_cents=(SELECT COALESCE(MIN(CASE WHEN seats_available>0 THEN price_cents END),MIN(price_cents)) FROM ticket_sections WHERE event_id=?) WHERE id=?",(eid,eid,eid))

def validated_event(data):
    values=[]
    for key in ('code','name','venue','category'):
        v=data.get(key)
        if not isinstance(v,str) or not v.strip() or len(v)>200: raise Error(400,f'{key} is required and must be at most 200 characters')
        values.append(v.strip())
    try: date=parse_date(data.get('starts_at')).isoformat()
    except ValueError as e: raise Error(400,str(e))
    return (*values,date,cents(data.get('price')),positive_int(data.get('seats_available'),'seats_available',True))

def build_app(db,secret):
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.mount('/assets', StaticFiles(directory=ROOT/'assets'), name='assets')
    @app.exception_handler(Error)
    async def handle_error(request,exc): return JSONResponse({'error':exc.message},status_code=exc.status)
    @app.exception_handler(sqlite3.IntegrityError)
    async def integrity(request,exc): return JSONResponse({'error':'Email or event code already exists'},status_code=409)
    @app.api_route('/api/{path:path}',methods=['GET','POST','PUT','DELETE'])
    async def api(request:Request,path:str):
        method=request.method
        try:
            data=await request.json() if method in ('POST','PUT') else {}
            if not isinstance(data,dict): raise ValueError()
        except Exception: raise Error(400,'Request body must be a JSON object')
        c=connect(db)
        try:
            if path in ('auth/register','auth/login') and method=='POST':
                email=data.get('email'); pw=data.get('password')
                if not isinstance(email,str) or '@' not in email or len(email)>254 or not isinstance(pw,str) or (path.endswith('register') and len(pw)<8) or len(pw)>1024: raise Error(400,'Enter a valid email and a password of at least 8 characters')
                email=email.strip().lower()
                if path.endswith('register'):
                    c.execute('INSERT INTO users(email,password) VALUES(?,?)',(email,password_hash(pw)))
                user=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
                if not user or not hmac.compare_digest(user['password'],password_hash(pw,user['password'].split('$')[0])): raise Error(401,'Invalid email or password')
                return JSONResponse({'token':make_token(user,secret),'user':{'email':user['email'],'role':user['role']}},status_code=201 if path.endswith('register') else 200)
            user=token_user(request.headers.get('authorization',''),secret,c)
            if not user: raise Error(401,'Authentication required')
            parts=path.split('/')
            admin_action=(path=='events' and method=='POST') or (len(parts)>=2 and parts[0]=='events' and (method in ('PUT','DELETE') or (len(parts)==3 and parts[2]=='add-seats') or (len(parts)>=3 and parts[2]=='sections' and method!='GET')))
            if admin_action and user['role']!='admin': raise Error(403,'Admin access required')
            if path=='admin/events' and method=='GET':
                if user['role']!='admin': raise Error(403,'Admin access required')
                return [event_json(r) for r in c.execute('SELECT * FROM events WHERE deleted=0 ORDER BY starts_at DESC')]
            if path in ('events','events/search') and method=='GET':
                sql='SELECT * FROM events WHERE deleted=0 AND starts_at>?'; args=[now().isoformat()]
                if request.query_params.get('q'):
                    term=request.query_params['q'].strip().replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
                    if term:
                        sql+=' AND (name LIKE ? ESCAPE "\\" OR venue LIKE ? ESCAPE "\\" OR category LIKE ? ESCAPE "\\")'
                        args.extend(['%'+term+'%']*3)
                for k in ('name','venue','category'):
                    if request.query_params.get(k): sql+=f' AND {k} LIKE ? ESCAPE "\\"'; args.append('%'+request.query_params[k].replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%')
                for k,op in [('date_from','>='),('date_to','<=')]:
                    if request.query_params.get(k):
                        try: d=parse_date(request.query_params[k]).isoformat()
                        except ValueError as e: raise Error(400,str(e))
                        sql+=f' AND starts_at {op} ?'; args.append(d)
                for k,op in [('min_price','>='),('max_price','<=')]:
                    if request.query_params.get(k): sql+=f' AND price_cents {op} ?'; args.append(cents(request.query_params[k]))
                return [event_json(r) for r in c.execute(sql+' ORDER BY starts_at',args)]
            if path=='events' and method=='POST':
                vals=validated_event(data); cur=c.execute('INSERT INTO events(code,name,venue,category,starts_at,price_cents,seats_available) VALUES(?,?,?,?,?,?,?)',vals)
                return JSONResponse(event_json(c.execute('SELECT * FROM events WHERE id=?',(cur.lastrowid,)).fetchone()),status_code=201)
            if len(parts)>=2 and parts[0]=='events' and parts[1].isdigit():
                eid=int(parts[1]); c.execute('BEGIN IMMEDIATE'); event=c.execute('SELECT * FROM events WHERE id=? AND deleted=0',(eid,)).fetchone()
                if not event: raise Error(404,'Event not found')
                if len(parts)==4 and parts[2]=='sections' and parts[3].isdigit() and method=='PUT':
                    section=c.execute('SELECT * FROM ticket_sections WHERE id=? AND event_id=?',(int(parts[3]),eid)).fetchone()
                    if not section: raise Error(404,'Section not found')
                    price=cents(data.get('price')); description=data.get('description',section['description'])
                    if not isinstance(description,str) or len(description)>200: raise Error(400,'Description must be at most 200 characters')
                    c.execute('UPDATE ticket_sections SET price_cents=?,description=? WHERE id=?',(price,description.strip(),section['id']))
                    sync_event_inventory(c,eid); result=sections_json(c,eid)
                elif len(parts)==3 and parts[2]=='sections' and method=='GET':
                    result=sections_json(c,eid)
                elif len(parts)==3 and parts[2]=='sections' and method=='PUT':
                    items=data.get('sections')
                    if not isinstance(items,list) or not 1<=len(items)<=12: raise Error(400,'Provide between 1 and 12 sections')
                    if c.execute('SELECT 1 FROM bookings WHERE event_id=? LIMIT 1',(eid,)).fetchone(): raise Error(400,'Sections cannot be replaced after bookings exist')
                    clean=[]; names=set()
                    for item in items:
                        if not isinstance(item,dict): raise Error(400,'Each section must be an object')
                        name=item.get('name'); desc=item.get('description','')
                        if not isinstance(name,str) or not name.strip() or len(name)>60 or not isinstance(desc,str) or len(desc)>200: raise Error(400,'Provide a section name and a short description')
                        name=name.strip()
                        if name.casefold() in names: raise Error(400,'Section names must be unique')
                        names.add(name.casefold()); clean.append((name,desc.strip(),cents(item.get('price')),positive_int(item.get('seats_available'),'seats_available',True)))
                    if sum(x[3] for x in clean)!=event['seats_available']: raise Error(400,'Section availability must add up to the event’s available seats')
                    c.execute('DELETE FROM ticket_sections WHERE event_id=?',(eid,))
                    for position,(name,desc,price,available) in enumerate(clean): c.execute('INSERT INTO ticket_sections(event_id,name,description,price_cents,seats_available,sort_order) VALUES(?,?,?,?,?,?)',(eid,name,desc,price,available,position))
                    sync_event_inventory(c,eid); result=sections_json(c,eid)
                elif len(parts)==2 and method=='PUT':
                    vals=validated_event(data)
                    if c.execute('SELECT 1 FROM ticket_sections WHERE event_id=?',(eid,)).fetchone() and (vals[-1]!=event['seats_available'] or vals[-2]!=event['price_cents']): raise Error(400,'Manage ticket prices and seats through the sections')
                    c.execute('UPDATE events SET code=?,name=?,venue=?,category=?,starts_at=?,price_cents=?,seats_available=? WHERE id=?',(*vals,eid)); result=event_json(c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone())
                elif len(parts)==2 and method=='DELETE': c.execute('UPDATE events SET deleted=1 WHERE id=?',(eid,)); result={'message':'Event deleted'}
                elif len(parts)==3 and parts[2]=='add-seats' and method=='POST':
                    amount=positive_int(data.get('seats'),'seats'); sections=c.execute('SELECT * FROM ticket_sections WHERE event_id=? ORDER BY sort_order,id',(eid,)).fetchall()
                    if sections:
                        sid=data.get('section_id',sections[0]['id'])
                        if type(sid) is not int or not any(row['id']==sid for row in sections): raise Error(400,'Choose a valid section for this event')
                        c.execute('UPDATE ticket_sections SET seats_available=seats_available+? WHERE id=?',(amount,sid)); sync_event_inventory(c,eid)
                    else:
                        if 'section_id' in data: raise Error(400,'Event has no sections')
                        c.execute('UPDATE events SET seats_available=seats_available+? WHERE id=?',(amount,eid))
                    result=event_json(c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone())
                elif len(parts)==3 and parts[2]=='book' and method=='POST':
                    count=positive_int(data.get('tickets'),'tickets')
                    if parse_date(event['starts_at'])<=now(): raise Error(400,'Event has already started')
                    rows=c.execute('SELECT * FROM ticket_sections WHERE event_id=? ORDER BY sort_order,id',(eid,)).fetchall()
                    allocation=[]
                    if rows:
                        if 'section_id' in data:
                            sid=data['section_id']
                            if type(sid) is not int: raise Error(400,'Choose a valid section for this event')
                            section=next((row for row in rows if row['id']==sid),None)
                            if not section: raise Error(400,'Choose a valid section for this event')
                            if count>section['seats_available']: raise Error(400,'Not enough tickets available in this section')
                            allocation=[(section,count)]
                        else:
                            remaining=count
                            for section in rows:
                                amount=min(remaining,section['seats_available'])
                                if amount: allocation.append((section,amount)); remaining-=amount
                                if not remaining: break
                            if remaining: raise Error(400,'Not enough tickets available')
                        if 'expected_price' in data and any(cents(data['expected_price'])!=section['price_cents'] for section,_ in allocation): raise Error(409,'The ticket price changed. Please review the updated event before booking.')
                        total=sum(section['price_cents']*amount for section,amount in allocation)
                        section_name=allocation[0][0]['name'] if len(allocation)==1 else 'Multiple sections'
                        for section,amount in allocation: c.execute('UPDATE ticket_sections SET seats_available=seats_available-? WHERE id=?',(amount,section['id']))
                        sync_event_inventory(c,eid)
                    else:
                        if 'section_id' in data: raise Error(400,'Event has no sections')
                        if count>event['seats_available']: raise Error(400,'Not enough tickets available')
                        if 'expected_price' in data and cents(data['expected_price'])!=event['price_cents']: raise Error(409,'The ticket price changed. Please review the updated event before booking.')
                        total=count*event['price_cents']; section_name='General admission'
                        c.execute('UPDATE events SET seats_available=seats_available-? WHERE id=?',(count,eid))
                    booked=now().isoformat()
                    cur=c.execute('INSERT INTO bookings(user_id,event_id,tickets,total_cents,booked_at,status,section_id,section_name) VALUES(?,?,?,?,?,?,?,?)',(user['id'],eid,count,total,booked,'confirmed',allocation[0][0]['id'] if len(allocation)==1 else None,section_name))
                    for section,amount in allocation: c.execute('INSERT INTO booking_sections(booking_id,section_id,tickets) VALUES(?,?,?)',(cur.lastrowid,section['id'],amount))
                    result={'id':cur.lastrowid,'event_id':eid,'tickets':count,'total_price':total/100,'booked_at':booked,'status':'confirmed','section_name':section_name}
                    c.commit(); return JSONResponse(result,status_code=201)
                else: raise Error(404,'Endpoint not found')
                c.commit(); return result
            if path=='bookings/me' and method=='GET':
                rows=c.execute('SELECT b.*,e.name,e.venue,e.starts_at,e.deleted FROM bookings b JOIN events e ON e.id=b.event_id WHERE b.user_id=? ORDER BY b.id DESC',(user['id'],)).fetchall()
                return [dict(id=r['id'],event_id=r['event_id'],name=r['name'],venue=r['venue'],starts_at=r['starts_at'],tickets=r['tickets'],total_price=r['total_cents']/100,booked_at=r['booked_at'],status=r['status'],section_name=r['section_name'] or 'General admission',deleted=bool(r['deleted'])) for r in rows]
            if len(parts)==3 and parts[0]=='bookings' and parts[1].isdigit() and parts[2]=='cancel' and method=='POST':
                c.execute('BEGIN IMMEDIATE'); b=c.execute('SELECT b.*,e.starts_at FROM bookings b JOIN events e ON e.id=b.event_id WHERE b.id=?',(int(parts[1]),)).fetchone()
                if not b: raise Error(404,'Booking not found')
                if b['user_id']!=user['id']: raise Error(403,'Only the booking owner can cancel')
                if b['status']!='confirmed': raise Error(400,'Booking is already cancelled')
                if parse_date(b['starts_at'])<=now(): raise Error(400,'Event has already started')
                c.execute("UPDATE bookings SET status='cancelled' WHERE id=?",(b['id'],))
                allocations=c.execute('SELECT section_id,tickets FROM booking_sections WHERE booking_id=?',(b['id'],)).fetchall()
                if allocations:
                    for allocation in allocations: c.execute('UPDATE ticket_sections SET seats_available=seats_available+? WHERE id=?',(allocation['tickets'],allocation['section_id']))
                    sync_event_inventory(c,b['event_id'])
                elif b['section_id']:
                    c.execute('UPDATE ticket_sections SET seats_available=seats_available+? WHERE id=?',(b['tickets'],b['section_id'])); sync_event_inventory(c,b['event_id'])
                else: c.execute('UPDATE events SET seats_available=seats_available+? WHERE id=?',(b['tickets'],b['event_id']))
                c.commit(); return {'message':'Booking cancelled'}
            raise Error(404,'Endpoint not found')
        finally: c.close()
    @app.get('/')
    async def index(): return FileResponse(ROOT/'index.html')
    return app

class TestServer:
    def __init__(self,host,port,db,secret):
        self.sock=socket.socket(); self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); self.sock.bind((host,port)); self.sock.listen(128); self.server_port=self.sock.getsockname()[1]
        self.server=uvicorn.Server(uvicorn.Config(build_app(db,secret),log_level='error',lifespan='off'))
    def serve_forever(self): self.server.run(sockets=[self.sock])
    def shutdown(self): self.server.should_exit=True
    def server_close(self): self.sock.close()
def create_server(host,port,db,secret): return TestServer(host,port,db,secret)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--create-admin',action='store_true'); p.add_argument('--email'); p.add_argument('--password'); p.add_argument('--db',default=os.getenv('DATABASE_PATH','events.db')); p.add_argument('--port',type=int,default=8000); args=p.parse_args(); init_db(args.db)
    if args.create_admin:
        if not args.email or not args.password or len(args.password)<8: p.error('admin email and password (at least 8 characters) required')
        create_admin(args.db,args.email,args.password); print('Admin created')
    else:
        secret=os.getenv('JWT_SECRET')
        if not secret or len(secret)<32: p.error('Set JWT_SECRET to a random secret of at least 32 characters')
        uvicorn.run(build_app(args.db,secret),host='127.0.0.1',port=args.port)
