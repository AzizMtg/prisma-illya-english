"""Step through the running game. run_keys.py <out.png> <seconds to wait after each key, before its screenshot> KEY KEY ...  ('-' = wait only)"""
import subprocess, sys, time, os
from PIL import Image
out, gap, keys = sys.argv[1], float(sys.argv[2]), sys.argv[3:]
here, ims = os.path.dirname(os.path.abspath(__file__)), []
for k in keys:
    subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(here, "shot.ps1"), out + ".tmp.png",
                    "-Keys", "" if k == "-" else k, "-Gap", str(int(gap * 1000))], check=True, stdout=subprocess.DEVNULL)
    ims.append(Image.open(out + ".tmp.png").crop((440, 70, 860, 552)).copy())
    time.sleep(gap if k == "-" else 0)
cols = min(4, len(ims))
sheet = Image.new("RGB", (420 * cols, 486 * -(-len(ims) // cols)))
for i, m in enumerate(ims):
    sheet.paste(m, (420 * (i % cols), 486 * (i // cols)))
sheet.save(out); os.remove(out + ".tmp.png")
