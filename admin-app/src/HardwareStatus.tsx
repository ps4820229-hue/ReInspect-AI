import React,{useEffect,useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {Activity} from 'lucide-react';
import {api,date,human,Row} from '../../shared/ui/api';
import LiveSensors from '../../shared/ui/LiveSensors';
import './hardware-status.css';

/** Existing administrator projection only; never connects to a device or sends a command. */
export function useHardwareHealth(robotId:string){
 const [,tick]=useState(0);
 useEffect(()=>{const timer=setInterval(()=>tick(value=>value+1),1000);return()=>clearInterval(timer)},[]);
 const query=useQuery<Row>({queryKey:['admin-diagnostics-telemetry',robotId],queryFn:({signal})=>api('/admin/robots/'+encodeURIComponent(robotId)+'/diagnostics',{signal}),enabled:!!robotId,refetchInterval:3000,retry:false});
 const elapsed=Math.max(0,(Date.now()-query.dataUpdatedAt)/1000);
 const fresh=(report:Row)=>!query.isError&&report.connection==='online'&&Number.isFinite(report.heartbeat_age_seconds)&&report.heartbeat_age_seconds+elapsed<=(report.freshness_thresholds_seconds?.heartbeat??60);
 const reports:Row[]=query.data?.devices||[];
 const report=reports.find(row=>row.data_source==='physical'&&fresh(row))||reports.find(row=>row.data_source==='physical')||reports[0];
 const current=!!report&&fresh(report);
 const errorStatus=(query.error as Error&{status?:number}|null)?.status;
 const status=!robotId?'No equipment selected':errorStatus===401?'Sign-in expired':errorStatus===403?'Device health access denied':query.isError?(query.isFetching?'Reconnecting to Jetson status':'Jetson connection unavailable'):query.isPending?'Checking Jetson connection':!report?'Jetson disconnected · no heartbeat':current?(report.data_source==='physical'?'Jetson connected · current hardware heartbeat':'Current recorded report'):'Jetson disconnected · heartbeat stale';
 return {query,report,current,status};
}

export default function HardwareStatus({robotId}:{robotId:string}){
 const {query,report,current,status}=useHardwareHealth(robotId);
 const component=(name:string)=>report?(current?human(report.component_status?.[name]||'unknown'):'Stale / unavailable'):'Unavailable';
 const sample=(field:string,unit:string,measurement?:{freshness:string,timestamp:string,threshold:number})=>{
  const value=report?.[field];
  if(!current||typeof value!=='number'||!Number.isFinite(value))return 'No current measurement';
  if(measurement){
   const evaluated=Date.parse(report?.evaluated_at||''),captured=Date.parse(report?.[measurement.timestamp]||'');
   const elapsed=Math.max(0,(Date.now()-query.dataUpdatedAt)/1000);
   const age=(evaluated-captured)/1000;
   if(report?.connection_freshness?.[measurement.freshness]!=='fresh'||!Number.isFinite(age)||age < -30||Math.max(0,age)+elapsed>measurement.threshold)return 'No current measurement';
  }
  return value.toFixed(1)+' '+unit;
 };
 const streamThreshold=report?.freshness_thresholds_seconds?.stream_and_localization??15;
 const heartbeatThreshold=report?.freshness_thresholds_seconds?.heartbeat??60;
 return <section className="admin-panel hardware-status" aria-label="Authenticated hardware health">
  <div className="admin-panel-heading"><h2><Activity size={18}/>Device health</h2><strong role="status" className={current?'hardware-current':''}>{status}</strong></div>
  <dl className="hardware-measurements"><div><dt>Robot</dt><dd>{robotId||'Unavailable'}</dd></div><div><dt>Reporting device</dt><dd>{report?.device_id||'Unavailable'}</dd></div><div><dt>Heartbeat received</dt><dd>{date(report?.received_at)}</dd></div><div><dt>Source</dt><dd>{human(report?.data_source)}</dd></div><div><dt>LiDAR driver reported</dt><dd>{component('lidar')}</dd></div><div><dt>Camera driver reported</dt><dd>{component('camera')}</dd></div><div><dt>AI service reported</dt><dd>{component('ai')}</dd></div><div><dt>Physical operation</dt><dd>Disabled · commissioning unverified</dd></div></dl>
  <dl className="hardware-measurements" aria-label="Reported hardware measurements"><div><dt>Jetson CPU</dt><dd>{sample('jetson_cpu_percent','%')}</dd></div><div><dt>Jetson GPU</dt><dd>{sample('jetson_gpu_percent','%')}</dd></div><div><dt>Memory usage</dt><dd>{sample('memory_percent','%')}</dd></div><div><dt>Temperature</dt><dd>{sample('temperature_c','°C')}</dd></div><div><dt>Camera capture rate</dt><dd>{sample('camera_fps','FPS',{freshness:'camera_frame',timestamp:'camera_last_frame_at',threshold:streamThreshold})}</dd></div><div><dt>AI inspection rate</dt><dd>{sample('current_ai_inspection_fps','FPS',{freshness:'ai_inference',timestamp:'ai_last_inference_at',threshold:heartbeatThreshold})}</dd></div><div><dt>LiDAR scan rate</dt><dd>{sample('lidar_scan_hz','Hz',{freshness:'lidar_scan',timestamp:'lidar_last_scan_at',threshold:streamThreshold})}</dd></div></dl>
  {query.isError&&<p role="alert">{status==='Device health access denied'?'Your account does not have access to this equipment’s health reports.':status==='Sign-in expired'?'Sign in again to retrieve device health.':'Device health could not be retrieved. Check administrator access and the application connection.'}</p>}
  <p className="small muted">CPU, GPU, memory and temperature use the current device heartbeat. Camera, AI and LiDAR rates additionally require their own fresh measurement timestamps. These publisher-reported rates do not measure browser video playback.</p>
  <p className="small muted">Incoming health and raw sensor data do not verify map alignment, localization, emergency stop or navigation readiness.</p>
 </section>;
}

export function HardwareMonitor({robots}:{robots:Row[]}){
 const [selected,setSelected]=useState('');
 const robot=robots.find(row=>row.id===selected)||robots.find(row=>row.source==='physical')||robots[0];
 if(!robot)return null;
 return <section className="hardware-monitor" aria-label="Read-only live equipment monitor"><label className="hardware-robot-selector">Sensor equipment<select aria-label="Sensor equipment" value={robot.id} onChange={event=>setSelected(event.target.value)}>{robots.map(row=><option value={row.id} key={row.id}>{row.name||row.id} · {row.id}</option>)}</select></label><HardwareStatus robotId={robot.id}/><LiveSensors key={robot.id} robotId={robot.id}/></section>;
}
