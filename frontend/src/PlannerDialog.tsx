import { useId, useLayoutEffect, useRef, type ReactNode } from "react";
import "./planner-dialog.css";

export function PlannerDialog({title, onClose, busy = false, children}: {
  title: string; onClose: () => void; busy?: boolean; children: ReactNode;
}) {
  const titleId = useId();
  const dialog = useRef<HTMLDialogElement>(null);

  useLayoutEffect(() => {
    const element = dialog.current;
    element?.showModal();
    element?.querySelector<HTMLElement>("[data-dialog-focus]")?.focus({preventScroll:true});
    return () => { element?.close(); };
  }, []);

  return <dialog ref={dialog} className="planner-dialog" aria-labelledby={titleId}
    onCancel={event => {event.preventDefault(); if (!busy) onClose();}}
    onClick={event => {if (!busy && event.target === event.currentTarget) onClose();}}>
    <div className="planner-dialog-frame">
      <header className="planner-dialog-header">
        <h2 id={titleId}>{title}</h2>
        <button type="button" className="planner-dialog-close" aria-label="Zavřít okno"
          disabled={busy} onClick={onClose}>×</button>
      </header>
      <div className="planner-dialog-body">{children}</div>
    </div>
  </dialog>;
}
