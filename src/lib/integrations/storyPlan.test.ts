import test from "node:test";
import assert from "node:assert/strict";
import { actionOf, cutsOnWords, emotionOf, feelingAfter, isNarration, planStory, subjectOf, wantsNarration } from "./storyPlan";
import { estimateTimeline, wordCaptions } from "./animationPlan";

const story = estimateTimeline([
 { speaker: "Narrator", text: "Leo and Mia walked to the candy shop every single day after school." },
 { speaker: "Narrator", text: "But one day, Mia was gone." },
 { speaker: "Narrator", text: "Leo ran down the street to find her." },
 { speaker: "Mia", text: "I'm right here, silly!" },
 { speaker: "Narrator", text: "He cried and hugged her." }]);

test("story beats: no gaps, short shots, cuts on words", () => {
 const b = planStory(story, ["Leo", "Mia"], { maxShot: 1.8 });
 for (let i = 1; i < b.length; i++) assert.equal(b[i].start, b[i - 1].end);
 assert.ok(b.every(x => x.end > x.start && x.end - x.start < 3.2), "no shot drags");
 assert.equal(b[0].shot, "establishing"); assert.equal(b.at(-1)!.shot, "wide");
 const words = wordCaptions(story).map(w => w.start);
 for (const c of story) for (const cut of cutsOnWords(c, 1.8)) assert.ok(words.includes(cut));
});
test("the picture follows the words", () => {
 const b = planStory(story, ["Leo", "Mia"]);
 const of = (t: string) => b.filter(x => x.text.startsWith(t));
 assert.equal(of("Leo and")[0].acts[0].action, "walk"); assert.equal(of("Leo and")[0].acts[1].action, "walk"); assert.equal(of("Leo and")[0].shot, "track");
 assert.equal(of("But one")[0].subject, 0, "Leo reacts"); assert.equal(of("But one")[0].acts[1].hidden, true, "Mia is gone"); assert.equal(of("But one")[0].acts[0].emotion, "shock"); assert.equal(of("But one")[0].shot, "face");
 assert.equal(of("Leo ran")[0].acts[0].action, "run"); assert.equal(of("Leo ran")[0].acts[0].emotion, "scared", "no grin while searching"); assert.equal(of("Leo ran")[0].acts[1].hidden, true);
 assert.ok(!of("I'm right")[0].acts[1].hidden, "she is back when she speaks");
 assert.equal(of("I'm right")[0].speaker, 1); assert.equal(of("Leo ran")[0].speaker, null, "a narrator moves nobody's mouth");
 assert.equal(of("He cried")[0].acts[of("He cried")[0].subject].action, "cry");
});
test("words to feeling and action", () => {
 assert.equal(emotionOf("She smiled at me"), "happy"); assert.equal(emotionOf("It was a Tuesday."), "calm"); assert.equal(emotionOf("How dare you!"), "angry");
 assert.equal(actionOf("Let me tell you.", true), "talk"); assert.equal(actionOf("It was a Tuesday.", false), "idle"); assert.equal(actionOf("They sat down", false), "sit");
 assert.equal(subjectOf("My mom called", ["Leo", "Mia"], 1), 0); assert.equal(subjectOf("Nobody came", ["Leo", "Mia"], 1), 1);
});
test("narration reads the story, not the character sheet", () => {
 assert.ok(wantsNarration("Leo walks home.")); assert.ok(!wantsNarration('Leo says "Hi".')); assert.ok(wantsNarration('Narrated. Leo says "Hi".'));
 assert.ok(isNarration("One day, Mia was gone.")); assert.ok(!isNarration("Leo is a 12 year old boy with black hair.")); assert.ok(!isNarration("Make a Roblox story."));
});

test("a hug shows both people",()=>{
 const plan=planStory([{index:1,speaker:"Mia",text:"Surprise!",start:0,end:1},{index:2,speaker:"Narrator",text:"Leo gave Mia the biggest hug.",start:1.2,end:3}],["Leo","Mia"]);
 for(const b of plan.filter(b=>/hug/.test(b.text))){assert.equal(b.shot,"two_shot");assert.ok(b.acts.every(a=>!a.hidden));}
});

test("speech tags are not read aloud",()=>{
 for(const t of ["said Mia.","Mia said.","he whispered softly."])assert.equal(isNarration(t),false,t);
 assert.equal(isNarration("Leo ran down the street."),true);
});

test("a story around the dialogue is narrated, a stage direction is not",()=>{
 assert.equal(wantsNarration('Mara and Kai stand in a hallway. Mara says "Hi." Kai says "Hello."'),false);
 const told='Leo walks Mia home. "Race you!" said Mia. But one day, Mia was gone. Leo ran after her. He cried.';
 assert.equal(wantsNarration(told),true);assert.equal(wantsNarration(told+" No narrator."),false);
});

test("nobody is in the room before the story brings them in",()=>{
 const cues=[["Narrator","That night, Leo went to his bedroom."],["Narrator","He sat down and cried."],["Mia","Surprise!"]].map(([speaker,text],i)=>({index:i+1,speaker,text,start:i*2,end:i*2+1.6}));
 const plan=planStory(cues,["Leo","Mia"]);
 for(const b of plan.filter(b=>b.speaker!==1&&b.shot!=="wide"))assert.equal(b.acts[1].hidden,true,b.text);
 assert.ok(!plan.find(b=>b.speaker===1)!.acts[1].hidden);assert.ok(!plan.at(-1)!.acts[1].hidden);
});

test("a scene ends, and the next one starts, in the mood of the story",()=>{
 const cue=(text:string)=>({index:1,speaker:"Narrator",text,start:0,end:2});
 const lost=[cue("One day, Mia was gone."),{...cue("Leo ran down the street."),start:2,end:4}];
 assert.equal(planStory(lost,["Leo","Mia"]).at(-1)!.acts[0].emotion,"scared");
 assert.equal(feelingAfter(lost,["Leo","Mia"]),"scared");
 assert.equal(planStory([cue("That night, Leo went to his bedroom.")],["Leo"],{mood:"scared"})[0].acts[0].emotion,"scared");
 assert.equal(emotionOf("Surprise! I was hiding the whole time!"),"laugh");
});
