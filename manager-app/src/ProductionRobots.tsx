import UncommissionedInventory from '../../shared/ui/UncommissionedInventory';
import LiveCameraViewer from '../../shared/ui/LiveCameraViewer';
import LiveSensors from '../../shared/ui/LiveSensors';
import React,{useState} from 'react';
import {Link,useSearchParams} from 'react-router-dom';
import {Plus,ShieldCheck} from 'lucide-react';
import {Row,post,upload,EvidenceImage,human} from '../../shared/ui/api';
import {useData} from './context';
import {Page,Empty,State,Fields,Table,when} from './ProductionCommon';
import {EquipmentIllustration} from './IndustrialAssets';

const hardware=[['Compute','NVIDIA Jetson Orin Nano · 8 GB'],['Camera','FINGERS 1080 Hi-Res USB webcam'],['Microcontroller','Arduino Mega 2560'],['Motor driver','Cytron MDD20A'],['Drive','Encoder DC motors'],['LiDAR','RPLIDAR'],['Controller link','USB serial']];
const reportsFor=(r:Row):Row[]=>r.device_health||[];
const reporting=(r:Row)=>r.connection==='online'||reportsFor(r).some(d=>d.connection==='online');
const measured=(value:unknown,unit='')=>typeof value!=='number'||!Number.isFinite(value)?'N/A':value.toFixed(1)+(unit?' '+unit:'');

function DeviceHealth({reports}:{reports:Row[]}){
 return <section className="pm-panel pm-pad pm-stack"><h2>Read-only device health</h2><p role="status" className="pm-muted">{reports.some(d=>d.data_source==='physical'&&d.connection==='online')?'Jetson connected · authenticated heartbeat current':'Jetson disconnected · waiting for a current authenticated heartbeat'}</p>
  {reports.length?reports.map(d=><article className="pm-bordered pm-stack" key={d.device_id}>
   <div className="pm-toolbar"><strong style={{minWidth:0,overflowWrap:'anywhere'}}>{d.device_id}</strong><State value={d.connection}/></div>
   <p className="pm-muted">{human(d.data_source)} report · Heartbeat {when(d.heartbeat_at)}</p>
   <div className="pm-service-list">{[['lidar','LiDAR driver'],['camera','Camera driver'],['ai','AI service'],['controller','Arduino connection'],['navigation','Localization'],['battery','Battery measurement']].map(([key,label])=><div key={key}><span>{label}</span><State value={d.component_status?.[key]||'unknown'}/></div>)}</div>
   <Fields row={{
    lidar:measured(d.lidar_scan_hz,'Hz'),lidar_scan:when(d.lidar_last_scan_at),lidar_freshness:human(d.connection_freshness?.lidar_scan||'unknown'),
    fps:measured(d.camera_fps,'fps'),frame:when(d.camera_last_frame_at),frame_freshness:human(d.connection_freshness?.camera_frame||'unknown'),
    ai:human(d.ai_service_health||'unknown'),inspection_fps:measured(d.current_ai_inspection_fps,'fps'),latency:measured(d.ai_inference_latency_ms,'ms'),inference:when(d.ai_last_inference_at),inference_freshness:human(d.connection_freshness?.ai_inference||'unknown'),
    cpu:measured(d.jetson_cpu_percent,'%'),gpu:measured(d.jetson_gpu_percent,'%'),memory:measured(d.memory_percent,'%'),temperature:measured(d.temperature_c,'°C'),
    battery:measured(d.battery_percent,'%'),voltage:measured(d.battery_voltage_v,'V'),current:measured(d.battery_current_a,'A'),charging:d.battery_charging==null?'Unknown':d.battery_charging?'Charging':'Not charging',battery_time:when(d.battery_measured_at),
    localization:human(d.localization_state||'unknown'),localization_time:when(d.localization_at),localization_freshness:human(d.connection_freshness?.localization||'unknown'),received:when(d.received_at)
   }} labels={[
    ['lidar','LiDAR scan frequency'],['lidar_scan','Last scan'],['lidar_freshness','Scan freshness'],
    ['fps','Camera frame rate'],['frame','Last camera frame'],['frame_freshness','Frame freshness'],
    ['ai','AI service health'],['inspection_fps','Current complete inspection rate'],['latency','Inference latency'],['inference','Last inference'],['inference_freshness','Inference freshness'],
    ['cpu','Jetson CPU utilisation'],['gpu','GPU utilisation'],['memory','Memory utilisation'],['temperature','Temperature'],
    ['battery','Battery level'],['voltage','Battery voltage'],['current','Battery current'],['charging','Charging state'],['battery_time','Battery sample'],
    ['localization','Localization state'],['localization_time','Localization sample'],['localization_freshness','Localization freshness'],['received','Report received']
   ]}/>
   {d.connection==='stale'&&<p className="pm-muted">This heartbeat is stale. Measurements remain visible with their recorded timestamps.</p>}
  </article>):<Empty title="Awaiting device telemetry">No authenticated device health report has been received for this equipment.</Empty>}
  <p className="pm-muted">N/A means no measurement was supplied. Driver connection and scan or frame freshness are separate. Health reports do not enable robot motion.</p>
 </section>
}

