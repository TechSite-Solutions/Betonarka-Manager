import { useEffect, useState, type FormEvent } from "react";

type Status={mfa_enabled:boolean;mfa_available:boolean;recovery_remaining:number};
type Setup={secret:string;uri:string;expires_in:number};
type Request=<T>(url:string,data?:object)=>Promise<T>;

export function AccountSecurity({request}:{request:Request}){
  const [status,setStatus]=useState<Status|null>(null);
  const [current,setCurrent]=useState("");
  const [next,setNext]=useState("");
  const [confirmation,setConfirmation]=useState("");
  const [code,setCode]=useState("");
  const [setup,setSetup]=useState<Setup|null>(null);
  const [recovery,setRecovery]=useState<string[]>([]);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const [mode,setMode]=useState<"password"|"mfa"|null>(null);
  async function load(){setStatus(await request<Status>("/api/v1/account/security/"));}
  useEffect(()=>{void load().catch(()=>setError("Nastavení zabezpečení nelze načíst."));},[]);
  function clear(){setCurrent("");setNext("");setConfirmation("");setCode("");setSetup(null);}
  function choose(value:"password"|"mfa"|null){clear();setMode(value);setError("");setNotice("");}
  async function run(operation:()=>Promise<void>){
    setBusy(true);setError("");setNotice("");
    try{await operation();}catch(e){setError(e instanceof Error?e.message:"Operaci nelze provést.");}
    finally{setBusy(false);}
  }
  async function password(event:FormEvent){
    event.preventDefault();
    if(next!==confirmation){setError("Hesla se neshodují.");return;}
    await run(async()=>{await request("/api/v1/account/password/",{current_password:current,new_password:next,code});clear();setMode(null);setNotice("Heslo bylo změněno. Ostatní relace byly zneplatněny.");await load();});
  }
  async function mfa(event:FormEvent){
    event.preventDefault();
    await run(async()=>{
      if(status?.mfa_enabled){
        await request("/api/v1/account/mfa/disable/",{current_password:current,code});
        clear();setMode(null);setNotice("Dvoufázové ověření vypnuto.");await load();
      }else if(!setup){
        setSetup(await request<Setup>("/api/v1/account/mfa/begin/",{current_password:current}));
        setCurrent("");setCode("");
      }else{
        const result=await request<{recovery_codes:string[]}>("/api/v1/account/mfa/confirm/",{current_password:current,code});
        setRecovery(result.recovery_codes);clear();setMode(null);setNotice("Dvoufázové ověření aktivováno.");await load();
      }
    });
  }
  return <section style={{borderTop:"1px solid #ccc",marginTop:24}}>
    <h2>Zabezpečení účtu</h2>
    {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
    {status&&<>
      <p>Dvoufázové ověření: <strong>{status.mfa_enabled?"Aktivní":"Neaktivní"}</strong>{status.mfa_enabled&&" · Zbývající záložní kódy: "+status.recovery_remaining}</p>
      <button disabled={busy} onClick={()=>choose("password")}>Změnit heslo</button>{" "}
      <button disabled={busy||(!status.mfa_enabled&&!status.mfa_available)} onClick={()=>choose("mfa")}>{status.mfa_enabled?"Vypnout dvoufázové ověření":"Nastavit dvoufázové ověření"}</button>
      {!status.mfa_available&&!status.mfa_enabled&&<p>Správce musí nejprve nakonfigurovat šifrovací klíč.</p>}
      {mode&&<form onSubmit={mode==="password"?password:mfa} style={{display:"grid",gap:10,maxWidth:480,marginTop:16}}>
        <h3>{mode==="password"?"Změna hesla":status.mfa_enabled?"Vypnutí dvoufázového ověření":setup?"Potvrzení nastavení":"Nastavení ověřovací aplikace"}</h3>
        {mode==="mfa"&&setup&&<div><p>V ověřovací aplikaci přidejte účet ručně: časový kód TOTP, 6 číslic, 30 sekund. Tajný klíč je platný pro nastavení po dobu 10 minut. Nikomu jej neposílejte.</p><input aria-label="Tajný klíč" value={setup.secret} readOnly style={{width:"100%"}}/></div>}
        <label>Současné heslo <input required type="password" autoComplete="current-password" value={current} maxLength={256} onChange={e=>setCurrent(e.target.value)}/></label>
        {mode==="password"&&<><label>Nové heslo <input required type="password" autoComplete="new-password" value={next} minLength={12} maxLength={256} onChange={e=>setNext(e.target.value)}/></label><label>Potvrzení hesla <input required type="password" autoComplete="new-password" value={confirmation} onChange={e=>setConfirmation(e.target.value)}/></label></>}
        {(status.mfa_enabled||mode==="mfa"&&setup)&&<label>Ověřovací kód {status.mfa_enabled?"nebo záložní kód":""} <input required autoComplete="one-time-code" value={code} maxLength={128} onChange={e=>setCode(e.target.value)}/></label>}
        <button disabled={busy}>Potvrdit</button><button type="button" disabled={busy} onClick={()=>choose(null)}>Zrušit</button>
      </form>}
    </>}
    {recovery.length>0&&<div><h3>Jednorázové záložní kódy</h3><p>Uložte je bezpečně mimo aplikaci. Každý lze použít pouze jednou; znovu se nezobrazí.</p><pre style={{whiteSpace:"pre-wrap"}}>{recovery.join("\n")}</pre><button onClick={()=>setRecovery([])}>Uloženo, skrýt kódy</button></div>}
  </section>;
}
