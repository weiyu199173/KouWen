"use strict";
const assert = require("node:assert/strict");
const evidence = require("../web/evidence.js");

const place = "北队先在大厅签到。南队在七号门集合。\r\n北队只登记；南队的集合点另行通知。\n"
  + " 北队使用 macOS 12.7。\u2028“保留逐字原文！”\n南队在七号门集合 <img src=//never-invalid/x>。";
assert.deepEqual(evidence.find(place, ["北队", "集合"]), {matches:[],more:false,invalid:false});
assert.deepEqual(evidence.find(place, ["南队", "七号门", "集合"]).matches,
  [{line:1,text:"南队在七号门集合。"}, {line:5,text:"南队在七号门集合 <img src=//never-invalid/x>。"}]);
assert.deepEqual(evidence.find(place, ["北队", "12.7"]).matches,
  [{line:3,text:"北队使用 macOS 12.7。"}]);
assert.deepEqual(evidence.find(place, ["逐字"]).matches, [{line:4,text:"“保留逐字原文！”"}]);
assert.equal(evidence.find("alpha helps. Beta gathers.", ["alpha","gathers"]).matches.length,0);
assert.equal(evidence.find("甲队与会\r乙队集合", ["甲队","集合"]).matches.length,0);
assert.equal(evidence.find("甲队备用…乙队集合", ["甲队","集合"]).matches.length,0);
assert.equal(evidence.find("ABC","abc").invalid,true);
assert.equal(evidence.find("ABC",["abc"]).matches.length,0);
assert.equal(evidence.find("任意语句",[" ", ""]).invalid,true);
assert.equal(evidence.find("任意语句",["a","b","c","d"]).invalid,true);
assert.equal(evidence.find("任意语句",[" ".repeat(50)+"词"]).invalid,false);
assert.equal(evidence.find("任意语句",["词".repeat(49)]).invalid,true);
assert.equal(evidence.find("字".repeat(262144)+"。末尾出现",["末尾","出现"]).matches.length,1);
const many = evidence.find("北队集合。\n".repeat(12), ["北队","集合","北队"]);
assert.equal(many.matches.length,8);
assert.equal(many.more,true);
assert.equal(many.matches[7].line,8);
assert.equal(evidence.find("北队集合。\n".repeat(8),["北队"]).more,false);
console.log("Evidence pure matching: PASS");
