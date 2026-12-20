import React,{createContext,useContext} from 'react';import {Row} from '../../shared/ui/api';
export type Select=(kind:string,row?:Row)=>void;
export const DataContext=createContext<{data:Row,select:Select,act:(fn:()=>Promise<any>,message?:string)=>Promise<boolean>}>({data:{},select:()=>{},act:async()=>false});
export const useData=()=>useContext(DataContext);
