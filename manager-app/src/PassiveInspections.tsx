import React,{useEffect,useState} from 'react';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {Camera,ShieldCheck,RefreshCw} from 'lucide-react';
import {apiV2,Row,date,human,token} from '../../shared/ui/api';
import {Empty,State} from './ProductionCommon';
import './passive-inspections.css';
import InspectionMaintenance from './InspectionMaintenance';
import {useSearchParams} from 'react-router-dom';

function PrivateCapture({id}:{id:string|null}){
 const[url,setUrl]=useState(''),[error,setError]=useState(false);
 useEffect(()=>{setUrl('');setError(false);if(!id)return;const controller=new AbortController();let active=true,objectUrl='';
  fetch('/api/v2/manager/passive-evidence/'+encodeURIComponent(id)+'/file',{credentials:'omit',signal:controller.signal,headers:{Authorization:'Bearer '+token(),'X-ReInspect-Application':'manager'}})
   .then(async response=>{if(response.status===401)window.dispatchEvent(new Event('auth-expired'));if(!response.ok)throw Error('Capture unavailable');return response.blob()})
   .then(blob=>{objectUrl=URL.createObjectURL(blob);if(active)setUrl(objectUrl);else URL.revokeObjectURL(objectUrl)})
   .catch(error=>{if(active&&error.name!=='AbortError')setError(true)});
  return()=>{active=false;controller.abort();if(objectUrl)URL.revokeObjectURL(objectUrl)};
 },[id]);
 return !id?<Empty title="Evidence not received">The observation has no associated image.</Empty>:error?<div className="pm-notice" role="alert">Private capture unavailable. Refresh the records or try again later.</div>:!url?<p role="status">Loading private capture…</p>:<img src={url} alt="Private physical inspection evidence submitted by the authorized device"/>;
}

