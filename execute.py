"""Execute the notebook with the current Python interpreter."""
import asyncio
import os
import tempfile
from pathlib import Path
import nbformat
from nbclient import NotebookClient
from ipykernel.kernelspec import write_kernel_spec

# ZeroMQ needs add_reader on Windows. Avoid the auxiliary thread at shutdown.
if os.name == 'nt':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

path = Path(__file__).resolve().with_name('analysis.ipynb')
os.chdir(path.parent)
nb = nbformat.read(path, as_version=4)
with tempfile.TemporaryDirectory() as tmp:
    os.environ['JUPYTER_PATH'] = tmp
    os.environ['JUPYTER_RUNTIME_DIR'] = tmp
    os.environ['IPYTHONDIR'] = tmp
    os.environ['MPLCONFIGDIR'] = tmp
    write_kernel_spec(path=str(Path(tmp)/'kernels'/'python3'))
    NotebookClient(nb, kernel_name='python3', timeout=900, record_timing=False).execute()
nbformat.write(nb, path)
print('Executed', sum(c.cell_type=='code' for c in nb.cells), 'cells')
