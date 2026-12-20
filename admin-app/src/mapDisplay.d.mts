export type Bounds={left:number,top:number,right:number,bottom:number};
export const OCCUPANCY_COLORS:Readonly<Record<'free'|'occupied'|'unknown',readonly number[]>>;
export function occupancyColor(cell:number,probabilities?:boolean):readonly number[];
export function exploredBounds(cells:unknown,width:number,height:number,probabilities?:boolean):Bounds|null;
export function exploredZoom(bounds:Bounds|null,width:number,height:number,frameWidth:number,frameHeight:number):number;
export function selectionFromDrag(start:{col:number,row:number},end:{col:number,row:number},projection:{toWorld:(point:{x:number,y:number})=>{x:number,y:number}},defaultYaw?:number):{x:number,y:number,yaw:number}|null;
