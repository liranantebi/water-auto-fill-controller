"""Replay the scenarios in real time (~70 s) against both builds. Called by run.sh.

Input line: "<low> <high> <leak volts> <joined> <command>"
Commands: reset, valve, enable, disable, cool0, t30 (Max Fill Timeout = 30 s),
hold, exthold (BOOT or external reset button held until the next command), maint, unmaint (Maintenance Mode on, off)
"""
import subprocess,time,os,re,shutil,threading,sys
S=sys.argv[1] if __name__=='__main__' else os.environ['SIM_BUILD']
def run(v,steps,dur,pref,fresh=True,boot_wait=False):
    d=f"{S}/pref_{v}_{pref}"; 
    if fresh: shutil.rmtree(d,ignore_errors=True)
    os.makedirs(d,exist_ok=True); inp=f"{d}/in"
    def w(x):
        with open(inp+".t","w") as f: f.write(x)
        os.replace(inp+".t",inp)
    w(steps[0][1]); out=[]
    p=subprocess.Popen([f"{S}/sim_{v}/.esphome/build/sim{v}/.pioenvs/sim{v}/program"],env={**os.environ,"SIM_IN":inp,"ESPHOME_PREFDIR":d,**({"SIM_BOOT_WAIT":"1"} if boot_wait else {})},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    t0=time.time()
    def rd():
        for l in p.stdout:
            l=re.sub(r"\x1b\[[0-9;]*m","",l).strip()
            if re.search(r"SIM|\[main|Blocked|script|blocking|took a long",l): out.append(f"   {time.time()-t0:5.1f}s {l[l.find(']: ')+3:] if ']: ' in l else l}")
    th=threading.Thread(target=rd,daemon=True); th.start()
    for t,x in steps[1:]:
        time.sleep(max(0,t0+t-time.time())); w(x)
    time.sleep(max(0,t0+dur-time.time())); alive=p.poll() is None; p.kill(); p.wait(); th.join(); p.stdout.close()
    return out+([] if alive else ["   !!! process died"])
def main():
    # input: low high volt joined cmd
    res={}
    def job(name,f): res[name]=f()
    J={}
    for v in ("old","new"):
        J[f"A {v}: bench, floating leak pin 0.6V, not joined"]=lambda v=v: run(v,[(0,"0 0 0.6 0 -")],16,"A")
        J[f"B {v}: high trips at 6s, killed 3.5s later, level drops below High, reboot"]=lambda v=v: run(v,[(0,"0 0 0 0 -"),(6,"0 1 0 0 -")],10.5,"B")+["   --- REBOOT, tank high now dry, low dry ---"]+run(v,[(0,"0 0 0 0 -")],12,"B",False)
        J[f"E {v}: normal fill, low wet at 12s"]=lambda v=v: run(v,[(0,"0 0 0 0 -"),(12,"1 0 0 0 -"),(16,"0 0 0 0 -")],24,"E")
        t=7.5 if v=="old" else 59.5
        J[f"C {v}: water reaches High 0.5s before a sync (t={t})"]=lambda v=v,t=t: run(v,[(0,"0 0 0 1 -"),(t,"0 1 0 1 -")],t+9,"C")
    J["D new: saved fault, then Reset"]=lambda: run("new",[(0,"0 0 0.6 0 -")],5,"D")+["   --- REBOOT, leak dry ---"]+run("new",[(0,"0 0 0 0 -"),(8,"0 0 0 0 reset")],15,"D",False)+["   --- REBOOT after reset ---"]+run("new",[(0,"0 0 0 0 -")],6,"D",False)
    J["F new: manual valve right at boot, high wet"]=lambda: run("new",[(0,"0 1 0 0 valve")],6,"F")
    J["G new: 30s timeout, then reboot"]=lambda: run("new",[(0,"0 0 0 0 t30")],37,"G")+["   --- REBOOT ---"]+run("new",[(0,"0 0 0 0 -")],4,"G",False)
    J["G old: 30s timeout"]=lambda: run("old",[(0,"0 0 0 0 t30")],45,"G")
    J["G new: 30s timeout, then reboot"]=lambda: run("new",[(0,"0 0 0 0 t30")],45,"G")+["   --- REBOOT ---"]+run("new",[(0,"0 0 0 0 -"),(3,"0 0 0 0 reset")],10,"G",False)
    J["H new: emergency stop"]=lambda: run("new",[(0,"0 0 0 0 -"),(5,"0 0 0 0 disable")],14,"H")
    ts=[threading.Thread(target=job,args=(k,f)) for k,f in J.items()]
    [t.start() for t in ts];[t.join() for t in ts]
    for k in sorted(res): print("##",k); print("\n".join([x for x in res[k] if not ("led_fault" in x and k[0]=="G")and "rf_" not in x]))

if __name__=='__main__': main()
