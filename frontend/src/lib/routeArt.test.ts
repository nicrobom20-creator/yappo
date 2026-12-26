import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { lessonArt, lessonGoal, shortCount } from "./routeArt.ts";
import { pickSectionId, viewSection } from "./world.ts";

for (const [skill,icon] of Object.entries({
  vocabulary:"book", listen:"headphones", speak:"mic", build:"puzzle", match:"puzzle",
  choice:"cards", conversation:"backpack",
})) {
  const section = viewSection({id:"en-1",nodes:[{id:"sample",title:"test",kind:"lesson",skill,xp:20,status:"locked"}]}, "en");
  const stop = section.locked[0];
  assert.equal(lessonArt(stop), "/journey/map-" + icon + ".webp");
  assert.ok(existsSync(new URL("../../public"+lessonArt(stop), import.meta.url)));
  assert.ok(existsSync(new URL("../../public/journey/views-"+icon+".webp", import.meta.url)));
  assert.ok(lessonGoal(stop,"").length>0);
}
assert.equal(shortCount(0),"0");
assert.equal(shortCount(1000000),"1 млн");
assert.equal(shortCount(1999999),"1,9 млн");
assert.equal(pickSectionId([{id:"first",complete:true,unlocked:true},{id:"closed",complete:false,unlocked:false}]),"first");
console.log("route info and Blender assets ok");
