"""Run the app without installing it: python main.py [--lang en|pt]"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "src"))

from htqrcodegen.window import main  # noqa: E402

if __name__ == "__main__":
    main()
