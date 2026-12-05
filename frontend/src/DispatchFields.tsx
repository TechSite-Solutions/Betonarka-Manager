export type DispatchFieldsValue = {
  fraction: string; pump_type: string; pump_length: number | null; pump_notes: string; notes: string; winter_mix: boolean;
};
export const emptyDispatchFields: DispatchFieldsValue = {
  fraction: "", pump_type: "none", pump_length: null, pump_notes: "", notes: "", winter_mix: false,
};
export const pumpLabels: Record<string, string> = {
  none: "Bez čerpadla", small: "Malé čerpadlo", large: "Velké čerpadlo",
};

export type PumpConfirmation = "not_required" | "pending" | "confirmed";
export const pumpConfirmationLabels = {
  not_required: "Bez čerpadla",
  pending: "Čeká na potvrzení dodavatele",
  confirmed: "Potvrzeno dodavatelem",
};

export function DispatchFields({value, onChange}: {
  value: DispatchFieldsValue; onChange: (value: DispatchFieldsValue) => void;
}) {
  return <>
    <div className="planner-field-row">
      <label>Frakce<select value={value.fraction} onChange={event => onChange({...value, fraction:event.target.value})}>
        <option value="">Nevybráno</option>
        {["0/4", "4/8", "8/16", "16/22", "0/22"].map(fraction => <option key={fraction}>{fraction}</option>)}
      </select></label>
      <label>Čerpadlo<select value={value.pump_type} onChange={event => {
        const pump_type=event.target.value;
        onChange({...value, pump_type, pump_length:null, pump_notes:pump_type==="none"?"":value.pump_notes});
      }}>
        {Object.entries(pumpLabels).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
    </div>
    <label className="planner-checkbox"><input type="checkbox" checked={value.winter_mix}
      onChange={event => onChange({...value, winter_mix:event.target.checked})} /> Zimní režim</label>
    {value.pump_type === "large" && <label>Délka ramene (m)<input type="number" min={36} max={300} step={1} required
      value={value.pump_length ?? ""} onChange={event => onChange({
        ...value, pump_length:event.target.value === "" ? null : event.target.valueAsNumber,
      })} /></label>}
    {value.pump_type !== "none" && <label>Poznámka k čerpadlu<textarea rows={2} maxLength={2000}
      value={value.pump_notes} onChange={event => onChange({...value,pump_notes:event.target.value})} /></label>}
  </>;
}

export function DispatchNote({value, onChange}: {
  value: string; onChange: (value: string) => void;
}) {
  return <label>Poznámka (obsluha / řidič)<textarea rows={2} maxLength={2000}
    value={value} onChange={event => onChange(event.target.value)} /></label>;
}
