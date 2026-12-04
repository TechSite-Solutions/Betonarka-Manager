import {useEffect, useState, type FormEvent} from "react";
import {DispatchFields, DispatchNote, emptyDispatchFields} from "./DispatchFields";

type Request = <T>(url: string, data?: object) => Promise<T>;
type Plant = {id:string; name:string; timezone?:string};
type Customer = {id:string; name:string; code:string; phone:string; email:string};
type Product = {id:string; name:string; sku:string; category:string; unit:string};
type Preview = {fingerprint:string; snapshot:{total:string}};
type Result = {id:string; scheduled_local:string};

function DirectoryPicker<T extends {id:string}>({url, keyName, label, request, format, onPick, value, onNavigate}: {
  url:string; keyName:string; label:string; request:Request; format:(row:T)=>string;
  onNavigate:()=>void; onPick:(row:T|null)=>void; value:T|null;
}) {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<{query:string; rows:T[]} | null>(null);
  const [error,setError] = useState("");
  useEffect(() => {
    if (value) return;
    let active = true;
    const search = query.trim();
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({q:search});
      if (keyName === "products") { params.set("category","concrete"); params.set("unit","m3"); }
      request<Record<string,T[]>>(url+"?"+params).then(data => {
        if (active) { setResult({query:search,rows:data[keyName]??[]}); setError(""); }
      }).catch(e => { if (active) setError(e instanceof Error ? e.message : "Vyhledávání se nezdařilo."); });
    }, search ? 180 : 0);
    return () => {active = false; window.clearTimeout(timer);};
  }, [url, keyName, query, value, request]);

  return <div className="planner-directory">
    <label>{label}<input type="search" data-dialog-focus={keyName==="customers" ? "" : undefined} maxLength={200} value={value ? format(value) : query} readOnly={!!value}
      onChange={event => {setQuery(event.target.value); setError("");}} /></label>
    {value ? <button type="button" className="planner-secondary" onClick={() => {setQuery(""); onPick(null);}}>
      {keyName === "customers" ? "Změnit zákazníka" : "Změnit beton"}</button> :
      error ? <p role="alert" className="crm-error">{error}</p> :
      result?.query === query.trim() && (result.rows.length ?
        <div role="group" aria-label={label + " – výsledky"} className="planner-directory-results">
          {result.rows.map(row => <button key={row.id} type="button" onClick={() => onPick(row)}>{format(row)}</button>)}
        </div> : <p className="planner-note">{keyName === "customers" ? "Žádný zákazník neodpovídá hledání. " : "Žádný beton v katalogu neodpovídá hledání. "}
          <a href={keyName==="customers"?"#zakaznici":"#produkty"} onClick={onNavigate}>
            {keyName==="customers"?"Otevřít adresář":"Otevřít katalog"}</a></p>)}
  </div>;
}

export function DispatchOrderForm({base, plants, initialPlant, initialWhen, request, busy, onBusy, onClose, onSaved}: {
  base:string; plants:Plant[]; initialPlant:string; initialWhen:string;
  request:Request; busy:boolean; onBusy:(value:boolean)=>void; onClose:()=>void; onSaved:(result:Result)=>void;
}) {
  const [customer, setCustomer] = useState<Customer|null>(null);
  const [product, setProduct] = useState<Product|null>(null);
  const [plant, setPlant] = useState(initialPlant);
  const [date, setDate] = useState(initialWhen.slice(0,10));
  const [time, setTime] = useState(initialWhen.slice(11,16));
  const [quantity, setQuantity] = useState("");
  const [address, setAddress] = useState("");
  const [contact, setContact] = useState({contact_name:"",phone:"",email:""});
  const [fields, setFields] = useState(emptyDispatchFields);
  const [review, setReview] = useState<{preview:Preview;key:string}|null>(null);
  const [error, setError] = useState("");

  function dirty() { setReview(null); setError(""); }
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (!customer || !product) {
      setError("Vyberte zákazníka a beton z katalogu.");
      return;
    }
    const input = {customer_id:customer.id, product_id:product.id, quantity};
    onBusy(true); setError("");
    try {
      if (!review) {
        const preview = await request<Preview>(base+"calculations/", {action:"preview", customer_id:customer.id,
          lines:[{product_id:product.id,quantity}]});
        setReview({preview,key:crypto.randomUUID()});
        return;
      }
      const result = await request<Result>(base+"orders/", {plant_id:plant, scheduled_local:date+"T"+time, address,
        dispatch:{...input, ...fields, ...contact, request_id:review.key, fingerprint:review.preview.fingerprint}});
      onSaved(result);
    } catch (e) {setError(e instanceof Error ? e.message : "Objednávku nelze uložit.");}
    finally {onBusy(false);}
  }

  return <form className="planner-form" onSubmit={submit} onChange={dirty}>
    {error && <p role="alert" className="crm-error">{error}</p>}
    <fieldset className="planner-fields" disabled={busy}>
      <DirectoryPicker<Customer> url={base+"customers/"} keyName="customers" label="Zákazník" request={request} onNavigate={onClose}
        value={customer} format={row => row.name+" · "+row.code} onPick={row => {
          dirty(); setCustomer(row); setContact({contact_name:"",phone:row?.phone??"",email:row?.email??""});
        }} />
      <label>Betonárna<select required value={plant} onChange={event => setPlant(event.target.value)}>
        <option value="">Vyberte betonárnu</option>{plants.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
      </select></label>
      <div className="planner-field-row">
        <label>Datum dodávky<input type="date" required min="1900-01-01" max="2199-12-31" value={date} onChange={event => setDate(event.target.value)} /></label>
        <label>Čas dodávky<input type="time" required value={time} onChange={event => setTime(event.target.value)} /></label>
      </div>
      <div className="planner-field-row planner-field-row-product">
        <DirectoryPicker<Product> url={base+"products/"} keyName="products" label="Třída betonu / Beton" request={request} onNavigate={onClose}
          value={product} format={row => row.name+" · "+row.sku} onPick={row => {dirty();setProduct(row);}} />
        <label>Množství (m³)<input type="number" inputMode="decimal" min="0.001" max="999999.999" step="0.001" required
          value={quantity} onChange={event => setQuantity(event.target.value)} /></label>
      </div>
      <DispatchFields value={fields} onChange={setFields} />
      <label>Adresa stavby<textarea rows={2} maxLength={500} required value={address} onChange={event => setAddress(event.target.value)} /></label>
      <div className="planner-field-row">
        <label>Kontaktní osoba<input maxLength={200} value={contact.contact_name} onChange={event => setContact({...contact,contact_name:event.target.value})} /></label>
        <label>Telefon<input type="tel" maxLength={64} required value={contact.phone} onChange={event => setContact({...contact,phone:event.target.value})} /></label>
      </div>
      <label>E-mail<input type="email" maxLength={254} value={contact.email} onChange={event => setContact({...contact,email:event.target.value})} /></label>
      <DispatchNote value={fields.notes} onChange={notes => setFields(current => ({...current, notes}))} />
    </fieldset>
    {review && <p className="planner-price" role="status">Celkem bez DPH <strong>{review.preview.snapshot.total.replace(".",",")} Kč</strong></p>}
    <div className="planner-dialog-actions">
      <button type="button" disabled={busy} onClick={onClose}>Zrušit</button>
      <button className="erp-button-primary" disabled={busy}>{review ? "Vytvořit objednávku" : "Zkontrolovat cenu"}</button>
    </div>
  </form>;
}
