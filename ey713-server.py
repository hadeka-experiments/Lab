"""EY713 Flight Twin - optional local data server.

Run this on a computer on the same Wi-Fi as the phone that opens ey713.html:

  python3 ey713-server.py

then open http://localhost:8765 on that computer, or http://<that computer local IP>:8765 on the phone.

It answers /api/state with the current public ADS-B position of callsign ETD713 from the OpenSky
Network, cached for about 20 seconds. Without it the page runs in demo mode. Optional OpenSky API
client credentials: OPENSKY_CLIENT_ID and OPENSKY_CLIENT_SECRET environment variables.
Do not expose this server to the internet.
"""

from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.request import urlopen, Request
from urllib.parse import urlencode
import json, os, time, threading
os.chdir(os.path.dirname(os.path.abspath(__file__)))
lock=threading.Lock(); cache={}; fetched=0; token=None; expiry=0
class Handler(SimpleHTTPRequestHandler):
 def do_GET(self):
  global cache,fetched,token,expiry
  if self.path!='/api/state': return super().do_GET()
  with lock:
   if time.time()-fetched>19:
    try:
     headers={'User-Agent':'EY713-educational-twin/1.0'}
     if os.getenv('OPENSKY_CLIENT_ID') and os.getenv('OPENSKY_CLIENT_SECRET'):
      if time.time()>expiry:
       data=urlencode({'grant_type':'client_credentials','client_id':os.environ['OPENSKY_CLIENT_ID'],'client_secret':os.environ['OPENSKY_CLIENT_SECRET']}).encode()
       with urlopen(Request('https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token',data=data),timeout=15) as r: j=json.load(r)
       token=j['access_token'];expiry=time.time()+j.get('expires_in',300)-30
      headers['Authorization']='Bearer '+token
     with urlopen(Request('https://opensky-network.org/api/states/all?lamin=15&lamax=36&lomin=24&lomax=60',headers=headers),timeout=15) as r: j=json.load(r)
     matches=[s for s in j.get('states') or [] if (s[1] or '').strip()=='ETD713']
     cache={'state':max(matches,key=lambda s:s[4]) if matches else None,'time':j.get('time')}
    except Exception as e: cache={'error':str(e)}
    fetched=time.time()
   body=json.dumps(cache).encode()
  self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
ThreadingHTTPServer(('0.0.0.0',8765),Handler).serve_forever()
