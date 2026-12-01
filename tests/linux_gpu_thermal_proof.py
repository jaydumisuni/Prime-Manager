"""Bounded real GPU rendering and native source comparison, no added dependencies.

The worker opens EGL deliberately for this qualification, never as part of
Manager startup. No display modes, clocks, thermal controls or power settings
are changed. No CPU burn if the package is already warm.
"""
import ctypes as C
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app/providers"))
import linux_native as native
P=C.c_void_p
I=C.c_int
U=C.c_uint

def bind(lib,name,restype,args):
    f=getattr(lib,name);f.restype=restype;f.argtypes=args
    return f

def package():
    for p in Path("/sys/class/thermal").glob("thermal_zone*"):
        if native.read(p/"type",128)=="x86_pkg_temp":
            v=native.integer(native.read(p/"temp",128))
            if v is not None:return p,v
    return None,None

def worker():
    egl=C.CDLL("libEGL.so.1")
    gl=C.CDLL("libGLESv2.so.2")
    platform=bind(egl,"eglGetPlatformDisplay",P,[U,P,P])
    display=platform(0x31DD,None,None) # EGL_PLATFORM_SURFACELESS_MESA
    if not display:raise RuntimeError("No surfaceless EGL display")
    init=bind(egl,"eglInitialize",U,[P,C.POINTER(I),C.POINTER(I)])
    terminate=bind(egl,"eglTerminate",U,[P])
    if not init(display,C.byref(I()),C.byref(I())):raise RuntimeError("EGL initialization failed")
    surface=context=None
    try:
        bind_api=bind(egl,"eglBindAPI",U,[U])
        assert bind_api(0x30A0)
        choose=bind(egl,"eglChooseConfig",U,[P,C.POINTER(I),C.POINTER(P),I,C.POINTER(I)])
        attrib=(I*13)(0x3033,1,0x3040,4,0x3024,8,0x3023,8,0x3022,8,0x3021,8,0x3038)
        config=P();count=I()
        assert choose(display,attrib,C.byref(config),1,C.byref(count)) and count.value
        surface=bind(egl,"eglCreatePbufferSurface",P,[P,P,C.POINTER(I)])(display,config,(I*5)(0x3057,1024,0x3056,1024,0x3038))
        context=bind(egl,"eglCreateContext",P,[P,P,P,C.POINTER(I)])(display,config,None,(I*3)(0x3098,2,0x3038))
        assert surface and context
        make_current=bind(egl,"eglMakeCurrent",U,[P,P,P,P])
        assert make_current(display,surface,surface,context)
        renderer=bind(gl,"glGetString",C.c_char_p,[U])(0x1F01).decode()
        if re.search(r"llvmpipe|softpipe|software|swrast",renderer,re.I):
            raise RuntimeError("Software renderer: "+renderer)
        clear_color=bind(gl,"glClearColor",None,[C.c_float]*4)
        clear=bind(gl,"glClear",None,[U])
        finish=bind(gl,"glFinish",None,[])
        read_pixels=bind(gl,"glReadPixels",None,[I,I,I,I,U,U,P])
        pixel=(C.c_ubyte*4)()
        print(json.dumps({"renderer":renderer}),flush=True)
        total=0
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            _,temp=package()
            if temp is None or temp>=82000:break
            clear_color(1.0,0.0,0.0,1.0)
            clear(0x4000)
            read_pixels(0,0,1,1,0x1908,0x1401,pixel)
            finish()
            assert pixel[0]>=250 and pixel[1]==0 and pixel[2]==0,list(pixel)
            total+=1
            time.sleep(.025)
        counters=[]
        for p in Path("/proc/self/fdinfo").glob("*"):
            raw=native.read(p,8192) or ""
            for line in raw.splitlines():
                if line.startswith("drm-engine-render:"):counters.append(line)
        print(json.dumps({"frames":total,"render_counters":counters,"pixel":list(pixel)}),flush=True)
        # Keep existing DRM clients alive for independent explicit inspection.
        time.sleep(3)
    finally:
        if context and surface:
            make_current(display,None,None,None)
        if context:bind(egl,"eglDestroyContext",U,[P,P])(display,context)
        if surface:bind(egl,"eglDestroySurface",U,[P,P])(display,surface)
        terminate(display)

