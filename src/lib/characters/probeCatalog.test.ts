import test from "node:test";
import assert from "node:assert/strict";
import { parseCharacterSpec } from "./characterSpec";
import { catalogFromReport, checkSpecAgainstCatalog } from "./probeCatalog";

// FIXTURE ONLY: a hand-written probe report, not output from a real Blender/MPFB2 run.
const fixture={stages:[{name:"probe",status:"succeeded",details:{ok:true,blender_version:"4.2.0",enabled_modules:["bl_ext.user_default.mpfb"],warnings:[],
 asset_scan:{roots:["/x"],truncated:[],categories:{
  hair:[{name:"long01"},{name:"short02"},{name:"ponytail01"}],eyebrows:[{name:"eyebrow001"}],eyelashes:[{name:"eyelashes01"}],
  eyes:[{name:"brown"}],teeth:[{name:"teeth_base"}],skins:[{name:"young_caucasian_male"}],rigs:[{name:"default"}],
  clothes:[{name:"male_casualsuit01"},{name:"leather_jacket01"}]}}}}]};
const meta={jobId:"j",reportPath:"/x/report.json",probedAt:"2026-01-01T00:00:00Z"};

test("catalog is built from a probe report and counts assets",()=>{
 const c=catalogFromReport(fixture,meta)!;
 assert.equal(c.mpfbEnabled,true);
 assert.equal(c.counts.hair,3);
 assert.deepEqual(c.categories.rigs,["default"]);
});
test("a report without a probe stage yields no catalog",()=>{
 assert.equal(catalogFromReport({stages:[]},meta),null);
});
test("spec check reports available, approximate and missing assets honestly",()=>{
 const c=catalogFromReport(fixture,meta)!;
 const spec=parseCharacterSpec("A tall man with long red hair, a beard, a black jacket and red trousers");
 const req=checkSpecAgainstCatalog(spec,c);
 const by=(prefix:string)=>req.find(r=>r.need.startsWith(prefix))!;
 assert.equal(by("Hair").status,"available");
 assert.deepEqual(by("Hair").candidates,["long01"]);
 assert.equal(by("Facial hair").status,"missing");
 assert.equal(by("Clothing: black jacket").status,"available");
 assert.equal(by("Clothing: red trousers").status,"approximate");
 assert.equal(by("Rig").status,"available");
});
test("empty categories are reported missing, bald needs no hair",()=>{
 const c=catalogFromReport({stages:[{name:"probe",details:{ok:true,asset_scan:{categories:{}}}}]},meta)!;
 const req=checkSpecAgainstCatalog(parseCharacterSpec("a bald man"),c);
 assert.equal(req.find(r=>r.category==="rigs")!.status,"missing");
 assert.equal(req.find(r=>r.need==="Hair")!.status,"not_needed");
});
