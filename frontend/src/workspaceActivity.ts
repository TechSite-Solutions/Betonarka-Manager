import {useEffect, useRef, useState} from "react";

type Request = <T>(url:string) => Promise<T>;
type Counts = Record<string, number>;
type Feed = {cursor?:number; counts:Counts};

function storedFeed(key:string):Feed {
  try {
    const value = JSON.parse(localStorage.getItem(key) ?? "{}");
    const cursor = Number.isSafeInteger(value.cursor) && value.cursor >= 0 ? value.cursor : undefined;
    const counts:Counts = {};
    for (const [section,count] of Object.entries(value.counts ?? {})) {
      if (/^[a-z]+$/.test(section) && typeof count === "number" && Number.isSafeInteger(count) && count > 0) counts[section] = count;
    }
    return {cursor,counts};
  } catch {
    return {counts:{}};
  }
}

export function useWorkspaceActivity({organizationId,username,section,request,onDispatchChange}:{
  organizationId:string; username:string; section:string; request:Request; onDispatchChange:()=>void;
}) {
  const active = useRef(section);
  active.current = section;
  const key = "betonarka-activity:" + organizationId + ":" + username;
  const current = useRef<{key:string;feed:Feed}|null>(null);
  const [shown,setShown] = useState<{key:string;counts:Counts}>({key:"",counts:{}});

  function publish(feed:Feed) {
    delete feed.counts[active.current];
    current.current = {key,feed};
    setShown({key,counts:{...feed.counts}});
    try { localStorage.setItem(key,JSON.stringify(feed)); } catch { /* Tab-local counters remain available. */ }
  }

  useEffect(()=>{
    if (current.current?.key===key && current.current.feed.counts[section]) publish(current.current.feed);
  },[key,section]);

  useEffect(()=>{
    if(!organizationId) return;
    let cancelled=false;
    let timer:number|undefined;
    publish(storedFeed(key));

    async function poll() {
      if(cancelled) return;
      if(document.visibilityState==="visible") {
        const feed=current.current?.feed;
        const suffix=feed?.cursor===undefined ? "" : "?after="+feed.cursor;
        try {
          const result=await request<{cursor:number;counts:Counts}>("/api/v1/organizations/"+organizationId+"/activity/"+suffix);
          if(cancelled || current.current?.key!==key) return;
          const state=current.current.feed;
          for(const [name,count] of Object.entries(result.counts)) state.counts[name]=(state.counts[name]??0)+count;
          state.cursor=Math.max(state.cursor ?? 0,result.cursor);
          publish(state);
          if(result.counts.plan || result.counts.objednavky || result.counts.doprava) onDispatchChange();
        } catch { /* A later poll can resume from the last successful cursor. */ }
      }
      if(!cancelled) timer=window.setTimeout(poll,5_000);
    }

    void poll();
    return ()=>{cancelled=true;window.clearTimeout(timer);};
  },[key,organizationId,request,onDispatchChange]);

  return shown.key===key ? shown.counts : {};
}
