import test from "node:test";
import assert from "node:assert/strict";
import {inspectLegacy,MAX_BYTES} from "../src/legacy-preview.mjs";
const row={id:"synthetic-1",customer:"DEMO",concrete:"C25/30",date:"2028-02-29",time:"08:30",quantity:12.345,status:"new",pumpType:"none",fraction:""};
const backup=(orders,extra={})=>JSON.stringify({version:3,orders,tasks:[],goals:[],notes:[],dailyNotes:{},weeklyNotes:{},weeklyChecklist:{},...extra});
test("actual v3 shape, exact quantity and excluded sections",()=>{
  const result=inspectLegacy(backup([row],{tasks:[{}],weeklyNotes:{"2028-02-28":"synthetic"}}));
  assert.equal(result.valid,1);assert.equal(result.invalid,0);assert.equal(result.rows[0].quantity,"12.345");
  assert.equal(result.excluded.tasks,1);assert.equal(result.excluded.weeklyNotes,1);
});
test("invalid row, date, time, quantity and status remain visible",()=>{
  const result=inspectLegacy(backup([null,{...row,date:"2027-02-29",time:"24:00",quantity:1.2345,status:"invented"}]));
  assert.equal(result.invalid,2);assert.deepEqual(result.rows[0].issues,["invalid_row"]);
  for(const code of ["invalid_date","invalid_time","invalid_quantity","invalid_status"])assert.ok(result.rows[1].issues.includes(code));
});
test("duplicate IDs and similar orders flagged on all rows, never merged",()=>{
  const result=inspectLegacy(backup([row,{...row,customer:" demo "},{...row,id:"synthetic-2"}]));
  assert.equal(result.rows.length,3);assert.equal(result.invalid,2);
  assert.ok(result.rows[0].issues.includes("duplicate_id"));assert.ok(result.rows[1].issues.includes("duplicate_id"));
  assert.ok(result.rows.every(r=>r.warnings.includes("similar_order")));
});
test("historical state and delivery require review; no raw contact or notes returned",()=>{
  const result=inspectLegacy(backup([{...row,status:"done",pumpType:"large",pumpLength:35,phone:"000000001",notes:"synthetic hidden text",fraction:"4/8"}]));
  const r=result.rows[0];assert.ok(r.issues.includes("invalid_pump_length"));
  for(const code of ["historical_status","pump_mapping","fraction_mapping","delivery_review","notes_review"])assert.ok(r.warnings.includes(code));
  assert.ok(!JSON.stringify(result).includes("000000001"));assert.ok(!JSON.stringify(result).includes("synthetic hidden text"));
});
test("reject malformed, unsupported, oversized and excessive backups",()=>{
  assert.throws(()=>inspectLegacy("{"));assert.throws(()=>inspectLegacy(backup([],{version:2})));
  assert.throws(()=>inspectLegacy(backup([],{weeklyNotes:[]})));assert.throws(()=>inspectLegacy(" ".repeat(MAX_BYTES+1)));
  assert.throws(()=>inspectLegacy(backup(Array(2001).fill(row))));
});
test("no silent coercion of quantity or unknown state; empty v3 is allowed",()=>{
  const result=inspectLegacy(backup([{...row,quantity:"12.345"},{...row,id:"synthetic-2",quantity:1e-7},{...row,id:"synthetic-3",quantity:1e9}]));
  assert.equal(result.invalid,3);assert.equal(inspectLegacy(backup([])).valid,0);
});
