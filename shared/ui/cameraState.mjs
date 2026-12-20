/** Fail closed: timestamps must be recent and not substantially in the future. */
export function cameraTimestampFresh(value,now=Date.now(),maxAge=2500){const at=Date.parse(value);return Number.isFinite(at)&&now-at>=-1000&&now-at<maxAge}
export function cameraMeasuredFPS(previous,current){if(!previous||!current||!Number.isFinite(current.frames)||!Number.isFinite(previous.frames)||current.frames<previous.frames||current.timestamp<=previous.timestamp)return null;return(current.frames-previous.frames)*1000/(current.timestamp-previous.timestamp)}
export function cameraFrameAligned(frame,rtp,live,now=Date.now()){return !!live&&cameraTimestampFresh(frame?.captured_at,now)&&Number.isInteger(frame?.rtp_timestamp)&&frame.rtp_timestamp===rtp}
/** A decoded callback alone proves rendering, not capture freshness. */
export function cameraDecodedFrameFresh(metadata,presentationNow,frame=null,wallNow=Date.now()){
 if(metadata&&metadata.captureTime!==undefined){const captured=metadata.captureTime;if(!Number.isFinite(captured)||captured<0||!Number.isFinite(presentationNow)||captured>presentationNow||presentationNow-captured>=2500)return false;return !frame||cameraTimestampFresh(frame.captured_at,wallNow)}
 return cameraFrameAligned(frame,metadata?.rtpTimestamp,true,wallNow);
}

/** Select only the exact outgoing RTP timestamp in the current publisher boot. */
export function cameraSelectFrame(history,rtp,instance,now=Date.now()){
 if(!Number.isInteger(rtp)||!instance)return null;
 const matches=(history||[]).filter(f=>f.publisher_instance_id===instance&&f.rtp_timestamp===rtp&&f.clock_synchronized===true&&cameraTimestampFresh(f.captured_at,now));
 return matches.length===1?matches[0]:null;
}
export function cameraMergeFrames(history,incoming,instance,now=Date.now()){
 const frames=new Map();for(const f of [...(history||[]),...(incoming||[])])if(f.publisher_instance_id===instance&&cameraTimestampFresh(f.captured_at,now))frames.set(f.cursor,f);
 return [...frames.values()].sort((a,b)=>a.cursor-b.cursor).slice(-90);
}
/** Re-evaluate only the currently displayed decoded frame when metadata arrives. */
export function cameraResolveDisplayedFrame({metadata,presentationNow,receivedAt,history,instance,legacy=null,now=Date.now()}){
 const exact=cameraSelectFrame(history,metadata?.rtpTimestamp,instance,now);
 const frame=exact||(legacy?.clock_synchronized===true&&cameraFrameAligned(legacy,metadata?.rtpTimestamp,true,now)?legacy:null);
 const fresh=Number.isFinite(receivedAt)&&now-receivedAt>=0&&now-receivedAt<2000&&cameraDecodedFrameFresh(metadata,presentationNow,frame,now);
 const capture=metadata?.captureTime;const age=typeof capture==='number'?presentationNow-capture:frame?.clock_synchronized?now-Date.parse(frame.captured_at):undefined;
 return{frame,fresh,latency_ms:fresh&&Number.isFinite(age)&&age>=0&&age<10000?age:undefined};
}
