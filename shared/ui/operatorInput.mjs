/** Deterministic input state: no I/O, robot address, or persistent motion. */
const directions={ArrowUp:'forward',w:'forward',W:'forward',ArrowDown:'reverse',s:'reverse',S:'reverse',ArrowLeft:'left',a:'left',A:'left',ArrowRight:'right',d:'right',D:'right'};
export const operatingKey=key=>key==='Shift'||key===' '||key==='Escape'||key in directions;
export const initialOperatorInput=()=>({enabled:false,direction:null,exit:false});
export function operatorInput(state,event){
 if(['blur','hidden','disconnect','stop','focus_form'].includes(event.type))return initialOperatorInput();
 if(event.type==='exit')return {...initialOperatorInput(),exit:true};
 if(event.type==='enable_hold')return {...state,enabled:true,direction:null};
 if(event.type==='pointer_direction')return {...state,direction:state.enabled?event.direction:null};
 if(event.type==='keyup')return event.key==='Shift'?initialOperatorInput():{...state,direction:null};
 if(event.type!=='keydown'||event.repeat)return state;
 if(event.editable)return initialOperatorInput();
 if(event.key==='Escape')return {...initialOperatorInput(),exit:true};
 if(event.key===' ')return initialOperatorInput();
 if(event.key==='Shift')return {...state,enabled:true,direction:null};
 if(directions[event.key])return {...state,direction:state.enabled?directions[event.key]:null};
 return state;
}
export function operatorVelocity(state,linear=.1,angular=.25){
 if(!state.enabled||!state.direction)return {linear:0,angular:0};
 return {linear:state.direction==='forward'?linear:state.direction==='reverse'?-linear:0,angular:state.direction==='left'?angular:state.direction==='right'?-angular:0};
}
