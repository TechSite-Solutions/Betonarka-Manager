import { useEffect, useState } from "react";
import type { GradeResult } from "./GradeReview";

type Request = <T>(url: string, data?: object) => Promise<T>;
export type ReservationFields = {
  mixer_id: string;
  driver_id: string;
  pump_id: string;
  starts_local: string;
  ends_local: string;
  quantity_m3: string;
};
export type EditableTrip = Omit<ReservationFields, "pump_id"> & {
  id: string;
  order_id: string;
  version: number;
  order_version: number;
  order_confirmed: boolean;
  pump_id: string | null;
  planned_grade: { product_id: string; sku: string; name: string } | null;
};
type ResourceOption = {
  id: string;
  kind: string;
  code: string;
  name: string;
  active: boolean;
  capacity_m3: string | null;
  boom_m: string | null;
};
export type ReservationEdit = ReservationFields & {
  product_id: string;
  reason: string;
  version: number;
  order_version: number;
};
type ResourceKey = "mixer_id" | "driver_id" | "pump_id";
const kinds = { mixer_id: "mixer", driver_id: "driver", pump_id: "pump" };
const labels = { mixer_id: "Autodomíchávač", driver_id: "Řidič", pump_id: "Čerpadlo" };
const quantity = new Intl.NumberFormat("cs-CZ", { maximumFractionDigits: 3 });

export function ReservationResourceSelect({ field, resources, value, disabled, onChange }: {
  field: ResourceKey;
  resources: ResourceOption[];
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  const options = resources.filter(r => r.active && r.kind === kinds[field]);
  const optional = field === "pump_id";
  const missing = value !== "" && !options.some(r => r.id === value);
  return <label>{labels[field]}
    <select required={!optional} disabled={disabled} value={value}
      onChange={event => onChange(event.target.value)}>
      <option value="">{optional ? "Bez čerpadla" : "Vyberte"}</option>
      {missing && <option value={value} disabled>Původní zdroj není dostupný</option>}
      {options.map(r => <option key={r.id} value={r.id}>
        {r.code} · {r.name}{r.capacity_m3 ? " · " + quantity.format(Number(r.capacity_m3)) + " m³" : ""}
        {r.boom_m ? " · " + r.boom_m + " m" : ""}
      </option>)}
    </select>
  </label>;
}

export function TripReservationEditor({ trip, resources, gradeUrl, request, busy, onSave, onCancel, onReload }: {
  trip: EditableTrip;
  resources: ResourceOption[];
  gradeUrl: string;
  request: Request;
  busy: boolean;
  onSave: (data: ReservationEdit) => void;
  onCancel: () => void;
  onReload: () => void;
}) {
  const [values, setValues] = useState({
    mixer_id: trip.mixer_id,
    driver_id: trip.driver_id,
    pump_id: trip.pump_id ?? "",
    starts_local: trip.starts_local,
    ends_local: trip.ends_local,
    quantity_m3: trip.quantity_m3,
    product_id: trip.planned_grade?.product_id ?? "",
    reason: "",
  });
  const [grades, setGrades] = useState<GradeResult | null>(null);
  const [gradeError, setGradeError] = useState("");
  const [reviewed, setReviewed] = useState(false);
  useEffect(() => {
    if (trip.order_confirmed) return;
    let active = true;
    request<GradeResult>(gradeUrl + "?" + new URLSearchParams({ order: trip.order_id }))
      .then(data => { if (active) setGrades(data); })
      .catch(error => {
        if (active) setGradeError(error instanceof Error ? error.message : "Druhy betonu nelze načíst.");
      });
    return () => { active = false; };
  }, [gradeUrl, request, trip.order_id, trip.order_confirmed]);

  const stale = grades !== null && grades.order_version !== trip.order_version;
  const validGrade = trip.order_confirmed ? !!trip.planned_grade
    : !!grades?.classification_complete && grades.grades.some(grade => grade.product_id === values.product_id);
  const mixer = resources.find(r => r.active && r.id === values.mixer_id);
  const hasDriver = resources.some(r => r.active && r.id === values.driver_id);
  const hasPump = !values.pump_id || resources.some(r => r.active && r.id === values.pump_id);
  const ready = validGrade && !stale && !!mixer && hasDriver && hasPump && values.reason.trim() !== "";
  function change(field: keyof typeof values, value: string) {
    setValues(current => ({ ...current, [field]: value }));
    setReviewed(false);
  }

  return <form className="crm-form" onSubmit={event => {
    event.preventDefault();
    if (ready && reviewed && !busy) onSave({ ...values, version: trip.version, order_version: trip.order_version });
  }}>
    <h4>Upravit rezervaci jízdy</h4>
    {trip.order_confirmed && <p>Potvrzená objednávka. Pro změnu druhu nebo objemu betonu nejprve odvolejte potvrzení.</p>}
    {gradeError && <p role="alert">{gradeError}</p>}
    {stale && <p role="alert">Objednávka byla změněna. Načtěte jízdy znovu.</p>}
    {!trip.order_confirmed && !grades && !gradeError && <p>Načítání druhů betonu…</p>}
    {grades && !grades.classification_complete && <p role="alert">Kalkulace nemá úplné zařazení betonových položek.</p>}
    <fieldset disabled={busy} className="crm-form">
      <legend>Plánované údaje jízdy</legend>
      {(["mixer_id", "driver_id", "pump_id"] as const).map(field =>
        <ReservationResourceSelect key={field} field={field} resources={resources} value={values[field]}
          disabled={busy} onChange={value => change(field, value)} />)}
      {trip.order_confirmed
        ? <p>Druh betonu: {trip.planned_grade?.sku ?? "Nepřiřazen"}</p>
        : <label>Druh betonu<select required value={values.product_id}
            onChange={event => change("product_id", event.target.value)}>
            <option value="">Vyberte</option>
            {grades?.grades.map(grade => <option key={grade.product_id} value={grade.product_id}>
              {grade.sku} · {grade.name}
            </option>)}
          </select></label>}
      <label>Množství betonu (m³)<input type="number" min=".001" step=".001" max={mixer?.capacity_m3 ?? "9999.999"}
        required value={values.quantity_m3} readOnly={trip.order_confirmed}
        onChange={event => change("quantity_m3", event.target.value)} /></label>
      <label>Začátek rezervace<input type="datetime-local" required value={values.starts_local}
        onChange={event => change("starts_local", event.target.value)} /></label>
      <label>Konec rezervace<input type="datetime-local" required value={values.ends_local}
        onChange={event => change("ends_local", event.target.value)} /></label>
      <label>Důvod změny<input required maxLength={500} value={values.reason}
        onChange={event => change("reason", event.target.value)} /></label>
      <label className="crm-inline"><input type="checkbox" checked={reviewed}
        onChange={event => setReviewed(event.target.checked)} required /> Zkontroloval jsem změny rezervace.</label>
    </fieldset>
    <button disabled={busy || !ready || !reviewed}>Uložit změny rezervace</button>
    <button type="button" disabled={busy} onClick={onCancel}>Zrušit úpravy</button>
    <button type="button" disabled={busy} onClick={onReload}>Znovu načíst jízdy</button>
  </form>;
}
