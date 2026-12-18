"""Instagram Login adapter. Never send bearer credentials to paging URLs."""
import os
import re
import time
import httpx


def ident(s):
    if not re.fullmatch('[A-Za-z0-9_=-]{1,512}',str(s)):
        raise ValueError('Invalid Meta identifier')
    return str(s)


class Instagram:
    def __init__(self, transport=None, session=None):
        version = os.environ['IG_VERSION']
        if not re.fullmatch(r'v[0-9]+\.0',version):
            raise ValueError('Set IG_VERSION to your Meta app API version')
        from .login import credentials
        uid,token = session or credentials()
        self.uid = ident(uid)
        if not self.uid.isdecimal() or not token:
            raise ValueError('Set a numeric IG_USER_ID and a nonempty IG_TOKEN')
        self.client = httpx.Client(base_url=f'https://graph.instagram.com/{version}/',
                                   headers={'Authorization':'Bearer '+token},
                                   transport=transport,timeout=25,follow_redirects=False)

    def call(self,path,post=None,**query):
        for attempt in range(3):
            try:
                r = (self.client.get(path,params=query) if post is None
                     else self.client.post(path,json=post))
            except httpx.HTTPError:
                raise RuntimeError('Meta network failure. Check remote state before retrying.') from None
            if r.is_success:
                return r.json()
            if post is None and attempt < 2 and r.status_code in (429,500,502,503,504):
                time.sleep(2**attempt)
                continue
            try:
                code = int(r.json()['error']['code'])
            except Exception:
                code = 'unknown'
            raise RuntimeError(f'Meta HTTP {r.status_code}, code {code}')

    def profile(self):
        return self.call('me',fields='id,user_id,username,followers_count,media_count')

    def verify(self):
        account = self.profile()
        if self.uid not in [str(account.get(k)) for k in ('id','user_id')]:
            raise RuntimeError('Token belongs to another account')
        return account

    def page(self,path,fields,limit=20,**params):
        out = []
        for _ in range(5):
            result = self.call(path,fields=fields,limit=min(limit-len(out),50),**params)
            out.extend(result.get('data',[]))
            paging = result.get('paging',{})
            cursor = paging.get('cursors',{}).get('after')
            if not cursor or not paging.get('next') or len(out)>=limit:
                break
            params['after'] = cursor
        return out[:limit]

    def posts(self,limit):
        return self.page(self.uid+'/media','id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count',limit)

    def insights(self,mid):
        rows = self.call(ident(mid)+'/insights',metric='reach,saved,shares')['data']
        return {r['name']:r['values'][0]['value'] for r in rows if r.get('values')}

    def comments(self,mid):
        return self.page(ident(mid)+'/comments','id,text,from,timestamp,hidden,replies{id,from}',40)

    def conversations(self):
        return self.page(self.uid+'/conversations','id,updated_time',20,platform='instagram')

    def messages(self,cid):
        return self.call(ident(cid),fields='messages.limit(10){id,from,message,created_time}')['messages']['data']

    def reply(self,event,text):
        if event['kind']=='dm':
            return self.call(self.uid+'/messages',{'recipient':{'id':ident(event['sender'])},
                                                    'message':{'text':text}})
        return self.call(ident(event['id'])+'/replies',{'message':text})

    def hide(self,mid,hidden):
        return self.call(ident(mid),{'hide':hidden})

    def ready(self,cid):
        for i in range(12):
            status = self.call(ident(cid),fields='status_code')['status_code']
            if status=='FINISHED':
                return
            if status!='IN_PROGRESS':
                raise RuntimeError('Container status '+str(status))
            time.sleep(5)
        raise RuntimeError('Container processing timed out')

    def publish(self,job,urls,checkpoint,guard):
        def create(payload):
            guard()
            cid = self.call(self.uid+'/media',payload)['id']
            checkpoint('container',cid)
            self.ready(cid)
            return cid

        kind = job['kind']
        def item(i):
            video = job['files'][i].lower().endswith('.mp4')
            return {'video_url':urls[i],'media_type':'REELS'} if video else {'image_url':urls[i]}
        if kind=='carousel':
            children = []
            for i in range(len(urls)):
                payload = item(i)
                if 'video_url' in payload:
                    payload['media_type']='VIDEO'
                children.append(create(dict(payload,is_carousel_item=True)))
            payload = {'media_type':'CAROUSEL','children':children}
        else:
            payload = item(0)
            if kind=='story':
                payload['media_type']='STORIES'
            elif kind=='reel':
                payload['share_to_feed']=True
        if kind!='story':
            payload['caption']=job['caption']
        cid = create(payload)
        guard()
        checkpoint('publishing',cid)
        return self.call(self.uid+'/media_publish',{'creation_id':cid})['id']


def stage(root,files):
    """Private object store with short-lived download links."""
    import boto3
    import uuid
    import mimetypes
    client = boto3.client('s3',endpoint_url=os.getenv('S3_ENDPOINT') or None)
    urls = []
    for name in files:
        key = 'instapilot/'+uuid.uuid4().hex+os.path.splitext(name)[1]
        args = {'Bucket':os.environ['S3_BUCKET'],'Key':key}
        client.upload_file(str(root/name),args['Bucket'],key,
                           ExtraArgs={'ContentType':mimetypes.guess_type(name)[0]})
        urls.append(client.generate_presigned_url('get_object',Params=args,ExpiresIn=7200))
    return urls
