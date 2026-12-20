import React,{useEffect,useState} from 'react';
import {ArrowDown,ArrowUp,ArrowUpDown,Columns3,List,MapPin,Search} from 'lucide-react';
import {Row,EvidenceImage,date,human,short} from '../../shared/ui/api';
import {Badge,Empty} from '../../shared/ui/components';
import OrbitSelect from '../../shared/ui/OrbitSelect';
import {PageTitle} from './Pages';
import {useData} from './context';
import './tables-edition.css';

const workflowLabels:Record<string,string>={all:'All requests',new:'New',review:'Under review',assigned:'Assigned',progress:'In progress',verification:'Awaiting verification',resolved:'Resolved',rejected:'Rejected'};
/** Only a manager-confirmed CLOSED ticket is resolved; VERIFIED still needs a decision. */
function complaintWorkflow(c:Row,t?:Row):string {
  if(c.status==='rejected'||t?.status==='REJECTED')return 'rejected';
  if(t?.status==='CLOSED')return 'resolved';
  if(['AWAITING_VERIFICATION','VERIFYING','VERIFIED','HUMAN_REVIEW'].includes(t?.status))return 'verification';
  if(['IN_PROGRESS','REOPENED'].includes(t?.status))return 'progress';
  if(t?.status==='ASSIGNED')return 'assigned';
  if(t?.status==='UNDER_REVIEW'||c.status==='reviewed')return 'review';
  return 'new';
}
function sourceInfo(t:Row):{kind:string,label:string,detail:string} {
  if(t.source==='resident')return {kind:'resident',label:'Resident',detail:'Resident complaint'};
  if(['simulated','recorded','live','ai'].includes(t.source))return {kind:'ai',label:'AI inspection',detail:t.source==='simulated'?'Simulated observation':t.source==='recorded'?'Recorded observation':human(t.source)};
  if(['manual','manager'].includes(t.source))return {kind:'manual',label:'Manual',detail:'Manager recorded'};
  return {kind:t.source||'unknown',label:human(t.source),detail:'Recorded source'};
}
const priorityRank:Record<string,number>={low:0,normal:1,high:2,urgent:3};
type SortState={key:string,direction:'asc'|'desc'};
function SortHeading({label,field,sort,onSort}:{label:string,field:string,sort:SortState,onSort:(field:string)=>void}) {
  const Icon=sort.key===field?(sort.direction==='asc'?ArrowUp:ArrowDown):ArrowUpDown;
  return <th aria-sort={sort.key===field?(sort.direction==='asc'?'ascending':'descending'):'none'}><button type="button" className="te-sort" onClick={()=>onSort(field)}>{label}<Icon size={13}/></button></th>;
}
const compare=(a:any,b:any)=>typeof a==='number'&&typeof b==='number'?a-b:String(a||'').localeCompare(String(b||''),undefined,{numeric:true,sensitivity:'base'});

