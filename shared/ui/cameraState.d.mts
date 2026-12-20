export function cameraTimestampFresh(value:unknown,now?:number,maxAge?:number):boolean;
export function cameraMeasuredFPS(previous:{frames:number,timestamp:number}|null,current:{frames:number,timestamp:number}|null):number|null;
export function cameraFrameAligned(frame:Record<string,any>|null,rtp:number|undefined,live:boolean,now?:number):boolean;
export function cameraDecodedFrameFresh(metadata:{captureTime?:number,rtpTimestamp?:number},presentationNow:number,frame?:Record<string,any>|null,wallNow?:number):boolean;

export function cameraSelectFrame(history:Record<string,any>[],rtp:number|undefined,instance:string|undefined,now?:number):Record<string,any>|null;
export function cameraMergeFrames(history:Record<string,any>[],incoming:Record<string,any>[],instance:string|undefined,now?:number):Record<string,any>[];
export function cameraResolveDisplayedFrame(value:{metadata:{captureTime?:number,rtpTimestamp?:number},presentationNow:number,receivedAt:number,history:Record<string,any>[],instance:string|undefined,legacy?:Record<string,any>|null,now?:number}):{frame:Record<string,any>|null,fresh:boolean,latency_ms:number|undefined};
