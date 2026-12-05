"""Authenticated, escaped, nonpersistent print projection of the dispatch plan."""
from zoneinfo import ZoneInfo
from datetime import date,timedelta
from django.core.exceptions import PermissionDenied,ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import format_html,format_html_join
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from core.admin_views import scoped,fail
from core.models import Organization
from catalog.calculation import uuid_value
from .calendar import projection
from .models import PlannerItem
from .planner_board import cells_for_week
from .planner_notes import scope as notes_scope

FILTERS={"active":"Nezrušené","all":"Všechny","draft":"Rozpracované","planned":"Interně naplánované","cancelled":"Zrušené"}
MODES={"day":"Denní","week":"Týdenní","month":"Měsíční"}
STATUSES={"draft":"Rozpracováno","planned":"Interně naplánováno","cancelled":"Zrušeno"}
FULFILLMENT={"confirmed":"Potvrzeno","dispatched":"Na cestě","partial":"Částečně dodáno","delivered":"Beton dodán","complete":"Jízdy ukončeny","unknown":"Neúplný objem"}
STYLE="""<style>
@page {size:A4 portrait;margin:13mm}
* {box-sizing:border-box}
body {font:14px/1.45 system-ui,sans-serif;color:#18251d;max-width:1000px;margin:24px auto;padding:0 16px}
h1 {font-size:23px;margin:0 0 8px} h2 {font-size:17px;margin:20px 0 6px}
p {margin:5px 0} table {border-collapse:collapse;width:100%;margin:8px 0 16px;table-layout:fixed}
th,td {border:1px solid #aeb8af;padding:6px;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th {background:#e8eee8} small {font-size:12px} thead {display:table-header-group}
tr {break-inside:avoid} h2 {break-after:avoid}
@media print {body {margin:0;padding:0;max-width:none;font-size:10pt} .screen-only {display:none!important} th {background:none}}
</style>"""

def shown(status,selected):
    return selected=="all" or (status!="cancelled" if selected=="active" else status==selected)

def count(day,selected):
    return sum(value for status,value in day["order_counts"].items() if shown(status,selected))

def decimal(value):
    return value.replace(".",",")

def dmy(value):
    d=date.fromisoformat(value)
    return f"{d.day}. {d.month}. {d.year}"

def items_text(order):
    return "; ".join(f'{item["name"]} · {decimal(item["quantity"])} {"m³" if item["unit"]=="m3" else item["unit"]}' for item in order["items"])

def order_state(order):
    stage=order["fulfillment"]["status"]
    label=STATUSES[order["status"]]
    if order["status"]!="cancelled" and stage in FULFILLMENT:
        label+=" · "+FULFILLMENT[stage]
    if order["unclassified"]:
        label+=" · Neúplný objem"
    if order["status"]!="cancelled" and order["fulfillment"]["underallocated"]:
        label+=" · Chybí rezervace"
    return label

def day_html(day,selected):
    entries=[o for o in day["orders"] if shown(o["status"],selected)]
    rows=format_html_join("", "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>",
        ((o["scheduled_local"][11:],o["customer_name"],items_text(o),order_state(o)) for o in entries))
    table=format_html('<table><thead><tr><th style="width:12%">Čas</th><th style="width:26%">Zákazník</th><th style="width:37%">Položky</th><th>Stav</th></tr></thead><tbody>{}</tbody></table>',rows) if entries else format_html("<p>{}</p>","Žádné objednávky podle filtru.")
    return format_html("<section><h2>{}</h2><p>Objednávky dle filtru: {} · Plán: {} m³ · Rozpracováno: {} m³ · Neúplný objem: {}</p>{}</section>",
        dmy(day["date"]),count(day,selected),decimal(day["planned_m3"]),decimal(day["draft_m3"]),day["unclassified"],table)

