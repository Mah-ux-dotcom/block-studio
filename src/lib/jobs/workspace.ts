import fs from "node:fs/promises";
import path from "node:path";

/** Every job gets its own folder; steps of one job share files through it. */
export const dataRoot=()=>path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"));
export function jobWorkspace(jobId:string){
 if(!/^[a-f0-9-]{36}$/i.test(jobId))throw new Error("Invalid job id.");
 return path.join(dataRoot(),"workspace",jobId);
}
export async function ensureDir(dir:string){await fs.mkdir(dir,{recursive:true});return dir;}
/** Resolve a relative path and refuse anything that escapes the base folder. */
export function inside(base:string,rel:string){
 const target=path.resolve(base,rel);
 if(target!==base&&!target.startsWith(base+path.sep))throw new Error("Path escapes the job workspace: "+rel);
 return target;
}
export async function exists(p:string){try{await fs.access(p);return true;}catch{return false;}}
export async function readJson<T>(p:string):Promise<T>{return JSON.parse(await fs.readFile(p,"utf8")) as T;}
export async function writeJson(p:string,value:unknown){await fs.mkdir(path.dirname(p),{recursive:true});const tmp=p+".tmp";await fs.writeFile(tmp,JSON.stringify(value,null,2),"utf8");await fs.rename(tmp,p);}
