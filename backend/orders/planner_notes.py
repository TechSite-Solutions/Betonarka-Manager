"""Internal plant calendar items, versioned and audited without copying note text into audit."""
import re
from datetime import date,time,timedelta
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction
from core.models import Organization,ModuleState,AuditEvent
from core.services import require_plant_access,_audit
from catalog.calculation import fingerprint,uuid_value
from crm.services import text_field
from .models import PlannerItem
from .services import authorize

def scope(actor,org,plant_id,write=False):
    authorize(actor,org,"orders.view")
    authorize(actor,org,"orders.planner_notes.view")
    if not ModuleState.objects.filter(organization=org,key="dispatch",enabled=True).exists():
        raise PermissionDenied("Modul Dispečink není zapnutý.")
    if write:
        authorize(actor,org,"orders.planner_notes.write")
    return require_plant_access(actor,org,plant_id)

def day_value(value):
    try:
        if not isinstance(value,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",value):
            raise ValueError()
        day=date.fromisoformat(value)
        if not 1900<=day.year<=2199:
            raise ValueError()
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValidationError("Zadejte platné datum.") from exc
    return day

def fields(data):
    day=day_value(data.get("day"))
    priority=data.get("priority")
    if priority not in ("normal","reminder","urgent"):
        raise ValidationError("Neplatná priorita.")
    return day,priority,text_field(data,"text",1000,True)

def time_value(value, kind):
    if value in ("", None):
        return None
    if kind != "task" or not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValidationError("Zadejte platný čas úkolu.")
    return time.fromisoformat(value)


TASK_COLORS = ("none", "green", "orange", "pink", "yellow")


def task_labels(data, kind, current=None):
    if kind != "task":
        return "", "", "none"
    description = text_field(data, "description", 2000) if "description" in data else (current.description if current else "")
    category = text_field(data, "category", 40) if "category" in data else (current.category if current else "")
    color = data.get("color", current.color if current else "none")
    if color not in TASK_COLORS:
        raise ValidationError("Vyberte platnou barvu úkolu.")
    return description, category, color


def state(row):
    return {"day":row.day.isoformat(),"kind":row.kind,"priority":row.priority,
        "time":row.time.strftime("%H:%M") if row.time else None, "closed":row.closed,"color":row.color,"version":row.version,"plant_id":str(row.plant_id)}

def serialize(row):
    return {"id":str(row.pk),**state(row),"text":row.text,"description":row.description,"category":row.category,"author":row.author.username,
        "updated_by":row.updated_by.username,"created_at":row.created_at.isoformat(),
        "updated_at":row.updated_at.isoformat()}

def get(plant,item_id):
    row=PlannerItem.objects.filter(plant=plant,pk=item_id).select_related("author","updated_by").first()
    if row is None:
        raise PlannerItem.DoesNotExist()
    return row

def detail(org,row):
    events=AuditEvent.objects.filter(organization=org,object_type="planneritem",object_id=str(row.pk),
        action__in=["planner_item.created","planner_item.changed","planner_item.closed","planner_item.reopened"]).select_related("actor").order_by("-created_at","-pk")[:100]
    return {**serialize(row),"history":[{"action":e.action,"actor":e.actor.username,
        "before":e.before,"after":e.after,"reason":e.reason,"created_at":e.created_at.isoformat()} for e in events]}

@transaction.atomic
def weekly(actor,org,plant_id,week,page,query="",kind=""):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=scope(actor,org,plant_id)
    start=day_value(week)
    if start.weekday()!=0:
        raise ValidationError("Vyberte pondělí platného týdne.")
    rows=PlannerItem.objects.filter(plant=plant,day__gte=start,day__lt=start+timedelta(days=7))
    if kind:
        if kind not in ("task", "note"):
            raise ValidationError("Neplatný druh položky.")
        rows=rows.filter(kind=kind)
    if query:
        rows=rows.filter(text__icontains=query)
    records=list(rows.select_related("author","updated_by")[(page-1)*50:page*50+1])
    return {"plant_id":str(plant.pk),"week":start.isoformat(),"page":page,
        "items":[serialize(row) for row in records[:50]],"has_next":len(records)>50}

@transaction.atomic
def create(actor,org,plant_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=scope(actor,org,plant_id,True)
    day,priority,text=fields(data)
    kind=data.get("kind")
    if kind not in ("note","task"):
        raise ValidationError("Neplatný druh položky.")
    request_id=uuid_value(data.get("request_id"))
    task_time=time_value(data.get("time"),kind)
    values={"day":day.isoformat(),"priority":priority,"kind":kind,"text":text}
    if task_time is not None:
        values["time"]=task_time.strftime("%H:%M")
    description,category,color=task_labels(data,kind)
    if description:
        values["description"]=description
    if category:
        values["category"]=category
    if color!="none":
        values["color"]=color
    signature=fingerprint(values)
    existing=PlannerItem.objects.filter(plant=plant,request_id=request_id).select_related("author","updated_by").first()
    if existing is not None:
        if existing.author_id==actor.pk and existing.creation_fingerprint==signature:
            return existing,False
        raise ValidationError("Identifikátor požadavku byl již použit.")
    row=PlannerItem.objects.create(plant=plant,day=day,kind=kind,priority=priority,text=text,time=task_time,
        description=description,category=category,color=color,
        request_id=request_id,creation_fingerprint=signature,author=actor,updated_by=actor)
    _audit(org,actor,"planner_item.created",row,after=state(row))
    return row,True

@transaction.atomic
def inspect(actor,org,plant_id,item_id):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=scope(actor,org,plant_id)
    return detail(org,get(plant,item_id))

@transaction.atomic
def change(actor,org,plant_id,item_id,data):
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plant=scope(actor,org,plant_id,True)
    row=get(plant,item_id)
    if type(data.get("version")) is not int or data["version"]!=row.version:
        raise ValidationError("Položka byla změněna. Načtěte ji znovu.")
    reason=text_field(data,"reason",500,True)
    action=data.get("action")
    before=state(row)
    changed={}
    if action=="edit":
        if row.closed:
            raise ValidationError("Nejprve položku znovu otevřete.")
        day,priority,text=fields(data)
        task_time=time_value(data["time"],row.kind) if "time" in data else row.time
        description,category,color=task_labels(data,row.kind,row)
        updates=dict(day=day,priority=priority,text=text,time=task_time,description=description,category=category,color=color)
        if all(getattr(row,key)==value for key,value in updates.items()):
            raise ValidationError("Nebyly provedeny žádné změny.")
        changed={key+"_changed":getattr(row,key)!=updates[key] for key in ("text","description","category")}
        for key,value in updates.items():
            setattr(row,key,value)
        event="planner_item.changed"
    elif action=="close" and not row.closed:
        row.closed=True
        event="planner_item.closed"
    elif action=="reopen" and row.closed:
        row.closed=False
        event="planner_item.reopened"
    else:
        raise ValidationError("Neplatná změna stavu položky.")
    row.version+=1
    row.updated_by=actor
    row.save(update_fields=["day","priority","text","time","description","category","color","closed","version","updated_by","updated_at"])
    _audit(org,actor,event,row,before=before,after={**state(row),"text_changed":False,**changed},reason=reason)
    return detail(org,row)
