"use client";
import { useState } from "react";
/** Shared bits for the workflow pages. */
export const fileUrl=(p:string)=>"/api/files?path="+encodeURIComponent(p);
export function PageShell({kicker,title,intro,children}:{kicker:string;title:string;intro:string;children:React.ReactNode}){
 return <main className="min-h-screen bg-ink-950 px-6 py-8 text-mist-100"><div className="mx-auto max-w-5xl"><a href="/" className="text-sm text-monitor">← Back to Production Desk</a>
  <p className="mt-7 font-mono text-xs uppercase tracking-widest text-monitor">{kicker}</p><h1 className="mt-2 text-3xl font-semibold">{title}</h1>
  <p className="mt-2 max-w-3xl text-sm leading-6 text-mist-500">{intro}</p>{children}</div></main>;
}
export const card="rounded-lg border border-ink-700 bg-ink-900 p-5";
export const input="mt-1 w-full rounded border border-ink-600 bg-ink-950 p-2 text-sm text-mist-100";
export const label="block text-xs text-mist-500";
export const primary="rounded bg-monitor px-5 py-3 text-sm font-bold text-ink-950 disabled:opacity-40";
export interface DirectStep{action:string;title?:string;params?:Record<string,unknown>;requiresApproval?:boolean}
/** Post explicit steps to /api/jobs/direct; the job waits for approval in the queue. */
export function useJobLauncher(){
 const [busy,setBusy]=useState(false),[message,setMessage]=useState("");
 async function launch(body:{mode:string;quality:string;summary:string;prompt?:string;steps:DirectStep[]}){
  setBusy(true);setMessage("");
  try{const r=await fetch("/api/jobs/direct",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const d=await r.json();if(!r.ok)throw new Error(d.error);
   setMessage("Job created ("+d.job.plan.steps.length+" steps). Nothing has run yet: approve it in the Production Desk → Job queue.");return d.job;}
  catch(e){setMessage(e instanceof Error?e.message:String(e));return null;}finally{setBusy(false);}
 }
 return {busy,message,setMessage,launch};
}
export function Notice({text}:{text:string}){return text?<div role="status" className="mt-5 rounded border border-ink-600 bg-ink-800 p-3 text-sm">{text} {text.startsWith("Job created")&&<a href="/?tab=queue" className="text-monitor underline">Open job queue</a>}</div>:null;}
export function QualitySelect({value,onChange}:{value:string;onChange:(v:string)=>void}){
 return <label className={label}>Quality<select value={value} onChange={e=>onChange(e.target.value)} className={input}>{["draft","standard","high","maximum"].map(q=><option key={q}>{q}</option>)}</select></label>;
}
