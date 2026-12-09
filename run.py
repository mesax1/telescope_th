"""End to end: extract (guarded, cached) -> score -> shortlist.

    python run.py            # uses cached extracts when present
    python run.py --refresh  # re-query the warehouse
"""
import subprocess, sys
py = sys.executable
flags = [a for a in sys.argv[1:] if a == "--refresh"]
for step in (["src/extract.py", "--plan"], ["src/extract.py", *flags], ["src/score.py"], ["src/report.py"]):
    subprocess.run([py, *step], check=True)
