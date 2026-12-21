"""Read-only fulfillment projection. This is not a production or invoice record."""
from decimal import Decimal
from django.core.exceptions import ValidationError

ZERO=Decimal("0")

def order_volume(order):
    total=ZERO
    for line in order.calculation.snapshot["lines"]:
        if line["unit"]=="m3":
            if not line.get("category"):
                raise ValidationError("Starší kalkulace nemá úplné zařazení produktů.")
            if line["category"]=="concrete":
                total+=Decimal(line["quantity"])
    return total

def stage(trip):
    if trip.cancelled:
        return "cancelled"
    if trip.returned_at is not None:
        return "returned"
    if trip.delivered_at is not None:
        return "delivered"
    if trip.departed_at is not None:
        return "dispatched"
    return "reserved"

def progress(order,trips=None):
    if trips is None:
        trips=order.trips.filter(cancelled=False)
    reserved=loaded=delivered=in_transit=allocated=ZERO
    open_count=0
    for trip in trips:
        state=stage(trip)
        if state=="cancelled":
            continue
        if state=="reserved":
            reserved+=trip.quantity_m3
            allocated+=trip.quantity_m3
        else:
            loaded+=trip.loaded_m3
            if trip.delivered_at is None:
                allocated+=trip.loaded_m3
                in_transit+=trip.loaded_m3
            else:
                delivered+=trip.delivered_m3
                allocated+=trip.delivered_m3
        open_count+=int(state!="returned")
    try:
        ordered=order_volume(order)
    except ValidationError:
        ordered=None
    remaining=None if ordered is None else ordered-allocated
    outstanding=None if ordered is None else ordered-delivered
    if order.status=="cancelled":
        status="cancelled"
    elif ordered is None:
        status="unknown"
    elif ordered==ZERO:
        status="not_applicable"
    elif delivered==ordered:
        status="complete" if open_count==0 else "delivered"
    elif delivered>ZERO:
        status="partial"
    elif in_transit>ZERO:
        status="dispatched"
    elif order.confirmed_at is not None:
        status="confirmed"
    else:
        status=order.status
    fmt=lambda x:None if x is None else format(x,".3f")
    return {"status":status,"ordered_m3":fmt(ordered),"booked_m3":fmt(allocated),
        "reserved_m3":fmt(reserved),"loaded_m3":fmt(loaded),"delivered_m3":fmt(delivered),
        "in_transit_m3":fmt(in_transit),"remaining_m3":fmt(remaining),"undelivered_m3":fmt(outstanding),
        "open_trips":open_count,"underallocated":order.confirmed_at is not None and remaining is not None and remaining>ZERO}
