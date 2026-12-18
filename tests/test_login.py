import os,time,tempfile,unittest
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs
from pathlib import Path
import httpx
from pilot import login
from pilot.meta import Instagram

@patch.dict(os.environ,dict(IG_APP_ID='55',IG_APP_SECRET='test-secret-only-123',IG_VERSION='v27.0',
                            IG_REDIRECT_URI='https://example.org/instagram/callback',IG_TOKEN='',
                            IG_REQUEST_PUBLISH='NO',IG_DMS='NO',IG_INSIGHTS='NO',IG_COMMENTS='NO'),clear=True)
class LoginTests(unittest.TestCase):
    def test_minimum(self):
        url=urlsplit(login.auth_url('abc'))
        self.assertEqual(url.hostname,'www.instagram.com')
        self.assertEqual(parse_qs(url.query)['scope'],['instagram_business_basic'])
        self.assertNotIn('secret',url.query)

    def test_callback(self):
        url='/instagram/callback?state=abc&code=xyz'
        self.assertEqual(login.callback(url,'abc'),'xyz')
        self.assertIsNone(login.callback(url,'no'))
        self.assertIsNone(login.callback(url+'&state=abc','abc'))
        self.assertEqual(login.callback(url+'&error=denied','abc'),'')

    def test_exchange(self):
        def handler(r):
            if r.url.host=='api.instagram.com':
                return httpx.Response(200,json={'access_token':'short','user_id':123})
            if r.url.path=='/access_token':
                return httpx.Response(200,json={'access_token':'long-secret-token','expires_in':600})
            self.assertEqual(r.headers['authorization'],'Bearer long-secret-token')
            return httpx.Response(200,json={'user_id':'123','username':'example'})
        t=httpx.MockTransport(handler)
        session,user=login.exchange('code',t)
        self.assertEqual(user,'example')
        with tempfile.TemporaryDirectory() as d,patch.object(login,'HOME',Path(d)):
            login.save(session)
            self.assertNotIn(b'long-secret-token',login.cache().read_bytes())
            api=Instagram(transport=t)
            self.assertEqual(api.verify()['username'],user)
            api.client.close()
            login.save(dict(session,expires=time.time()-1))
            with self.assertRaises(RuntimeError):
                login.credentials()

    def test_https(self):
        os.environ['IG_REDIRECT_URI']='http://example.org/instagram/callback'
        with self.assertRaises(ValueError):
            login.auth_url('state')
