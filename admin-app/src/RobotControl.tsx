import RobotWorkspace from './RobotWorkspace';
import RobotLiveMapping from './RobotLiveMapping';
import NavigationPlanning from '../../shared/ui/NavigationPlanning';
import LiveCameraViewer from '../../shared/ui/LiveCameraViewer';
import LiveSensors from '../../shared/ui/LiveSensors';
import HardwareStatus,{useHardwareHealth} from './HardwareStatus';
import React,{useEffect,useRef,useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {ArrowUp,ArrowDown,RotateCcw,RotateCw,OctagonX,ShieldCheck,Video,Map as MapIcon,Target} from 'lucide-react';
import {api,post,put,Row,useAuth} from '../../shared/ui/api';
import {initialOperatorInput,operatorInput,operatorVelocity,operatingKey} from '../../shared/ui/operatorInput.mjs';
import {AdminContext,Notice,PageHead,message} from './common';
import './robot-control.css';

async function controlPost(path:string,body:unknown,keepalive=false){
 const controller=new AbortController(),timer=window.setTimeout(()=>controller.abort(),450);
 try{return await api(path,{method:'POST',body:JSON.stringify(body),signal:controller.signal,keepalive})}
 catch(error){if(controller.signal.aborted)throw new Error('Control communication timed out. Held input has been cleared.');throw error}
 finally{window.clearTimeout(timer)}
}
const editable=(target:EventTarget|null)=>target instanceof Element&&!!target.closest('input,textarea,select,[contenteditable="true"],[role="textbox"],[role="combobox"],[role="listbox"],[role="option"]');
export function ManualRobotController({workspace,propertyId,selectedRobotId,embedded=false}:Pick<AdminContext,'workspace'|'propertyId'>&{selectedRobotId?:string,embedded?:boolean}){
 const {user}=useAuth();const q=useQuery<Row>({queryKey:['admin-control'],queryFn:()=>api('/admin/control/robots'),refetchInterval:1500});
 const [robotId,setRobotId]=useState(''),[cameraOpen,setCameraOpen]=useState(false),[error,setError]=useState(''),[busy,setBusy]=useState(false),[lease,setLease]=useState<Row|null>(null),[input,setInput]=useState(initialOperatorInput),[operator,setOperator]=useState(''),[linear,setLinear]=useState(.1),[angular,setAngular]=useState(.25);
 const current=useRef<Row|null>(null),inputRef=useRef(initialOperatorInput()),sequence=useRef(0),inflight=useRef(false),stopping=useRef(false),generation=useRef(0),stopCount=useRef(0);
 const robots=(q.data?.robots||[]).filter((r:Row)=>r.property_id===propertyId),robot=robots.find((r:Row)=>r.id===robotId),operators=(workspace.users||[]).filter((u:Row)=>u.role==='admin'&&u.active);
 const updateInput=(event:Parameters<typeof operatorInput>[1])=>{inputRef.current=operatorInput(inputRef.current,event);setInput(inputRef.current)};
 const stopRef=useRef<(reason:string,release?:boolean)=>Promise<void>>(async()=>{});
 stopRef.current=async(reason,release=false)=>{
  updateInput({type:'stop'});const active=current.current;if(!active)return;
  stopping.current=true;stopCount.current+=1;
  // No browser event is trusted to guarantee delivery: both independent watchdogs remain authoritative.
  try{const result=await controlPost(`/admin/control/sessions/${active.id}/stop`,{reason,release},reason==='exit_manual'||reason==='component_unmount');if(current.current?.id===active.id){generation.current=Math.max(generation.current,result.hold_generation);setLease(result);if(release){current.current=null;setLease(null)}}}
  catch(e){setError(message(e));current.current=null;setLease(null)}finally{stopCount.current-=1;stopping.current=stopCount.current>0}
 };
 useEffect(()=>{const target=selectedRobotId===undefined?(robots.some((r:Row)=>r.id===robotId)?robotId:robots[0]?.id||''):selectedRobotId;if(target!==robotId){void stopRef.current('exit_manual',true);setRobotId(target)}},[propertyId,selectedRobotId,JSON.stringify(robots.map((r:Row)=>r.id)),robotId]);
 useEffect(()=>{if(!operator)setOperator(user?.id||'')},[operator,user?.id]);
 useEffect(()=>{
  const keydown=(e:KeyboardEvent)=>{if(!current.current||!operatingKey(e.key))return;if(editable(e.target))return;
   e.preventDefault();if(stopping.current)return;updateInput({type:'keydown',key:e.key,repeat:e.repeat,editable:false});
   if(e.key==='Escape')void stopRef.current('exit_manual',true);else if(e.key===' ')void stopRef.current('browser_stop');
  };
  const keyup=(e:KeyboardEvent)=>{if(!current.current||!operatingKey(e.key))return;
   // Releasing a key always stops, even if focus moved into a form since keydown.
   if(!editable(e.target))e.preventDefault();updateInput({type:'keyup',key:e.key});void stopRef.current(e.key==='Shift'?'hold_released':'key_release');
  };
  const blur=()=>void stopRef.current('focus_loss'),hidden=()=>{if(document.hidden)void stopRef.current('visibility_loss')},offline=()=>void stopRef.current('connection_loss',true),focus=(e:FocusEvent)=>{if(editable(e.target))void stopRef.current('focus_loss')},leaving=()=>void stopRef.current('exit_manual',true),expired=()=>void stopRef.current('connection_loss',true);
  window.addEventListener('keydown',keydown);window.addEventListener('keyup',keyup);window.addEventListener('blur',blur);window.addEventListener('offline',offline);window.addEventListener('pagehide',leaving);window.addEventListener('auth-logout',leaving);window.addEventListener('auth-expired',expired);document.addEventListener('visibilitychange',hidden);document.addEventListener('focusin',focus);
  return()=>{window.removeEventListener('keydown',keydown);window.removeEventListener('keyup',keyup);window.removeEventListener('blur',blur);window.removeEventListener('offline',offline);window.removeEventListener('pagehide',leaving);window.removeEventListener('auth-logout',leaving);window.removeEventListener('auth-expired',expired);document.removeEventListener('visibilitychange',hidden);document.removeEventListener('focusin',focus);void stopRef.current('component_unmount',true)};
 },[]);
 useEffect(()=>{const timer=setInterval(async()=>{
  const active=current.current;if(!active||inflight.current||stopping.current)return;
  if(document.hidden||!document.hasFocus()||!navigator.onLine){void stopRef.current('connection_loss',true);return}
  inflight.current=true;const velocity=operatorVelocity(inputRef.current,linear,angular),next=++sequence.current;
  try{const result=await controlPost(`/admin/control/sessions/${active.id}/command`,{sequence:next,hold_generation:generation.current,sent_at_ms:Date.now(),hold_enabled:inputRef.current.enabled,linear_mps:velocity.linear,angular_rps:velocity.angular});
   if(current.current?.id===active.id&&!stopping.current&&result.hold_generation>=generation.current){generation.current=result.hold_generation;setLease(result)}
  }catch(e){setError(message(e));void stopRef.current('connection_loss',true)}finally{inflight.current=false}
 },100);return()=>clearInterval(timer)},[linear,angular]);
 useEffect(()=>{if(lease&&robot&&!robot.control_available)void stopRef.current('connection_loss',true)},[robot?.control_available]);
 async function acquire(){if(!robot)return;setBusy(true);setError('');try{const result=await post(`/admin/control/robots/${robot.id}/sessions`);current.current=result;sequence.current=0;generation.current=result.hold_generation;updateInput({type:'stop'});setLease(result)}catch(e){setError(message(e))}finally{setBusy(false)}}
 async function changeGrant(enabled:boolean){if(!robot||!operator)return;setBusy(true);setError('');try{await put(`/admin/control/robots/${robot.id}/grants/${operator}`,{enabled,expires_at:new Date(Date.now()+60*60*1000).toISOString()});await q.refetch()}catch(e){setError(message(e))}finally{setBusy(false)}}
 useEffect(()=>setCameraOpen(false),[robotId]);
 const health=useHardwareHealth(robotId);
 const velocity=operatorVelocity(input,linear,angular),available=!!robot?.control_available,active=!!lease?.active;
 const pointerDirection=(direction:string)=>(e:React.PointerEvent<HTMLButtonElement>)=>{e.preventDefault();if(!active||stopping.current)return;e.currentTarget.setPointerCapture(e.pointerId);updateInput({type:'pointer_direction',direction})};
 const pointerStop=()=>{void stopRef.current('pointer_release')};
 const manualPanel=<section className={`admin-panel rc-manual-panel ${embedded?'rc-embedded':''}`}><div className="admin-panel-heading"><h2>Manual controls</h2><span className="rc-state">{active?'Session owned by you':'No control ownership'}</span></div><p className="muted rc-key-help" title="Release movement keys to stop. Space stops; Escape releases ownership. Form inputs ignore movement keys.">Shift + W/A/S/D or arrow keys · release to stop.</p>
 <div className="button-row"><button className="primary" disabled={busy||!available||active||!!robot?.session?.active} onClick={acquire}>Acquire exclusive control</button><button disabled={!active} onClick={()=>void stopRef.current('exit_manual',true)}>Exit manual control</button></div>
 <div className="rc-pad" aria-label="Directional controls"><button aria-label="Forward" aria-pressed={input.enabled&&input.direction==='forward'} disabled={!active} onPointerDown={pointerDirection('forward')} onPointerUp={pointerStop} onPointerCancel={pointerStop} onLostPointerCapture={pointerStop}><ArrowUp/>Forward</button><button aria-label="Rotate left" aria-pressed={input.enabled&&input.direction==='left'} disabled={!active} onPointerDown={pointerDirection('left')} onPointerUp={pointerStop} onPointerCancel={pointerStop} onLostPointerCapture={pointerStop}><RotateCcw/>Left</button><button className="rc-stop" disabled={!active} onClick={()=>void stopRef.current('browser_stop')}><OctagonX/>Stop request</button><button aria-label="Rotate right" aria-pressed={input.enabled&&input.direction==='right'} disabled={!active} onPointerDown={pointerDirection('right')} onPointerUp={pointerStop} onPointerCancel={pointerStop} onLostPointerCapture={pointerStop}><RotateCw/>Right</button><button aria-label="Reverse" aria-pressed={input.enabled&&input.direction==='reverse'} disabled={!active} onPointerDown={pointerDirection('reverse')} onPointerUp={pointerStop} onPointerCancel={pointerStop} onLostPointerCapture={pointerStop}><ArrowDown/>Reverse</button></div>
 <button className={`rc-enable ${input.enabled?'held':''}`} disabled={!active} onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);updateInput({type:'enable_hold'})}} onPointerUp={pointerStop} onPointerCancel={pointerStop} onLostPointerCapture={pointerStop}>Hold to enable · Shift</button>
 <div className="rc-speeds"><label>Linear limit (m/s)<input type="number" min="0.01" max="0.2" step="0.01" value={linear} disabled={active} onChange={e=>setLinear(Math.min(.2,Math.max(.01,+e.target.value||.1)))}/></label><label>Angular limit (rad/s)<input type="number" min="0.05" max="0.5" step="0.05" value={angular} disabled={active} onChange={e=>setAngular(Math.min(.5,Math.max(.05,+e.target.value||.25)))}/></label></div>
 <details className="rc-controller-details"><summary>Control diagnostics</summary><dl className="rc-velocity"><div><dt>Requested linear speed</dt><dd>{velocity.linear.toFixed(2)} m/s</dd></div><div><dt>Requested angular speed</dt><dd>{velocity.angular.toFixed(2)} rad/s</dd></div><div><dt>Actual robot speed</dt><dd>Unavailable</dd></div><div><dt>Lease remaining</dt><dd>{active?`${Math.ceil(lease?.expires_in_seconds||0)} s`:'No active lease'}</dd></div></dl><p className="small muted">Physical output disabled · controller timeout 250 ms · server timeout 650 ms.</p></details></section>;
 if(embedded)return <div className="rc-embedded-workspace">{error&&<p role="alert" className="form-error">{error}</p>}{q.error&&<p role="alert" className="form-error">{message(q.error)}</p>}<p className="small rc-control-connection">{active?'Control owned by you':'No control ownership'} · {available?'Authorised controller available':robot?.restriction||'Physical control unavailable'}</p>{manualPanel}<details><summary>Operator access</summary><label>Operator<select aria-label="Manual authorised operator" value={operator} onChange={e=>setOperator(e.target.value)}>{operators.map((u:Row)=><option key={u.id} value={u.id}>{u.name}</option>)}</select></label><div className="button-row"><button disabled={busy||!robot||!operator} onClick={()=>changeGrant(true)}>Grant one hour</button><button disabled={busy||!robot||!operator} onClick={()=>changeGrant(false)}>Revoke access</button></div>{robot?.operator_grant&&<p className="small">Your grant: {robot.operator_grant.enabled?'Enabled':'Revoked'} · expires {new Date(robot.operator_grant.expires_at).toLocaleString()}</p>}</details><details><summary>Equipment diagnostics</summary>{robotId&&<><HardwareStatus robotId={robotId}/><LiveSensors key={'sensors-'+robotId} robotId={robotId}/></>}</details></div>;
 return <><PageHead eyebrow="AUTHORISED OPERATOR" title="Robot control" description="Exclusive operator workspace with application stop requests and independent control timeouts."/>
 <Notice tone="safety"><ShieldCheck size={20}/><div><strong>Physical command output is disabled.</strong><p>A browser stop request does not replace a physical emergency stop. Physical emergency-stop status is unknown until a commissioned hardware adapter supplies verified evidence.</p></div></Notice>
 {error&&<Notice tone="error"><span role="alert">{error}</span></Notice>}{q.error&&<Notice tone="error">{message(q.error)}</Notice>}
 <section className="admin-panel rc-toolbar"><label>Robot<select aria-label="Control robot" value={robotId} disabled={active} onChange={e=>setRobotId(e.target.value)}>{!robots.length&&<option value="">No equipment registered</option>}{robots.map((r:Row)=><option value={r.id} key={r.id}>{r.name} · {r.id}</option>)}</select>{robot&&<span className="rc-identity">{robot.name}<br/><span>{robot.id}</span></span>}</label><dl className="rc-status"><div><dt>Operational mode</dt><dd>{active?'Exclusive manual session':robot?.operational_mode==='isolated_manual'?'Isolated adapter ready':'Unavailable'}</dd></div><div><dt>Device health</dt><dd>{health.status}</dd></div><div><dt>Physical emergency stop</dt><dd>Unknown</dd></div><div><dt>Control connection</dt><dd>{active?'Server and controller deadlines enforced':robot?.connection_status==='isolated_adapter'?'Isolated controller only':'Physical control unavailable'}</dd></div></dl></section>
 {!available&&<Notice>{robot?.restriction||'Register equipment for this property to prepare operator configuration.'}</Notice>}
 <div className="rc-layout"><div className="rc-controls-column">{manualPanel}<section className="admin-panel rc-camera-under-controls" aria-label="Robot camera controls"><button className="rc-camera-toggle" aria-expanded={cameraOpen} onClick={()=>setCameraOpen(open=>!open)}>{cameraOpen?'Close camera':'On-demand camera'}</button>{cameraOpen?<LiveCameraViewer key={robotId||'none'} robotId={robotId} robotName={robot?.name}/>:<p className="small muted">Video transmission off. Viewing requires your explicit permission and request.</p>}</section></div>
 <section className="rc-observation"><RobotLiveMapping key={robotId||'none'} workspace={workspace} propertyId={propertyId} robot={robot}/><details className="admin-panel rc-equipment-diagnostics"><summary>Equipment and raw LiDAR diagnostics</summary>{robotId&&<><HardwareStatus robotId={robotId}/><LiveSensors key={'sensors-'+robotId} robotId={robotId}/></>}</details></section></div>
 <NavigationPlanning propertyId={propertyId} robots={robots} administrator/><section className="admin-panel"><h2>Explicit operator authorisation</h2><p className="muted">An administrator account alone cannot acquire control. Grant a property-scoped operator access for one hour. A grant cannot enable a physical adapter or replace commissioning.</p><div className="rc-grants"><label>Authorised operator<select value={operator} onChange={e=>setOperator(e.target.value)}>{operators.map((u:Row)=><option key={u.id} value={u.id}>{u.name} · {u.username||u.id}</option>)}</select>{operators.find((u:Row)=>u.id===operator)&&<span className="rc-identity">{operators.find((u:Row)=>u.id===operator)?.name}<br/><span>{operator}</span></span>}</label><button disabled={busy||!robot||!operator} onClick={()=>changeGrant(true)}>Grant one-hour access</button><button disabled={busy||!robot||!operator} onClick={()=>changeGrant(false)}>Revoke access</button></div>{robot?.operator_grant&&<p className="small">Your grant: {robot.operator_grant.enabled?'Enabled':'Revoked'} · expires {new Date(robot.operator_grant.expires_at).toLocaleString()}</p>}</section></>;
}

export default function RobotControl(props:AdminContext){return <RobotWorkspace {...props}/>;}
