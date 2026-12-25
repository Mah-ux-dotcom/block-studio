import test from "node:test";
import assert from "node:assert/strict";
import { cleanStory, findCast, planStory, splitStory } from "./storyPlan";

const STORY = `My brother Sam was my best friend.
Every day we played in the park with our puppy, Biscuit.
One night there was a big storm.
Biscuit ran out the front door, and Sam ran after him into the woods.
I cried all night.
"Please come back," I whispered.
The next morning, Sam knocked on the door, holding Biscuit.
I hugged him and never let go.`;

test("names, roles, the narrator and the pet are found",()=>{
 const {cast,pet}=findCast(STORY);
 assert.deepEqual(cast.map(c=>c.name).sort(),["Me","Sam"]);
 assert.equal(pet?.name,"Biscuit");
});
test("a role without a name becomes a character with a fitting look",()=>{
 const {cast}=findCast("Leo asked his mom for help. His mom said no. His grandpa laughed.");
 assert.deepEqual(cast.map(c=>c.name),["Leo","Mom","Grandpa"]);
 assert.equal(cast[1].age,"adult");
});
test("zombie lines turn the people in them, never the narrator",()=>{
 const s=planStory("My name is Theo. My sister Ivy helped me. Ivy groaned like a zombie. We ran to the bell tower.");
 const z=s.lines[2];assert.equal(z.action,"zombie");assert.ok(z.who.includes("Ivy:zombie")&&!z.who.some(n=>n.startsWith("Me")));
 assert.equal(s.lines[3].place,"tower");assert.ok(!s.lines[3].who.some(n=>n.includes(":")));
});
test("hand-made storyboards keep their extras, bad ones are dropped",()=>{
 const s=cleanStory({cast:[{name:"Ivy",hair:"afro",extra:"headphones"},{name:"Finch"}],lines:[{text:"Run",who:["Ivy:zombie","Nobody:zombie","Ivy:dragon"],behind:["Finch:zombie"],crowd:true,framing:"feet",view:1,sound:"bell:5",pause:9,place:"belfry"},{text:"x",sound:"rm -rf",framing:"toString",view:-1}]});
 assert.deepEqual(s.lines[0].who,["Ivy:zombie"]);assert.deepEqual(s.lines[0].behind,["Finch:zombie"]);
 assert.equal(s.lines[0].framing,"feet");assert.equal(s.lines[0].sound,"bell:5");assert.equal(s.lines[0].pause,3);assert.equal(s.cast[0].hair,"afro");
 assert.ok(!("sound" in s.lines[1])&&!("framing" in s.lines[1])&&!("view" in s.lines[1]));
});
test("a family looks alike, others do not",()=>{
 const {cast}=findCast(STORY+" My friend Zoe laughed.");const by=Object.fromEntries(cast.map(c=>[c.name,c]));
 assert.equal(by.Sam.skin,by.Me.skin);assert.notEqual(by.Zoe.skin,by.Me.skin);
});
test("sentence starts, places and days are not people",()=>{
 const {cast}=findCast("Suddenly everything went dark. Nobody moved. Birds sang on Monday in Paris. Zoe was scared.");
 assert.deepEqual(cast.map(c=>c.name),["Zoe"]);
});
test("the storyboard follows the story",()=>{
 const {lines}=planStory(STORY);
 assert.equal(lines.length,9);
 // the dog bolts first, Sam goes after him: two pictures, not two runners side by side
 const run=lines.splice(3,1)[0];
 assert.deepEqual([run.text,run.who,run.pet,run.place,run.action],["Biscuit ran out the front door,",[],true,"home","run"]);
 assert.equal(lines[3].pet,true);
 assert.equal(lines[1].place,"park"); assert.equal(lines[1].pet,true);
 assert.equal(lines[2].time,"storm"); assert.equal(lines[2].action,"place");
 assert.equal(lines[3].action,"run"); assert.equal(lines[3].place,"woods"); assert.equal(lines[3].time,"storm"); assert.deepEqual(lines[3].who,["Sam"]);
 assert.deepEqual([lines[4].who,lines[4].action,lines[4].mood],[["Me"],"cry","cry"]);
 assert.equal(lines[5].action,"talk");
 assert.equal(lines[6].time,"day"); assert.equal(lines[6].place,"home");
 assert.deepEqual(lines[7].who,["Me","Sam"]); assert.equal(lines[7].action,"hug");
});
test("whoever is chased is in front",()=>{
 const one=(s:string)=>{const l=planStory("Leo met Zoe. "+s).lines[1];return [l.action,l.who,l.behind];};
 assert.deepEqual(one("Zoe chased Leo down the street."),["run",["Leo"],["Zoe"]]);
 assert.deepEqual(one("Leo was chased by Zoe."),["run",["Leo"],["Zoe"]]);
 assert.deepEqual(one("Leo and Zoe ran to school."),["run",["Leo","Zoe"],undefined]);
});
test("a carried pet is in their arms",()=>{
 const l=planStory("Leo had a dog named Rex. Leo was holding Rex in his arms.").lines[1];
 assert.deepEqual([l.action,l.pet,l.who],["hold",true,["Leo"]]);
});
test("script lines drop the speaker from the voice and show them talking",()=>{
 const {lines}=planStory("Leo was lost.\nLeo: Where is everyone?");
 assert.deepEqual([lines[1].text,lines[1].who,lines[1].action],["Where is everyone?",["Leo"],"talk"]);
});
test("sentences are split, long ones at a comma, and nothing is lost",()=>{
 assert.deepEqual(splitStory("Mr. Fox ran. He fell!  Why?\n\n...\nThe end"),["Mr Fox ran.","He fell!","Why?","The end"]);
 const long="She walked past the old school, past the empty playground, past the shop with the broken window, and past the house where nobody had lived for years.";
 const parts=splitStory(long); assert.ok(parts.length>1&&parts.every(p=>p.length<=130)); assert.equal(parts.join(" "),long);
});
test("a storyboard from outside is checked",()=>{
 assert.throws(()=>cleanStory({}),/Write a story first/);
 assert.throws(()=>cleanStory({cast:[{name:"A"},{name:"A"}],lines:[{text:"x"}]}),/same name/);
 assert.throws(()=>cleanStory({lines:[{text:" "}]}),/Line 1 is empty/);
 const s=cleanStory({cast:[{name:"Leo",skin:"red; rm"}],lines:[{text:"Hi",who:["Leo","Ghost"],place:"constructor",action:"fly",pet:true,prop:"toString"}]});
 assert.deepEqual([s.lines[0].who,s.lines[0].place,s.lines[0].action,s.lines[0].pet,s.lines[0].prop],[["Leo"],"town","stand",false,null]);
 assert.match(s.cast[0].skin,/^#[0-9a-f]{6}$/);
 const plan=planStory(STORY); assert.deepEqual(cleanStory(JSON.parse(JSON.stringify(plan))),plan);
});