export function ComplaintsEdition() {
  const {data,select}=useData();
  const [query,setQuery]=useState(''),[category,setCategory]=useState('all'),[building,setBuilding]=useState('all'),[floor,setFloor]=useState('all'),[workflow,setWorkflow]=useState('all');
  const [sort,setSort]=useState<SortState>({key:'created_at',direction:'desc'});
  const tickets=new Map<string,Row>(data.tickets.map((t:Row)=>[t.id,t]));
  const categories=Array.from(new Set<string>([...data.config.categories,...data.complaints.map((c:Row)=>c.category)]));
  const scoped=data.complaints.filter((c:Row)=>{
    const t=tickets.get(c.ticket_id),resident=data.users.find((u:Row)=>u.id===c.resident_id);
    return (category==='all'||c.category===category)&&(building==='all'||t?.building_id===building)&&(floor==='all'||t?.floor_id===floor)&&[c.id,c.description,c.category,human(c.category),t?.location,t?.id,resident?.name,resident?.email].join(' ').toLowerCase().includes(query.trim().toLowerCase());
  });
  const counts=Object.fromEntries(Object.keys(workflowLabels).map(key=>[key,key==='all'?scoped.length:scoped.filter((c:Row)=>complaintWorkflow(c,tickets.get(c.ticket_id))===key).length]));
  const filtered=scoped.filter((c:Row)=>workflow==='all'||complaintWorkflow(c,tickets.get(c.ticket_id))===workflow).sort((a:Row,b:Row)=>{
    const ta=tickets.get(a.ticket_id),tb=tickets.get(b.ticket_id);
    const value=(c:Row,t?:Row)=>sort.key==='priority'?priorityRank[t?.priority]??-1:sort.key==='workflow'?workflowLabels[complaintWorkflow(c,t)]:sort.key==='location'?t?.location:c[sort.key];
    return compare(value(a,ta),value(b,tb))*(sort.direction==='asc'?1:-1);
  });
  const onSort=(key:string)=>setSort(previous=>({key,direction:previous.key===key&&previous.direction==='asc'?'desc':'asc'}));
  const reset=()=>{setQuery('');setCategory('all');setBuilding('all');setFloor('all');setWorkflow('all')};
  const activeFilters=!!query||category!=='all'||building!=='all'||floor!=='all'||workflow!=='all';
  return <div className="tables-edition"><PageTitle title="Resident complaints" description={data.config.properties[0]?.name}/>
    <section className="panel">
      <div className="te-workflow-tabs" aria-label="Filter complaints by workflow">{Object.entries(workflowLabels).map(([key,label])=><button type="button" key={key} className={workflow===key?'active':''} aria-pressed={workflow===key} onClick={()=>setWorkflow(key)}>{label}<span>{counts[key]}</span></button>)}</div>
      <div className="te-filters te-complaint-filters">
        <label className="te-search"><span>Search requests</span><div><Search size={17}/><input type="search" aria-label="Search resident complaints" placeholder="Reference, concern, resident or location" value={query} onChange={e=>setQuery(e.target.value)}/></div></label>
        <label>Category<OrbitSelect value={category} onChange={e=>setCategory(e.target.value)}><option value="all">All categories</option>{categories.map(c=><option key={c} value={c}>{human(c)}</option>)}</OrbitSelect></label>
        <label>Building<OrbitSelect value={building} onChange={e=>{setBuilding(e.target.value);setFloor('all')}}><option value="all">All buildings</option>{data.config.buildings.map((b:Row)=><option key={b.id} value={b.id}>{b.name}</option>)}</OrbitSelect></label>
        <label>Floor<OrbitSelect value={floor} onChange={e=>setFloor(e.target.value)}><option value="all">All floors</option>{data.config.floors.filter((f:Row)=>building==='all'||f.building_id===building).map((f:Row)=><option key={f.id} value={f.id}>{f.name}</option>)}</OrbitSelect></label>
      </div>
      <div className="te-results"><span>{filtered.length} {filtered.length===1?'request':'requests'}{activeFilters?' match your filters':''}</span>{activeFilters&&<button type="button" className="text-link" onClick={reset}>Clear filters</button>}</div>
      {filtered.length?<div className="te-table-scroll"><table className="te-complaints-table"><thead><tr><th>Request / resident</th><th>Concern / evidence</th><SortHeading label="Location" field="location" {...{sort,onSort}}/><SortHeading label="Priority" field="priority" {...{sort,onSort}}/><SortHeading label="Workflow" field="workflow" {...{sort,onSort}}/><SortHeading label="Submitted" field="created_at" {...{sort,onSort}}/><th><span className="sr-only">Actions</span></th></tr></thead><tbody>{filtered.map((c:Row)=>{
        const t=tickets.get(c.ticket_id),stage=complaintWorkflow(c,t),resident=data.users.find((u:Row)=>u.id===c.resident_id);
        return <tr key={c.id}><td><button className="table-link mono" onClick={()=>select('complaint',c)}>RQ-{short(c.id)}</button><small>{resident?.name||'Resident'}</small>{t&&<button className="te-related-link" onClick={()=>select('ticket',t)}>Work order TK-{short(t.id)}</button>}</td><td><div className="te-evidence-cell">{c.evidence_id&&<button type="button" className="te-photo-button" aria-label={`Review photograph for request ${short(c.id)}`} onClick={()=>select('complaint',c)}><EvidenceImage id={c.evidence_id} alt="Resident photograph"/></button>}<div><strong>{human(c.category)}</strong><small className="te-description" title={c.description}>{c.description}</small></div></div></td><td>{t?.location||data.config.checkpoints.find((cp:Row)=>cp.id===c.checkpoint_id)?.name||'Location unavailable'}<small>{t?.floor_name}</small></td><td>{t?.priority?<Badge status={t.priority}/>:<span className="muted">Not set</span>}</td><td><Badge status={stage==='resolved'?'CLOSED':stage==='rejected'?'REJECTED':t?.status||'REPORTED'}>{workflowLabels[stage]}</Badge>{['REOPENED','HUMAN_REVIEW','VERIFIED'].includes(t?.status)&&<small>{human(t?.status)}</small>}</td><td className="te-time">{date(c.created_at)}</td><td><button className="small-button" onClick={()=>select('complaint',c)}>Review request</button></td></tr>;
      })}</tbody></table></div>:<Empty title={activeFilters?'No requests match these filters':'No resident requests yet'}>{activeFilters?'Adjust the search or clear your filters to see other requests.':'Resident reports appear here for review. Reports never dispatch a robot automatically.'}</Empty>}
    </section><p className="te-note">Workflow follows the linked work order. Resolution requires manager-confirmed closure; reviewed complaints remain open until the maintenance process is complete.</p>
  </div>;
}

