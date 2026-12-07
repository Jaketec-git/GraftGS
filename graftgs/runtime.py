"""Bounded local execution without changing machine-wide settings."""
from pathlib import Path
import os
import shutil
import time

def configure_cpu(cores=2):
    if cores not in (1, 2):
        raise ValueError("CPU budget must be one or two cores")
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    if hasattr(os, "sched_getaffinity"):
        allowed = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, set(allowed[:cores]))

def configure_torch():
    import torch
    torch.set_num_threads(1)
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        if torch.get_num_interop_threads() != 1:
            raise
    if hasattr(torch.backends, "cuda"):
        torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = True

def check_storage(output, minimum_gib=5):
    p = Path(output).resolve()
    while not p.exists():
        p = p.parent
    if shutil.disk_usage(p).free < minimum_gib * 1024**3:
        raise RuntimeError("Output filesystem has less than 5 GiB free")

class Budget:
    def __init__(self, output, hours=24):
        self.output = output
        self.end = time.monotonic() + hours * 3600
    def check(self):
        check_storage(self.output)
        if time.monotonic() >= self.end:
            raise RuntimeError("Fixed execution wall-clock budget exhausted")
