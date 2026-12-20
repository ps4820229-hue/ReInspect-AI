#!/usr/bin/env python3
"""Loopback-only TLS reverse proxy for the existing service; no hardware tasks.

Uses the installed verified TLS stack, httpx and websockets. It never creates a
second application scheduler. Only an operator-established SSH forward can make
this listener available on another computer.
"""
import argparse
import asyncio
from pathlib import Path
import ssl
import httpx
import uvicorn
from websockets.asyncio.client import connect

HOP={'proxy-connection','connection','keep-alive','proxy-authenticate','proxy-authorization','te','trailer','transfer-encoding','upgrade'}
ALLOWED_HOSTS={'localhost:9443','127.0.0.1:9443','localhost:19443','127.0.0.1:19443'}
MAX_BODY=16*1024*1024

def hop_headers(headers):
    """Connection may nominate additional headers that cannot cross this hop."""
    return HOP|{value.strip().lower() for key,values in headers if key.lower()=='connection' for value in values.split(',') if value.strip()}

def websocket_close_code(value,fallback=1011):
    return value if type(value) is int and (value in {1000,1001,1002,1003,1007,1008,1009,1010,1011,1012,1013,1014} or 3000<=value<=4999) else fallback

class Proxy:
    def __init__(self,backend_port=8790,*,allowed_hosts=None,preserve_client_address=False):
        if not 1024<=backend_port<=65535:raise ValueError('Invalid backend port')
        self.backend_port=backend_port
        self.allowed_hosts=frozenset(ALLOWED_HOSTS if allowed_hosts is None else allowed_hosts)
        self.preserve_client_address=preserve_client_address
        self.client=None

    async def __call__(self,scope,receive,send):
        if scope['type']=='lifespan':
            while True:
                event=await receive()
                if event['type']=='lifespan.startup':
                    self.client=httpx.AsyncClient(trust_env=False,timeout=httpx.Timeout(30,connect=3),follow_redirects=False)
                    await send({'type':'lifespan.startup.complete'})
                else:
                    if self.client:await self.client.aclose()
                    await send({'type':'lifespan.shutdown.complete'});return
        raw_headers=[(k.decode('latin1').lower(),v.decode('latin1')) for k,v in scope.get('headers',[])]
        headers=dict(raw_headers)
        host=headers.get('host','')
        if host not in self.allowed_hosts or sum(k=='host' for k,v in raw_headers)!=1:
            if scope['type']=='websocket':await send({'type':'websocket.close','code':4403});return
            await send({'type':'http.response.start','status':421,'headers':[]})
            await send({'type':'http.response.body','body':b'Unexpected private integration host'});return
        excluded=hop_headers(raw_headers)
        forwarded={k:v for k,v in headers.items() if k not in excluded and k not in {'host','forwarded'} and not k.startswith(('x-forwarded-','sec-websocket-'))}
        forwarded.update({'host':host,'x-forwarded-proto':'https','x-forwarded-for':scope.get('client',('127.0.0.1',0))[0] if self.preserve_client_address else '127.0.0.1','x-forwarded-host':host})
        path=scope.get('raw_path',scope['path'].encode()).decode('ascii')
        query=scope.get('query_string',b'').decode('ascii')
        target=path+('?' + query if query else '')
        if scope['type']=='websocket':
            await self.websocket(host,target,forwarded,receive,send);return
        if scope['method'] in ('CONNECT','TRACE'):
            await send({'type':'http.response.start','status':405,'headers':[]});await send({'type':'http.response.body','body':b'Method refused'});return
        body=bytearray()
        while True:
            event=await receive()
            if event['type']=='http.disconnect':return
            body.extend(event.get('body',b''))
            if len(body)>MAX_BODY:
                await send({'type':'http.response.start','status':413,'headers':[]});await send({'type':'http.response.body','body':b'Request too large'});return
            if not event.get('more_body',False):break
        started=False
        try:
            async with self.client.stream(scope['method'],f'http://127.0.0.1:{self.backend_port}'+target,headers=forwarded,content=bytes(body)) as response:
                excluded=hop_headers(list(response.headers.multi_items()))
                output=[(k,v) for k,v in response.headers.raw if k.decode().lower() not in excluded]
                await send({'type':'http.response.start','status':response.status_code,'headers':output});started=True
                async for part in response.aiter_raw():await send({'type':'http.response.body','body':part,'more_body':True})
                await send({'type':'http.response.body','body':b''})
        except httpx.HTTPError:
            # Completing an already-started body would disguise truncation as a
            # successful download. Let the ASGI server terminate that response.
            if started:raise
            await send({'type':'http.response.start','status':502,'headers':[]})
            await send({'type':'http.response.body','body':b'Application connection unavailable'})

    async def websocket(self,host,target,headers,receive,send):
        event=await receive()
        if event['type']!='websocket.connect':return
        origin=headers.pop('origin',None)
        headers.pop('host',None)
        browser_disconnected=False
        close_attempted=False
        async def close_browser(code):
            nonlocal close_attempted
            if browser_disconnected or close_attempted:return
            close_attempted=True
            try:await send({'type':'websocket.close','code':code})
            except (OSError,RuntimeError):pass  # The downstream channel already ended.
        try:
            # URI controls the HTTP Host; host/port kwargs route the TCP socket
            # only to the existing loopback application, never to the URI host.
            async with connect('ws://'+host+target,host='127.0.0.1',port=self.backend_port,origin=origin,
                additional_headers=headers,proxy=None,max_size=1024*1024,max_queue=16,open_timeout=5,close_timeout=3) as upstream:
                await send({'type':'websocket.accept'})
                async def browser_to_backend():
                    nonlocal browser_disconnected
                    while True:
                        message=await receive()
                        if message['type']=='websocket.disconnect':
                            browser_disconnected=True
                            await upstream.close(code=websocket_close_code(message.get('code'),1001))
                            return
                        value=message.get('text') if message.get('text') is not None else message.get('bytes')
                        if value is not None:await upstream.send(value)
                async def backend_to_browser():
                    async for message in upstream:
                        if browser_disconnected:return
                        await send({'type':'websocket.send',**({'text':message} if isinstance(message,str) else {'bytes':message})})
                tasks=[asyncio.create_task(browser_to_backend()),asyncio.create_task(backend_to_browser())]
                try:await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in tasks:task.cancel()
                    results=await asyncio.gather(*tasks,return_exceptions=True)
                if not browser_disconnected:
                    fallback=1011 if any(isinstance(result,Exception) for result in results) else 1000
                    await close_browser(websocket_close_code(upstream.close_code,fallback))
        except Exception:
            await close_browser(1011)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cert',type=Path,required=True)
    parser.add_argument('--key',type=Path,required=True)
    parser.add_argument('--backend-port',type=int,default=8790)
    args=parser.parse_args()
    if not args.cert.is_file() or not args.key.is_file():parser.error('Certificate and private key files required')
    if args.key.stat().st_mode&0o077:parser.error('Private key permissions must be 600 or stricter')
    uvicorn.run(Proxy(args.backend_port),host='127.0.0.1',port=9443,workers=1,
        ssl_certfile=str(args.cert),ssl_keyfile=str(args.key),ssl_version=ssl.PROTOCOL_TLS_SERVER,
        proxy_headers=False,access_log=False,log_level='warning')

if __name__=='__main__':main()
