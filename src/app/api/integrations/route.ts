import { NextResponse } from "next/server";
import { INTEGRATIONS, testIntegration, enabledForMode } from "@/lib/integrations/catalog";
import { readIntegrationSettings, writeIntegrationSettings } from "@/lib/integrations/settings";
import type { IntegrationId, WorkspaceMode } from "@/lib/types";
export const runtime="nodejs";
export async function GET(){const settings=await readIntegrationSettings();return NextResponse.json({definitions:INTEGRATIONS,settings});}
export async function POST(req:Request){try{const body=await req.json();if(body.action==="test"){const id=body.id as IntegrationId;const settings=await readIntegrationSettings();if(!settings[id])return NextResponse.json({error:"Unknown integration."},{status:400});return NextResponse.json({result:testIntegration(id,body.path??settings[id].executablePath)});}
if(body.action==="save"){const incoming=body.settings as Record<string,any>;const next=await readIntegrationSettings();for(const def of INTEGRATIONS){const value=incoming?.[def.id];if(value){next[def.id]={id:def.id,enabled:value.enabled===true,executablePath:String(value.executablePath??"").slice(0,1000)};}}return NextResponse.json({settings:await writeIntegrationSettings(next)});}
if(body.action==="allowed"){const mode=body.mode as WorkspaceMode;const settings=await readIntegrationSettings();return NextResponse.json({enabled:Object.values(settings).filter(x=>x.enabled&&enabledForMode(x.id,mode)).map(x=>x.id)});}
return NextResponse.json({error:"Unknown action."},{status:400});}catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Integration request failed."},{status:500});}}