export default function ProductionRobots(){
 const{data,act,select}=useData();
 const[params]=useSearchParams(),[adding,setAdding]=useState(false),[selected,setSelected]=useState(''),[photo,setPhoto]=useState<string|null>(null);
 const robots=data.robots.filter((r:Row)=>(!data.current_building||data.config.floors.find((f:Row)=>f.id===r.floor_id)?.building_id===data.current_building)&&(!params.get('connection')||(params.get('connection')==='online'?reporting(r):r.connection===params.get('connection'))));
 const r=robots.find((r:Row)=>r.id===selected)||robots[0],meta=data.operations.equipment[r?.id]||{};
 const live=!!r&&r.source==='physical'&&r.connection==='online'&&r.last_seen&&Date.now()-new Date(r.last_seen).getTime()<30000;
 const reports=r?reportsFor(r):[];
 return <>
  <Page title="Robot equipment" description="Equipment inventory, connection health and maintenance history." actions={<button className="primary" onClick={()=>setAdding(!adding)}><Plus size={17}/>Register equipment</button>}/>
  <UncommissionedInventory propertyId={data.config.properties[0]?.id}/>
  {adding&&<form className="pm-panel pm-pad pm-stack" onSubmit={e=>{e.preventDefault();const v=new FormData(e.currentTarget);act(async()=>{const r=await post('/manager/robots',{property_id:data.config.properties[0].id,identifier:v.get('identifier'),name:v.get('name'),floor_id:v.get('floor_id'),image_evidence_id:photo});setSelected(r.id);setAdding(false);setPhoto(null)},'Equipment registered; no connection was opened')}}>
   <h2>Register physical equipment</h2><div className="pm-form-grid">
    <label>Equipment identifier<input name="identifier" required minLength={2} pattern="[A-Za-z0-9_-]+"/></label>
    <label>Display name<input name="name" required minLength={2}/></label>
    <label>Assigned floor<select name="floor_id" required><option value="">Select floor</option>{data.config.floors.map((f:Row)=> <option key={f.id} value={f.id}>{f.name}</option>)}</select></label>
    <label>Actual equipment photo (optional)<input type="file" accept="image/jpeg,image/png,image/webp" onChange={async e=>{if(e.target.files?.[0])await act(async()=>setPhoto((await upload(e.target.files![0])).id),'Equipment photo uploaded')}}/></label>
   </div>{!data.config.floors.length&&<p><Link to="/settings?section=Buildings%20and%20floors">Configure a floor first</Link></p>}
   <p className="pm-muted">Registration creates an inventory record. Health reports and navigation require their own authorized integration.</p>
   <button className="primary" disabled={!data.config.floors.length}>Save equipment</button>
  </form>}
  {!r?<div className="pm-panel pm-equipment-empty"><div className="pm-equipment-art"><EquipmentIllustration/><small>Illustrative industrial AMR · not an exact hardware replica</small></div><Empty title={params.get('connection')?'No equipment matches this filter':'No equipment registered'} action={<button onClick={()=>setAdding(true)}>Register equipment</button>}>Register your robot to organise its inspection history. No battery, position or health values are assumed.</Empty></div>:<>
   <div className="pm-toolbar"><label>Equipment<select value={r.id} onChange={e=>setSelected(e.target.value)}>{robots.map((r:Row)=> <option key={r.id} value={r.id}>{r.id} · {r.name}</option>)}</select></label><span>Position stream</span><State value={r.connection||'unknown'}/><span className="pm-muted">Last position heartbeat: {when(r.last_seen)}</span></div>
   <div className="pm-two-columns"><section className="pm-panel pm-pad pm-stack">
    <div className="pm-equipment-art">{meta.image_evidence_id?<EvidenceImage id={meta.image_evidence_id} alt="Registered physical equipment photograph"/>:<><EquipmentIllustration/><small>Illustrative industrial AMR · upload an actual photo when available</small></>}</div>
    <h2>{r.name}</h2><Fields row={{...r,floor:data.config.floors.find((f:Row)=>f.id===r.floor_id)?.name,pose:live&&r.pose?`${r.pose.x}, ${r.pose.y}, ${r.pose.yaw} rad`:'N/A'}} labels={[
     ['id','Equipment identifier'],['floor','Assigned floor'],['pose','Position (m) and heading'],['current_mission_id','Current mission']
    ]}/><p className="pm-muted">Position telemetry and device health are independent. A device heartbeat does not establish a robot position.</p>
   </section><DeviceHealth reports={reports}/></div>
   <LiveCameraViewer key={r.id} robotId={r.id} robotName={r.name}/><LiveSensors key={'sensors-'+r.id} robotId={r.id}/><section className="pm-panel"><div className="pm-section-head"><h2>Mission history</h2></div><Table heads={['Mission','Type','Requested','Status','']} rows={data.missions.filter((m:Row)=>m.robot_id===r.id).map((m:Row)=>[m.id,human(m.type),when(m.created_at),<State value={m.status}/>,<button onClick={()=>select('mission',m)}>View</button>])}/></section>
   <section className="pm-panel pm-pad"><h2>Fault and maintenance history</h2><p className="pm-muted">No equipment maintenance log is connected. Device health reports above describe measured status; they do not create maintenance records.</p></section>
  </>}
  <div className="pm-two-columns"><section className="pm-panel pm-pad"><h2>Declared hardware architecture</h2><p className="pm-muted">Project hardware specification. This is separate from detected or verified hardware.</p><dl className="pm-definition">{hardware.map(([k,v])=> <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></section>
   <section className="pm-panel pm-pad"><h2>Supported operations</h2><div className="pm-service-list"><div><span>Inspection / reinspection</span><span>Planned · awaiting commissioning</span></div><div><span>Cleaning hardware</span><span>Not verified</span></div><div><span>Recovery cleaning</span><span>Not verified</span></div><div><span>Physical execution</span><span>Disabled</span></div></div><div className="pm-notice"><ShieldCheck size={20}/><span>Cleaning stays unavailable until its physical capability is verified. Equipment registration never enables robot motion.</span></div></section>
  </div>
 </>
}
