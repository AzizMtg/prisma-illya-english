"""play.py <out.png> "<steps>": run play.ps1 and join its screenshots into one sheet."""
import glob, os, subprocess, sys
from PIL import Image
out, here = sys.argv[1], os.path.dirname(os.path.abspath(__file__))
subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(here, "play.ps1"), out + ".tmp", sys.argv[2]], check=True)
files = sorted(glob.glob(glob.escape(out) + ".tmp.*.png"))
ims = [Image.open(f).crop((440, 70, 860, 552)).copy() for f in files]
cols = min(4, len(ims))
sheet = Image.new("RGB", (420 * cols, 486 * -(-len(ims) // cols)))
for i, m in enumerate(ims):
    sheet.paste(m, (420 * (i % cols), 486 * (i // cols)))
sheet.save(out)
for f in files:
    os.remove(f)