const statuses=['REPORTED','UNDER_REVIEW','ASSIGNED','IN_PROGRESS','REOPENED','AWAITING_VERIFICATION','VERIFYING','VERIFIED','HUMAN_REVIEW','CLOSED','REJECTED'];
const kanbanColumns=[{name:'Reported',states:['REPORTED','UNDER_REVIEW']},{name:'In progress',states:['ASSIGNED','IN_PROGRESS','REOPENED']},{name:'Verification',states:['AWAITING_VERIFICATION','VERIFYING','VERIFIED','HUMAN_REVIEW']},{name:'Closed',states:['CLOSED','REJECTED']}];
export function WorkOrdersEdition({search=''}:{search?:string}) {
  const {data,select}=useData();
  const [query,setQuery]=useState(search),[status,setStatus]=useState('all'),[priority,setPriority]=useState('all'),[source,setSource]=useState('all'),[view,setView]=useState('table');
  const [sort,setSort]=useState<SortState>({key:'updated_at',direction:'desc'});
  useEffect(()=>setQuery(search),[search]);
  const sourceOptions=Array.from(new Map<string,string>([['resident','Resident'],['ai','AI inspection'],['manual','Manual'],...data.tickets.map((t:Row)=>{const info=sourceInfo(t);return [info.kind,info.label] as [string,string]})]).entries());
  const filtered=data.tickets.filter((t:Row)=>(status==='all'||t.status===status)&&(priority==='all'||t.priority===priority)&&(source==='all'||sourceInfo(t).kind===source)&&[t.id,t.title,t.category,human(t.category),t.location,t.floor_name,t.technician_name,sourceInfo(t).label].join(' ').toLowerCase().includes(query.trim().toLowerCase())).sort((a:Row,b:Row)=>{
    const value=(t:Row)=>sort.key==='priority'?priorityRank[t.priority]??-1:sort.key==='source'?sourceInfo(t).label:t[sort.key];
    return compare(value(a),value(b))*(sort.direction==='asc'?1:-1);
  });
  const onSort=(key:string)=>setSort(previous=>({key,direction:previous.key===key&&previous.direction==='asc'?'desc':'asc'}));
  const activeFilters=!!query||status!=='all'||priority!=='all'||source!=='all';
  const reset=()=>{setQuery('');setStatus('all');setPriority('all');setSource('all')};
  return <div className="tables-edition"><PageTitle title="Maintenance work orders" description={data.config.properties[0]?.name}/><section className="panel">
    <div className="te-filters te-order-filters"><label className="te-search"><span>Search work orders</span><div><Search size={17}/><input type="search" aria-label="Search work orders" placeholder="Reference, issue, location or technician" value={query} onChange={e=>setQuery(e.target.value)}/></div></label><label>Status<OrbitSelect value={status} onChange={e=>setStatus(e.target.value)}><option value="all">All statuses</option>{statuses.map(s=><option key={s} value={s}>{human(s)}</option>)}</OrbitSelect></label><label>Priority<OrbitSelect value={priority} onChange={e=>setPriority(e.target.value)}><option value="all">All priorities</option>{['urgent','high','normal','low'].map(p=><option key={p} value={p}>{human(p)}</option>)}</OrbitSelect></label><label>Source<OrbitSelect value={source} onChange={e=>setSource(e.target.value)}><option value="all">All sources</option>{sourceOptions.map(([key,label])=><option key={key} value={key}>{label}</option>)}</OrbitSelect></label></div>
    <div className="te-results"><span>{filtered.length} {filtered.length===1?'work order':'work orders'}{activeFilters?' match your filters':''}</span><div>{activeFilters&&<button type="button" className="text-link" onClick={reset}>Clear filters</button>}<div className="segmented" aria-label="Work order view"><button type="button" aria-label="Table view" aria-pressed={view==='table'} className={view==='table'?'active':''} onClick={()=>setView('table')}><List size={18}/></button><button type="button" aria-label="Kanban view" aria-pressed={view==='kanban'} className={view==='kanban'?'active':''} onClick={()=>setView('kanban')}><Columns3 size={18}/></button></div></div></div>
    {!filtered.length?<Empty title={activeFilters?'No work orders match these filters':'No maintenance work orders yet'}>{activeFilters?'Adjust or clear your filters to see other work orders.':'Resident complaints and inspection observations create work orders. Open a work order to assign a technician, request inspection or record a repair.'}</Empty>:view==='table'?<div className="te-table-scroll"><table className="te-orders-table"><thead><tr><SortHeading label="Work order / issue" field="title" {...{sort,onSort}}/><SortHeading label="Location" field="location" {...{sort,onSort}}/><SortHeading label="Source" field="source" {...{sort,onSort}}/><SortHeading label="Priority" field="priority" {...{sort,onSort}}/><SortHeading label="Assigned technician" field="technician_name" {...{sort,onSort}}/><SortHeading label="Status" field="status" {...{sort,onSort}}/><SortHeading label="Updated" field="updated_at" {...{sort,onSort}}/><th><span className="sr-only">Actions</span></th></tr></thead><tbody>{filtered.map((t:Row)=>{
      const origin=sourceInfo(t);return <tr key={t.id}><td><button className="table-link mono" onClick={()=>select('ticket',t)}>TK-{short(t.id)}</button><strong className="te-issue-title">{t.title}</strong></td><td>{t.location}<small>{t.floor_name}</small></td><td>{origin.label}<small>{origin.detail}</small></td><td><Badge status={t.priority}/></td><td>{t.technician_name||<span className="muted">Unassigned</span>}</td><td><Badge status={t.status}/></td><td className="te-time">{date(t.updated_at)}</td><td><button className="small-button" onClick={()=>select('ticket',t)}>{['REPORTED','UNDER_REVIEW','REOPENED'].includes(t.status)&&!t.technician_name?'Review & assign':'Open work order'}</button></td></tr>;
    })}</tbody></table></div>:<div className="te-kanban">{kanbanColumns.map(col=>{const rows=filtered.filter((t:Row)=>col.states.includes(t.status));return <section key={col.name}><header><h2>{col.name}</h2><span>{rows.length}</span></header>{rows.length?rows.map((t:Row)=><button type="button" className="te-kanban-ticket" key={t.id} onClick={()=>select('ticket',t)}><span className="between"><small className="mono">TK-{short(t.id)}</small><Badge status={t.priority}/></span><strong>{t.title}</strong><span className="te-kanban-location"><MapPin size={14}/>{t.location}</span><Badge status={t.status}/><span className="te-kanban-footer">{t.technician_name||'Unassigned'}<small>{sourceInfo(t).label}</small></span></button>):<p>No matching work orders</p>}</section>})}</div>}
  </section></div>;
}
