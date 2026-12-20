import React,{useEffect,useState} from 'react';
import {Row,put} from './api';

const stamp=(s:string)=>new Date(s).toLocaleString('en-IN');
function remaining(expires:string,at:number){
 const seconds=Math.max(0,Math.ceil((Date.parse(expires)-at)/1000));
 if(!Number.isFinite(seconds)||!seconds)return 'Expired';
 const h=Math.floor(seconds/3600),m=Math.floor(seconds%3600/60),s=seconds%60;
 return `${h?`${h}h `:''}${m}m ${String(s).padStart(2,'0')}s remaining`;
}
export default function CameraGrantControls({robotId,status,busy,act}:{robotId:string,status:Row,busy:boolean,act:(fn:()=>Promise<unknown>,text:string)=>Promise<void>}){
 const [operator,setOperator]=useState(''),[evidence,setEvidence]=useState(false),[minutes,setMinutes]=useState(60),[renewing,setRenewing]=useState(false),[authorized,setAuthorized]=useState(false),[clock,setClock]=useState(Date.now());
 useEffect(()=>{const timer=setInterval(()=>setClock(Date.now()),1000);return()=>clearInterval(timer)},[]);
 useEffect(()=>{setOperator('');setEvidence(false);setRenewing(false);setAuthorized(false)},[robotId]);
 const viewers:Row[]=status.eligible_viewers||[];
 return <>
  <form aria-label={renewing?'Renew camera permission':'Grant camera permission'} onSubmit={event=>{event.preventDefault();if(!authorized)return;void act(()=>put(`/camera/robots/${encodeURIComponent(robotId)}/grants/${encodeURIComponent(operator)}`,{enabled:true,evidence_allowed:evidence,expires_at:new Date(Date.now()+minutes*60000).toISOString()}),renewing?'Explicit camera permission renewal recorded.':'Explicit camera viewing grant saved.').then(()=>setAuthorized(false))}}>
   <h3>{renewing?'Renew time-limited camera permission':'Grant time-limited viewing access'}</h3>
   <div className="ri-camera-config-grid"><label>Administrator or property manager<select aria-label="Camera access account" required value={operator} onChange={event=>{setOperator(event.target.value);setAuthorized(false);setRenewing(false)}}><option value="">Choose assigned account</option>{viewers.map(u=><option key={u.id} value={u.id}>{u.name||u.id} · {u.role}</option>)}</select></label><label>Access duration<select aria-label="Camera access duration" value={minutes} onChange={event=>{setMinutes(Number(event.target.value));setAuthorized(false)}}>{[[15,'15 minutes'],[30,'30 minutes'],[60,'1 hour'],[120,'2 hours'],[240,'4 hours'],[480,'8 hours']].map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label></div>
   <label className="ri-camera-check"><input type="checkbox" checked={evidence} onChange={event=>{setEvidence(event.target.checked);setAuthorized(false)}}/>Allow evidence capture within property policy</label>
   <label className="ri-camera-check"><input type="checkbox" required checked={authorized} onChange={event=>setAuthorized(event.target.checked)}/>I explicitly authorise this access period and the selected evidence permission.</label>
   <p>Access expires automatically. Renewal requires a new explicit authorisation and does not start live video.</p>
   <button type="submit" disabled={busy||!operator||!authorized}>{renewing?'Confirm permission renewal':'Grant viewing access'}</button>
   {renewing&&<button type="button" onClick={()=>{setRenewing(false);setAuthorized(false)}}>Cancel renewal</button>}
  </form>
  {!!status.grants?.length&&<div className="ri-camera-grants">{status.grants.map((g:Row)=>{
   const eligible=viewers.find(u=>u.id===g.user_id),active=g.enabled&&Date.parse(g.expires_at)>clock;
   return <div key={g.user_id}><span><strong>{eligible?.name||'Previously authorised account'}</strong><small>{active?remaining(g.expires_at,clock):g.enabled?'Expired':'Revoked'} · Until {stamp(g.expires_at)}</small><small>Evidence capture: {g.evidence_allowed?'Permitted within policy':'Not permitted'}</small></span><span className="ri-camera-actions"><button type="button" disabled={busy||!eligible} onClick={()=>{setOperator(g.user_id);setEvidence(!!g.evidence_allowed);setRenewing(true);setAuthorized(false)}}>Renew access</button><button type="button" disabled={busy||!g.enabled||!eligible} onClick={()=>void act(()=>put(`/camera/robots/${encodeURIComponent(robotId)}/grants/${encodeURIComponent(g.user_id)}`,{enabled:false,evidence_allowed:false,expires_at:new Date().toISOString()}),'Viewing and evidence permission revoked; active sessions ended.')}>Revoke</button></span></div>
  })}</div>}
 </>;
}
