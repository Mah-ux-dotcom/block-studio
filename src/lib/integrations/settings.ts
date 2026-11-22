import fs from "node:fs/promises";
import path from "node:path";
import { DEFAULT_INTEGRATIONS } from "./catalog";
import type { IntegrationConfig, IntegrationId } from "../types";
export type IntegrationSettings = Record<IntegrationId, IntegrationConfig>;
const ROOT=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"));
const FILE=path.join(ROOT,"settings.json");
export async function readIntegrationSettings():Promise<IntegrationSettings>{
 try{const raw=JSON.parse(await fs.readFile(FILE,"utf8"));return {...DEFAULT_INTEGRATIONS,...(raw.integrations||{})} as IntegrationSettings;}
 catch(e){if((e as NodeJS.ErrnoException).code!=="ENOENT")throw e;return DEFAULT_INTEGRATIONS;}
}
export async function writeIntegrationSettings(value:IntegrationSettings):Promise<IntegrationSettings>{
 await fs.mkdir(ROOT,{recursive:true});let current:Record<string,unknown>={};
 try{current=JSON.parse(await fs.readFile(FILE,"utf8")) as Record<string,unknown>;}catch(e){if((e as NodeJS.ErrnoException).code!=="ENOENT")throw e;}
 const temp=FILE+".tmp";await fs.writeFile(temp,JSON.stringify({...current,integrations:value},null,2),"utf8");await fs.rename(temp,FILE);return value;
}
