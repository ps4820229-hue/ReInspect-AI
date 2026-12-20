import React,{useId} from 'react';
import OrbitSelectCore from './OrbitSelectCore';
/** Native-select compatible facade around the original ORBIT portaled dropdown. */
export default function OrbitSelect({value,onChange,children,searchable=false,...props}:React.SelectHTMLAttributes<HTMLSelectElement>&{searchable?:boolean}){
 const uid=useId();
 return <OrbitSelectCore id={props.id||uid} name={props.name} value={value as string|number} disabled={props.disabled} required={props.required} className={props.className} aria-label={props['aria-label']} aria-labelledby={props['aria-labelledby']} searchable={searchable} onValueChange={v=>onChange?.({target:{value:v},currentTarget:{value:v}} as React.ChangeEvent<HTMLSelectElement>)}>{children}</OrbitSelectCore>
}
