"""Shared weekly sheet cells and explicit rollover actions for a scoped plant."""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from catalog.calculation import fingerprint
from core.models import Organization
from core.services import _audit
from crm.services import text_field
from .models import PlannerBoardCell, PlannerItem
from .planner_notes import day_value, scope, state

CHECKLIST = tuple(f"check-{index}" for index in range(1, 15))
WEEKLY_NOTES = ("important", "reminder")


def check_week(value):
    week = day_value(value)
    if week.weekday() != 0:
        raise ValidationError("Vyberte pondělí platného týdne.")
    return week


def cells_for_week(plant, start):
    return PlannerBoardCell.objects.filter(plant=plant, day__gte=start, day__lt=start+timedelta(days=7))


def cell_json(row):
    return {"day":row.day.isoformat(),"slot":row.slot,"text":row.text,"done":row.done,"version":row.version}


def overdue_list(plant, today):
    return PlannerItem.objects.filter(plant=plant, day__lt=today, kind="task", closed=False).order_by("pk")


def overdue_summary(plant):
    today = timezone.localdate(timezone=ZoneInfo(plant.timezone))
    entries = list(overdue_list(plant, today).values_list("pk", "version")[:501])
    signature = fingerprint([today.isoformat(), [[str(pk),version] for pk,version in entries]])
    return {"today":today.isoformat(),"count":len(entries),"fingerprint":signature,"over_limit":len(entries)>500}


def read(actor, org, plant_id, week):
    plant = scope(actor, org, plant_id)
    start = check_week(week)
    return {"week":start.isoformat(),"cells":[cell_json(row) for row in cells_for_week(plant,start)],
        "overdue":overdue_summary(plant)}


@transaction.atomic
def change(actor, org, plant_id, data):
    org = Organization.objects.select_for_update().get(pk=org.pk)
    plant = scope(actor, org, plant_id, True)
    if data.get("action") == "rollover":
        reason = text_field(data,"reason",500,True)
        overdue = overdue_summary(plant)
        if overdue["over_limit"]:
            raise ValidationError("Ze seznamu přesuňte část úkolů jednotlivě a načtěte plán znovu.")
        if data.get("fingerprint") != overdue["fingerprint"]:
            raise ValidationError("Seznam úkolů se změnil. Načtěte plán znovu.")
        today = day_value(overdue["today"])
        rows = list(overdue_list(plant,today))
        for row in rows:
            before=state(row)
            row.day=today
            row.version+=1
            row.updated_by=actor
            row.save(update_fields=["day","version","updated_by","updated_at"])
            _audit(org,actor,"planner_item.changed",row,before=before,after={**state(row),"text_changed":False},reason=reason)
        return {"today":today.isoformat(),"moved":len(rows)}

    day = day_value(data.get("day"))
    slot = data.get("slot")
    checklist = slot in CHECKLIST
    if slot != "daily" and (slot not in (*CHECKLIST, *WEEKLY_NOTES) or day.weekday()!=0):
        raise ValidationError("Neplatná položka plánovací tabule.")
    text = text_field(data,"text",200 if checklist else 4000)
    done = data.get("done")
    version = data.get("version")
    if type(version) is not int or version < 0 or type(done) is not bool or (done and (not checklist or not text)):
        raise ValidationError("Neplatná verze nebo stav položky.")
    row = PlannerBoardCell.objects.filter(plant=plant, day=day, slot=slot).first()
    if row and (row.text,row.done)==(text,done):
        return cell_json(row)
    if version != (row.version if row else 0):
        raise ValidationError("Položku změnil jiný uživatel. Načtěte uložené znění.")
    before = {"version":version,"done":row.done if row else False}
    text_changed = (row.text if row else "") != text
    if row is None:
        row=PlannerBoardCell.objects.create(plant=plant,day=day,slot=slot,text=text,done=done)
    else:
        row.text=text
        row.done=done
        row.version+=1
        row.save(update_fields=["text","done","version"])
    _audit(org,actor,"planner_board.saved",row,before=before,
        after={"day":day.isoformat(),"slot":slot,"version":row.version,"done":done,"text_changed":text_changed},
        reason="Úprava plánovací tabule")
    return cell_json(row)
