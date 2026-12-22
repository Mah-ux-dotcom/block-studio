import { NextResponse } from "next/server";
import { basesDir } from "@/lib/integrations/blenderDriver";
import { readIntegrationSettings } from "@/lib/integrations/settings";
import { libraryFolders, listLibrary } from "@/lib/characters/library";
export const runtime="nodejs";
/** Ready-made characters: the bases folder and the Blender asset library folders from the Blender settings. */
export async function GET(){
 const settings=await readIntegrationSettings();
 const folders=[{dir:basesDir(),label:"Bases"},...libraryFolders(String(settings.blender.options?.assetLibraries||"")).map(d=>({dir:d,label:d}))];
 return NextResponse.json({characters:await listLibrary(folders),folders:folders.map(f=>f.dir)});
}