def planner_html(actor,org,plant_id,plan):
    plant=notes_scope(actor,org,uuid_value(plant_id))
    start=date.fromisoformat(plan["start"])
    end=date.fromisoformat(plan["until_exclusive"])
    week=start-timedelta(days=start.weekday())
    cells=cells_for_week(plant,week).exclude(text="")
    rows=[]
    for cell in cells:
        if cell.slot.startswith("check-"):
            label=("☑ " if cell.done else "☐ ")+"Úkol týdne "+cell.slot.split("-")[1]
        elif cell.slot=="daily":
            if not start<=cell.day<end:
                continue
            label="Poznámky "+dmy(cell.day.isoformat())
        else:
            label="Velmi důležité" if cell.slot=="important" else "Nezapomeň"
        rows.append((label,cell.text))
    items=list(PlannerItem.objects.filter(plant=plant,day__gte=start,day__lt=end).order_by("day","time","id")[:501])
    if len(items)>500:
        raise ValidationError("Příliš mnoho položek pro tento výtisk. Zvolte kratší období.")
    for item in items:
        label=("☑ " if item.closed else "☐ ")+"Úkol" if item.kind=="task" else "Poznámka"
        label+=" "+dmy(item.day.isoformat())
        if item.time:
            label+=" "+item.time.strftime("%H:%M")
        rows.append((label,item.text+("\n"+item.description if item.description else "")))
    if not rows:
        return ""
    content=format_html_join("",'<tr><th scope="row">{}</th><td style="white-space:pre-wrap">{}</td></tr>',rows)
    return format_html("<section><h2>Interní úkoly a poznámky</h2><table>{}</table></section>",content)


@transaction.atomic
def printable(actor,org,plant_id,anchor,view,selected,include_planner=False):
    if selected not in FILTERS:
        raise ValidationError("Neplatný filtr tisku.")
    org=Organization.objects.select_for_update().get(pk=org.pk)
    plan=projection(actor,org,plant_id,anchor,view,include_payment=False)
    generated=timezone.localtime(timezone.now(),ZoneInfo(plan["timezone"])).strftime("%d.%m.%Y %H:%M:%S")
    last=(date.fromisoformat(plan["until_exclusive"])-timedelta(days=1)).isoformat()
    title=format_html("<h1>{} plán betonárky</h1><p><strong>{}</strong> · {} – {}</p><p>Filtr: {} · Objednávky dle filtru: {} · Vygenerováno: {} ({})</p>",
        MODES[view],plan["plant_name"],dmy(plan["start"]),dmy(last),FILTERS[selected],
        sum(count(d,selected) for d in plan["days"]),generated,plan["timezone"])
    if view=="month":
        rows=format_html_join("", "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>",
            ((dmy(d["date"]),count(d,selected),decimal(d["planned_m3"]),decimal(d["draft_m3"]),d["unclassified"]) for d in plan["days"]))
        content=format_html("<table><thead><tr><th>Datum</th><th>Objednávky dle filtru</th><th>Plán m³</th><th>Rozpracováno m³</th><th>Neúplný objem</th></tr></thead><tbody>{}</tbody></table>",rows)
    else:
        content=format_html_join("","{}",((day_html(d,selected),) for d in plan["days"]))
    planner=planner_html(actor,org,plant_id,plan) if include_planner and view!="month" else ""
    privacy="Kontakty, adresy a ceny nejsou součástí výtisku." if include_planner and view!="month" else "Kontakty, adresy, ceny a interní poznámky nejsou součástí výtisku."
    # Only static HTML and escaped values; no scripts, embedded resources or raw order payload.
    return ("<!doctype html><html lang=\"cs\"><head><meta charset=\"utf-8\"><title>Plán betonárky – tisk</title>"+STYLE+
        "</head><body><p class=\"screen-only\">Tisk nebo uložení do PDF: Ctrl+P (nebo nabídka prohlížeče). Po použití kartu zavřete.</p>"+
        str(title)+"<p>Interní plán, nikoli potvrzení objednávky nebo doklad výroby. Objemy betonu jsou dle stavu bez ohledu na filtr; starší nezařazené položky mohou být neúplné. "+privacy+"</p>"+
        str(content)+str(planner)+"</body></html>")

@never_cache
@require_GET
def print_calendar(request,organization_id):
    org,error=scoped(request,organization_id)
    if error is not None:
        return error
    try:
        html=printable(request.user,org,request.GET.get("plant"),request.GET.get("date"),
            request.GET.get("view"),request.GET.get("status","active"),request.GET.get("planner")=="1")
    except (PermissionDenied,ValidationError) as exc:
        return fail(exc)
    response=HttpResponse(html,content_type="text/html; charset=utf-8")
    response["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    response["Referrer-Policy"]="no-referrer"
    response["X-Content-Type-Options"]="nosniff"
    return response
