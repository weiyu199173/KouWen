const {Rig,render,clips}=require('./model.js').KWLight,fs=require('fs');
const path=[['flip',2.9],['barrel',2.55],['tumble',3.8],['idle',1.7],['listen',1.8],['think',2.8],['rethink',.95],['act',3.4],['stop',.9],['hold',.8],['wake',1.15],['idle',1.6]];
let r=new Rig('flip');
const {once}=require('events');
(async()=>{for(const [key,duration] of path){
 r.set(key);
 for(let i=0;i<Math.round(duration*30);i++){
 r.input.x=Math.sin(i*.11);
 let p=r.step(1/30);
 const data=Buffer.from(render(500,400,p));
 for(let j=0;j<data.length;j+=4){const red=data[j],a=data[j+3]/255;data[j]=data[j+2]*a;data[j+1]*=a;data[j+2]=red*a}
 if(!process.stdout.write(Buffer.concat([Buffer.from([Object.keys(clips).indexOf(key)]),data])))await once(process.stdout,'drain');
 }
}})()
