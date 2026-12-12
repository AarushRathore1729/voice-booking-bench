import argparse
import json
from pathlib import Path
from agent.run import run_case

def main():
    parser=argparse.ArgumentParser(description="Run a directory of annotated WAV cases.")
    parser.add_argument("--cases",type=Path,default=Path("bench/cases"))
    parser.add_argument("--version",required=True)
    parser.add_argument("--index",type=Path,required=True)
    args=parser.parse_args()
    paths=sorted(args.cases.glob("*.json"))
    if not paths:
        parser.error("no JSON case manifests found")
    with args.index.open("x") as output:
        for path in paths:
            try:
                run=run_case(path,args.version)
                record={"case":path.stem,"run_id":run}
            except Exception as exc:
                record={"case":path.stem,"error":str(exc)}
            output.write(json.dumps(record)+"\n")
            output.flush()
if __name__=="__main__":
    main()
