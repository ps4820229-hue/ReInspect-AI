export const LIDAR_DEFAULT_RADIUS_M:number;
export const LIDAR_PRESET_RADII_M:readonly number[];
export function lidarViewingRadius(previous:number,action:number|'reset'|'in'|'out'):number;
export function lidarPlotPoints(payload:Record<string,any>|null|undefined,radius?:number):{index:number,x_m:number,y_m:number,x:number,y:number}[];
export function lidarScanFresh(scan:Record<string,any>|null|undefined,elapsedSeconds?:number):boolean;
export function lidarHealthFresh(health:Record<string,any>|null|undefined,elapsedSeconds?:number):boolean;
export function lidarShouldRequestRaw(value:{session:unknown,visible:boolean,online:boolean,authorized:boolean,now:number,deadline:number}):boolean;
export function lidarReceptionRate(receipts:number[],now:number,windowMs?:number):number|null;
