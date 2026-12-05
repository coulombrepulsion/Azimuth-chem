"""Run by the Python of AutoDock Vina (install_tools: .tools/vina) — not by the program itself: the docking of one
ligand into one receptor through the Python interface of Vina 1.2. Argument: a JSON file with receptor, ligand, out,
centre, size, exhaustiveness, poses, seed, cpu. Prints «error: …» on a failure and returns 1."""

import json
import sys


def main(argv):
    try:
        task = json.loads(open(argv[1], encoding='utf-8').read())
        from vina import Vina
    except Exception as exc:  # noqa: BLE001 — told to the program
        print('error: ' + str(exc))
        return 1
    try:
        v = Vina(sf_name='vina', cpu=int(task.get('cpu', 0)), seed=int(task.get('seed', 1)), verbosity=1)
        v.set_receptor(task['receptor'])
        v.set_ligand_from_file(task['ligand'])
        v.compute_vina_maps(center=task['centre'], box_size=task['size'])
        v.dock(exhaustiveness=int(task.get('exhaustiveness', 8)), n_poses=int(task.get('poses', 9)))
        v.write_poses(task['out'], n_poses=int(task.get('poses', 9)), overwrite=True)
    except Exception as exc:  # noqa: BLE001
        print('error: ' + str(exc))
        return 1
    print('done')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
