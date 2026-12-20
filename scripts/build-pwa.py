"""Cache only public mobile app shells; never API, evidence or account data."""
from pathlib import Path
import hashlib,json,os
root=Path(os.environ.get('REINSPECT_BUILD_ROOT',Path(__file__).resolve().parents[1])).resolve()
for application in ['resident','worker']:
 dist=root/(application+'-app')/'dist'
 if not (dist/'assets').is_dir():continue
 prefix='/'+application+'/'
 files=[prefix,prefix+'logo.svg',prefix+'manifest.webmanifest',prefix+'icon-192.png',prefix+'icon-512.png']+[prefix+str(p.relative_to(dist)) for p in (dist/'assets').glob('*') if p.is_file()]
 version=hashlib.sha256(''.join(hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((dist/'assets').glob('*')) if p.is_file()).encode()).hexdigest()[:12]
 script='''const CACHE='reinspect-APPLICATION-VERSION';const FILES=FILES_LIST;
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('reinspect-APPLICATION-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const url=new URL(e.request.url);if(e.request.method!=='GET'||url.origin!==self.location.origin||!url.pathname.startsWith('/APPLICATION/'))return;
if(e.request.mode==='navigate'){e.respondWith(fetch(e.request).catch(()=>caches.match('/APPLICATION/')));return;}
e.respondWith(caches.match(e.request).then(c=>c||fetch(e.request)));});
'''.replace('APPLICATION',application).replace('VERSION',version).replace('FILES_LIST',json.dumps(files))
 (dist/'sw.js').write_text(script)
 print(application.capitalize()+' public PWA shell prepared. API and evidence are never cached.')