def read_view():
    r=subprocess.run(["node",str(ROOT/"app/providers/linux-read.mjs")],capture_output=True,text=True,timeout=25)
    assert r.returncode==0,r.stderr
    v=json.loads(r.stdout)
    gpu=next((x for x in v["pages"]["Compute"]["rows"] if x["id"].startswith("Display:") and x["detail"].get("GPU driver")=="i915"),None)
    sensor=next((x for x in v["pages"]["Power"]["rows"] if x["detail"].get("Type")=="x86_pkg_temp"),None)
    assert gpu and sensor
    p=Path("/sys/class/drm")/gpu["id"].split(":",1)[1]
    f=gpu["detail"].get("Actual GPU frequency (MHz)")
    t=int(sensor["detail"]["Temperature (m°C)"])
    assert f is not None and str(f).isdigit(),gpu
    assert v["overview"][4]["value"] is None
    assert v["overview"][5]["value"]==str(t/1000).removesuffix(".0")+" °C",v["overview"][5]
    return {"gpu":gpu["id"],"frequency_mhz":int(f),"temperature_mC":t,
            "independent_frequency_mhz":native.integer(native.read(p/"gt_act_freq_mhz",128)),
            "independent_temperature_mC":package()[1],"pressure":[x["id"] for x in v["pages"]["Compute"]["rows"] if x["id"].startswith("pressure:")]}

def main():
    baseline=read_view()
    receipt={"baseline":baseline,"status":"NOT_YET_PROVEN","samples":[]}
    if baseline["temperature_mC"]>=82000:
        receipt["reason"]="Thermal guard: package already at or above 82 C"
        print(json.dumps(receipt));return 1
    p=subprocess.Popen([sys.executable,"-B",__file__,"--worker"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        first=p.stdout.readline()
        if not first:raise RuntimeError(p.stderr.read())
        receipt["renderer"]=json.loads(first)["renderer"]
        while p.poll() is None and len(receipt["samples"])<4:
            receipt["samples"].append(read_view())
            if receipt["samples"][-1]["temperature_mC"]>=82000:break
        line=p.stdout.readline()
        assert line,p.stderr.read()
        receipt["worker"]=json.loads(line)
        row=native.process(p.pid,native.boot(),{})
        assert row
        detail=native.deep_process(row["id"])
        gpu_section=next(x for x in detail["sections"] if x["title"]=="GPU client engine time")
        receipt["manager_gpu_clients"]=gpu_section["rows"]
        render=[r["values"] for r in gpu_section["rows"] if r["values"]["Engine"]=="render"]
        assert render and any(int(r["Engine time (ns)"])>0 for r in render),gpu_section
        assert len({(r["Driver"],r["Device"],r["Client"],r["Engine"]) for r in render})==len(render)
        rest,err=p.communicate(timeout=10)
        assert p.returncode==0,err
        assert receipt["worker"]["frames"]>0,receipt
        assert receipt["worker"]["render_counters"],receipt
        independent={int(x.split()[1]) for x in receipt["worker"]["render_counters"]}
        assert any(int(r["Engine time (ns)"]) in independent for r in render),receipt
        assert receipt["samples"],receipt
        receipt["after"]=read_view()
        receipt["frequency_changed"]=len({v["frequency_mhz"] for v in [baseline,*receipt["samples"],receipt["after"]]})>1
        receipt["temperature_changed"]=len({v["temperature_mC"] for v in [baseline,*receipt["samples"],receipt["after"]]})>1
        receipt["status"]="PASS" if receipt["temperature_changed"] and render else "PARTIAL"
    finally:
        if p.poll() is None:p.kill();p.wait(timeout=3)
    receipt["cleanup"]=True
    print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt["status"]=="PASS" else 1
if __name__=="__main__":
    if "--worker" in sys.argv:worker()
    else:sys.exit(main())
