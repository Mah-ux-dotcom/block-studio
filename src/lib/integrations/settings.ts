import fs from "node:fs/promises";
import path from "node:path";
import { DEFAULT_INTEGRATIONS } from "./catalog";
import type { IntegrationId } from "../types";
const ROOT=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"));
const FILE=path.join(ROOT,"settings.json");
export async function readIntegrationSettings(){try{const raw=JSON.parse(await fs.readFile(FILE,"utf8"));return {...DEFAULT_INTEGRATIONS,...(raw.integrations||{})};}catch(e){if((e as NodeJS.ErrnoException).code!=="ENOENT")throw e;return DEFAULT_INTEGRATIONS;}}
export async function writeIntegrationSettings(value:Record<IntegrationId,{id:IntegrationId;enabled:boolean;executablePath:string}>){await fs.mkdir(ROOT,{recursive:true});let current:any={};try{current=JSON.parse(await fs.readFile(FILE,"utf8"));}catch{}const temp=FILE+".tmp";await fs.writeFile(temp,JSON.stringify({...current,integrations:value},null,2),"utf8");await fs.rename(temp,FILE);return value;}
