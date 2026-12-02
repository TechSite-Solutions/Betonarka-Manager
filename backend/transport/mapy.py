"""Ephemeral Mapy.com previews; never persist or log provider responses or keys."""
import json
import math
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError
from django.conf import settings
from django.core.exceptions import ValidationError

class ProviderUnavailable(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def configured():
    return bool(getattr(settings,"MAPY_API_KEY",""))

def fetch(endpoint,params):
    if endpoint not in {"geocode","routing"} or not configured():
        raise ProviderUnavailable()
    url="https://api.mapy.com/v1/"+endpoint+"?"+urlencode(params)
    request=Request(url,headers={"X-Mapy-Api-Key":settings.MAPY_API_KEY,"Accept":"application/json"})
    try:
        with build_opener(NoRedirect()).open(request,timeout=8) as response:
            payload=response.read(2_000_001)
            if len(payload)>2_000_000:
                raise ValueError()
            value=json.loads(payload)
            if not isinstance(value,dict):
                raise ValueError()
            return value
    except (OSError,URLError,ValueError,TypeError) as exc:
        # Never return or log provider exception details (may contain confidential input).
        raise ProviderUnavailable() from None

def point(value):
    if not isinstance(value,dict):
        raise ValidationError("Vyberte platný bod trasy.")
    lon,lat=value.get("lon"),value.get("lat")
    if type(lon) not in (int,float) or type(lat) not in (int,float) or not (11.9<=lon<=19.0 and 48.4<=lat<=51.2):
        raise ValidationError("Bod musí ležet v oblasti České republiky.")
    return lon,lat

def geocode(address):
    data=fetch("geocode",{"query":address,"lang":"cs","limit":5,"locality":"cz","type":"regional.address"})
    result=[]
    items=data.get("items")
    if not isinstance(items,list):
        raise ProviderUnavailable()
    for item in items[:5]:
        try:
            pos=item["position"]
            lon,lat=point({"lon":pos["lon"],"lat":pos["lat"]})
            label=" · ".join(str(item.get(k,""))[:300] for k in ("name","location") if item.get(k))
            if label:
                result.append({"label":label,"lon":lon,"lat":lat})
        except (KeyError,TypeError,ValidationError):
            continue
    return result

def leg(start,end,departure,traffic=False):
    data=fetch("routing",{"start":",".join(map(str,start)),"end":",".join(map(str,end)),
        "routeType":"car_fast_traffic" if traffic else "car_fast","departure":departure,"lang":"cs"})
    result={}
    for key in ("length","duration"):
        v=data.get(key)
        if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=10_000_000:
            raise ProviderUnavailable()
        result[key]=math.ceil(v)
    points=data.get("routePoints",[])
    result["restricted"]=any(isinstance(p,dict) and p.get("restricted") is True for p in points) if isinstance(points,list) else False
    return result
