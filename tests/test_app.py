import json, os, tempfile, threading, unittest
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
from app import create_server, init_db

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, 'test.db')
        init_db(self.db)
        self.server = create_server('127.0.0.1', 0, self.db, 'test-secret')
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True); self.thread.start()
        self.url = 'http://127.0.0.1:%d' % self.server.server_port
        self.admin = self.register('admin@example.com', admin=True)
        self.user = self.register('user@example.com')
        self.other = self.register('other@example.com')
    def tearDown(self):
        self.server.shutdown(); self.thread.join(timeout=5); self.server.server_close(); self.tmp.cleanup()
    def req(self, method, path, data=None, token=None):
        headers = {'Content-Type':'application/json'}
        if token: headers['Authorization'] = 'Bearer '+token
        request = Request(self.url+path, json.dumps(data).encode() if data is not None else None, headers, method=method)
        try:
            with urlopen(request) as response: return response.status, json.load(response)
        except HTTPError as e:
            with e: return e.code, json.load(e)
    def register(self, email, admin=False):
        if admin:
            from app import create_admin
            create_admin(self.db, email, 'password123')
            return self.req('POST','/api/auth/login',{'email':email,'password':'password123'})[1]['token']
        return self.req('POST','/api/auth/register',{'email':email,'password':'password123'})[1]['token']
    def event(self, seats=3, code='EV1'):
        data={'code':code,'name':'Jazz night','venue':'Hall','category':'concert','starts_at':(datetime.now(timezone.utc)+timedelta(days=2)).isoformat(),'price':12.5,'seats_available':seats}
        status, event=self.req('POST','/api/events',data,self.admin); self.assertEqual(status,201); return event
    def test_registration_login_and_authorization(self):
        self.assertEqual(self.req('POST','/api/auth/login',{'email':'user@example.com','password':'wrong'})[0],401)
        self.assertEqual(self.req('GET','/api/events')[0],401)
        self.assertEqual(self.req('POST','/api/events',{},self.user)[0],403)
        self.assertEqual(self.req('POST','/api/auth/register',{'email':'user@example.com','password':'password123'})[0],409)
    def test_booking_validation_cancel_and_ownership(self):
        event=self.event(); path='/api/events/%s/book'%event['id']
        for tickets in [0,-1,1.5,True,4]: self.assertEqual(self.req('POST',path,{'tickets':tickets},self.user)[0],400)
        status, booking=self.req('POST',path,{'tickets':2},self.user); self.assertEqual(status,201); self.assertEqual(booking['total_price'],25)
        self.assertEqual(self.req('POST','/api/bookings/%s/cancel'%booking['id'],{},self.other)[0],403)
        self.assertEqual(self.req('POST','/api/bookings/%s/cancel'%booking['id'],{},self.user)[0],200)
        self.assertEqual(self.req('POST','/api/bookings/%s/cancel'%booking['id'],{},self.user)[0],400)
        self.assertEqual(self.req('GET','/api/events',token=self.user)[1][0]['seats_available'],3)
    def test_duplicate_code_search_and_snapshot_price(self):
        e=self.event(); self.assertEqual(self.req('POST','/api/events',dict(e),self.admin)[0],409)
        self.assertEqual(len(self.req('GET','/api/events/search?name=jazz&category=concert&max_price=13',token=self.user)[1]),1)
        b=self.req('POST','/api/events/%s/book'%e['id'],{'tickets':1},self.user)[1]
        e['price']=99; self.assertEqual(self.req('PUT','/api/events/%s'%e['id'],e,self.admin)[0],200)
        self.assertEqual(self.req('GET','/api/bookings/me',token=self.user)[1][0]['total_price'],b['total_price'])
    def test_search_by_venue_category_dates_and_prices(self):
        from urllib.parse import urlencode
        event=self.event()
        matching={'venue':'hall','category':'concert','date_from':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),'date_to':(datetime.now(timezone.utc)+timedelta(days=3)).isoformat(),'min_price':'12','max_price':'13'}
        self.assertEqual(len(self.req('GET','/api/events/search?'+urlencode(matching),token=self.user)[1]),1)
        for key, value in [('name','missing'),('venue','elsewhere'),('category','theatre'),('min_price','13'),('max_price','12'),('date_from',(datetime.now(timezone.utc)+timedelta(days=4)).isoformat()),('date_to',(datetime.now(timezone.utc)+timedelta(days=1)).isoformat())]:
            self.assertEqual(self.req('GET','/api/events/search?'+urlencode({key:value}),token=self.user)[1],[])

    def test_general_search_matches_name_venue_or_category_and_combines_filters(self):
        from urllib.parse import urlencode
        self.event()
        for query in ('jazz', 'hall', 'concert'):
            self.assertEqual(len(self.req('GET','/api/events/search?'+urlencode({'q':query}),token=self.user)[1]),1)
        self.assertEqual(self.req('GET','/api/events/search?'+urlencode({'q':'missing'}),token=self.user)[1],[])
        self.assertEqual(self.req('GET','/api/events/search?'+urlencode({'q':'jazz','category':'theatre'}),token=self.user)[1],[])
        self.assertEqual(self.req('GET','/api/events/search?'+urlencode({'q':'%'}),token=self.user)[1],[])

    def test_booking_persists_user_event_total_time_and_status(self):
        event=self.event()
        status, booking=self.req('POST','/api/events/%s/book'%event['id'],{'tickets':2},self.user)
        self.assertEqual(status,201)
        self.assertEqual(booking['event_id'],event['id'])
        self.assertEqual(booking['tickets'],2)
        self.assertEqual(booking['total_price'],25)
        self.assertEqual(booking['status'],'confirmed')
        self.assertIsNotNone(datetime.fromisoformat(booking['booked_at']))
        self.assertEqual(len(self.req('GET','/api/bookings/me',token=self.user)[1]),1)
        self.assertEqual(self.req('GET','/api/bookings/me',token=self.other)[1],[])

    def test_admin_management_and_past_event_rules(self):
        event=self.event(); other=self.event(code='EV2')
        self.assertEqual(self.req('GET','/api/admin/events',token=self.user)[0],403)
        self.assertEqual(len(self.req('GET','/api/admin/events',token=self.admin)[1]),2)
        other['code']=event['code']
        self.assertEqual(self.req('PUT','/api/events/%s'%other['id'],other,self.admin)[0],409)
        self.assertEqual(self.req('POST','/api/events/%s/add-seats'%event['id'],{'seats':3},self.user)[0],403)
        self.assertEqual(self.req('POST','/api/events/%s/add-seats'%event['id'],{'seats':3},self.admin)[1]['seats_available'],6)
        self.assertEqual(self.req('DELETE','/api/events/%s'%other['id'],token=self.admin)[0],200)
        self.assertEqual(len(self.req('GET','/api/events',token=self.user)[1]),1)
        past=dict(event, starts_at=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat())
        self.assertEqual(self.req('PUT','/api/events/%s'%event['id'],past,self.admin)[0],200)
        self.assertEqual(self.req('POST','/api/events/%s/book'%event['id'],{'tickets':1},self.user)[0],400)
        self.assertEqual(len(self.req('GET','/api/admin/events',token=self.admin)[1]),1)

    def test_checkout_rejects_changed_price_without_booking(self):
        event=self.event()
        event['price']=20
        self.assertEqual(self.req('PUT','/api/events/%s'%event['id'],event,self.admin)[0],200)
        status,result=self.req('POST','/api/events/%s/book'%event['id'],{'tickets':2,'expected_price':12.5},self.user)
        self.assertEqual(status,409)
        self.assertIn('price',result['error'].lower())
        self.assertEqual(self.req('GET','/api/bookings/me',token=self.user)[1],[])
        self.assertEqual(self.req('GET','/api/events',token=self.user)[1][0]['seats_available'],3)
        status,result=self.req('POST','/api/events/%s/book'%event['id'],{'tickets':2,'expected_price':20},self.user)
        self.assertEqual(status,201)
        self.assertEqual(result['total_price'],40)

    def test_cannot_cancel_after_event_starts(self):
        event=self.event()
        booking=self.req('POST','/api/events/%s/book'%event['id'],{'tickets':1},self.user)[1]
        event['starts_at']=(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat()
        self.req('PUT','/api/events/%s'%event['id'],event,self.admin)
        self.assertEqual(self.req('POST','/api/bookings/%s/cancel'%booking['id'],{},self.user)[0],400)
        self.assertEqual(self.req('GET','/api/bookings/me',token=self.user)[1][0]['status'],'confirmed')

    def test_sections_book_cancel_and_prices_are_isolated(self):
        event=self.event(seats=5)
        path='/api/events/%s/sections'%event['id']
        sections=[{'name':'Bronze','price':10,'seats_available':3,'description':'General admission'},{'name':'Gold','price':25,'seats_available':2,'description':'Closer to stage'}]
        self.assertEqual(self.req('PUT',path,{'sections':sections},self.user)[0],403)
        self.assertEqual(self.req('PUT',path,{'sections':sections},self.admin)[0],200)
        result=self.req('GET',path,token=self.user)[1]
        self.assertEqual([s['name'] for s in result],['Bronze','Gold'])
        gold=result[1]
        self.assertEqual(self.req('POST','/api/events/%s/book'%event['id'],{'tickets':3,'section_id':gold['id']},self.user)[0],400)
        self.assertEqual(self.req('POST','/api/events/%s/book'%event['id'],{'tickets':1,'section_id':gold['id'],'expected_price':10},self.user)[0],409)
        status,booking=self.req('POST','/api/events/%s/book'%event['id'],{'tickets':2,'section_id':gold['id'],'expected_price':25},self.user)
        self.assertEqual(status,201); self.assertEqual(booking['total_price'],50); self.assertEqual(booking['section_name'],'Gold')
        self.assertEqual([s['seats_available'] for s in self.req('GET',path,token=self.user)[1]],[3,0])
        self.assertEqual(self.req('GET','/api/bookings/me',token=self.user)[1][0]['section_name'],'Gold')
        self.assertEqual(self.req('POST','/api/bookings/%s/cancel'%booking['id'],{},self.user)[0],200)
        self.assertEqual([s['seats_available'] for s in self.req('GET',path,token=self.user)[1]],[3,2])
        self.assertEqual(self.req('GET','/api/events',token=self.user)[1][0]['seats_available'],5)

    def test_section_integrity_and_existing_contract(self):
        first=self.event(seats=2); second=self.event(seats=2,code='OTHER')
        path='/api/events/%s/sections'%first['id']
        self.assertEqual(self.req('PUT',path,{'sections':[{'name':'Bad','price':5,'seats_available':3}]},self.admin)[0],400)
        self.assertEqual(self.req('PUT',path,{'sections':[{'name':'Bronze','price':10,'seats_available':1},{'name':'Gold','price':20,'seats_available':1}]},self.admin)[0],200)
        section=self.req('GET',path,token=self.user)[1][0]
        self.assertEqual(self.req('POST','/api/events/%s/book'%second['id'],{'tickets':1,'section_id':section['id']},self.user)[0],400)
        status,booking=self.req('POST','/api/events/%s/book'%first['id'],{'tickets':1},self.user)
        self.assertEqual(status,201); self.assertEqual(booking['section_name'],'Bronze')
        self.assertEqual(self.req('PUT',path,{'sections':[{'name':'Standard','price':20,'seats_available':1}]},self.admin)[0],400)
        self.assertEqual(self.req('POST','/api/events/%s/add-seats'%first['id'],{'seats':2,'section_id':section['id']},self.admin)[0],200)
        self.assertEqual(self.req('GET',path,token=self.user)[1][0]['seats_available'],2)

    def test_admin_can_change_section_price_after_booking_without_changing_snapshot(self):
        event=self.event(seats=2); path='/api/events/%s/sections'%event['id']
        self.req('PUT',path,{'sections':[{'name':'Gold','price':20,'seats_available':2}]},self.admin)
        sid=self.req('GET',path,token=self.user)[1][0]['id']
        status,booking=self.req('POST','/api/events/%s/book'%event['id'],{'tickets':1,'section_id':sid},self.user)
        self.assertEqual(status,201)
        self.assertEqual(self.req('PUT',path+'/'+str(sid),{'price':30},self.user)[0],403)
        self.assertEqual(self.req('PUT',path+'/'+str(sid),{'price':30},self.admin)[0],200)
        self.assertEqual(self.req('GET','/api/bookings/me',token=self.user)[1][0]['total_price'],20)
        self.assertEqual(self.req('POST','/api/events/%s/book'%event['id'],{'tickets':1,'section_id':sid,'expected_price':20},self.other)[0],409)
        self.assertEqual(self.req('GET',path,token=self.user)[1][0]['seats_available'],1)

    def test_legacy_booking_can_span_sections_and_cancel_restores_each(self):
        event=self.event(seats=3); path='/api/events/%s/sections'%event['id']
        sections=[{'name':'Bronze','price':10,'seats_available':1},{'name':'Gold','price':25,'seats_available':2}]
        self.assertEqual(self.req('PUT',path,{'sections':sections},self.admin)[0],200)
        status,booking=self.req('POST','/api/events/%s/book'%event['id'],{'tickets':3},self.user)
        self.assertEqual(status,201); self.assertEqual(booking['total_price'],60); self.assertEqual(booking['section_name'],'Multiple sections')
        self.assertEqual([s['seats_available'] for s in self.req('GET',path,token=self.user)[1]],[0,0])
        self.assertEqual(self.req('POST','/api/bookings/%s/cancel'%booking['id'],{},self.user)[0],200)
        self.assertEqual([s['seats_available'] for s in self.req('GET',path,token=self.user)[1]],[1,2])

    def test_two_users_cannot_buy_last_ticket_in_same_section(self):
        event=self.event(seats=2); path='/api/events/%s/sections'%event['id']
        self.req('PUT',path,{'sections':[{'name':'Bronze','price':10,'seats_available':1},{'name':'Gold','price':20,'seats_available':1}]},self.admin)
        sid=self.req('GET',path,token=self.user)[1][0]['id']
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses=list(pool.map(lambda t:self.req('POST','/api/events/%s/book'%event['id'],{'tickets':1,'section_id':sid},t)[0],[self.user,self.other]))
        self.assertEqual(sorted(statuses),[201,400])
        self.assertEqual([s['seats_available'] for s in self.req('GET',path,token=self.user)[1]],[0,1])

    def test_concurrent_bookings_do_not_oversell(self):
        e=self.event(seats=1); path='/api/events/%s/book'%e['id']
        with ThreadPoolExecutor(max_workers=2) as pool: statuses=list(pool.map(lambda t:self.req('POST',path,{'tickets':1},t)[0],[self.user,self.other]))
        self.assertEqual(sorted(statuses),[201,400])
        self.assertEqual(self.req('GET','/api/events',token=self.user)[1][0]['seats_available'],0)
if __name__ == '__main__': unittest.main()
