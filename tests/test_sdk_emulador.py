"""O SDK importa usando apenas a biblioteca padrão."""

import os
import subprocess
import sys
from pathlib import Path


def test_sdk_importa_sem_fastapi_e_sem_simuladores():
    fontes = Path(__file__).resolve().parents[1] / "src"
    processo = subprocess.run(
        [sys.executable, "-S", "-c", "from qorc_emulador import ClienteEmulador"],
        env={**os.environ, "PYTHONPATH": str(fontes)},
        check=False,
        capture_output=True,
        text=True,
    )
    assert processo.returncode == 0, processo.stderr
