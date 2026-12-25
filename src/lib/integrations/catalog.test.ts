import test from "node:test";
import assert from "node:assert/strict";
import { allowedIntegrations, enabledForMode, testIntegration } from "./catalog";

test("Manga and Manhwa modes exclude Roblox Studio and Piper",()=>{
 for(const mode of ["manga","manhwa"] as const){
  assert.equal(enabledForMode("robloxStudio",mode),false);
  assert.equal(enabledForMode("piper",mode),false);
  assert.equal(enabledForMode("blender",mode),true);
  assert.equal(enabledForMode("krita",mode),true);
 }
});
test("Roblox mode excludes Clip Studio but uses Krita for the cover",()=>{
 assert.equal(enabledForMode("clipStudioPaint","roblox"),false);
 assert.equal(enabledForMode("krita","roblox"),true);
 assert.equal(enabledForMode("robloxStudio","roblox"),true);
});
test("Custom mode permits each studio to be individually selected",()=>{
 for(const id of ["blender","robloxStudio","clipStudioPaint","procreate","krita","piper","ffmpeg"] as const)assert.equal(enabledForMode(id,"custom"),true);
});
test("MCP launcher test refuses to claim a connection when no path is configured",()=>{
 const result=testIntegration("robloxStudio","");
 assert.equal(result.ok,false);
 assert.match(result.detail,/No executable or launcher path configured/);
});

test("planner receives only enabled studios compatible with the selected mode",()=>{
 const allowed=allowedIntegrations(["blender","robloxStudio","piper","ffmpeg"],"manga");
 assert.deepEqual(allowed,["blender","ffmpeg"]);
});

test("Procreate is for comics only and its test checks the shared folder",()=>{
 for(const mode of ["manga","manhwa"] as const)assert.equal(enabledForMode("procreate",mode),true);
 assert.equal(enabledForMode("procreate","roblox"),false);
 assert.equal(testIntegration("procreate","").ok,true);
 assert.equal(testIntegration("procreate",process.cwd()).ok,true);
 assert.equal(testIntegration("procreate","/no/such/folder").ok,false);
});
