// Read-only inspection of actual legacy v3 export. No network, persistence or ERP mapping.
export const MAX_BYTES=2*1024*1024;
const MAX_ROWS=2000;
const record=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const clean=(v,max)=>typeof v==="string"&&v.length<=max&&!/[\u0000-\u001f\u007f]/u.test(v)&&v.trim().length>0;
const optional=(v,max)=>v===undefined||v===null||v===""||clean(v,max);
const statuses=new Set(["new","confirmed","enroute","done","cancelled"]);
const pumps=new Set(["none","small","large"]);
const fractions=new Set(["","0/4","4/8","8/16","16/22","0/22"]);
function validDate(v){
  if(typeof v!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(v)||v<"1900-01-01"||v>"2199-12-31")return false;
  const d=new Date(v+"T00:00:00Z");
  return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===v;
}
function quantity(v){
  // The legacy exporter stores a JSON number, not a decimal string. Reject
  // exponent notation after conversion, unsafe magnitude and >3 decimals.
  if(typeof v!=="number"||!Number.isFinite(v)||v<=0||v>=1e9)return null;
  const s=String(v);
  return /^\d{1,9}(?:\.\d{1,3})?$/.test(s)?s:null;
}
export function inspectLegacy(raw){
  if(typeof raw!=="string"||raw.length>MAX_BYTES)throw Error("Soubor je příliš velký.");
  let data;
  try{data=JSON.parse(raw);}catch{throw Error("Soubor není platný JSON.");}
  if(!record(data)||data.version!==3||!["orders","tasks","goals","notes"].every(k=>Array.isArray(data[k]))||
    !["dailyNotes","weeklyNotes","weeklyChecklist"].every(k=>record(data[k]))){
    throw Error("Očekávána úplná záloha původního plánovače verze 3.");
  }
  if(data.orders.length>MAX_ROWS)throw Error("Záloha má více než 2 000 objednávek. Připravte menší export.");
  const byId=new Map(),bySignature=new Map();
  const rows=data.orders.map((o,index)=>{
    const row={index:index+1,id:null,customer:null,concrete:null,date:null,time:null,quantity:null,status:null,pump:null,issues:[],warnings:[]};
    if(!record(o)){row.issues.push("invalid_row");return row;}
    if(clean(o.id,200))row.id=o.id;else row.issues.push("invalid_id");
    if(clean(o.customer,180))row.customer=o.customer;else row.issues.push("invalid_customer");
    if(clean(o.concrete,100))row.concrete=o.concrete;else row.issues.push("invalid_concrete");
    if(validDate(o.date))row.date=o.date;else row.issues.push("invalid_date");
    if(typeof o.time==="string"&&/^([01]\d|2[0-3]):[0-5]\d$/.test(o.time))row.time=o.time;else row.issues.push("invalid_time");
    row.quantity=quantity(o.quantity);if(row.quantity===null)row.issues.push("invalid_quantity");
    if(statuses.has(o.status)){row.status=o.status;if(o.status!=="new")row.warnings.push("historical_status");}else row.issues.push("invalid_status");
    if(pumps.has(o.pumpType)){row.pump=o.pumpType;if(o.pumpType!=="none")row.warnings.push("pump_mapping");}else row.issues.push("invalid_pump");
    if(o.pumpType==="large"&&(typeof o.pumpLength!=="number"||!Number.isFinite(o.pumpLength)||o.pumpLength<36))row.issues.push("invalid_pump_length");
    if(o.fraction!==undefined&&!fractions.has(o.fraction))row.issues.push("invalid_fraction");
    if(o.fraction)row.warnings.push("fraction_mapping");
    if(!optional(o.address,500)||!optional(o.contactName,200)||!optional(o.phone,64)||!optional(o.email,254))row.issues.push("invalid_delivery");
    if(o.address||o.contactName||o.phone||o.email)row.warnings.push("delivery_review");
    if(o.notes)row.warnings.push("notes_review");
    if(row.id!==null){const group=byId.get(row.id)||[];group.push(row);byId.set(row.id,group);}
    if([row.customer,row.concrete,row.date,row.time,row.quantity].every(v=>v!==null)){
      const norm=s=>s.trim().normalize("NFC").toLocaleLowerCase("cs-CZ");
      const key=JSON.stringify([norm(row.customer),norm(row.concrete),row.date,row.time,row.quantity]);
      const group=bySignature.get(key)||[];group.push(row);bySignature.set(key,group);
    }
    return row;
  });
  for(const group of byId.values())if(group.length>1)for(const row of group)row.issues.push("duplicate_id");
  for(const group of bySignature.values())if(group.length>1)for(const row of group)row.warnings.push("similar_order");
  // Structural validity never means import approval. No data is transferred.
  const invalid=rows.filter(r=>r.issues.length>0).length;
  return {version:3,rows,invalid,valid:rows.length-invalid,warningRows:rows.filter(r=>r.warnings.length>0).length,
    excluded:{tasks:data.tasks.length,goals:data.goals.length,notes:data.notes.length,
      dailyNotes:Object.keys(data.dailyNotes).length,weeklyNotes:Object.keys(data.weeklyNotes).length,
      weeklyChecklist:Object.keys(data.weeklyChecklist).length}};
}
