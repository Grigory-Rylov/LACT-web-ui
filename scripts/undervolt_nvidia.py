import json, urllib.request, sys

URL="http://127.0.0.1:8080/api"
def api(cmd,args=None):
    req=urllib.request.Request(URL,data=json.dumps({"command":cmd,**({"args":args} if args else {})}).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=15) as r:
        j=json.load(r)
    assert j["status"]=="ok",(j,)
    return j["data"]

import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("--apply", action="store_true", help="реально применить (без флага — dry-run)")
_ap.parse_args()
dry = not _ap.args.apply
targets=[d["id"] for d in api("list_devices") if d["id"].startswith("10DE")]
print("targets:",targets, "| dry-run" if dry else "| APPLYING")
for tid in targets:
    ci=api("device_clocks_info",{"id":tid})
    curve=ci["table"]["value"]["gpu_vf_curve"]
    curvem={str(p["index"]):{"clockspeed":(1750 if p["voltage"]>=825 else p["base_freq"]),"voltage":p["voltage"]} for p in curve}
    cfg={"power_cap":250.0,"min_core_clock":1750,"max_core_clock":1750,"gpu_vf_curve":curvem,"voltage_boost":0}
    print(tid,"pts:",len(curvem),"-> cap<=1750, 1750@>=825mV, power 250W")
    if dry: continue
    timer=api("set_gpu_config",{"id":tid,"config":cfg})
    api("confirm_pending_config",{"command":"confirm"})
    g=api("get_gpu_config",{"id":tid})
    print(tid,"timer:",timer,"saved:",bool(g),"power_cap:",g and g.get("power_cap"),
          "core:",g and g.get("min_core_clock"),"-",g and g.get("max_core_clock"))
