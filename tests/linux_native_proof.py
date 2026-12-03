"""Standalone Linux backend proof. Effects target only disposable child processes."""
import importlib.util
import fcntl
import json
import tempfile
import os
import socket
import threading
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("linux_native",Path(__file__).resolve().parents[1]/"app/providers/linux_native.py")
native=importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

def stable_revision(child):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        if child.poll() is not None:
            raise AssertionError("Disposable target exited")
        row=native.process(child.pid,native.boot(),{})
        if row and row["action_revision"] and native.action_revision(child.pid,int(row["start"]))==row["action_revision"]:
            return row["id"],row["action_revision"]
        time.sleep(.025)
    raise AssertionError("Disposable revision did not stabilize")

class NativeProof(unittest.TestCase):
    def test_own_process_and_deep_inspection(self):
        b=native.boot()
        self.assertTrue(b)
        p=native.process(os.getpid(),b,{})
        self.assertIsNotNone(p)
        self.assertEqual(p["pid"],os.getpid())
        self.assertEqual(native.parse_target(p["id"]),(os.getpid(),int(p["start"])))
        detail=native.deep_process(p["id"])
        self.assertEqual(detail["target"],p["id"])
        self.assertEqual(detail["state"],"PARTIAL")
        self.assertTrue(any(s["title"]=="Threads" and s["rows"] for s in detail["sections"]))
        self.assertTrue(any(s["title"]=="Memory maps" for s in detail["sections"]))

    def test_deep_thread_file_and_socket_observations(self):
        stop=threading.Event()
        started=threading.Event()
        def worker():
            started.set()
            stop.wait(5)
        thread=threading.Thread(target=worker,name="fixture-thread")
        thread.start()
        try:
            self.assertTrue(started.wait(2))
            with tempfile.TemporaryDirectory() as root, socket.socket() as listener, socket.socket(socket.AF_UNIX) as unix:
                file=Path(root)/"removed.txt"
                with file.open("x+b") as handle:
                    handle.write(b"fixture")
                    handle.flush()
                    file.unlink()
                    listener.bind(("127.0.0.1",0));listener.listen(1)
                    unix.bind(str(Path(root)/"socket"));unix.listen(1)
                    p=native.process(os.getpid(),native.boot(),{})
                    result=native.deep_process(p["id"])
                    sections={x["title"]:x for x in result["sections"]}
                    threads=[r["values"] for r in sections["Threads"]["rows"]]
                    observed=next(x for x in threads if x["TID"]==str(thread.native_id))
                    raw=native.proc_stat(os.getpid(),thread.native_id)
                    self.assertEqual(observed["Instance"],f"thread:{native.boot()}:{os.getpid()}:{p['start']}:{thread.native_id}:{raw['start']}")
                    self.assertEqual(int(observed["CPU time (µs)"]),int(observed["CPU_ticks"])*1000000//native.CLK)
                    rows=[r["values"] for r in sections["Open files / deleted-open files"]["rows"]]
                    opened=next(r for r in rows if r["FD"]==str(handle.fileno()))
                    self.assertEqual(opened["Inode"],str(os.fstat(handle.fileno()).st_ino))
                    self.assertEqual(opened["Kernel deleted-path marker"],"Present")
                    self.assertEqual(opened["Position"],"7")
                    connections=[r["values"] for r in sections["Sockets / listeners"]["rows"]]
                    tcp=next(x for x in connections if x["Inode"]==str(os.fstat(listener.fileno()).st_ino))
                    self.assertEqual(tcp["Local"],"127.0.0.1:"+str(listener.getsockname()[1]))
                    self.assertEqual(tcp["State"],"LISTEN")
                    local=next(x for x in connections if x["Inode"]==str(os.fstat(unix.fileno()).st_ino))
                    self.assertEqual(local["Local"],unix.getsockname())
                    self.assertEqual(local["State"],"LISTEN")
        finally:
            stop.set()
            thread.join(3)

    def test_native_endpoint_decoding_and_replaced_thread(self):
        loopback=int.from_bytes(socket.inet_pton(socket.AF_INET,"127.0.0.1"),sys.byteorder)
        self.assertEqual(native.socket_endpoint(f"{loopback:08X}:0050"),"127.0.0.1:80")
        ip6=socket.inet_pton(socket.AF_INET6,"::1")
        raw="".join(f"{int.from_bytes(ip6[i:i+4],sys.byteorder):08X}" for i in range(0,16,4))
        self.assertEqual(native.socket_endpoint(raw+":01BB",True),"[::1]:443")
        self.assertIsNone(native.socket_endpoint("bad"))
        a={"pid":42,"start":1,"name":"old","state":"S","ticks":7,"nice":0}
        with patch.object(native,"proc_stat",side_effect=[a,{**a,"start":2}]),patch.object(native,"kv",return_value={}):
            self.assertEqual(native.thread_observations(1,1,["42"]),[])

    def test_bounded_command_output_and_deadline(self):
        with patch.object(native,"MAX_TEXT",1024):
            self.assertEqual(native.command([sys.executable,"-c","print('ok')"]),"ok\n")
            self.assertIsNone(native.command([sys.executable,"-c","print('x'*2048)"]))
            self.assertIsNone(native.command([sys.executable,"-c","import time;time.sleep(2)"],timeout=.1))

    def test_service_history_keeps_boot_and_invocation_separate(self):
        b=native.boot().replace("-","")
        events=[{"_BOOT_ID":b,"__CURSOR":"cursor-1","__REALTIME_TIMESTAMP":"9007199254740993","_SYSTEMD_INVOCATION_ID":"older","EXIT_CODE":"exited","EXIT_STATUS":"1","USER_UNIT":"fixture.service"},
                {"_BOOT_ID":"different","__CURSOR":"cursor-2"},
                {"_BOOT_ID":b,"__CURSOR":"cursor-3","_SYSTEMD_INVOCATION_ID":["invalid"]}]
        with patch.object(native,"command",return_value="\n".join(json.dumps(e) for e in events)) as call:
            history=native.service_history("user","fixture.service")
        self.assertIn("--user-unit=fixture.service",call.call_args.args[0])
        self.assertEqual(len(history["rows"]),2)
        self.assertEqual(history["rows"][0]["values"]["Realtime (µs)"],"9007199254740993")
        self.assertEqual(history["rows"][0]["values"]["Invocation"],"older")
        self.assertEqual(history["rows"][0]["values"]["Exit status"],"1")
        self.assertEqual(history["rows"][0]["values"]["Reported unit"],"fixture.service")
        self.assertIsNone(history["rows"][1]["values"]["Exit status"])
        self.assertIsNone(history["rows"][1]["values"]["Invocation"])

    def test_stale_target_and_invalid_scope(self):
        s=native.proc_stat(os.getpid())
        wrong=f"process:{native.boot()}:{os.getpid()}:{s['start']+1}"
        self.assertNotEqual(native.process_action(wrong,"force-stop")["result"],"SUCCESS")
        with self.assertRaises(ValueError):
            native.parse_target("process:wrong:1:1")
        with self.assertRaises(ValueError):
            native.parse_unit("service:wrong:system:sample.service:abc")

    @unittest.skipUnless(hasattr(os,"pidfd_open") and hasattr(native.signal,"pidfd_send_signal"),"pidfd support required")
    def test_disposable_child_suspend_resume_terminate(self):
        child=subprocess.Popen(["sleep","30"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            self.assertEqual(native.process_action(target,"suspend")["result"],"SUCCESS")
            self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
            self.assertEqual(native.process_action(target,"resume")["result"],"SUCCESS")
            self.assertEqual(native.process_action(target,"terminate")["result"],"SUCCESS")
            child.wait(timeout=3)
            self.assertIsNotNone(child.returncode)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)

    @unittest.skipUnless(hasattr(os,"pidfd_open") and hasattr(native.signal,"pidfd_send_signal"),"pidfd support required")
    def test_disposable_child_force_stop(self):
        child=subprocess.Popen(["sleep","30"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            self.assertEqual(native.process_action(target,"force-stop")["result"],"SUCCESS")
            self.assertEqual(child.wait(timeout=3),-native.signal.SIGKILL)
            self.assertNotEqual(native.process_action(target,"force-stop")["result"],"SUCCESS")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)

    @unittest.skipUnless(hasattr(os,"pidfd_open"),"pidfd support required")
    def test_disposable_leader_scheduling(self):
        child=subprocess.Popen(["sleep","30"])
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            nice=os.getpriority(os.PRIO_PROCESS,child.pid)
            requested=min(19,nice+3)
            result=native.scheduling_action(target,"set-priority",str(requested))
            self.assertEqual(result["result"],"SUCCESS",result)
            self.assertEqual(os.getpriority(os.PRIO_PROCESS,child.pid),requested)
            cpu=min(os.sched_getaffinity(child.pid))
            result=native.scheduling_action(target,"set-affinity",str(cpu))
            self.assertEqual(result["result"],"SUCCESS",result)
            self.assertEqual(os.sched_getaffinity(child.pid),{cpu})
            self.assertEqual(native.scheduling_action(target,"set-affinity","bad")["result"],"UNAVAILABLE")
        finally:
            child.kill()
            child.wait(timeout=3)

    @unittest.skipUnless(hasattr(os,"pidfd_open"),"pidfd support required")
    def test_disposable_captured_tree(self):
        child=subprocess.Popen([sys.executable,"-c","import subprocess,time; c=subprocess.Popen(['sleep','30']); print(c.pid,flush=True); time.sleep(30)"],stdout=subprocess.PIPE,text=True)
        leaf=int(child.stdout.readline())
        fd=os.pidfd_open(leaf)
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            result=native.process_tree_action(target)
            self.assertEqual(result["result"],"SUCCESS",result)
            self.assertEqual(result["coverage"],"CAPTURED_TREE_ONLY")
            self.assertEqual(result["captured"],2)
            self.assertTrue(native.pidfd_exited(fd))
            child.wait(timeout=3)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)
            if not native.pidfd_exited(fd):
                native.signal.pidfd_send_signal(fd,native.signal.SIGKILL)
            os.close(fd)
            child.stdout.close()

    def test_conflicting_manager_effects_are_not_dispatched(self):
        child=subprocess.Popen(["sleep","30"])
        try:
            target,revision=stable_revision(child)
            with tempfile.TemporaryDirectory(prefix="manager-lock-proof-") as root:
                env={**os.environ,"XDG_RUNTIME_DIR":root}
                path=Path(root)/"prime-manager-native-actions.lock"
                with path.open("x") as lock:
                    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    cmd=[sys.executable,str(Path(native.__file__)),"action",target,"suspend","--revision",revision]
                    blocked=json.loads(subprocess.check_output(cmd,env=env,text=True,timeout=5))
                    self.assertEqual(blocked["result"],"UNAVAILABLE")
                    self.assertIn("Another Manager",blocked["reason"])
                    self.assertNotIn(native.proc_stat(child.pid)["state"],{"T","t"})
                allowed=json.loads(subprocess.check_output(cmd,env=env,text=True,timeout=5))
                self.assertEqual(allowed["result"],"SUCCESS")
                self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
        finally:
            child.kill()
            child.wait(timeout=3)

    def test_systemd_descriptor_rejects_changed_activation(self):
        before={"Id":"proof.service","LoadState":"loaded","NeedDaemonReload":"no","FragmentPath":"/fixture/proof.service",
                "DropInPaths":"","UnitFileState":"disabled","ActiveState":"active","InvocationID":"old"}
        with patch.object(native,"boot",return_value="fixture-boot"),patch.object(native,"unit_definition_revision",return_value="fixture-definition"):
            target=native.unit_token("user",before)
            after={**before,"InvocationID":"new"}
            self.assertNotEqual(target,native.unit_token("user",after))
            with patch.object(native,"unit_records",return_value={"proof.service":after}),patch.object(native.subprocess,"run") as call:
                result=native.service_action(target,"stop-service")
                self.assertEqual(result["result"],"UNAVAILABLE")
                call.assert_not_called()

    def test_optional_startup_deferred_after_essential_scopes(self):
        calls=[]
        def command(args,timeout=2):
            calls.append(args)
            return "sample.service loaded active running Fixture" if "list-units" in args else ""
        with patch.object(native,"command",side_effect=command),patch.object(native,"unit_records",return_value={}):
            services,activation,coverage=native.systemd_inventory(lambda:False)
        self.assertEqual({r["scope"] for r in services},{"system","user"})
        self.assertTrue(coverage["system"] and coverage["user"])
        self.assertFalse(coverage["system_startup"] or coverage["user_startup"])
        self.assertEqual(activation,[])
        self.assertTrue(all("list-units" in a for a in calls))
        self.assertEqual(len(calls),2)

    def test_dormant_and_deferred_optional_device_reads(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for runtime,allowed in (("suspended",True),("active",False),("active",True)):
                with self.subTest(runtime=runtime,allowed=allowed):
                    paths=[]
                    def entries(path,maximum):
                        return (["card1"],True) if path==root/"class/drm" else (["0000:00:02.0"],True) if path==root/"bus/pci/devices" else ([],True)
                    def read(path,limit=native.MAX_TEXT):
                        paths.append(str(path))
                        if str(path).endswith("runtime_status"):return runtime
                        if str(path).endswith("freq_mhz"):return "350"
                        return None
                    with patch.object(native,"SYS",root),patch.object(native,"entries",side_effect=entries),patch.object(native,"read",side_effect=read),patch.object(native,"link",return_value="/fixture/i915"),patch.object(native,"device_identity",return_value="fixture-instance"):
                        hardware,*_=native.devices(lambda:allowed)
                    gpu=next(x for x in hardware if x["id"]=="Display:card1")
                    observed=runtime=="active" and allowed
                    self.assertEqual(gpu["facts"]["Actual GPU frequency (MHz)"],"350" if observed else None)
                    self.assertEqual(any(x.endswith("gt_act_freq_mhz") for x in paths),observed)
                    self.assertEqual(any(x.endswith("current_link_speed") for x in paths),observed)
                    self.assertIsNone(gpu["facts"]["GPU utilization (%)"])

    def test_device_detail_identity_and_health_provenance(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root)
            path=base/"class/block/sdz"
            path.mkdir(parents=True)
            (path/"diskseq").write_text("1")
            (path/"dev").write_text("8:240")
            (path/"size").write_text("4096")
            (path/"device").mkdir()
            (path/"device/model").write_text("fixture disk")
            with patch.object(native,"SYS",base),patch.object(native.shutil,"which",return_value=None):
                token=native.device_detail_target("Block","sdz",native.device_identity(path,"diskseq"))
                result=native.device_detail(token)
                self.assertEqual(result["sections"][0]["facts"]["Model"],"fixture disk")
                self.assertEqual(result["sections"][1]["state"],"UNAVAILABLE")
                self.assertNotIn("SMART overall assessment",result["sections"][1]["facts"])
                self.assertEqual(native.dispatch_action(token,"force-stop")["result"],"UNAVAILABLE")
                (path/"diskseq").write_text("2")
                self.assertEqual(native.device_detail(token)["state"],"UNAVAILABLE")
                self.assertIsNone(native.device_detail_target("Block","../sdz","fixture"))
    def test_pci_detail_identity_and_assignment_facts(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root)
            path=base/"bus/pci/devices/0000:02:00.0"
            path.mkdir(parents=True)
            (path/"device").write_text("0xa80d")
            (path/"vendor").write_text("0x144d")
            (path/"iommu_group").symlink_to("/fixture/groups/17")
            with patch.object(native,"SYS",base):
                target=native.device_detail_target("PCI",path.name,native.device_identity(path,"device"))
                self.assertIsNotNone(target)
                detail=native.device_detail(target)
                facts=detail["sections"][0]["facts"]
                self.assertEqual(facts["IOMMU group"],"17")
                self.assertEqual(facts["Vendor"],"0x144d")
                self.assertNotIn("Negotiated link speed",facts)
                self.assertIsNone(native.device_detail_target("PCI","0000:02:00/0","fixture"))
                (path/"device").write_text("0xa80e")
                self.assertEqual(native.device_detail(target)["state"],"UNAVAILABLE")

    def test_smart_failure_bitmask_exact_endurance_and_counter(self):
        d={"smart_status":{"passed":False},"nvme_smart_health_information_log":{"percentage_used":105,"media_errors":9007199254740993,"critical_warning":1},"ata_smart_attributes":{"table":[{"id":5,"raw":{"value":17}}]}}
        facts=native.smart_facts(d,8)
        self.assertEqual(facts["SMART overall assessment"],"FAILED")
        self.assertEqual(facts["Estimated endurance used (%)"],"105")
        self.assertEqual(facts["Media/data integrity errors"],"9007199254740993")
        self.assertEqual(facts["ATA raw attribute 5"],"17")
        self.assertEqual(native.smart_facts(d,2),{})
        self.assertEqual(native.smart_facts({"smart_status":{"passed":"yes"}},0),{})
    def test_block_health_missing_tool_and_runtime_guard(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)
            (path/"partition").write_text("1")
            with patch.object(native.shutil,"which",return_value="/fixture/smartctl"),patch.object(native,"command_result") as command:
                facts,reason=native.block_health("sdz1",path)
                self.assertEqual(facts,{})
                self.assertIn("whole",reason)
                command.assert_not_called()

    def test_selected_sensor_and_throttle_detail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def put(path,value):
                p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value)
            sensor="class/hwmon/hwmon1/"
            put(sensor+"name","fixture")
            put(sensor+"device/power/runtime_status","active")
            put(sensor+"temp1_input","-5000")
            put(sensor+"temp1_label","Fixture")
            put(sensor+"fan1_input","1200")
            put(sensor+"fan2_input","bad")
            put(sensor+"humidity1_input","55000")
            cpu="devices/system/cpu/cpu0/"
            put(cpu+"topology/core_id","0")
            put(cpu+"thermal_throttle/package_throttle_count","9007199254740993")
            put(cpu+"thermal_throttle/core_throttle_count","0")
            with patch.object(native,"SYS",root):
                hw,_,_,power=native.devices()
                sources={r["id"]:r for r in power}
                self.assertIn("Hwmon:hwmon1",sources)
                self.assertIn("CPU:cpu0",sources)
                self.assertNotIn("Reading",sources["Hwmon:hwmon1"]["facts"])
                token=sources["Hwmon:hwmon1"]["detail_target"]
                detail=native.device_detail(token)
                self.assertEqual(detail["state"],"PARTIAL")
                rows={r["id"]:r["values"] for r in detail["sections"][1]["rows"]}
                self.assertEqual(rows["temp1"]["Reading"],"-5000")
                self.assertEqual(rows["fan1"]["Unit"],"RPM")
                self.assertEqual(rows["fan1"]["Reading"],"1200")
                self.assertEqual(rows["humidity1"]["Unit"],"m%")
                self.assertNotIn("fan2",rows)
                put(sensor+"device/power/runtime_status","suspended")
                real=native.read
                with patch.object(native,"read",wraps=real) as read:
                    detail=native.device_detail(token)
                    self.assertEqual(detail["sections"][1]["state"],"UNAVAILABLE")
                    self.assertFalse(any(str(c.args[0]).endswith("_input") for c in read.call_args_list))
                put(sensor+"name","replacement")
                self.assertEqual(native.device_detail(token)["state"],"UNAVAILABLE")
                throttles=native.device_detail(sources["CPU:cpu0"]["detail_target"])["sections"][1]
                self.assertEqual(throttles["facts"]["package_throttle_count"],"9007199254740993")
                self.assertEqual(throttles["facts"]["core_throttle_count"],"0")
                self.assertIn("Not a current throttling flag",throttles["reason"])

    def test_power_transition_and_gpu_constraints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def put(path,value):
                p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value)
            sensor=root/"class/hwmon/hwmon1"
            put("class/hwmon/hwmon1/fan1_input","1200")
            real=native.read
            states=iter(["active","suspended"])
            def read(p,limit=native.MAX_TEXT):
                if str(p).endswith("runtime_status"):return next(states)
                return real(p,limit)
            with patch.object(native,"read",side_effect=read):
                self.assertEqual(native.hwmon_detail(sensor)["rows"],[])
            pci="bus/pci/devices/0000:00:02.0/"
            put(pci+"device","0x1234")
            put(pci+"power/runtime_status","active")
            put(pci+"drm/card1/gt_min_freq_mhz","300")
            put(pci+"drm/card1/gt_max_freq_mhz","1150")
            (root/pci/"driver").symlink_to("/fixture/i915")
            with patch.object(native,"SYS",root):
                target=native.device_detail_target("PCI","0000:00:02.0",native.device_identity(root/pci,"device"))
                facts=native.device_detail(target)["sections"][-1]["facts"]
                self.assertEqual(facts["card1 Configured minimum (MHz)"],"300")
                self.assertEqual(facts["card1 Configured maximum (MHz)"],"1150")
                put(pci+"power/runtime_status","suspended")
                self.assertEqual(native.device_detail(target)["sections"][-1]["state"],"UNAVAILABLE")

    def test_selected_usb_and_battery_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def put(path,value):
                p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value)
            usb="bus/usb/devices/2-7/"
            for key,value in {"devnum":"1","idVendor":"152d","idProduct":"0583","speed":"5000","version":"3.20"}.items():put(usb+key,value)
            battery="class/power_supply/BAT0/"
            for key,value in {"type":"Battery","cycle_count":"89","energy_full":"44000000","energy_full_design":"50000000"}.items():put(battery+key,value)
            with patch.object(native,"SYS",root):
                _,accessories,_,power=native.devices()
                detail=native.device_detail(accessories[0]["detail_target"])
                self.assertEqual(detail["sections"][0]["facts"]["Negotiated speed (Mb/s)"],"5000")
                self.assertEqual(detail["sections"][0]["facts"]["USB version"],"3.20")
                detail=native.device_detail(power[0]["detail_target"])
                self.assertEqual(detail["sections"][0]["facts"]["Cycle count"],"89")
                self.assertNotIn("Charge (%)",detail["sections"][0]["facts"])
                self.assertEqual(detail["sections"][0]["facts"]["Full energy (µWh)"],"44000000")

    def test_memory_events_keep_local_and_hierarchical_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"memory.events").write_text("oom 9007199254740993\noom_kill 7\nmax invalid\n")
            (root/"memory.events.local").write_text("oom 0\noom_kill 0\n")
            facts=native.memory_event_observations(root)
            self.assertEqual(facts["memory.events oom"],"9007199254740993")
            self.assertEqual(facts["memory.events.local oom_kill"],"0")
            self.assertNotIn("memory.events max",facts)
            self.assertNotIn("memory.events.local max",facts)
            self.assertEqual(native.memory_event_observations(None),{})

    def test_platform_chassis_and_battery_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);dmi=root/"class/dmi/id";dmi.mkdir(parents=True)
            supplies=root/"class/power_supply";supplies.mkdir(parents=True)
            (dmi/"chassis_type").write_text("3")
            (dmi/"product_name").write_text("Fixture desktop")
            with patch.object(native,"SYS",root):
                context=native.host_platform_context()
                self.assertEqual(context["chassis_type"],"Desktop")
                self.assertEqual(context["battery_observation"],"NONE_OBSERVED")
                self.assertIn("Not normally expected",context["battery_expectation"])
                battery=supplies/"BAT0";battery.mkdir()
                self.assertEqual(native.host_platform_context()["battery_observation"],"UNKNOWN")
                (battery/"type").write_text("Battery")
                self.assertEqual(native.host_platform_context()["battery_observation"],"OS_VISIBLE")
                (dmi/"chassis_type").write_text("10")
                context=native.host_platform_context()
                self.assertEqual(context["chassis_type"],"Notebook")
                self.assertIn("Normally expected",context["battery_expectation"])
                (battery/"type").unlink();battery.rmdir();supplies.rmdir()
                self.assertEqual(native.host_platform_context()["battery_observation"],"UNKNOWN")
                (dmi/"chassis_type").write_text("999")
                self.assertIsNone(native.host_platform_context()["chassis_type"])

    def test_cgroup_namespace_root_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cg=root/"fs/cgroup";cg.mkdir(parents=True)
            (cg/"memory.max").write_text("4294967296")
            (cg/"memory.events").write_text("oom_kill 2")
            with patch.object(native,"SYS",root):
                self.assertIsNone(native.group_path({"ControlGroup":"/"}))
                self.assertEqual(native.group_path({"ControlGroup":"/"},read_only=True),cg)
                self.assertEqual(native.memory_event_observations(native.group_path({"ControlGroup":"/"},read_only=True))["memory.events oom_kill"],"2")
                self.assertIsNone(native.group_path({"ControlGroup":"/../"},read_only=True))

    def test_native_snapshot_source(self):
        s=native.snapshot()
        self.assertEqual(s["schema"],"manager.native.linux.v1")
        self.assertTrue(s["cpu"].get("cpu"))
        self.assertTrue(s["memory_kib"].get("MemTotal"))
        self.assertTrue(any(p["pid"]==os.getpid() for p in s["processes"]))
        self.assertTrue(s["mounts"])
        self.assertTrue(s["network"])

if __name__=="__main__":
    unittest.main()
