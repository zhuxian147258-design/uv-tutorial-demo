import sys

import nbformat
from nbclient import NotebookClient

path = sys.argv[1]
cwd = sys.argv[2]
kernel = sys.argv[3] if len(sys.argv) > 3 else "uv-demo"

nb = nbformat.read(path, as_version=4)
client = NotebookClient(
    nb,
    timeout=300,
    kernel_name=kernel,
    resources={"metadata": {"path": cwd}},
    allow_errors=False,
)
client.execute()
nbformat.write(nb, path)
print("executed OK ->", path)
for i, c in enumerate(nb.cells):
    if c.cell_type != "code":
        continue
    for o in c.get("outputs", []):
        t = o.get("text") or (o.get("data", {}) or {}).get("text/plain")
        if isinstance(t, list):
            t = "".join(t)
        print(f"--- cell {i} [{o['output_type']}] ---")
        print((t or "")[:400])
