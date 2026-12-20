import React,{useEffect,useId,useRef,useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {Activity,Maximize,Minus,Plus,RotateCcw,Square} from 'lucide-react';
import {apiV2,date,human,Row,useAuth} from './api';
import {LIDAR_DEFAULT_RADIUS_M,LIDAR_PRESET_RADII_M,lidarViewingRadius,lidarPlotPoints,lidarScanFresh,lidarHealthFresh,lidarShouldRequestRaw,lidarReceptionRate} from './lidarState.mjs';
import './liveSensors.css';

/** Raw data is requested only after an explicit, authenticated viewing lease. */
export default function LiveSensors({robotId}:{robotId:string}){
 const {user}=useAuth();
 const roleAllowed=user?.role==='admin'||user?.role==='manager';
 const root=useRef<HTMLElement>(null),current=useRef<Row|null>(null),generation=useRef(0),deadline=useRef(0),requests=useRef(new Set<AbortController>()),mounted=useRef(true),receipts=useRef<number[]>([]),lastPacket=useRef(''),activity=useRef(performance.now());
 const [session,setSession]=useState<Row|null>(null),[phase,setPhase]=useState('off'),[notice,setNotice]=useState(''),[error,setError]=useState(''),[scanData,setScanData]=useState<Row|null>(null),[selected,setSelected]=useState(''),[radius,setRadius]=useState(LIDAR_DEFAULT_RADIUS_M),[fullscreen,setFullscreen]=useState(false);
 const [,tick]=useState(0);
 const clipId='lidar-'+useId().replaceAll(':','');
 const stopRef=useRef<(reason?:string,next?:string)=>void>(()=>{});
 const healthReceipt=useRef({updatedAt:0,at:performance.now()});
 const health=useQuery<Row>({queryKey:['lidar-view-health-v21',robotId],queryFn:({signal})=>apiV2('/robots/'+encodeURIComponent(robotId)+'/sensors/lidar/health',{signal}),enabled:!!robotId&&roleAllowed,refetchInterval:5000,refetchIntervalInBackground:false,retry:false});
 if(healthReceipt.current.updatedAt!==health.dataUpdatedAt)healthReceipt.current={updatedAt:health.dataUpdatedAt,at:performance.now()-Math.max(0,Date.now()-health.dataUpdatedAt)};
 const healthElapsed=Math.max(0,(performance.now()-healthReceipt.current.at)/1000);
 const healthFresh=navigator.onLine&&!health.isError&&lidarHealthFresh(health.data,healthElapsed);
 const sensorConnected=healthFresh?health.data?.sensor_connected:null;
 const healthCode=(health.error as Error&{status?:number}|null)?.status;
 const permitted=roleAllowed&&health.data?.viewing_allowed===true&&!health.isError;
 const denied=!roleAllowed||healthCode===401||healthCode===403||health.data?.viewing_allowed===false;
 const stop=(reason='Live viewing is off',next='off')=>{
  generation.current++;const previous=current.current;current.current=null;deadline.current=0;
  for(const controller of requests.current)controller.abort();requests.current.clear();
  receipts.current=[];lastPacket.current='';
  if(document.fullscreenElement===root.current)void document.exitFullscreen().catch(()=>{});
  if(mounted.current){setSession(null);setScanData(null);setPhase(next);setNotice(reason)}
  if(previous)void apiV2('/lidar/viewing-sessions/'+encodeURIComponent(previous.id),{method:'DELETE',keepalive:true}).catch(()=>{});
 };
 stopRef.current=stop;
 useEffect(()=>{mounted.current=true;const timer=setInterval(()=>tick(n=>n+1),500);return()=>{mounted.current=false;clearInterval(timer);stopRef.current('')}},[]);
 useEffect(()=>{setSelected('');setRadius(LIDAR_DEFAULT_RADIUS_M);setNotice('');setError('');return()=>stopRef.current('')},[robotId]);
 useEffect(()=>{
  const hidden=()=>{if(document.hidden)stopRef.current('Viewing stopped while this tab is hidden. Start again when ready.')};
  const leave=()=>stopRef.current('Viewing ended with this page or account session.');
  const offline=()=>stopRef.current('Connection lost. Select View live LiDAR to reconnect.','offline');
  const recordActivity=()=>{activity.current=performance.now()};
  const changed=()=>setFullscreen(document.fullscreenElement===root.current);
  document.addEventListener('visibilitychange',hidden);document.addEventListener('fullscreenchange',changed);
  window.addEventListener('pagehide',leave);window.addEventListener('offline',offline);window.addEventListener('auth-expired',leave);window.addEventListener('auth-logout',leave);
  window.addEventListener('pointerdown',recordActivity);window.addEventListener('keydown',recordActivity);
  return()=>{document.removeEventListener('visibilitychange',hidden);document.removeEventListener('fullscreenchange',changed);window.removeEventListener('pagehide',leave);window.removeEventListener('offline',offline);window.removeEventListener('auth-expired',leave);window.removeEventListener('auth-logout',leave);window.removeEventListener('pointerdown',recordActivity);window.removeEventListener('keydown',recordActivity)};
 },[]);
 useEffect(()=>{if(current.current&&(!roleAllowed||health.data?.viewing_allowed===false||healthCode===401||healthCode===403))stopRef.current('LiDAR viewing permission ended.','denied')},[roleAllowed,health.data?.viewing_allowed,healthCode]);
 useEffect(()=>{
  if(!session)return;
  let cancelled=false,pollTimer:ReturnType<typeof setTimeout>,renewTimer:ReturnType<typeof setTimeout>;
  const id=session.id,attempt=generation.current;
  const stillCurrent=()=>!cancelled&&generation.current===attempt&&current.current?.id===id;
  const fail=(value:unknown)=>{if(!stillCurrent())return;const e=value as Error&{status?:number};setError(e.message||'The viewing connection ended.');stopRef.current(e.status===401||e.status===403?'Viewing permission ended.':'Viewing ended. Select View live LiDAR to start again.',e.status===401||e.status===403?'denied':e.status===410?'off':'offline')};
  const request=async(path:string,options:RequestInit={})=>{const controller=new AbortController();requests.current.add(controller);const timeout=setTimeout(()=>controller.abort(),Math.max(1,Math.min(5000,deadline.current-performance.now())));try{return await apiV2<Row>(path,{...options,signal:controller.signal})}finally{clearTimeout(timeout);requests.current.delete(controller)}};
  const poll=async()=>{
   if(!stillCurrent())return;
   if(!lidarShouldRequestRaw({session:current.current,visible:!document.hidden,online:navigator.onLine,authorized:roleAllowed,now:performance.now(),deadline:deadline.current})){stopRef.current('Viewing lease ended or this page is unavailable. Start again to reconnect.');return}
   try{
    const value=await request('/lidar/viewing-sessions/'+encodeURIComponent(id)+'/scan');
    if(!stillCurrent())return;
    if(value.status==='closed')throw Object.assign(Error('The viewing lease has ended.'),{status:410});
    const now=performance.now();setScanData({...value,clientReceivedAt:now});
    const packet=value.devices?.find((device:Row)=>device.device_id===selected)||value.devices?.[0];
    const key=packet?[packet.device_id,packet.boot_id,packet.sequence,packet.event_id].join(':'):'';
    if(key&&key!==lastPacket.current){receipts.current=[...receipts.current.filter(t=>now-t<=10000),now];lastPacket.current=key}
    setPhase('viewing');
   }catch(e){fail(e);return}
   if(stillCurrent())pollTimer=setTimeout(poll,300);
  };
  const renew=async()=>{
   if(!stillCurrent())return;
   if(document.hidden||!navigator.onLine||performance.now()>=deadline.current||performance.now()-activity.current>120000){stopRef.current('Viewing stopped after inactivity, disconnection or lease expiry. Start again when ready.');return}
   try{
    const requestedAt=performance.now();const renewed=await request('/lidar/viewing-sessions/'+encodeURIComponent(id)+'/renew',{method:'POST',body:'{}'});
    if(!stillCurrent())return;
    if(renewed.status!=='active'||!Number.isFinite(renewed.expires_in_seconds)||renewed.expires_in_seconds<=0)throw Object.assign(Error('The viewing lease has expired.'),{status:410});
    current.current={...current.current,...renewed};deadline.current=requestedAt+Math.min(30,renewed.expires_in_seconds)*1000;
    renewTimer=setTimeout(renew,Math.max(1,Math.min(10,renewed.renew_after_seconds||10))*1000);
   }catch(e){fail(e)}
  };
  const expiryTimer=setInterval(()=>{if(stillCurrent()&&performance.now()>=deadline.current)stopRef.current('The viewing lease expired. Select View live LiDAR to start again.')},250);
  void poll();renewTimer=setTimeout(renew,Math.max(1,Math.min(10,session.renew_after_seconds||10))*1000);
  return()=>{cancelled=true;clearTimeout(pollTimer);clearTimeout(renewTimer);clearInterval(expiryTimer)};
 },[session?.id,roleAllowed,selected]);
 async function start(){
  if(!robotId||!permitted||current.current||phase==='connecting'||document.hidden||!navigator.onLine)return;
  const attempt=++generation.current;setPhase('connecting');setError('');setNotice('');setScanData(null);receipts.current=[];lastPacket.current='';activity.current=performance.now();const requestedAt=performance.now();
  // Let a bounded in-flight creation return its ID after unmount/Stop so its lease
  // can be released immediately. Unknown outcomes still expire server-side.
  const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),5000);
  try{
   const created=await apiV2<Row>('/robots/'+encodeURIComponent(robotId)+'/sensors/lidar/viewing-sessions',{method:'POST',body:'{}',signal:controller.signal});
   if(!mounted.current||generation.current!==attempt||document.hidden||!navigator.onLine){if(created.id)void apiV2('/lidar/viewing-sessions/'+encodeURIComponent(created.id),{method:'DELETE',keepalive:true}).catch(()=>{});return}
   if(!created.id||created.status!=='active'||!Number.isFinite(created.expires_in_seconds)||created.expires_in_seconds<=0){if(created.id)void apiV2('/lidar/viewing-sessions/'+encodeURIComponent(created.id),{method:'DELETE',keepalive:true}).catch(()=>{});throw Error('No active LiDAR viewing lease was issued.')}
   current.current=created;deadline.current=requestedAt+Math.min(30,created.expires_in_seconds)*1000;setSession(created);setPhase('waiting');
  }catch(value){if(mounted.current&&generation.current===attempt){const e=value as Error&{status?:number};setError(e.message);setPhase(e.status===401||e.status===403?'denied':'offline')}}finally{clearTimeout(timeout)}
 }
 const devices:Row[]=scanData?.devices||[];
 const scan=devices.find(device=>device.device_id===selected)||devices[0];
 const elapsed=scanData?Math.max(0,(performance.now()-scanData.clientReceivedAt)/1000):0;
 const fresh=!!session&&lidarScanFresh(scan,elapsed);
 const points=fresh?lidarPlotPoints(scan?.payload,radius):[];
 const active=!!session||phase==='connecting';
 const state=denied||phase==='denied'?'denied':!active?phase==='offline'?'offline':'off':phase==='connecting'?'connecting':fresh?'live':scan?'stale':sensorConnected===false?'offline':'waiting';
 const label=({off:'Viewing off',connecting:'Connecting',live:'Receiving live scans',waiting:'Waiting for data',stale:'Stale data',offline:sensorConnected===false?'Sensor offline':'Live viewing unavailable',denied:'Permission denied'} as Record<string,string>)[state];
 const sensorLabel=health.isPending?'Checking sensor health':sensorConnected===true?'Sensor connected':sensorConnected===false?'Sensor offline':'Sensor health unavailable';
 const frequency=fresh&&typeof scan?.payload?.scan_rate_hz==='number'?scan.payload.scan_rate_hz:null;
 const reception=fresh?lidarReceptionRate(receipts.current,performance.now()):null;
 const receiptAge=scan&&Number.isFinite(scan.receipt_age_seconds)?Math.max(0,scan.receipt_age_seconds+elapsed):null;
 const payload=scan?.payload;
 return <section ref={root} className={'sensor-view '+(active?'sensor-expanded':'sensor-compact')} aria-label="On-demand LiDAR viewer">
  <header><div><h2><Activity size={20}/>LiDAR</h2><p className="sensor-health">{sensorLabel}</p>{!active&&<p className="sensor-off-label">Live viewing is off</p>}</div><strong role="status" className={'sensor-status '+(fresh?'sensor-fresh':'')}>{label}</strong></header>
  <div className="sensor-actions"><button type="button" onClick={()=>void start()} disabled={!permitted||active||!navigator.onLine}><Activity size={16}/>View live LiDAR</button>{active&&<><button type="button" onClick={()=>stop()}><Square size={15}/>Stop viewing</button><button type="button" onClick={()=>{if(document.fullscreenElement===root.current)void document.exitFullscreen().catch(()=>setError('Fullscreen could not be closed.'));else void root.current?.requestFullscreen().catch(()=>setError('Fullscreen is unavailable in this browser.'))}}><Maximize size={16}/>{fullscreen?'Exit fullscreen':'Fullscreen'}</button></>}</div>
  {active&&<>
   <div className="sensor-toolbar"><div className="sensor-zoom"><button type="button" aria-label="Zoom in" onClick={()=>setRadius(r=>lidarViewingRadius(r,'in'))}><Plus size={16}/></button><button type="button" aria-label="Zoom out" onClick={()=>setRadius(r=>lidarViewingRadius(r,'out'))}><Minus size={16}/></button><button type="button" onClick={()=>setRadius(LIDAR_DEFAULT_RADIUS_M)}><RotateCcw size={15}/>Reset view</button></div><label>Viewing radius<select aria-label="Viewing radius" value={radius} onChange={event=>setRadius(lidarViewingRadius(radius,Number(event.target.value)))}>{!LIDAR_PRESET_RADII_M.includes(radius)&&<option value={radius}>{radius} m</option>}{LIDAR_PRESET_RADII_M.map(value=><option key={value} value={value}>{value} m</option>)}</select></label>{devices.length>1&&<label>Reporting device<select value={scan?.device_id||''} onChange={event=>{setSelected(event.target.value);receipts.current=[];lastPacket.current=''}}>{devices.map(device=><option key={device.device_id}>{device.device_id}</option>)}</select></label>}</div>
   <div className="sensor-content"><div className="sensor-plot"><svg viewBox="-122 -122 244 244" preserveAspectRatio="xMidYMid meet" data-viewing-radius={radius} data-origin="0,0" role="img" aria-label={'LiDAR sensor coordinates, fixed '+radius+' metre radius; '+(fresh?points.length+' genuine measurements':'no live points displayed')}>
    <defs><clipPath id={clipId}><circle cx="0" cy="0" r="100"/></clipPath></defs>
    {[25,50,75,100].map(r=><g key={r}><circle cx="0" cy="0" r={r} className="sensor-ring"/><text x="3" y={-r+8}>{Number((radius*r/100).toFixed(2))} m</text></g>)}
    <path d="M-103 0H103M0-103V103" className="sensor-axis"/><text x="106" y="-3">+X</text><text x="3" y="-109">+Y</text><text x="-115" y="116">Laser frame · radius {radius} m</text>
    <g clipPath={'url(#'+clipId+')'}>{points.map(point=><circle key={point.index} cx={point.x} cy={point.y} r=".8" className="sensor-return"/>)}</g><circle cx="0" cy="0" r="2" className="sensor-origin"/>
   </svg>{!fresh&&<div className="sensor-overlay"><strong>{label}</strong><span>{scan?.freshness==='unverified_clock'?'Capture clock unverified. Previous points are hidden.':scan?'Previous scan points are hidden.':'Waiting for a fresh authenticated scan.'}</span></div>}</div>
   <dl className="sensor-measurements sensor-summary"><div><dt>Sensor frequency</dt><dd>{frequency!=null?frequency.toFixed(1)+' Hz':'No current measurement'}</dd></div><div><dt>Preview reception frequency</dt><dd>{reception!=null?reception.toFixed(1)+' Hz':'Measuring / unavailable'}</dd></div><div><dt>Last received scan age</dt><dd>{receiptAge!=null?receiptAge.toFixed(1)+' s':'No scan received'}</dd></div><div><dt>Viewing radius</dt><dd>{radius} m · fixed</dd></div></dl></div>
   <details className="sensor-localization"><summary>Diagnostics</summary><dl className="sensor-measurements"><div><dt>Robot / reporting device</dt><dd>{robotId} / {scan?.device_id||'Waiting'}</dd></div><div><dt>Sensor frame</dt><dd>{payload?.frame_id||'Unavailable'}</dd></div><div><dt>Captured at</dt><dd>{date(scan?.captured_at)}</dd></div><div><dt>Received at application</dt><dd>{date(scan?.received_at)}</dd></div><div><dt>Clock uncertainty</dt><dd>{payload?.clock_uncertainty_ms==null?'Unavailable':payload.clock_uncertainty_ms+' ms · publisher reported'}</dd></div><div><dt>Timestamp basis</dt><dd>{human(payload?.timestamp_basis)}</dd></div><div><dt>Valid samples</dt><dd>{payload?lidarPlotPoints(payload,radius).length+' / '+payload.ranges_m.length:'Unavailable'}</dd></div><div><dt>Sequence</dt><dd>{scan?.sequence??'Unavailable'}</dd></div><div><dt>Backend ingestion frequency</dt><dd>{fresh&&typeof scan?.reception_rate_hz==='number'?scan.reception_rate_hz.toFixed(1)+' Hz':'No current measurement'}</dd></div><div><dt>Map alignment</dt><dd>Unverified · laser frame only</dd></div><div><dt>Publisher demand support</dt><dd>{human(health.data?.publisher_demand_support)}</dd></div><div><dt>Viewing lease</dt><dd>Renewable · expires within 30 seconds without renewal</dd></div></dl><p>Sensor frequency is publisher-reported. Backend ingestion and this browser’s distinct scan reception are measured separately. Missing ranges remain empty; no blind sectors or map alignment are inferred.</p></details>
  </>}
  {denied&&<p className="sensor-message" role="status">{health.data?.permission_reason||'Your account is not authorised for raw LiDAR viewing.'}</p>}{notice&&<p className="sensor-message" role="status">{notice}</p>}{error&&<p className="sensor-error" role="alert">{error}</p>}
 </section>;
}
