import UncommissionedInventory from '../../shared/ui/UncommissionedInventory';
import IntegrationAccess from './IntegrationAccess';
import React,{useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {NavLink} from 'react-router-dom';
import {Activity,ArrowUpRight,RefreshCw,ShieldCheck} from 'lucide-react';
import {api,date,human,Row} from '../../shared/ui/api';
import {AdminContext,PageHead} from './common';
import './diagnostics.css';
import LiveSensors from '../../shared/ui/LiveSensors';

type Check={name:string,status:string,detail:string,time?:string};
export default function Diagnostics({workspace,propertyId}:AdminContext){
 const [selected,setSelected]=useState('');
 const robots=(workspace.robots||[]).filter((r:Row)=>r.property_id===propertyId),robot=robots.find((r:Row)=>r.id===selected)||robots[0];
 const backend=useQuery({queryKey:['admin-diagnostics-backend',propertyId],queryFn:async()=>{const start=performance.now();await api('/admin/workspace'+(propertyId?'?property_id='+encodeURIComponent(propertyId):''));return {latency:performance.now()-start,checkedAt:new Date().toISOString()}},refetchInterval:15000,retry:false});
 const mapping=useQuery<Row>({queryKey:['admin-diagnostics-mapping'],queryFn:()=>api('/admin/mapping/status'),refetchInterval:15000,retry:false});
 const camera=useQuery<Row>({queryKey:['admin-diagnostics-camera',robot?.id],queryFn:()=>api('/camera/robots/'+encodeURIComponent(robot.id)+'/status'),enabled:!!robot,refetchInterval:15000,retry:false});
 const telemetry=useQuery<Row>({queryKey:['admin-diagnostics-telemetry',robot?.id],queryFn:()=>api('/admin/robots/'+encodeURIComponent(robot.id)+'/diagnostics'),enabled:!!robot,refetchInterval:15000,retry:false});
 const controls=useQuery<Row>({queryKey:['admin-diagnostics-control'],queryFn:()=>api('/admin/control/robots'),refetchInterval:15000,retry:false});
 const control=(controls.data?.robots||[]).find((r:Row)=>r.id===robot?.id);
 const reports:Row[]=telemetry.isError?[]:telemetry.data?.devices||[];
 const latest=reports[0];
 const component=(key:string)=>reports.find(r=>r.component_status?.[key]&&r.component_status[key]!=='unknown');
 const state=(r:Row|undefined,key?:string)=>r?(r.data_source==='recorded'?'Recorded · ':'')+human(key?r.component_status?.[key]||'unknown':r.connection||'unknown'):'Unverified';
 const sample=(r:Row|undefined,value:unknown,unit:string)=>r?.connection==='online'&&value!=null?String(value)+' '+unit:'No current measurement';
 const ai=component('ai'),lidar=component('lidar'),controller=component('controller'),localization=component('navigation');
 const unavailable=telemetry.isError?'Device health could not be retrieved. Check administrator access and the backend connection.':latest?'The received device report does not supply this component status. Verify the supported measurement on the Jetson.':'No authenticated device health report has been received. Verify the Jetson integration account and exact property / robot identifiers.';
 const scopedMap=!!robot&&mapping.data?.robot_id===robot.id&&mapping.data?.property_id===propertyId;
 const checks:Check[]=[
  {name:'Jetson connection',status:state(latest),detail:latest?'Authenticated device heartbeat · '+latest.device_id:unavailable,time:latest?.received_at},
  {name:'Camera publisher',status:!robot?'No equipment selected':camera.isError?'Status unavailable':camera.isPending?'Checking':camera.data?.connection_status==='online'?'Connected':'Offline',detail:camera.isError?'Camera status could not be retrieved. Check your connection and administrator access.':camera.data?.connection_status==='online'?'Authenticated publisher heartbeat received. Video transmission still requires an explicit viewing request.':'Start the approved Jetson publisher after binding its integration account, robot and reviewed privacy policy.',time:camera.isError?undefined:camera.data?.last_connection_at},
  {name:'AI inference service',status:state(ai,'ai'),detail:ai?'Inference latency: '+sample(ai,ai.connection_freshness?.ai_inference==='fresh'?ai.ai_inference_latency_ms:null,'ms')+' · Inspection rate: '+sample(ai,ai.current_ai_inspection_fps,'fps')+' · Sample '+human(ai.connection_freshness?.ai_inference||'unknown'):unavailable,time:ai?.ai_last_inference_at},
  {name:'LiDAR health',status:state(lidar,'lidar'),detail:lidar?'Scan rate: '+sample(lidar,lidar.connection_freshness?.lidar_scan==='fresh'?lidar.lidar_scan_hz:null,'Hz')+' · Scan '+human(lidar.connection_freshness?.lidar_scan||'unknown'):unavailable,time:lidar?.lidar_last_scan_at},
  {name:'Arduino communication',status:state(controller,'controller'),detail:controller?'Reported controller connection. This does not verify encoders, emergency stop or physical commissioning.':unavailable,time:controller?.heartbeat_at},
  {name:'Encoder feedback',status:'Unavailable',detail:'Encoder feedback has no measured field in the current administrator contract. Confirm feedback on the Jetson before commissioning.'},
  {name:'Odometry',status:scopedMap&&!mapping.isError?human(mapping.data?.odometry_health||'unknown'):'Unverified',detail:'A matching, current mapping source must report odometry health. A saved map does not establish odometry.'},
  {name:'Localization',status:localization?state(localization,'navigation'):scopedMap&&!mapping.isError?human(mapping.data?.localization||'unknown'):'Unverified',detail:'Reported localization: '+human(localization?.localization_state||'unknown')+'. Verify current map revision, pose freshness and frame alignment before relying on localization.',time:localization?.localization_at},
  {name:'Mapping',status:mapping.isError?'Status unavailable':scopedMap?human(mapping.data?.connection||'unknown'):'Disconnected',detail:mapping.isError?'Mapping status could not be retrieved. Retry after checking the backend connection.':'No live mapping source is verified for this selected robot. Stored revisions remain available in Maps & stations.'},
  {name:'Navigation',status:'Unavailable',detail:'Physical navigation is disabled. A localization report or inventory state cannot establish navigation readiness.'},
  {name:'Network latency',status:backend.isError||!backend.data?'Unavailable':Math.round(backend.data.latency)+' ms',detail:'Measured browser-to-backend request round trip. Jetson network latency is not supplied by the current contract.'},
  {name:'Last received telemetry',status:latest?date(latest.received_at):'Unavailable',detail:latest?'Last authenticated device-health report received by the backend. Device: '+latest.device_id:unavailable},
  {name:'Hardware commissioning',status:'Not verified',detail:controls.isError?'Commissioning status could not be retrieved. Physical operation remains disabled.':control?.restriction||'Physical commissioning evidence has not been verified. Inventory registration does not commission hardware.'}
 ];
 const refresh=()=>{void backend.refetch();void mapping.refetch();void controls.refetch();if(robot){void camera.refetch();void telemetry.refetch()}};
 return <><PageHead eyebrow="HARDWARE READINESS" title="Equipment diagnostics" description="Connection evidence and outstanding checks for your selected property."><button onClick={refresh} disabled={backend.isFetching||mapping.isFetching||controls.isFetching||camera.isFetching||telemetry.isFetching}><RefreshCw size={17}/>Refresh status</button></PageHead>
 <section className="admin-panel diagnostics-summary" aria-label="Backend connection"><div className="diagnostics-summary-icon"><Activity size={24}/></div><div><h2>Backend connection</h2><p role="status">{backend.isError?'Connection check failed':backend.isPending?'Checking connection…':backend.isFetching?'Refreshing connection…':'Authenticated connection verified'}</p><small>{backend.isError?'Check the application connection, then refresh.':backend.data?'Last verified '+date(backend.data.checkedAt):'Awaiting a successful authenticated response.'}</small></div><span className={'diagnostics-state '+(!backend.isError&&backend.data&&!backend.isFetching?'is-connected':'')}>{backend.isError?'Unavailable':backend.isFetching?'Checking':'Connected'}</span></section>
 <div className="diagnostics-toolbar"><label>Equipment<select value={robot?.id||''} onChange={e=>setSelected(e.target.value)}>{!robots.length&&<option value="">No equipment registered</option>}{robots.map((r:Row)=><option key={r.id} value={r.id}>{r.name} · {r.id}</option>)}</select></label><NavLink className="text-link" to="/configuration">Manage equipment<ArrowUpRight size={16}/></NavLink></div>
 {!robots.length&&<p className="muted">Register equipment for this property to inspect its camera publisher. Sensor readings remain unavailable until an authorised integration supplies them.</p>}
 <section className="diagnostics-grid" aria-label="Integration diagnostics">{checks.map(check=><article key={check.name} className="admin-panel diagnostics-card"><div><h2>{check.name}</h2><span className={'diagnostics-state '+(check.status==='Connected'?'is-connected':'')}>{check.status}</span></div><p>{check.detail}</p>{check.time&&<small>Recorded at: {date(check.time)}</small>}</article>)}</section>
 {robot&&<LiveSensors key={robot.id} robotId={robot.id}/>}
 <UncommissionedInventory propertyId={propertyId}/><IntegrationAccess workspace={workspace} propertyId={propertyId}/><section className="admin-panel diagnostics-next"><ShieldCheck size={22}/><div><h2>Before connecting the Jetson</h2><p>Use the connection checklist to configure HTTPS, a dedicated integration account, exact property and robot identifiers, and the reviewed camera privacy policy. Validate incoming telemetry before hardware commissioning.</p><div className="button-row"><NavLink className="button" to="/robots">Camera access & equipment</NavLink><NavLink className="button" to="/maps">Maps & stations</NavLink></div><p className="small muted">Physical robot operation remains disabled. Refreshing diagnostics does not start video or send hardware commands.</p></div></section></>;
}
