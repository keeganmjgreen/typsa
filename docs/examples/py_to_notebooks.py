import subprocess
from pathlib import Path

NB_FOLDERS_DIR = Path(__file__).parent

for path in NB_FOLDERS_DIR.iterdir():
    if not path.is_dir():
        continue
    for py_file in path.iterdir():
        if py_file.suffix != ".py":
            continue
        nb_files_dir = Path(NB_FOLDERS_DIR, path.stem)
        nb_file = Path(nb_files_dir, py_file.stem + ".ipynb")
        print(f"Converting `{py_file}` to `{nb_file}`.")
        subprocess.run(
            [
                "uv",
                "run",
                "jupytext",
                "--to=notebook",
                f"--output={nb_file}",
                f"{py_file}",
                "--update",
            ],
            check=True,
        )
