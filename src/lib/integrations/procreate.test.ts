import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import type { DriverContext } from "../jobs/worker";

test("procreate.export writes named pages to the shared folder and never overwrites",async()=>{
 const root=await fs.mkdtemp(path.join(os.tmpdir(),"procreate-"));
 process.env.BLOCKTALES_DATA_DIR=path.join(root,"data"); // read when the modules load
 await import("./handoffDrivers");
 const { getIntegrationDriver }=await import("../jobs/driverRegistry");
 const { DEFAULT_INTEGRATIONS }=await import("./catalog");
 const { writeIntegrationSettings }=await import("./settings");
 const driver=getIntegrationDriver("procreate")!;
 const workspace=path.join(root,"job"),comic=path.join(workspace,"comic"),shared=path.join(root,"icloud");
 const logs:string[]=[];
 const context={job:{id:"abcdef12-0000-0000-0000-000000000000"},step:{action:"procreate.export"},workspace,
  log:async(m:string)=>{logs.push(m);},addOutputs:async()=>{}} as unknown as DriverContext;
 await assert.rejects(driver.execute(context),/run pages\.compose/);

 await fs.mkdir(comic,{recursive:true});await fs.mkdir(shared);
 for(const f of ["page-01.psd","page-01.png","page-02.psd","page-02.png"])await fs.writeFile(path.join(comic,f),f);
 await fs.writeFile(path.join(comic,"layout.json"),JSON.stringify({pages:[{mode:"manhwa"},{mode:"manhwa"}]}));
 const settings=(executablePath:string)=>writeIntegrationSettings({...DEFAULT_INTEGRATIONS,procreate:{id:"procreate",enabled:true,executablePath}});
 await settings(shared);
 await driver.execute(context);
 const out=path.join(shared,"manhwa-abcdef12");
 assert.deepEqual((await fs.readdir(out)).sort(),["READ ME.txt","finished","manhwa-abcdef12-page-01.psd","manhwa-abcdef12-page-02.psd","preview"]);
 assert.equal(await fs.readFile(path.join(out,"manhwa-abcdef12-page-02.psd"),"utf8"),"page-02.psd");
 await assert.rejects(driver.execute(context),/will not be overwritten/);

 await settings(path.join(root,"unplugged"));
 await driver.execute(context);
 assert.match(logs.join("\n"),/Shared folder not found/);
 await fs.access(path.join(root,"data","handoff","procreate","manhwa-abcdef12","READ ME.txt"));
 await fs.rm(root,{recursive:true});
});
