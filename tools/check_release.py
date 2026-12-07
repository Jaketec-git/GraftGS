"""Static release checks plus frozen model, camera and input catalog consistency."""
from pathlib import Path
import ast,hashlib,io,json,re,tokenize
from release_files import files
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_text("utf8"))
def check_catalog():
    index=read(ROOT/"models/index.json");lock=read(ROOT/"models/assets.lock.json")["assets"]
    inputs=read(ROOT/"models/inputs.lock.json")["assets"];cameras=read(ROOT/"configs/cameras.json")["scenes"]
    jobs=read(ROOT/"configs/refinement_inputs.json")["jobs"]
    if len(index["scenes"])!=18 or sum(s["dataset"]=="Inpaint360" for s in index["scenes"].values())!=11:raise ValueError("Scene catalog changed")
    if index["default_variant"] is not None:raise ValueError("An implicit best variant was introduced")
    if set(cameras)!=set(index["scenes"]) or set(jobs)!=set(cameras):raise ValueError("Scene mappings differ")
    count=0;views=0
    def dependencies(x):
        if isinstance(x,dict):
            if set(x)=={"asset_SHA256"} and x["asset_SHA256"] not in lock and x["asset_SHA256"] not in inputs:raise ValueError("Unregistered input dependency")
            for v in x.values():dependencies(v)
        elif isinstance(x,list):
            for v in x:dependencies(v)
    for scene,row in index["scenes"].items():
        if set(row["variants"])!=set(index["variants"]):raise ValueError("Missing variant")
        for variant,entry in row["variants"].items():
            if len(entry["fields_SHA256"])!=7 or not all(re.fullmatch("[0-9a-f]{64}",h) for h in entry["fields_SHA256"].values()):raise ValueError("Malformed field identities")
            if variant!="Current":
                if entry["updates_this_round"]!=1000 or entry["artifact_SHA256"] not in lock:raise ValueError("Terminal identity changed")
                count+=1
                if set(entry["images"])!=set(row["display_cameras"]):raise ValueError("Display pairing changed")
        test=[Path(n).stem for n in jobs[scene]["job"]["test_names"]]
        if cameras[scene]["test_cameras"]!=test or len(test)!=len(set(test)):raise ValueError("Frozen evaluation order changed")
        if not all(n in cameras[scene]["rows"] for n in test+row["display_cameras"]+[row["reference_camera"]]):raise ValueError("Missing camera")
        if cameras[scene]["rows"][row["reference_camera"]]["role"]!="legal_training_reference":raise ValueError("Reference role mismatch")
        views+=len(test);dependencies(jobs[scene])
    if count!=54 or views!=644:raise ValueError("Model/view count changed")
    fingerprints=read(ROOT/"provenance/source_fingerprints.json")["sources"]
    for folder in ["graftgs_snapshot","reference_implementation"]:
        for p in (ROOT/folder).glob("*.py"):
            if p.name in fingerprints and hashlib.sha256(p.read_bytes()).hexdigest()!=fingerprints[p.name]:raise ValueError("Historical archive changed: "+p.name)
    return {"scenes":18,"terminal_models":count,"evaluation_views":views,"model_assets":len(lock),"unique_model_and_input_assets":len({**lock,**inputs})}

def main():
    found=[];comments=[];checked=0
    forbidden=[r"-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----",r"github_pat_[A-Za-z0-9_]{20,}",r"ghp_[A-Za-z0-9]{20,}",r"/home/[A-Za-z0-9_]+/",r"/mnt/[A-Za-z0-9_]+/"]
    paths=files(ROOT)
    upstream=read(ROOT/'provenance/upstream_legacy_paths.json')['files']
    retained_upstream=[]
    for p in paths:
        if p.suffix in [".pyc"]:continue
        rel=p.relative_to(ROOT).as_posix();checked+=1
        try:text=p.read_text("utf8")
        except UnicodeDecodeError:
            if rel.startswith('vendor/') and p.suffix.lower() in {'.cpp','.hpp','.h','.c','.cu','.inl'}:
                text=p.read_bytes().decode('latin1')
            else:
                if p.suffix.lower() not in {'.png','.jpg','.jpeg','.whl'}:found.append({'file':rel,'issue':'Unexpected binary in source package'})
                continue
        for pattern in forbidden:
            if re.search(pattern,text):
                is_path=pattern.startswith('/home/') or pattern.startswith('/mnt/')
                expected=upstream.get(rel)
                if is_path and expected and hashlib.sha256(p.read_bytes()).hexdigest()==expected['SHA256']:
                    retained_upstream.append({'file':rel,'reason':expected['reason']})
                else:found.append({"file":rel,"issue":"private path or credential pattern","pattern":pattern})
        if p.suffix==".py":
            tree=ast.parse(text,filename=rel)
            if rel.startswith("graftgs/") and any(isinstance(n,ast.Assert) for n in ast.walk(tree)):
                found.append({"file":rel,"issue":"runtime check disabled by python -O"})
            for t in tokenize.generate_tokens(io.StringIO(text).readline):
                if t.type==tokenize.COMMENT and re.search(r"(?i)(test|gt|mask|psnr|ssim|lpips|teacher|metric|quantiz|round|pp|clamp)",t.string):
                    comments.append({"file":rel,"line":t.start[0],"comment":t.string})
    manifest=read(ROOT/"SHA256SUMS.json")
    actual={p.relative_to(ROOT).as_posix() for p in paths if p.suffix!=".pyc" and p.name!="SHA256SUMS.json"}
    if set(manifest)!=actual:found.append({"issue":"source manifest file-set mismatch"})
    for name,digest in manifest.items():
        path=ROOT/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:found.append({"file":name,"issue":"source manifest SHA256 mismatch"})
    result={"complete":not found,"catalog":check_catalog(),"files_checked":checked,"findings":found,
            "byte_pinned_upstream_legacy_paths":retained_upstream,
            "evaluation_related_comments_for_manual_review":comments,"comment_scan_is_not_a_behavior_audit":True}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if found:raise SystemExit(1)
if __name__=="__main__":main()
