"""Operator-initiated, single-account Instagram Login. No password fields."""
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import tempfile
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit
import httpx
from cryptography.fernet import Fernet

HOME = Path(__file__).resolve().parent.parent
CALLBACK = '/instagram/callback'


def cache():
    return HOME/'data'/'instagram.session'


def cipher():
    secret = os.environ['IG_APP_SECRET']
    if len(secret)<16:
        raise ValueError('Missing or invalid Instagram app secret')
    key = hashlib.sha256(('instapilot-session-v1:'+secret).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def credentials():
    if os.getenv('IG_TOKEN'):
        return os.environ['IG_USER_ID'],os.environ['IG_TOKEN']
    if not cache().is_file():
        raise RuntimeError('Run python -m pilot connect first')
    try:
        data = json.loads(cipher().decrypt(cache().read_bytes()))
    except Exception:
        raise RuntimeError('Cannot unlock session. Check app configuration or reconnect.') from None
    if data['expires']<=time.time()+60:
        raise RuntimeError('Session expired. Run python -m pilot connect')
    return data['uid'],data['token']


def save(session):
    dst = cache()
    dst.parent.mkdir(mode=0o700,exist_ok=True)
    encrypted = cipher().encrypt(json.dumps(session).encode())
    with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as f:
        f.write(encrypted)
    os.replace(f.name,dst)


def auth_url(state):
    redirect = os.environ['IG_REDIRECT_URI']
    u = urlsplit(redirect)
    if u.scheme!='https' or not u.hostname or u.username or u.query or u.fragment or u.path!=CALLBACK:
        raise ValueError('Register an HTTPS URL ending in /instagram/callback')
    scopes = ['instagram_business_basic']
    if os.getenv('IG_REQUEST_PUBLISH')=='YES':
        scopes.append('instagram_business_content_publish')
    if os.getenv('IG_INSIGHTS')=='YES':
        scopes.append('instagram_business_manage_insights')
    for flag,suffix in [('IG_COMMENTS','comments'),('IG_DMS','messages')]:
        if os.getenv(flag)=='YES':
            scopes.append('instagram_business_manage_'+suffix)
    return 'https://www.instagram.com/oauth/authorize?'+urlencode(dict(
        client_id=os.environ['IG_APP_ID'],redirect_uri=redirect,response_type='code',
        scope=','.join(scopes),state=state,enable_fb_login='0',force_authentication='1'))


def exchange(code,transport=None):
    secret = os.environ['IG_APP_SECRET']
    with httpx.Client(timeout=25,transport=transport,follow_redirects=False) as c:
        short = c.post('https://api.instagram.com/oauth/access_token',
                       files={k:(None,v) for k,v in dict(client_id=os.environ['IG_APP_ID'],
                       client_secret=secret,grant_type='authorization_code',
                       redirect_uri=os.environ['IG_REDIRECT_URI'],code=code).items()}).raise_for_status().json()
        if 'data' in short:
            short = short['data'][0]
        long = c.get('https://graph.instagram.com/access_token',
                     params=dict(grant_type='ig_exchange_token',client_secret=secret,
                                 access_token=short['access_token'])).raise_for_status().json()
        uid = str(short['user_id'])
        token = long['access_token']
        if not uid.isdecimal() or not token or int(long['expires_in'])<=60:
            raise ValueError('Invalid session')
        from .meta import Instagram
        api = Instagram(transport=transport,session=(uid,token))
        try:
            profile = api.verify()
        finally:
            api.client.close()
        return dict(uid=uid,token=token,expires=time.time()+int(long['expires_in'])),profile['username']


def callback(target,state):
    u = urlsplit(target)
    args = parse_qs(u.query,keep_blank_values=True)
    states = args.get('state',[])
    if u.path!=CALLBACK or len(states)!=1 or not secrets.compare_digest(states[0].encode(),state.encode()):
        return None
    codes = args.get('code',[])
    if 'error' in args or len(codes)!=1 or not codes[0]:
        return ''
    return codes[0]


def connect():
    if os.getenv('IG_TOKEN'):
        raise ValueError('Unset the legacy IG_TOKEN to use Instagram Login')
    cipher()
    state = secrets.token_urlsafe(32)
    url = auth_url(state)
    result = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            code = callback(self.path,state)
            if code is not None:
                result.append(code)
            self.send_response(200 if code is not None else 400)
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.end_headers()
            self.wfile.write(b'Return to InstaPilot to finish connecting.' if code else b'Login cancelled or invalid.')

    with HTTPServer(('127.0.0.1',8765),Handler) as server:
        server.timeout=1
        deadline=time.monotonic()+300
        print('Sign in on Instagram. Keep this one-time URL private.\n'+url,flush=True)
        webbrowser.open(url)
        while not result and time.monotonic()<deadline:
            server.handle_request()
    if not result or not result[0]:
        raise SystemExit('Login cancelled or timed out. No changes made.')
    try:
        session,username=exchange(result[0])
    except Exception:
        raise SystemExit('Instagram could not verify this account. Check app, redirect URL, scopes and API version.') from None
    if input(f'Connect @{username} to this installation? [y/N] ').lower()=='y':
        save(session)
        print('Connected. Set PILOT_MODE=live and restart the worker and MCP server.')
