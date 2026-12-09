"""Create a unique work directory using the enclosing project directory's normal access rules."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import warnings
from uuid import uuid4

@contextmanager
def work_directory(parent, prefix):
    folder=Path(parent).resolve()/(prefix+uuid4().hex[:16])
    folder.mkdir()
    try:
        yield folder
    finally:
        try:
            shutil.rmtree(folder)
        except OSError as error:
            warnings.warn(f"Temporary files retained at {folder}: {error}", RuntimeWarning)

