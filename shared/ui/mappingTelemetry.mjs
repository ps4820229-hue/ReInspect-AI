/** Pure defensive projection for future read-only mapping transport. No commands. */
const finite=v=>typeof v==='number'&&Number.isFinite(v);
export function mappingOverlay(map,stream,robotId,now=Date.now()){
 const empty={scan:[],pose:null,footprint:[],grid:null,reason:'Verified, fresh map-frame telemetry is unavailable.'};
 if(!map||!stream||!robotId||stream.robot_id!==robotId||stream.frame_alignment!=='verified'||!['physical','recorded'].includes(stream.source)||['property_id','floor_id','map_id','map_revision'].some(k=>stream[k]!==map[k]))return empty;
 const proof=stream.frame_alignment_proof,transformTime=Date.parse(proof?.transform_captured_at);
 if(!proof?.evidence_id||proof.map_frame!=='map'||proof.base_frame!=='base_link'||!proof.odom_frame||!proof.sensor_frame||!/[zZ]|[+-]\d\d:\d\d$/.test(proof.transform_captured_at||'')||!Number.isFinite(transformTime)||now-transformTime < -5000||now-transformTime>15000)return empty;
 const scope=['property_id','floor_id','map_id','map_revision'];
 function valid(e){if(!e||( ['physical','recorded'].includes(stream.source)&&e.source!==stream.source)||!/[zZ]|[+-]\d\d:\d\d$/.test(e.captured_at||'')||!/[zZ]|[+-]\d\d:\d\d$/.test(e.received_at||'')||!['physical','recorded'].includes(e.source)||e.frame_id!=='map'||e.freshness!=='fresh'||e.connected!==true||!e.data||scope.some(k=>e[k]!==map[k]))return false;const capture=Date.parse(e.captured_at),receive=Date.parse(e.received_at);return Number.isFinite(capture)&&Number.isFinite(receive)&&capture<=receive+5000&&now-capture>=-5000&&now-capture<=15000&&now-receive>=-5000&&now-receive<=15000}
 const o=map.origin;if(!Array.isArray(o)||o.length!==3||!o.every(finite)||!finite(map.resolution)||map.resolution<=0||!Number.isInteger(map.width)||!Number.isInteger(map.height))return empty;
 const project=(x,y)=>{const dx=x-o[0],dy=y-o[1],c=Math.cos(o[2]),s=Math.sin(o[2]);return {x:(c*dx+s*dy)/map.resolution,y:map.height-(-s*dx+c*dy)/map.resolution}};
 let scan=[],pose=null,footprint=[],grid=null;
 if(valid(stream.map)){const d=stream.map.data;if(d.width===map.width&&d.height===map.height&&d.resolution===map.resolution&&Array.isArray(d.origin)&&d.origin.length===3&&d.origin.every((n,i)=>n===o[i])&&Array.isArray(d.cells)&&d.cells.length===map.width*map.height&&d.cells.length<=1000000&&d.cells.every(c=>c===-1||c===0||c===100))grid=d}
 if(valid(stream.scan)){
  const d=stream.scan.data;
  if(Array.isArray(d.sensor_origin)&&d.sensor_origin.length===3&&d.sensor_origin.every(finite)&&Array.isArray(d.ranges)&&d.ranges.length<=20000&&[d.angle_min,d.angle_max,d.angle_increment,d.range_min,d.range_max].every(finite)&&d.angle_increment>0&&d.range_min>=0&&d.range_max>d.range_min&&Math.abs((d.angle_max-d.angle_min)/d.angle_increment-(d.ranges.length-1))<=.51){
   const [x,y,yaw]=d.sensor_origin;
   scan=d.ranges.flatMap((r,i)=>finite(r)&&r>=d.range_min&&r<=d.range_max?[project(x+r*Math.cos(yaw+d.angle_min+i*d.angle_increment),y+r*Math.sin(yaw+d.angle_min+i*d.angle_increment))]:[]);
  }
 }
 if(valid(stream.pose)){
  const d=stream.pose.data;
  if([d.x,d.y,d.yaw].every(finite)&&Math.abs(d.yaw)<=Math.PI&&d.localization==='localized'){
   pose={...project(d.x,d.y),yaw:d.yaw-o[2],source:stream.pose.source};
   const f=stream.footprint;
   if(f?.verified===true&&f.robot_id===robotId&&f.frame_id==='base_link'&&Array.isArray(f.vertices)&&f.vertices.length>=3&&f.vertices.length<=64&&f.vertices.every(v=>Array.isArray(v)&&v.length===2&&v.every(finite)&&v.every(n=>Math.abs(n)<=20))){const c=Math.cos(d.yaw),s=Math.sin(d.yaw);footprint=f.vertices.map(([x,y])=>project(d.x+c*x-s*y,d.y+s*x+c*y))}
  }
 }
 return {scan,pose,footprint,grid,reason:scan.length||pose?'Fresh verified telemetry':'Verified, fresh map-frame telemetry is unavailable.'};
}