export default function PassiveInspections({propertyId}:{propertyId?:string}){
 const [searchParams,setSearchParams]=useSearchParams();
 const client=useQueryClient(),[selected,setSelected]=useState(''),[before,setBefore]=useState(''),[binding,setBinding]=useState(''),[minutes,setMinutes]=useState('60'),[reason,setReason]=useState(''),[privacy,setPrivacy]=useState(false),[unlocalized,setUnlocalized]=useState(false),[review,setReview]=useState('needs_review'),[reviewReason,setReviewReason]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('');
 const endpoint=(name:string)=>'/manager/'+name+'?property_id='+encodeURIComponent(propertyId||'');
 const records=useQuery<Row>({queryKey:['passive-observations',propertyId,before],queryFn:()=>apiV2(endpoint('passive-observations')+(before?'&before='+encodeURIComponent(before):'')),enabled:!!propertyId,refetchInterval:10000});
 const deepId=searchParams.get('observation');
 const deepObservation=useQuery<Row>({queryKey:['passive-observation-detail',deepId],queryFn:()=>apiV2('/manager/passive-observations/'+encodeURIComponent(deepId!)),enabled:!!deepId,refetchInterval:10000});
 const sessions=useQuery<Row>({queryKey:['passive-sessions',propertyId],queryFn:()=>apiV2(endpoint('passive-inspection-sessions')),enabled:!!propertyId,refetchInterval:10000});
 const devices=useQuery<Row>({queryKey:['passive-devices',propertyId],queryFn:()=>apiV2(endpoint('passive-devices')),enabled:!!propertyId,refetchInterval:30000});
 useEffect(()=>{setSelected('');setBefore('');setBinding('');setReason('');setPrivacy(false);setUnlocalized(false);setError('');setMessage('')},[propertyId]);
 const pageObservations:Row[]=records.data?.observations||[];
 const observations:Row[]=deepObservation.data?.property_id===propertyId&&!pageObservations.some(row=>row.id===deepId)?[deepObservation.data!,...pageObservations]:pageObservations,available:Row[]=devices.data?.devices||[],current=observations.find(row=>row.id===selected)||observations[0],device=available.find(row=>row.id===binding);
 useEffect(()=>{setReview('needs_review');setReviewReason('')},[current?.id]);
 useEffect(()=>{const id=searchParams.get('observation');if(id)setSelected(id)},[searchParams]);
 const refresh=()=>{client.invalidateQueries({queryKey:['passive-observations',propertyId]});client.invalidateQueries({queryKey:['passive-sessions',propertyId]});client.invalidateQueries({queryKey:['passive-devices',propertyId]});client.invalidateQueries({queryKey:['passive-observation-detail']})};
 const act=async(action:()=>Promise<unknown>,success:string)=>{setBusy(true);setError('');setMessage('');try{await action();setMessage(success);refresh();return true}catch(error){setError((error as Error).message);return false}finally{setBusy(false)}};
 if(!propertyId)return null;
 return <section className="pm-panel passive-inspections" aria-label="Physical inspection review">
  <div className="pm-section-head"><div><h2><ShieldCheck size={19}/>Physical inspection review</h2><p className="pm-muted">Private device captures require an explicit inspection authorization and manager review.</p></div><button type="button" className="icon-button" onClick={refresh} aria-label="Refresh physical inspections"><RefreshCw size={17}/></button></div>
  {(error||records.error||sessions.error||devices.error||deepObservation.error)&&<div className="pm-notice" role="alert">{error||(records.error||sessions.error||devices.error||deepObservation.error as Error)?.message||'Unable to load physical inspection records.'}</div>}
  {message&&<p className="pm-notice" role="status">{message}</p>}
  <details className="passive-authorization"><summary>Inspection authorization</summary>
   <p className="pm-muted">Authorize only the registered device and capture area you have reviewed. This permission does not authorize robot movement.</p>
   {devices.isLoading?<p role="status">Loading authorized equipment…</p>:!available.length?<Empty title="No device authorized for physical AI">An administrator must bind the registered device before an inspection can be authorized.</Empty>:<form onSubmit={async event=>{event.preventDefault();if(await act(()=>apiV2('/manager/passive-inspection-sessions',{method:'POST',body:JSON.stringify({binding_id:binding,expires_in_seconds:Number(minutes)*60,reason,unlocalized_capture_allowed:unlocalized,privacy_review_confirmed:privacy})}),'Inspection authorization saved')){setReason('');setPrivacy(false);setUnlocalized(false)}}}>
    <div className="passive-form-grid"><label>Registered equipment<select value={binding} onChange={event=>{setBinding(event.target.value);setUnlocalized(false)}} required disabled={busy}><option value="">Select equipment</option>{available.map(item=><option key={item.id} value={item.id}>{item.robot_name} · {item.device_id}</option>)}</select></label><label>Authorization duration<select value={minutes} onChange={event=>setMinutes(event.target.value)} disabled={busy}><option value="15">15 minutes</option><option value="60">1 hour</option><option value="240">4 hours</option><option value="480">8 hours</option></select></label></div>
    <label>Inspection purpose<textarea value={reason} onChange={event=>setReason(event.target.value)} minLength={10} maxLength={2000} required disabled={busy}/></label>
    {device&&!device.unlocalized_capture_available&&<p className="pm-notice">World privacy zones require verified localization. Capture authorization is unavailable until physical alignment has been reviewed.</p>}
    <label className="pm-check"><input type="checkbox" checked={privacy} onChange={event=>setPrivacy(event.target.checked)} required disabled={busy}/>I reviewed the capture area and required privacy filtering.</label>
    <label className="pm-check"><input type="checkbox" checked={unlocalized} onChange={event=>setUnlocalized(event.target.checked)} required disabled={busy||!device?.unlocalized_capture_available}/>Permit capture with unknown location within this reviewed area.</label>
    <button type="submit" disabled={busy||!binding||!device?.unlocalized_capture_available||!privacy||!unlocalized}><ShieldCheck size={16}/>Authorize inspection</button>
   </form>}
   {!!sessions.data?.sessions?.length&&<div className="pm-table-scroll" tabIndex={0} aria-label="Inspection authorizations"><table><thead><tr><th>Equipment</th><th>Expires</th><th>Status</th><th>Action</th></tr></thead><tbody>{sessions.data.sessions.slice(0,10).map((session:Row)=>{const active=!session.revoked_at&&session.expires_at>sessions.data!.server_time;return <tr key={session.id}><td>{session.robot_id}<small>{session.device_id}</small></td><td>{date(session.expires_at)}</td><td><State value={session.revoked_at?'revoked':active?'authorized':'expired'}/></td><td>{active?<button type="button" disabled={busy} onClick={()=>act(()=>apiV2('/manager/passive-inspection-sessions/'+encodeURIComponent(session.id),{method:'DELETE'}),'Inspection authorization revoked')}>Revoke</button>:'—'}</td></tr>})}</tbody></table></div>}
  </details>
  {records.isLoading?<p className="pm-pad" role="status">Loading physical inspection observations…</p>:!observations.length?<Empty title="No physical inspection evidence received">Authorized device observations will appear here for review.</Empty>:<div className="passive-review-grid">
   <div><label>Captured observation<select value={current?.id||''} onChange={event=>{setSelected(event.target.value);setSearchParams({observation:event.target.value})}}>{observations.map(row=><option key={row.id} value={row.id}>{date(row.captured_at)} · {human(row.payload.category)} · {row.robot_id}</option>)}</select></label>
    <div className="passive-capture"><PrivateCapture key={current?.evidence_id} id={current?.evidence_id}/></div><p className="passive-capture-label"><Camera size={15}/>Physical inspection capture · {date(current?.captured_at)}</p>
   </div>
   {current&&<div className="passive-details"><h3>{human(current.payload.category)}</h3><State value={current.review}/><dl className="pm-definition">{[['Robot',current.robot_id],['Device',current.payload.device_id],['Captured',date(current.captured_at)],['Received',date(current.received_at)],['Timestamp provenance','Reported by publisher'],['Location',current.payload.checkpoint_id||'Unknown location'],['Map alignment','Unverified'],['Camera direction',human(current.payload.camera_orientation)],['Model',current.payload.model.model_id+' · '+current.payload.model.version],['Confidence',current.payload.confidence==null?'Unavailable':Math.round(current.payload.confidence*100)+'%'],['Frame',current.frame_id],['Event',current.event_id]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    <form onSubmit={async event=>{event.preventDefault();if(await act(()=>apiV2('/manager/passive-observations/'+encodeURIComponent(current.id)+'/review',{method:'POST',body:JSON.stringify({decision:review,reason:reviewReason})}),'Inspection review recorded'))setReviewReason('')}}>
     <label>Review outcome<select value={review} onChange={event=>setReview(event.target.value)} disabled={busy}><option value="needs_review">Needs further review</option><option value="reviewed">Reviewed by manager</option><option value="dismissed">Dismiss observation</option></select></label><label>Review notes<textarea required minLength={10} maxLength={2000} value={reviewReason} onChange={event=>setReviewReason(event.target.value)} disabled={busy}/></label><button type="submit" disabled={busy}>Save review</button>
    </form><p className="pm-muted">Reviewing an observation does not confirm a defect or close a work order.</p><InspectionMaintenance key={current.id} observation={current} onChanged={refresh}/>
   </div>}
  </div>}
  <div className="passive-pagination">{before&&<button type="button" onClick={()=>{setBefore('');setSelected('');setSearchParams({})}}>Latest observations</button>}{records.data?.next_before&&<button type="button" onClick={()=>{setBefore(records.data!.next_before);setSelected('');setSearchParams({})}}>Older observations</button>}</div>
 </section>
}
