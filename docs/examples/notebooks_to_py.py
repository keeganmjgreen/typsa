import subprocess
from pathlib import Path

NB_FOLDERS_DIR = Path(__file__).parent

for path in NB_FOLDERS_DIR.iterdir():
    if not path.is_dir():
        continue
    for nb_file in path.iterdir():
        if nb_file.suffix != ".ipynb":
            continue
        py_files_dir = Path(NB_FOLDERS_DIR, path.stem)
        py_files_dir.mkdir(parents=True, exist_ok=True)
        py_file = Path(py_files_dir, nb_file.stem + ".py")
        print(f"Converting `{nb_file}` to `{py_file}`.")
        subprocess.run(
            [
                "uv",
                "run",
                "jupytext",
                "--to=py",
                f"--output={py_file}",
                f"{nb_file}",
            ],
            check=True,
        )
