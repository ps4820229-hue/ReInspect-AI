import React,{useEffect,useState} from 'react';
import {Link} from 'react-router-dom';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {apiV2,Row,human,date} from '../../shared/ui/api';
import {useData} from './context';

export default function InspectionMaintenance({observation,onChanged}:{observation:Row,onChanged:()=>void}){
 const {data}=useData(),client=useQueryClient();
 const [checkpoint,setCheckpoint]=useState(''),[category,setCategory]=useState(''),[reason,setReason]=useState(''),[reviewed,setReviewed]=useState(false),[located,setLocated]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const endpoint='/manager/passive-observations/'+encodeURIComponent(observation.id)+'/maintenance';
 const link=useQuery<Row>({queryKey:['inspection-maintenance',observation.id],queryFn:()=>apiV2(endpoint),refetchInterval:10000});
 const robot=data.robots.find((r:Row)=>r.id===observation.robot_id);
 const points=data.config.checkpoints.filter((p:Row)=>p.active!==false&&p.access_scope==='shared'&&p.floor_id===robot?.floor_id);
 useEffect(()=>{setCheckpoint('');setCategory('');setReason('');setReviewed(false);setLocated(false);setError('')},[observation.id]);
 if(link.isPending)return <p role="status">Checking maintenance history…</p>;
 if(link.error)return <p role="alert">{(link.error as Error).message}<button onClick={()=>void link.refetch()}>Try again</button></p>;
 if(link.data?.linked)return <div className="pm-note"><h3>Maintenance confirmed by manager</h3><p>{link.data.reason}</p><p>{human(link.data.ticket_status)} · {date(link.data.confirmed_at)}</p><Link to={'/maintenance?search='+encodeURIComponent(link.data.ticket_id)}>Open work order {link.data.ticket_id}</Link><p className="pm-muted">Repeated observations use the existing open work order. Private AI images remain restricted to managers.</p></div>;
 return <details className="pm-bordered"><summary>Confirm maintenance after evidence review</summary><form className="pm-stack pm-pad" onSubmit={async event=>{event.preventDefault();setBusy(true);setError('');try{await apiV2(endpoint,{method:'POST',body:JSON.stringify({schema_version:'2.1',checkpoint_id:checkpoint,category,reason,evidence_reviewed:reviewed,location_confirmed:located})});await client.invalidateQueries({queryKey:['inspection-maintenance',observation.id]});await client.invalidateQueries({queryKey:['snapshot']});await client.invalidateQueries({queryKey:['operational-inbox']});onChanged()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}}>
  <p className="pm-muted">AI confidence does not confirm a defect. Review the private evidence and select a known location before creating or linking maintenance. This does not verify localization.</p>
  {!observation.evidence_id&&<p role="status">Evidence has not arrived. Keep this observation under review.</p>}
  {observation.review==='dismissed'&&<p>Reopen the observation review before confirming maintenance.</p>}
  <label>Confirmed maintenance location<select aria-label="Confirmed maintenance location" required value={checkpoint} onChange={event=>setCheckpoint(event.target.value)}><option value="">Select an existing shared location</option>{points.map((p:Row)=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
  {!points.length&&<p>No active shared checkpoint is configured on this robot’s registered floor. Configure the genuine location before confirming maintenance.</p>}
  <label>Maintenance category<select aria-label="Maintenance category" required value={category} onChange={event=>setCategory(event.target.value)}><option value="">Select the reviewed category</option>{data.config.categories.map((c:string)=><option value={c} key={c}>{human(c)}</option>)}</select></label>
  <label>Manager findings<textarea required minLength={10} maxLength={2000} value={reason} onChange={event=>setReason(event.target.value)}/></label>
  <label className="pm-check"><input type="checkbox" required checked={reviewed} onChange={event=>setReviewed(event.target.checked)}/>I reviewed the evidence and confirm that maintenance is required.</label>
  <label className="pm-check"><input type="checkbox" required checked={located} onChange={event=>setLocated(event.target.checked)}/>I confirmed the selected location independently; it was not inferred from the robot’s position.</label>
  {error&&<p className="pm-error" role="alert">{error}</p>}
  <button disabled={busy||!observation.evidence_id||observation.review==='dismissed'||!reviewed||!located||!checkpoint||!category}>{busy?'Saving decision…':'Confirm and open maintenance'}</button>
 </form></details>;
}

export function InspectionOrigins({ticketId}:{ticketId:string}){
 const q=useQuery<Row>({queryKey:['inspection-origins',ticketId],queryFn:()=>apiV2('/manager/work-orders/'+encodeURIComponent(ticketId)+'/inspection-origins')});
 return q.error?<p role="alert">Inspection history unavailable. <button onClick={()=>void q.refetch()}>Try again</button></p>:!q.data?.origins.length?null:<section className="pm-note"><h3>Manager-reviewed inspection origin</h3>{q.data.origins.map((r:Row)=><div key={r.observation_id}><p>{r.reason}</p><p>{date(r.confirmed_at)} · Existing location selected by manager</p><Link to={'/inspections?observation='+encodeURIComponent(r.observation_id)}>Review private source observation</Link></div>)}</section>;
}
