export type OperatorInput={enabled:boolean,direction:string|null,exit:boolean};
export function operatingKey(key:string):boolean;
export function initialOperatorInput():OperatorInput;
export function operatorInput(state:OperatorInput,event:{type:string,key?:string,repeat?:boolean,editable?:boolean,direction?:string}):OperatorInput;
export function operatorVelocity(state:OperatorInput,linear?:number,angular?:number):{linear:number,angular:number};
