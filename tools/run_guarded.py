"""Run one command on an explicitly allocated GPU with bounded resources (Linux)."""
from pathlib import Path
import argparse,fcntl,json,os,shutil,signal,subprocess,time,traceback

def run(args):
    allocated=sorted(os.sched_getaffinity(0))[:2]
    if not allocated:raise RuntimeError("No allocated CPU")
    cpu=allocated[-1];os.sched_setaffinity(0,{allocated[0]})
    output=args.log_dir.resolve();output.mkdir(parents=True,exist_ok=False)
    uuid=subprocess.check_output(["nvidia-smi","-i",args.gpu,"--query-gpu=uuid","--format=csv,noheader"],text=True).strip()
    if not uuid.startswith("GPU-") or "\n" in uuid:raise ValueError("Select exactly one GPU")
    locks=Path.home()/".cache"/"graftgs-locks";locks.mkdir(parents=True,exist_ok=True)
    lock=(locks/(uuid+".lock")).open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    start=time.monotonic();deadline=start+24*3600;process=None;identity=None;held=False;hot=None;max_temp=0;paused=0.;paused_since=None
    def write(name,data):
        with (output/name).open("x") as f:json.dump(data,f,indent=2)
    def token(pid):return Path("/proc",str(pid),"stat").read_text().split(") ")[1].split()[19]
    def status():
        row=subprocess.check_output(["nvidia-smi","-i",uuid,"--query-gpu=temperature.gpu,memory.used,utilization.gpu","--format=csv,noheader,nounits"],text=True).split(",")
        apps=subprocess.check_output(["nvidia-smi","--query-compute-apps=gpu_uuid,pid","--format=csv,noheader,nounits"],text=True)
        return {"temperature":int(row[0]),"memory_MiB":int(row[1]),"utilization":int(row[2]),"compute_PIDs":[int(x.split(",")[1]) for x in apps.splitlines() if x.split(",")[0].strip()==uuid]}
    def resources(kernel=True):
        if time.monotonic()>=deadline:raise RuntimeError("24h wall-clock limit")
        for p in [Path("/"),output]:
            if shutil.disk_usage(p).free<5*1024**3:raise RuntimeError("5 GiB disk floor")
        if kernel:
            p=subprocess.run(["journalctl","-k","-b","--no-pager"],capture_output=True,text=True)
            if p.returncode or not p.stdout.strip():raise RuntimeError("Cannot inspect current-boot kernel log")
            if "NVRM: Xid" in p.stdout:raise RuntimeError("Current-boot GPU Xid")
    def own_signal(sig):
        if process is None or process.poll() is not None:raise RuntimeError("Worker already exited")
        if token(process.pid)!=identity["token"] or os.getpgid(process.pid)!=identity["PGID"] or identity["PGID"]!=process.pid:
            raise RuntimeError("Refusing signal after worker identity change")
        os.killpg(process.pid,sig)
    try:
        idle=None
        while True:
            resources();s=status()
            okay=not s["compute_PIDs"] and s["utilization"]==0 and s["memory_MiB"]<100 and s["temperature"]<80
            idle=idle if okay and idle is not None else time.monotonic() if okay else None
            if idle is not None and time.monotonic()-idle>=60:break
            time.sleep(1)
        env=os.environ.copy()
        env.update(CUDA_VISIBLE_DEVICES=uuid,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1",PYTORCH_CUDA_ALLOC_CONF="max_split_size_mb:128")
        log=(output/"worker.log").open("xb")
        process=subprocess.Popen(["taskset","-c",str(cpu)]+args.command,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        identity={"PID":process.pid,"PGID":os.getpgid(process.pid),"token":token(process.pid)}
        write("started.json",{"worker":identity,"GPU_UUID":uuid,"CPU":[cpu],"command":args.command})
        with (output/"resources.jsonl").open("x") as f:
            n=0
            while process.poll() is None:
                resources(kernel=n%30==0);s=status();max_temp=max(max_temp,s["temperature"]);foreign=[]
                for pid in s["compute_PIDs"]:
                    try:
                        if os.getpgid(pid)!=process.pid:foreign.append(pid)
                    except ProcessLookupError:pass
                if foreign:raise RuntimeError(("Another GPU compute process appeared",foreign))
                hot=(hot or time.monotonic()) if s["temperature"]>=85 else None
                if hot is not None and time.monotonic()-hot>=10:raise RuntimeError("85C sustained 10 seconds")
                if not held and s["temperature"]>=80:
                    own_signal(signal.SIGSTOP);held=True;paused_since=time.monotonic()
                elif held and s["temperature"]<=70:
                    own_signal(signal.SIGCONT);held=False;paused+=time.monotonic()-paused_since
                f.write(json.dumps({**s,"paused":held,"elapsed":time.monotonic()-start})+"\n");f.flush();n+=1;time.sleep(1)
        rc=process.wait();log.close()
        if rc!=0:raise RuntimeError(("Command failed",rc))
        write("complete.json",{"complete":True,"returncode":rc,"worker":identity,"seconds":time.monotonic()-start,"max_temperature":max_temp,"paused_seconds":paused})
    except BaseException as e:
        if process is not None and process.poll() is None:
            if held:own_signal(signal.SIGCONT)
            own_signal(signal.SIGTERM)
            try:process.wait(timeout=15)
            except subprocess.TimeoutExpired:own_signal(signal.SIGKILL);process.wait()
        write("failure.json",{"error":repr(e),"traceback":traceback.format_exc(),"worker":identity})
        raise
    finally:lock.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gpu",required=True,help="One allocated physical GPU index or UUID")
    p.add_argument("--log-dir",type=Path,required=True)
    p.add_argument("command",nargs=argparse.REMAINDER)
    args=p.parse_args()
    if args.command and args.command[0]=="--":args.command=args.command[1:]
    if not args.command:p.error("Supply a command after --")
    run(args)
if __name__=="__main__":main()
