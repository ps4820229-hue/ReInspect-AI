/** Sensor-coordinate helpers only: no smoothing, inferred returns, auto-fit or map transform. */
export const LIDAR_DEFAULT_RADIUS_M=5;
export const LIDAR_PRESET_RADII_M=Object.freeze([2,5,10,16]);

export function lidarViewingRadius(previous,action){
  const current=Number.isFinite(previous)&&previous>0?previous:LIDAR_DEFAULT_RADIUS_M;
  if(action==='reset')return LIDAR_DEFAULT_RADIUS_M;
  if(action==='in')return Math.max(.5,Math.round(current/1.5*10)/10);
  if(action==='out')return Math.min(32,Math.round(current*1.5*10)/10);
  return typeof action==='number'&&Number.isFinite(action)&&action>=.5&&action<=32?action:current;
}

export function lidarPlotPoints(payload,radius=LIDAR_DEFAULT_RADIUS_M){
  if(!payload||!Array.isArray(payload.ranges_m)||!Number.isFinite(radius)||radius<=0||!Number.isFinite(payload.angle_min_rad)||!Number.isFinite(payload.angle_increment_rad))return [];
  return payload.ranges_m.flatMap((range,index)=>{
    if(typeof range!=='number'||!Number.isFinite(range)||range<=0||Number.isFinite(payload.range_min_m)&&range<payload.range_min_m||Number.isFinite(payload.range_max_m)&&range>payload.range_max_m)return [];
    const angle=payload.angle_min_rad+index*payload.angle_increment_rad;
    const x_m=range*Math.cos(angle),y_m=range*Math.sin(angle);
    return [{index,x_m,y_m,x:100*x_m/radius,y:-100*y_m/radius}];
  });
}

export function lidarScanFresh(scan,elapsedSeconds=0){
  const threshold=scan?.freshness_threshold_seconds;
  return !!scan?.payload&&scan.freshness==='fresh'&&Number.isFinite(threshold)&&threshold>0&&Number.isFinite(elapsedSeconds)&&elapsedSeconds>=0&&
    Number.isFinite(scan.capture_age_seconds)&&scan.capture_age_seconds>=-1&&Math.max(0,scan.capture_age_seconds)+elapsedSeconds<=threshold&&
    Number.isFinite(scan.receipt_age_seconds)&&scan.receipt_age_seconds>=0&&scan.receipt_age_seconds+elapsedSeconds<=threshold;
}

/** Use server-relative heartbeat age plus local elapsed time; never compare the two clocks. */
export function lidarHealthFresh(health,elapsedSeconds=0){
  const evaluated=Date.parse(health?.evaluated_at||''),heartbeat=Date.parse(health?.last_heartbeat_at||'');
  const threshold=health?.health_freshness_threshold_seconds;
  const age=(evaluated-heartbeat)/1000;
  return health?.health_freshness==='fresh'&&Number.isFinite(age)&&age>=-30&&Number.isFinite(threshold)&&threshold>0&&
    Number.isFinite(elapsedSeconds)&&elapsedSeconds>=0&&Math.max(0,age)+elapsedSeconds<=threshold;
}

export function lidarShouldRequestRaw({session,visible,online,authorized,now,deadline}){
  return !!session&&visible===true&&online===true&&authorized===true&&Number.isFinite(deadline)&&Number.isFinite(now)&&now<deadline;
}

/** Distinct source packets received by this browser, not publisher or ingestion frequency. */
export function lidarReceptionRate(receipts,now,windowMs=10000){
  const samples=receipts.filter(value=>Number.isFinite(value)&&value<=now&&now-value<=windowMs);
  if(samples.length<2||samples.at(-1)<=samples[0]||now-samples.at(-1)>3000)return null;
  return (samples.length-1)*1000/(samples.at(-1)-samples[0]);
}
