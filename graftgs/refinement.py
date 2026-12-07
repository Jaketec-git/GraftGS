"""Run a fixed final-stage arm from the registered complete parent."""
from pathlib import Path
import hashlib
import time
from .assets import read_json, write_new, file_sha
from .runtime import Budget

class Context:
    def __init__(self, snapshot, scene, output, smoke_steps=None):
        self.snapshot = snapshot
        source = snapshot.root/"configs/refinement_inputs.json"
        registration = read_json(source)
        if scene not in registration["jobs"]:
            raise ValueError("Scene not registered")
        self.reg = {k:v for k,v in registration.items() if k != "jobs"}
        self.reg["jobs"] = {scene: snapshot.store.resolve_tree(registration["jobs"][scene])}
        if self.reg["mainline_SHA256"] != snapshot.index["parent_manifest_SHA256"]:
            raise ValueError("Training parent differs from snapshot")
        self.spec = {"scene":scene, "mode":"preflight" if smoke_steps else "train"}
        self.folder = Path(output).resolve()
        self.folder.mkdir(parents=True, exist_ok=False)
        self.budget = Budget(self.folder)
        self.camera_records = read_json(snapshot.root/"configs/cameras.json")["scenes"][scene]["rows"]
        self.check()
        write_new(self.folder/"registration.json", {
            "scene":scene, "version":snapshot.index["version"], "parent_manifest_SHA256":self.reg["mainline_SHA256"],
            "input_config_SHA256":file_sha(source), "steps":smoke_steps or 1000,
            "mode":self.spec["mode"], "discard_smoke_terminal":bool(smoke_steps),
            "no_test_GT_RGB":True, "source_SHA256":file_sha(Path(__file__).with_name("refine_core.py")),
            "protocol":self.reg["protocol"]})
    def check(self):
        self.budget.check()
    def parent_receipt(self, arrays):
        import numpy as np
        actual = {k:hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest() for k,v in arrays.items()}
        expected = self.reg["jobs"][self.spec["scene"]]["parent_fields"]
        if actual != expected:
            raise ValueError("Complete parent state mismatch")
        return {"parent_version":self.snapshot.index["parent_version"], "parent_manifest_SHA256":self.reg["mainline_SHA256"],
                "scene":self.spec["scene"], "parent_fields":actual}

def run(snapshot, scene, variant, output, smoke_steps=None):
    if variant not in ("ColorFit","MaterialFit","SurfaceCapacity","all"):
        raise ValueError("Explicit refinement variant required")
    if smoke_steps is not None and not 1 <= smoke_steps <= 50:
        raise ValueError("Smoke checks use 1..50 discarded updates")
    from .native import check_backend
    check_backend()
    context = Context(snapshot, scene, output, smoke_steps)
    from .refine_core import Session
    session = Session(context)
    arms = list(context.reg["protocol"]["arms"]) if variant=="all" else [variant]
    results = {}
    for arm in arms:
        context.check()
        results[arm] = session.run_arm(arm,smoke_steps or 1000,bool(smoke_steps))
    write_new(context.folder/"complete.json", {"complete":True,"scene":scene,"arms":list(results),
        "updates":len(arms)*(smoke_steps or 1000),"smoke_only":bool(smoke_steps),
        "terminal_models_saved":not bool(smoke_steps),"no_test_GT_RGB":True,
        "seconds":time.monotonic()-session.begin})
    return results
