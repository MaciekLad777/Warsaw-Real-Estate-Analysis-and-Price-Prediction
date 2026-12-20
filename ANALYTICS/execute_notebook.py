"""Execute and validate a research notebook without hidden kernel state."""
import argparse
from pathlib import Path

import nbformat
from nbclient import NotebookClient


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('notebook', type=Path)
    args = parser.parse_args()
    path = args.notebook.resolve()
    root = Path(__file__).resolve().parents[1]
    nb = nbformat.read(path, as_version=4)
    nbformat.validate(nb)
    NotebookClient(nb, timeout=600, kernel_name='python3', resources={'metadata':{'path':str(root)}}).execute()
    nbformat.validate(nb)
    nbformat.write(nb,path)
    print(f'Executed {sum(cell.cell_type=="code" for cell in nb.cells)} code cells: {path.name}')


if __name__ == '__main__':
    main()
