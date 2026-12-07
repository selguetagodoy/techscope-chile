from pathlib import Path
import shutil,os,sys,argparse
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"src"))
from techscope.connectivity_integration import build
parser=argparse.ArgumentParser()
parser.add_argument("--source",type=Path,default=root.parent/"techscope-dark-signal-upstream")
parser.add_argument("--output",type=Path,default=root.parent/"techscope-territorial-atlas-preview-20261204-v2")
parser.add_argument("--public-safe",action="store_true")
parser.add_argument("--overlap-pilot",type=Path,help="Private checkpoint outside repository trees")
args=parser.parse_args()
if args.overlap_pilot:
    if args.public_safe:raise SystemExit("Private overlap input is incompatible with public-safe preview")
    pilot=args.overlap_pilot.resolve()
    if not pilot.is_file() or pilot.is_relative_to(root.resolve()) or pilot.is_relative_to(args.source.resolve()):raise SystemExit("Use a valid private checkpoint outside repository trees")
    os.environ["TECHSCOPE_OVERLAP_PILOT"]=str(pilot)
preview=args.output.resolve()
if preview.exists():raise SystemExit("Preview already exists; refusing to overwrite")
if preview.is_relative_to(root.resolve()) or preview.is_relative_to(args.source.resolve()):raise SystemExit("Use a preview directory outside repository trees")
shutil.copytree(root/"site",preview)
if not args.public_safe:os.environ["TECHSCOPE_ATLAS_PRIVATE_PREVIEW"]="1"
else:os.environ.pop("TECHSCOPE_ATLAS_PRIVATE_PREVIEW",None)
build(preview,args.source)
print("LOCAL PREVIEW",preview/"conectividad/index.html")
