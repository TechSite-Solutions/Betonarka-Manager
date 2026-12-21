export const MAX_BYTES:number;
export type LegacyRow={index:number;id:string|null;customer:string|null;concrete:string|null;date:string|null;time:string|null;quantity:string|null;status:string|null;pump:string|null;issues:string[];warnings:string[]};
export type LegacyReport={version:number;rows:LegacyRow[];invalid:number;valid:number;warningRows:number;excluded:{tasks:number;goals:number;notes:number;dailyNotes:number;weeklyNotes:number;weeklyChecklist:number}};
export function inspectLegacy(raw:string):LegacyReport;
