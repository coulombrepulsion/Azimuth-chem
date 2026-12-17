"""Azimuth as an MCP server (stdio): a language model — Claude, or a local one through an MCP client — prepares and runs
calculations, reads their results and runs the checks of the program, by the commands of azimuth/headless.py.

§1 USE
    .venv/bin/python tools/azimuth_mcp.py — speaks JSON-RPC 2.0, one message per line on stdin and stdout (the stdio
    transport of the Model Context Protocol); everything else goes to stderr. Registered in a client as
        {"command": "<program folder>/.venv/bin/python", "args": ["<program folder>/tools/azimuth_mcp.py"]}
    (docs/features/HEADLESS.md). Windows: .venv\\Scripts\\python.exe tools\\azimuth_mcp.py.
§2 RULES
    1. Methods: initialize (the protocol version of the client is answered back), tools/list, tools/call, ping;
       notifications get no answer; an unknown method — error -32601.
    2. A tool answers JSON as text; a ValueError of the command is a tool result with isError (the model reads why),
       any other exception too, with its type — the server goes on.
    3. Only what TOOLS declares can be done: programs of Sextant on this computer (a crystal — Quantum ESPRESSO and
       CP2K, azimuth/headless_crystal.py), structures built and edited by the code of Compass and written to a file
       (azimuth/headless_structure.py: a new file every time, never over one), tools/test.py with safe options,
       and — the owner, 2026-11-22 — one calculation of ORCA or MOPAC sent to the SLURM server of a profile of
       Sextant (azimuth/headless_server.py: the login by the key only, never a password; the cores and the memory
       of a queue of SLURM — those asked for, of a server without it — within what is free; a time limit; a journal; stop is
       scancel of its own job); a crystal of Quantum ESPRESSO or CP2K sent there too (0.249.15). The open window of
       Azimuth, when the user has it running, shows a structure, chooses atoms and gives a picture of itself
       (azimuth/window_control.py: this computer and this user only, a token of the window). Nothing is deleted,
       nothing is pushed, no command of the model is run on the server.
    4. The paths of the programs chosen in «Настройки → Программы» are read from the settings of Azimuth when
       PySide6 is there (QtCore only, no window); without it the programs are searched as Sextant searches them.
§7 TESTS tests/core/test_mcp_server.py (the protocol through a pipe, the tools on the test data).
"""

import contextlib
import io
import json
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from azimuth import headless  # noqa: E402

NAME, VERSION = 'azimuth', '1'
MOLECULE = {
    'type': 'object',
    'description': 'One of: {"smiles": "CC=O"}, {"xyz": "<text of an XYZ file>"}, {"path": "<structure file>"}; '
                   'optional "title".',
    'properties': {'smiles': {'type': 'string'}, 'xyz': {'type': 'string'}, 'path': {'type': 'string'},
                   'title': {'type': 'string'}},
}
SETTINGS = {
    'type': 'object',
    'description': 'Fields of the calculation of Sextant, e.g. {"method": "B3LYP", "basis": "def2-SVP", "task": '
                   '"Оптимизация + частоты", "charge": 0, "multiplicity": 1, "cores": 4, "memory_mb": 1000, '
                   '"solvent": "water", "dispersion": "D3BJ"}; tasks, methods and bases — azimuth_options. '
                   'A reaction path (ORCA, task "Путь реакции (NEB-CI)", also with the method "GFN2-xTB"): "neb_end" '
                   '— the end structure given as a molecule ({"xyz": …}, the atoms in the order of the start), '
                   '"neb_images" (default 8), optional "neb_guess" — a structure near the saddle (needed when both ends are '
                   'linear along one line); the result then has "reaction_path" (images, barrier_kj, saddle_xyz). '
                   'A radical: "hyperfine": true with the task "Энергия" — A_iso of the nuclei in MHz '
                   '("hyperfine_mhz"; bases EPR-II, EPR-III). Ghost atoms (ORCA): "ghosts": [4, 5, 6] — atom numbers '
                   'from 1 that carry only their basis functions — or the lines "O: x y z" in the XYZ text. The task '
                   '"Энергия взаимодействия с BSSE (две молекулы)" (ORCA, azimuth_run) runs five single points as a '
                   'queue — the pair, each molecule in the basis of the pair, each alone — and its status has '
                   '"interaction" (dE, bsse, dE_cp in kcal/mol and kJ/mol); the two molecules are found by the bonds, '
                   'or "fragment_a": [1, 2, 3] names the atoms of the first. Start orbitals (ORCA): "guess": '
                   '"<path of a .gbw>" — the SCF starts from the orbitals of another calculation (another basis or '
                   'another metal of the same charge will do); "pre_basis": "def2-SVP" — two stages in one job: the SCF '
                   'in this small basis first, then the calculation in "basis" from its orbitals (EuF3, PBE0, def2-SVP → '
                   'def2-TZVP: 126 s against 300 s at once).',
}
# the programs of calculation (inputs.KINDS): Gaussian no more (0.358.0) — its outputs are still read (azimuth_result)
PROGRAM = {'type': 'string', 'enum': ['orca', 'psi4', 'xtb', 'crest', 'mopac', 'gamess', 'nwchem', 'pyscf', 'dftbplus', 'sparrow', 'veloxchem', 'gpaw', 'siesta']}
CRYSTAL_PROGRAM = {'type': 'string', 'enum': ['qe', 'cp2k', 'mace'],
                   'description': 'qe — Quantum ESPRESSO, cp2k — CP2K, mace — the machine-learned potential MACE-MP-0 '
                                  '(this computer only).'}
CRYSTAL = {
    'type': 'object',
    'description': 'One of: {"cif": "<text of a CIF file>"}, {"path": "<a .cif file>"}, {"project": "<a project of '
                   'a crystal: its folder or project.qcc>", "crystal": "<the id or the title of one of its crystals; '
                   'the one shown by default>"}; optional "title".',
    'properties': {'cif': {'type': 'string'}, 'path': {'type': 'string'}, 'project': {'type': 'string'},
                   'crystal': {'type': 'string'}, 'title': {'type': 'string'}},
}
CRYSTAL_SETTINGS = {
    'type': 'object',
    'description': 'Settings of the panel of the crystal calculation, e.g. {"task": "Зонная структура", "primitive": '
                   'true, "supercell": [1, 1, 1], "spacing": 0.25, "functional": "pbesol", "vdw": "d3bj", "processes": '
                   '4}; the tasks and the names — azimuth_crystal_options. Quantum ESPRESSO, the bands: "path_format": '
                   '"crystal_b" writes the path as its corners (K_POINTS crystal_b) instead of every point.',
}
QTAIM_STEP = {'description': 'ORCA only: true, or {"where": "here" | "server" (a calculation of a server: Multiwfn '
                             'there), "cores", "metals" (default true), "out_folder" (default <folder>/qtaim)} — QTAIM '
                             'of the output when the calculation ends normally.',
              'oneOf': [{'type': 'boolean'}, {'type': 'object', 'properties': {
                  'where': {'type': 'string', 'enum': ['here', 'server']}, 'cores': {'type': 'integer'},
                  'metals': {'type': 'boolean'}, 'out_folder': {'type': 'string'}}}]}

TOOLS = [
    {'name': 'azimuth_programs', 'description': 'Which calculation programs are installed on this computer.',
     'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'azimuth_install', 'description': 'The programs of calculation Azimuth installs on this computer '
                                               '(xtb, CREST, MOPAC, MPI, Quantum ESPRESSO, NWChem, Psi4, PySCF, DFTB+, Sparrow, VeloxChem, CP2K — from '
                                               'conda-forge into its .tools; no administrator rights). action "list": '
                                               'each with where it is found and whether Azimuth installed it; '
                                               '"install": a job (minutes; follow it with azimuth_wait); "remove": '
                                               'deletes from this computer only what Azimuth installed — ask the user '
                                               'first and pass confirm: true. ORCA and GAMESS are free after a '
                                               'registration on the sites of their authors: not installed here. '
                                               'pseudopotentials: ["PBE", "PBEsol"] with the action install — the SSSP '
                                               'libraries of Quantum ESPRESSO (60 MB each) as a job; list says which '
                                               'are here.',
     'inputSchema': {'type': 'object', 'properties': {
         'action': {'type': 'string', 'enum': ['list', 'install', 'remove']},
         'packages': {'type': 'array', 'items': {'type': 'string', 'enum': ['openmpi', 'xtb', 'crest', 'mopac', 'qe',
                                                                           'nwchem', 'psi4', 'cp2k', 'pyscf', 'dftbplus', 'sparrow', 'veloxchem',
                                                                           'gpaw', 'siesta', 'gxtb', 'aimnet2',
                                                                           'critic2', 'mace']}},
         'pseudopotentials': {'type': 'array', 'items': {'type': 'string', 'enum': ['PBE', 'PBEsol']}},
         'confirm': {'type': 'boolean', 'description': 'remove: the user agreed to delete these programs'}},
         'required': ['action']}},
    {'name': 'azimuth_options', 'description': 'The tasks, methods, basis sets, solvents and dispersions a program '
                                               'can be asked for in Azimuth.',
     'inputSchema': {'type': 'object', 'properties': {'program': PROGRAM}, 'required': ['program']}},
    {'name': 'azimuth_preview_input', 'description': 'The input file Sextant would write for a molecule and settings '
                                                     '(nothing is run). Use it before azimuth_run.',
     'inputSchema': {'type': 'object', 'properties': {'program': PROGRAM, 'molecule': MOLECULE, 'settings': SETTINGS},
                     'required': ['program', 'molecule']}},
    {'name': 'azimuth_run', 'description': 'Start a calculation on this computer (in the folder of the calculations '
                                           'of Azimuth). Returns a job id; follow it with azimuth_status. qtaim '
                                           '(ORCA): when it ends normally, QTAIM of its output as azimuth_qtaim does '
                                           '(in the queue of QTAIM of this computer, one at a time); its job is in '
                                           'the status of the calculation (qtaim.job).',
     'inputSchema': {'type': 'object', 'properties': {'program': PROGRAM, 'molecule': MOLECULE, 'settings': SETTINGS,
                                                      'qtaim': QTAIM_STEP},
                     'required': ['program', 'molecule']}},
    {'name': 'azimuth_crystal_options', 'description': 'The tasks and the settings of a calculation of a crystal in '
                                                       'Quantum ESPRESSO, CP2K or MACE, with their defaults.',
     'inputSchema': {'type': 'object', 'properties': {'program': CRYSTAL_PROGRAM}, 'required': ['program']}},
    {'name': 'azimuth_crystal_preview', 'description': 'The input files Azimuth would write for a crystal and '
                                                       'settings (nothing is run). Use it before azimuth_crystal_run.',
     'inputSchema': {'type': 'object', 'properties': {'program': CRYSTAL_PROGRAM, 'crystal': CRYSTAL,
                                                      'settings': CRYSTAL_SETTINGS}, 'required': ['program', 'crystal']}},
    {'name': 'azimuth_crystal_run', 'description': 'Start a calculation of a crystal on this computer: Quantum '
                                                   'ESPRESSO (energy, optimizations, bands, density of states, '
                                                   'phonons, series of convergence, equation of state …) or CP2K (at '
                                                   'the Γ point of a supercell) or MACE (the potential MACE-MP-0 '
                                                   '«small»: energy, optimizations, equation of state, phonon '
                                                   'branches by Phonopy, molecular dynamics NVT with g(r) at '
                                                   'several temperatures; energies in eV with the zero of the '
                                                   'model). Returns a job id for azimuth_status '
                                                   'and azimuth_stop; azimuth_result reads its folder.',
     'inputSchema': {'type': 'object', 'properties': {'program': CRYSTAL_PROGRAM, 'crystal': CRYSTAL,
                                                      'settings': CRYSTAL_SETTINGS}, 'required': ['program', 'crystal']}},
    {'name': 'azimuth_crystal_run_server', 'description': 'Send a calculation of a crystal (Quantum ESPRESSO or CP2K, '
                                                          'the tasks of azimuth_crystal_run) to the server of a '
                                                          'profile of Sextant and watch it, with the rules of '
                                                          'azimuth_run_server: the SSH key only, the cores asked for '
                                                          '(default 8, at most 80 % of the node), a time limit, the '
                                                          'journal; the program is the server\'s own (azimuth_server '
                                                          'shows what is found there); the pseudopotentials go with '
                                                          'the folder. A job id for azimuth_status and azimuth_stop.',
     'inputSchema': {'type': 'object', 'properties': {
         'program': CRYSTAL_PROGRAM, 'crystal': CRYSTAL, 'settings': CRYSTAL_SETTINGS, 'server': {'type': 'string'},
         'cores': {'type': 'integer'}, 'memory_mb': {'type': 'integer'}, 'hours': {'type': 'integer'}},
         'required': ['program', 'crystal']}},
    {'name': 'azimuth_window_state', 'description': 'What the open window of Azimuth shows now (the section, the '
                                                    'formula and the atoms of the structure in Compass, the atoms '
                                                    'chosen). The window answers this computer and this user only.',
     'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'azimuth_window_show', 'description': 'Open a structure, a crystal or a project of this computer in '
                                                   'Compass of the open window, as «File → Open…» (for example the '
                                                   'file azimuth_structure_molecule or _crystal wrote), so the user '
                                                   'sees what is built.',
     'inputSchema': {'type': 'object', 'properties': {'path': {'type': 'string'}}, 'required': ['path']}},
    {'name': 'azimuth_window_select', 'description': 'Choose atoms on the model of Compass in the open window '
                                                     '(numbers from 1; an empty list — none).',
     'inputSchema': {'type': 'object', 'properties': {'atoms': {'type': 'array', 'items': {'type': 'integer'}}},
                     'required': ['atoms']}},
    {'name': 'azimuth_window_snapshot', 'description': 'A picture (PNG) of the open window of Azimuth; its path is '
                                                       'answered. out — a .png or a folder under the home folder '
                                                       '(nothing is written over: a number is added); what = '
                                                       '"windows" — the window and every other window of the program '
                                                       'shown now (dialogs, tool windows), each a picture.',
     'inputSchema': {'type': 'object', 'properties': {
         'out': {'type': 'string'}, 'what': {'type': 'string', 'enum': ['window', 'windows']}}}},
    {'name': 'azimuth_run_queue', 'description': 'Calculations of this computer strictly one after another (the next '
                                                 'starts when the one before ended): items — [{"program", "molecule", '
                                                 '"settings", "title"}], each checked before the first runs; cores of '
                                                 'an item without them — `cores` (default 7). One job id: '
                                                 'azimuth_status lists every position with its own job, azimuth_wait '
                                                 'waits for the whole queue, azimuth_stop stops the running one and '
                                                 'cancels the rest. resume — the id of a queue of an earlier server '
                                                 '(restarted): the positions never started go on.',
     'inputSchema': {'type': 'object', 'properties': {
         'items': {'type': 'array', 'items': {'type': 'object', 'properties': {
             'program': PROGRAM, 'molecule': MOLECULE, 'settings': SETTINGS, 'title': {'type': 'string'}},
             'required': ['program', 'molecule']}},
         'cores': {'type': 'integer', 'default': 7}, 'resume': {'type': 'string'}}}},
    {'name': 'azimuth_wait', 'description': 'Wait until a job (a calculation, a queue, the tests, QTAIM, a server) no '
                                            'longer runs — at most `seconds` (default 120, at most 150 — a longer call is cut by the bridge); answers its '
                                            'status with waited and timed_out. Call it again when timed_out.',
     'inputSchema': {'type': 'object', 'properties': {'job': {'type': 'string'}, 'seconds': {'type': 'integer'},
                                                      'brief': {'type': 'boolean', 'description': 'the short status'}},
                     'required': ['job']}},
    {'name': 'azimuth_calculations', 'description': 'The folders of the calculations of this computer, the newest '
                                                    'first: the output, whether it ended normally, the last energy. '
                                                    'text — a part of the name (a formula, a title), program, since — '
                                                    'YYYY-MM-DD, limit (default 50, at most 300).',
     'inputSchema': {'type': 'object', 'properties': {
         'text': {'type': 'string'}, 'program': {'type': 'string'}, 'since': {'type': 'string'},
         'limit': {'type': 'integer'}}}},
    {'name': 'azimuth_copy_outputs', 'description': 'Copy files of calculations (files or whole folders) into a folder '
                                                    'under the home folder or the folder of the program (the data of '
                                                    'tests, a project, an article): only the kinds asked (default '
                                                    '.inp .out .xyz), never over a file (a number is added); names '
                                                    'renames by the stem of the source, e.g. {"H3N_B3LYP_def2-TZVP": '
                                                    '"NH3"}. Nothing is moved or deleted.',
     'inputSchema': {'type': 'object', 'properties': {
         'paths': {'type': 'array', 'items': {'type': 'string'}}, 'to': {'type': 'string'},
         'kinds': {'type': 'array', 'items': {'type': 'string'}}, 'names': {'type': 'object'}},
         'required': ['paths', 'to']}},
    {'name': 'azimuth_projects', 'description': 'The projects of Compass on this computer, the newest first: folder, '
                                                'name, number of molecules. text — a part of the folder name.',
     'inputSchema': {'type': 'object', 'properties': {'text': {'type': 'string'}, 'limit': {'type': 'integer'}}}},
    {'name': 'azimuth_project', 'description': 'One project (its folder or project.qcc). action "show" (default): its '
                                               'molecules — formula, charge, multiplicity, role and coefficient in the '
                                               'reaction, the current result (state, energy, G, output). "add": '
                                               'molecules [{"molecule": {smiles | xyz | path}, "name", "charge", '
                                               '"multiplicity"}] with the settings of their calculation (charge — '
                                               'from the structure when not given). "roles": roles {"id or name": '
                                               '["reactant" | "product" | "ts", coefficient]} or an equation (the '
                                               'molecules of the project by name or formula); the others lose their '
                                               'role. "run": the molecules (ids/names; default — those of the reaction '
                                               'without a result, else all without one) calculated one after another '
                                               'by one protocol (program, settings, cores — default 7) as a queue; '
                                               'each result is recorded in the project. A project open for writing in '
                                               'a window of Azimuth is not written to (its message says so).',
     'inputSchema': {'type': 'object', 'properties': {
         'path': {'type': 'string'}, 'action': {'type': 'string', 'enum': ['show', 'add', 'roles', 'run']},
         'molecules': {'type': 'array', 'items': {'type': 'object'}}, 'settings': SETTINGS,
         'roles': {'type': 'object'}, 'equation': {'type': 'string'}, 'program': PROGRAM,
         'ids': {'type': 'array', 'items': {'type': 'string'}}, 'cores': {'type': 'integer'}},
         'required': ['path']}},
    {'name': 'azimuth_reaction', 'description': 'ΔE, ΔH°, −TΔS°, ΔG° and lg K of a reaction from the outputs of '
                                                'frequency calculations of its species (one method for all): equation '
                                                '(«2 NO2 ⇌ N2O4», arrows ⇌ → -> or « = ») with outputs {name: path}; '
                                                'or project — the roles of its molecules (or the equation, its names '
                                                'found in the project). standard "1M" (solution, default) | "gas" '
                                                '(1 atm); water — H2O as the pure liquid (55.34 M, not in K; default '
                                                'true); qrrho (default true); reference [lg K calculated, lg K '
                                                'measured] of a similar reaction — its error is taken away; measured '
                                                '— to compare; table — 250–400 K. build with settings: the species '
                                                'without an output are built (library, SMILES, PubChem; a bare metal '
                                                'ion «Sr2+» — write it as [Sr(H2O)6]2+ for ligand exchange) and queued '
                                                '— the answer is the queue; call again with their outputs.',
     'inputSchema': {'type': 'object', 'properties': {
         'equation': {'type': 'string'}, 'outputs': {'type': 'object'}, 'project': {'type': 'string'},
         'temperature': {'type': 'number'}, 'standard': {'type': 'string', 'enum': ['1M', 'gas']},
         'qrrho': {'type': 'boolean'}, 'water': {'type': 'boolean'},
         'reference': {'type': 'array', 'items': {'type': 'number'}}, 'measured': {'type': 'number'},
         'table': {'type': 'boolean'}, 'build': {'type': 'boolean'}, 'program': PROGRAM, 'settings': SETTINGS}}},
    {'name': 'azimuth_orbitals', 'description': 'The orbitals of a wavefunction (a Molden file, .fchk, an ORCA '
                                                'output or .gbw — its .molden.input is made by orca_2mkl): `around` '
                                                'orbitals on each side of the HOMO with labels HOMO−n / LUMO+n, '
                                                'energies (Eh, eV), occupations, symmetry, the HOMO–LUMO gap.',
     'inputSchema': {'type': 'object', 'properties': {'path': {'type': 'string'}, 'around': {'type': 'integer'}},
                     'required': ['path']}},
    {'name': 'azimuth_nbo', 'description': 'NBO analysis as data. source "auto" (default): the analysis the NBO program '
                                           'printed into an output (ORCA «! NBO», Gaussian «Pop=NBO») when the file '
                                           'has one, else computed by Azimuth itself from the wavefunction (as '
                                           'azimuth_orbitals takes it: Molden, .fchk, .gbw, an ORCA output); "own" / '
                                           '"output" force one. Answers the natural charges and configurations, the '
                                           'orbitals (label, occupancy, energy, hybrids; bond σ | π — the '
                                           'numbers follow the occupancy as in NBO 7, BD(1) of a C=O may be '
                                           'its π), the Lewis share, the '
                                           'interactions E(2) ≥ threshold (kcal/mol, 0.5), the strongest `top` (40) '
                                           'first, the Wiberg indices (own); resonance=true — the resonance '
                                           'structures with weights and natural bond orders (own). The whole '
                                           'analysis is written as <name>_nbo.json into `out` (default: «Анализ» '
                                           'beside the file; never over a file).',
     'inputSchema': {'type': 'object', 'properties': {
         'path': {'type': 'string'}, 'source': {'type': 'string', 'enum': ['auto', 'own', 'output']},
         'threshold': {'type': 'number'}, 'top': {'type': 'integer'}, 'resonance': {'type': 'boolean'},
         'out': {'type': 'string'}}, 'required': ['path']}},
    {'name': 'azimuth_wavefunction', 'description': 'Pictures and files of a wavefunction (as azimuth_orbitals takes '
                                                    'it), into `out` (default: «Анализ» beside it; never over a file). '
                                                    'action "surface": a grid as a .cube and a PNG of its isosurface — '
                                                    'what = orbital (orbital: "homo", "lumo+1", "beta:homo" or a '
                                                    'number), density, spin, laplacian (−∇²ρ) by Azimuth itself; elf, '
                                                    'lol by Multiwfn; iso, step (Å, 0.15), view [elevation, azimuth]. '
                                                    '"plane": a map in the plane of three atoms (atoms from 1; without '
                                                    'them — the best plane) — field rho, laplacian, orbital, or a '
                                                    'function of Multiwfn (elf, lol, esp, rdg, sign …); half (Å), '
                                                    'points; cps — the critical points and bond paths of the plane; '
                                                    'PNG and CSV. "graph": the molecular graph of QTAIM — critical '
                                                    'points (ρ, ∇²ρ, H, ellipticity) and bond paths, PNG and JSON. '
                                                    '"nci": NCI / IRI / promolecular (kind) by Multiwfn — the two cubes, '
                                                    'the scatter plot and the coloured isosurface. "esp": the ESP on '
                                                    'the surface ρ = 0.001 by Multiwfn — the statistics, a picture '
                                                    '(range, view) and the surface as CSV (vertices with the ESP, '
                                                    'triangles) for a figure drawn elsewhere. '
                                                    '"spectrum": IR, Raman, UV-Vis or NMR (kind) of an output — PNG '
                                                    'and the lines (width: cm⁻¹ or eV). Answers when done within '
                                                    '`seconds` (default 120), else a job for azimuth_wait.',
     'inputSchema': {'type': 'object', 'properties': {
         'path': {'type': 'string'},
         'action': {'type': 'string', 'enum': ['surface', 'plane', 'graph', 'nci', 'esp', 'spectrum']},
         'what': {'type': 'string'}, 'orbital': {'type': 'string'}, 'iso': {'type': 'number'},
         'step': {'type': 'number'}, 'field': {'type': 'string'}, 'atoms': {'type': 'array', 'items': {'type': 'integer'}},
         'half': {'type': 'number'}, 'points': {'type': 'integer'}, 'cps': {'type': 'boolean'},
         'kind': {'type': 'string'}, 'grid': {'type': 'string', 'enum': ['low', 'medium', 'high']},
         'width': {'type': 'number'}, 'view': {'type': ['string', 'array'], 'items': {'type': 'number'},
                  'description': 'top (along the normal of the mean plane — a ring seen from above), side, oblique, '
                                 'or [elevation, azimuth] in degrees'},
         'range': {'type': 'array', 'items': {'type': 'number'}, 'minItems': 2, 'maxItems': 2,
                   'description': 'the colour range [low, high], low < 0 < high, white on zero — one scale for many '
                                  'pictures: kcal/mol for the ESP (esp, plane of esp; e.g. [-60, 30]), else the units of the field'},
         'out': {'type': 'string'}, 'cores': {'type': 'integer'}, 'seconds': {'type': 'integer'},
         'scale': {'type': 'boolean', 'description': 'the scale on the picture (default true): the colour bar of ESP '
                   '(kcal/mol) and NCI, the signs and isovalue of an orbital'}},
         'required': ['path', 'action']}},
    {'name': 'azimuth_status', 'description': 'The state of a job (calculation or tests): running or finished, its '
                                              'progress, the end of its output; for a finished calculation — its '
                                              'result. brief: true — the short answer: the state and the numbers to '
                                              'decide by (energy, convergence, imaginary frequencies, problems; of '
                                              'QTAIM the files of the tables), no geometry, no tables, the last line '
                                              'of the output. jobs: [ids] — the short state of several jobs by one '
                                              'call. Prefer these two when following many jobs.',
     'inputSchema': {'type': 'object', 'properties': {'job': {'type': 'string'}, 'lines': {'type': 'integer'},
                                                      'brief': {'type': 'boolean'},
                                                      'jobs': {'type': 'array', 'items': {'type': 'string'}}}}},
    {'name': 'azimuth_stop', 'description': 'Stop a job started here.',
     'inputSchema': {'type': 'object', 'properties': {'job': {'type': 'string'}}, 'required': ['job']}},
    {'name': 'azimuth_jobs', 'description': 'The jobs started by this server (and those of an earlier one taken back '
                                            'from the journal): id, kind, when started, title, folder. text — only '
                                            'those whose id, title, folder, program or server holds it; since — '
                                            'started at or after «2026-12-17», «2026-12-17 14:30» or «14:30» (today); '
                                            'kind — calculation, server, qtaim, queue, server_batch, tests…',
     'inputSchema': {'type': 'object', 'properties': {'text': {'type': 'string'}, 'since': {'type': 'string'},
                                                      'kind': {'type': 'string'}}}},
    {'name': 'azimuth_result', 'description': 'Read an output (or the folder of a calculation): energy, convergence, '
                                              'frequencies, thermochemistry, excitations, problems and the remedies '
                                              'of the doctor of Sextant; of a crystal (pw.out, cp2k.out) — energy, '
                                              'cell, pressure, the levels at the gap, the runs of a series; of the '
                                              'folder of a series — the gap along the path of the bands, V₀, B₀ and '
                                              'a₀ of the equation of state, from which value a series of '
                                              'convergence converged, the elastic constants.',
     'inputSchema': {'type': 'object', 'properties': {'path': {'type': 'string'}}, 'required': ['path']}},
    {'name': 'azimuth_server', 'description': 'What the SLURM server of a profile of Sextant says now (login by the '
                                              'SSH key only): free cores and memory, the most one calculation may '
                                              'ask (with SLURM a job asking more than is free waits in the queue), '
                                              'ORCA, MOPAC and xtb found there, the calculations sent from here and '
                                              'still open. Call it before azimuth_run_server.',
     'inputSchema': {'type': 'object', 'properties': {'server': {'type': 'string', 'description': 'The title of a '
                     'profile; without it — the one chosen in Azimuth.'}}}},
    {'name': 'azimuth_run_server', 'description': 'Send one calculation of ORCA or MOPAC to the server (sbatch; a '
                                                  'server without SLURM — nohup, only on free cores) and watch it: a '
                                                  'job id for azimuth_status and azimuth_stop (the end of this job '
                                                  'alone). With SLURM the job is queued: cores — those asked for '
                                                  '(default 8), at most 80 % of the node for one job; more than are '
                                                  'free — it waits (waits_in_queue). Without SLURM: at most what is '
                                                  'free, no more than 80 % of the node busy, at most 3 calculations '
                                                  'at once. memory_mb per process (default 2000), hours — the time '
                                                  'limit when the profile has none (default 4, at most 24). The cores '
                                                  'and memory of settings are replaced by these.',
     'inputSchema': {'type': 'object', 'properties': {
         'program': {'type': 'string', 'enum': ['orca', 'mopac', 'xtb']}, 'molecule': MOLECULE, 'settings': SETTINGS,
         'server': {'type': 'string'}, 'cores': {'type': 'integer'}, 'memory_mb': {'type': 'integer'},
         'hours': {'type': 'integer'}, 'qtaim': QTAIM_STEP}, 'required': ['program', 'molecule']}},
    {'name': 'azimuth_qtaim_collect', 'description': 'One CSV of the tables of many QTAIM jobs: folders — the folders '
                                                     'of the tables (out_folder of azimuth_qtaim or '
                                                     'azimuth_qtaim_server) or folders above them, searched for every '
                                                     'result. table — contacts (default; with metal_only, default '
                                                     'true: the bonds of the metals only — metal, donor atom and its '
                                                     'type, d, ρ, |V|/G, DI, the AIM charges), bonds or summary. The '
                                                     'first column is the folder of each row. Answers the file and the '
                                                     'counts, not the rows.',
     'inputSchema': {'type': 'object', 'properties': {
         'folders': {'type': 'array', 'items': {'type': 'string'}}, 'out_file': {'type': 'string'},
         'table': {'type': 'string', 'enum': ['contacts', 'bonds', 'summary']},
         'metal_only': {'type': 'boolean', 'default': True}}, 'required': ['folders']}},
    {'name': 'azimuth_run_server_batch', 'description': 'Many calculations of ORCA or MOPAC sent to the server by one '
                                                        'call: items — [{"molecule", "settings"?, "title"?}], the '
                                                        'settings of an item laid over the common settings; every '
                                                        'input is checked before the first is sent. They are sent one '
                                                        'by one, at most at_once (default 4) of them on the server at '
                                                        'a time — a queue also where the server has no SLURM. cores, '
                                                        'memory_mb, hours — of each calculation, as azimuth_run_server; '
                                                        'qtaim — the step after each. Returns the job of the batch: '
                                                        'azimuth_status lists the positions with the job of each; '
                                                        'azimuth_stop cancels what was not sent yet. It goes on after '
                                                        'a restart of this server.',
     'inputSchema': {'type': 'object', 'properties': {
         'program': {'type': 'string', 'enum': ['orca', 'mopac', 'xtb']},
         'items': {'type': 'array', 'items': {'type': 'object', 'properties': {
             'molecule': MOLECULE, 'settings': SETTINGS, 'title': {'type': 'string'}}, 'required': ['molecule']}},
         'settings': SETTINGS, 'server': {'type': 'string'}, 'cores': {'type': 'integer'},
         'memory_mb': {'type': 'integer'}, 'hours': {'type': 'integer'}, 'at_once': {'type': 'integer', 'default': 4},
         'qtaim': QTAIM_STEP}, 'required': ['program', 'items']}},
    {'name': 'azimuth_run_chain', 'description': 'A chain of calculations by one call: stages — two or more '
                                                 '{"settings", "program"? (orca), "cores"?, "memory_mb"?, "hours"?}; '
                                                 'each stage starts from the last geometry of the one before, e.g. '
                                                 '[{"settings": {"task": "Оптимизация", "method": "PBE0", "basis": '
                                                 '"def2-SVP"}}, {"settings": {"task": "Энергия", "method": "PBE0", '
                                                 '"basis": "def2-TZVP", "relativistic": "ZORA"}}] with "qtaim": '
                                                 'true — an optimisation at a cheap level, an all-electron single point '
                                                 'at its geometry, the bond analysis of that point. where — "server" '
                                                 '(default; server, cores, memory_mb, hours as azimuth_run_server, '
                                                 'those of a stage first) or "here". Every input is checked before the '
                                                 'first stage starts; a stage that fails or does not converge ends the '
                                                 'chain. Returns the job of the chain: azimuth_status lists the stages '
                                                 'with the job and the energy of each; it goes on after a restart of '
                                                 'this server.',
     'inputSchema': {'type': 'object', 'properties': {
         'molecule': MOLECULE,
         'stages': {'type': 'array', 'items': {'type': 'object', 'properties': {
             'settings': SETTINGS, 'program': {'type': 'string', 'enum': ['orca', 'mopac', 'xtb']},
             'cores': {'type': 'integer'}, 'memory_mb': {'type': 'integer'}, 'hours': {'type': 'integer'}},
             'required': ['settings']}},
         'where': {'type': 'string', 'enum': ['server', 'here'], 'default': 'server'}, 'server': {'type': 'string'},
         'cores': {'type': 'integer'}, 'memory_mb': {'type': 'integer'}, 'hours': {'type': 'integer'},
         'qtaim': QTAIM_STEP}, 'required': ['molecule', 'stages']}},
    {'name': 'azimuth_qtaim_server', 'description': 'QTAIM of calculations already made on a server from here (their '
                                                    'outputs here, next to job.json): Multiwfn of the server in one '
                                                    'SLURM job, one calculation after another on `cores` threads — '
                                                    'the critical points and, with a metal, the AIM charges and the '
                                                    'delocalization indices; its files downloaded next to each output '
                                                    '(qtaim_server/), the tables of azimuth_qtaim made here into '
                                                    'out_folder. metals: false — the quick analysis: the critical '
                                                    'points only, no AIM basins (charges, delocalization indices), '
                                                    'several times faster. The status counts the calculations done on '
                                                    'the server while the job runs. Returns a job id for '
                                                    'azimuth_status. A slow '
                                                    'answer of the server is asked again, not a failure. resume: the '
                                                    'folder of a job sent before (<out_folder>/qtaim-<date>-<time>) — '
                                                    'nothing is sent again, the job is watched from where it is and '
                                                    'its results are brought; for a job sent before 0.380.0 give the '
                                                    'same paths again (and slurm_job if its number is known). A server '
                                                    'without SLURM runs the job at once.',
     'inputSchema': {'type': 'object', 'properties': {
         'paths': {'type': 'array', 'items': {'type': 'string'}}, 'out_folder': {'type': 'string'},
         'cores': {'type': 'integer', 'default': 8}, 'server': {'type': 'string'}, 'hours': {'type': 'integer'},
         'metals': {'type': 'boolean', 'default': True}, 'resume': {'type': 'string'},
         'slurm_job': {'type': 'integer'}}}},
    {'name': 'azimuth_server_resume', 'description': 'Watch again a calculation sent to a server from here before this '
                                                     'server process was restarted (its folder is in azimuth_server → '
                                                     'calculations_open): nothing is sent again; returns a job id.',
     'inputSchema': {'type': 'object', 'properties': {'folder': {'type': 'string'}}, 'required': ['folder']}},
    {'name': 'azimuth_server_extend', 'description': 'Ask the server for more time for a calculation that runs there '
                                                     '(its azimuth_status has "time_left_s" and, near the limit, '
                                                     '"near_limit"): scontrol raises the limit by "hours". SLURM grants '
                                                     'it to its administrator only — the answer has "extended" and what '
                                                     'the server said.',
     'inputSchema': {'type': 'object', 'properties': {'job': {'type': 'string'}, 'hours': {'type': 'integer'}},
                     'required': ['job', 'hours']}},
    {'name': 'azimuth_server_restart', 'description': 'Take up again a calculation of ORCA that ended on a server '
                                                      'before its end — the server ended it at the time limit (status '
                                                      '"timed_out"), or it was stopped: the same settings, the '
                                                      'geometry of its last step and its orbitals as the start, sent '
                                                      'as a new job with "hours" (and cores, memory_mb) of this call.',
     'inputSchema': {'type': 'object', 'properties': {'job': {'type': 'string'}, 'hours': {'type': 'integer'},
                                                      'cores': {'type': 'integer'}, 'memory_mb': {'type': 'integer'}},
                     'required': ['job']}},
    {'name': 'azimuth_structure_molecule', 'description': 'Build a molecule and edit it, as Compass does by hand; '
                                                          'write it to a file Compass opens. Atoms are numbered from 1 '
                                                          '(the answer lists them with the bonds — use the numbers in the '
                                                          'next call, on {"path": the file}). Operations in turn: '
                                                          '{"op": "element", "atom": n, "symbol": "N"}; {"op": '
                                                          '"substitute", "atom": n (a terminal H), "fragment": "methyl"}; '
                                                          '{"op": "delete", "atoms": [n]}; {"op": "add_hydrogens"}; '
                                                          '{"op": "set", "atoms": [a, b(, c(, d))], "value": Å or '
                                                          'degrees}; {"op": "optimize"} (UFF); {"op": "conformers", '
                                                          '"count": 5}. Fragments and the library — '
                                                          'azimuth_structure_catalogue.',
     'inputSchema': {'type': 'object', 'properties': {
         'molecule': {'type': 'object', 'description': 'One of {"smiles"}, {"name"} (PubChem), {"library"} (a '
                                                       'molecule of Compass, e.g. "water", "Бензол"), {"xyz"}, '
                                                       '{"path"}; optional "title".'},
         'operations': {'type': 'array', 'items': {'type': 'object'}},
         'out': {'type': 'string', 'description': 'The file to write (.xyz or .mol); default ~/Documents/Azimuth/'
                                                  'Структуры.'}}, 'required': ['molecule']}},
    {'name': 'azimuth_structure_crystal', 'description': 'Make a crystal and change it; write a CIF Compass opens (and '
                                                         'azimuth_crystal_run takes). Operations in turn: {"op": '
                                                         '"primitive"}; {"op": "supercell", "n": [2, 2, 2]}; {"op": '
                                                         '"surface", "hkl": [1, 1, 1], "layers": 3, "vacuum": 15}; '
                                                         '{"op": "monolayer", "vacuum": 15}; {"op": "vacuum", "value": '
                                                         '20}; {"op": "substitute", "sites": [n], "symbol": "Fe"}; '
                                                         '{"op": "vacancy", "sites": [n]} — the sites are the atoms of '
                                                         'one cell numbered from 1, as the answer lists them.',
     'inputSchema': {'type': 'object', 'properties': {
         'crystal': {'type': 'object', 'description': 'One of {"cif"}, {"path"} (.cif), {"cod": number} '
                                                      '(Crystallography Open Database); optional "title".'},
         'operations': {'type': 'array', 'items': {'type': 'object'}},
         'out': {'type': 'string', 'description': 'The .cif to write; default ~/Documents/Azimuth/Структуры.'}},
         'required': ['crystal']}},
    {'name': 'azimuth_structure_catalogue', 'description': 'The fragments for "substitute", the molecules of the '
                                                           'library and the operations of azimuth_structure_molecule '
                                                           'and azimuth_structure_crystal.',
     'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'azimuth_tests', 'description': 'Run the checks of the program: tools/test.py affected (the tests of '
                                             'what changed — after a small change) | quick | area <name> | full | '
                                             'isolated | list (full takes about 20 minutes, before a push). Returns a job id; follow '
                                             'it with azimuth_status. options: pytest options after «--», e.g. ["-x", '
                                             '"-k", "crystal"] or a test file under tests/.',
     'inputSchema': {'type': 'object', 'properties': {
         'profile': {'type': 'string', 'enum': list(headless.PROFILES)}, 'area': {'type': 'string'},
         'options': {'type': 'array', 'items': {'type': 'string'}}}, 'required': ['profile']}},
    {'name': 'azimuth_qtaim', 'description': 'QTAIM of ORCA outputs (*_t.out or *.out): for each, one after another '
                                             'on `cores` processes, <base>.molden.input (made from <base>.gbw by '
                                             'orca_2mkl when missing), the critical points by Multiwfn and the '
                                             'contacts named, as «QTAIM для очереди» does; the core density of atoms '
                                             'with an ECP from the EDF library of Multiwfn (checked; a molecule '
                                             'without it is noted). A molecule with a metal: the AIM charges and the '
                                             'delocalization indices too (metals=false skips them) — the bonds of the '
                                             'metal named coordination | ionic | metal–metal, with DI, q(M) and the '
                                             'charge of the ligand. The tables summary, bonds, contacts as CSV and '
                                             'qtaim_result.json in out_folder. Returns a job id; follow it with '
                                             'azimuth_status (the tables are in its result when done).',
     'inputSchema': {'type': 'object', 'properties': {
         'paths': {'type': 'array', 'items': {'type': 'string'}}, 'cores': {'type': 'integer', 'default': 7},
         'out_folder': {'type': 'string'}, 'metals': {'type': 'boolean', 'default': True}},
         'required': ['paths', 'out_folder']}},
]


def configured_programs():
    """{kind: path} chosen in «Настройки → Программы» of Azimuth, when its settings can be read here."""
    try:
        from azimuth.settings import open_settings
    except ImportError:
        return {}
    try:
        settings = open_settings()
        return {k: settings.value(f'programs/{k}', '') or None for k in PROGRAM['enum']}
    except Exception:  # noqa: BLE001 — no Qt, or a broken store: search as Sextant does
        return {}


def settings_store():
    """The settings of Azimuth (the server profiles of Sextant are there); ValueError when they cannot be opened."""
    try:
        from azimuth.settings import open_settings

        return open_settings()
    except Exception as exc:  # noqa: BLE001 — no PySide6 here, or a broken store
        raise ValueError(f'the settings of Azimuth cannot be read here ({type(exc).__name__}: {exc}) — the server '
                         'profiles are kept in them') from None


class Server:
    def __init__(self, journal=True):
        from azimuth import headless_queue

        # the jobs of an earlier server process too (0.354.0: the journal beside the folder of the calculations)
        self.jobs = headless.Jobs(journal=headless_queue.journal_path() if journal is True else journal or None)
        self.configured = configured_programs()
        if journal is True:  # 0.382.0: what was sent to a server before a restart is watched again, by itself
            import threading

            def again():
                try:
                    self.jobs.reconnect(settings_store())
                except Exception as exc:  # noqa: BLE001 — the start of the server never fails for it
                    self.jobs.reconnect_errors = {'registry': f'{type(exc).__name__}: {exc}'}

            threading.Thread(target=again, name='azimuth-reconnect', daemon=True).start()

    def call(self, name, args):
        if name == 'azimuth_programs':
            return headless.programs(self.configured)
        if name == 'azimuth_install':
            from azimuth import headless_install

            action = args.get('action')
            if action == 'list':
                return headless_install.offered(self.configured)
            if action not in ('install', 'remove'):
                raise ValueError('action: list, install or remove')
            if args.get('pseudopotentials'):  # the libraries of Quantum ESPRESSO (0.379.1), a job of their own
                if action != 'install':
                    raise ValueError('pseudopotentials: with the action install')
                started = headless_install.start_pseudo(self.jobs, args['pseudopotentials'])
                if args.get('packages'):
                    started['programs'] = headless_install.start(self.jobs, args['packages'])
                return started
            return headless_install.start(self.jobs, args.get('packages') or [], remove=action == 'remove',
                                          confirm=args.get('confirm') is True)
        if name == 'azimuth_options':
            return headless.options(args['program'])
        if name == 'azimuth_preview_input':
            return headless.preview(args['program'], args['molecule'], args.get('settings'))
        if name == 'azimuth_run':
            return self.jobs.start_calculation(args['program'], args['molecule'], args.get('settings'),
                                               configured=self.configured, qtaim=args.get('qtaim'))
        if name == 'azimuth_crystal_options':
            from azimuth import headless_crystal

            return headless_crystal.options(args['program'])
        if name == 'azimuth_crystal_preview':
            from azimuth import headless_crystal

            return headless_crystal.preview(args['program'], args['crystal'], args.get('settings'))
        if name == 'azimuth_crystal_run':
            return self.jobs.start_crystal(args['program'], args['crystal'], args.get('settings'))
        if name == 'azimuth_crystal_run_server':
            return self.jobs.start_crystal_server(args['program'], args['crystal'], args.get('settings'), settings_store(),
                                                  args.get('server'), args.get('cores'), args.get('memory_mb'),
                                                  args.get('hours'))
        if name.startswith('azimuth_window_'):
            from azimuth import window_client

            op = name[len('azimuth_window_'):]
            fields = ({'path': args['path']} if op == 'show' else {'atoms': args['atoms']} if op == 'select' else
                      {k: args[k] for k in ('out', 'what') if args.get(k)} if op == 'snapshot' else {})
            return window_client.ask(op, **fields)
        if name == 'azimuth_run_queue':
            if args.get('resume'):
                return self.jobs.resume_queue(args['resume'])
            return self.jobs.start_queue(args.get('items'), int(args.get('cores') or 7), configured=self.configured)
        if name == 'azimuth_wait':
            found = self.jobs.wait(args['job'], args.get('seconds'))
            if args.get('brief'):
                from azimuth import headless_brief

                return headless_brief.brief(found)
            return found
        if name in ('azimuth_calculations', 'azimuth_copy_outputs'):
            from azimuth import headless_files

            if name == 'azimuth_calculations':
                return headless_files.calculations(args.get('text', ''), args.get('program', ''), args.get('since', ''),
                                                   args.get('limit') or 50)
            return headless_files.copy_outputs(args.get('paths'), args['to'], args.get('kinds') or None,
                                               args.get('names'))
        if name in ('azimuth_projects', 'azimuth_project', 'azimuth_reaction'):
            from azimuth import headless_projects as hp

            if name == 'azimuth_projects':
                return hp.projects(text=args.get('text', ''), limit=args.get('limit') or 50)
            if name == 'azimuth_reaction':
                keys = ('equation', 'outputs', 'project', 'temperature', 'standard', 'qrrho', 'water', 'reference',
                        'measured', 'table', 'build', 'program', 'settings')
                return hp.reaction(**{k: args[k] for k in keys if k in args}, jobs=self.jobs,
                                   configured=self.configured)
            action = args.get('action') or 'show'
            if action == 'add':
                return {'added': hp.add_molecules(args['path'], args.get('molecules'), args.get('settings')),
                        'project': hp.project(args['path'])}
            if action == 'roles':
                return hp.set_roles(args['path'], args.get('roles'), args.get('equation'))
            if action == 'run':
                return hp.run_project(self.jobs, args['path'], args.get('program') or 'orca', args.get('settings'),
                                      args.get('ids'), int(args.get('cores') or 7), self.configured)
            return hp.project(args['path'])
        if name in ('azimuth_orbitals', 'azimuth_wavefunction'):
            return self.wavefunction(name, args)
        if name == 'azimuth_nbo':
            from azimuth import headless_nbo

            return headless_nbo.analyse(args['path'], args.get('source') or 'auto',
                                        float(args['threshold']) if args.get('threshold') is not None else 0.5,
                                        int(args['top']) if args.get('top') is not None else 40,
                                        bool(args.get('resonance')), args.get('out'),
                                        (self.configured or {}).get('orca'))
        if name == 'azimuth_status':
            if args.get('jobs'):  # several at once: always short (0.384.0)
                return self.jobs.statuses(args['jobs'], int(args.get('lines', 5)))
            if not args.get('job'):
                raise ValueError('job (one id) or jobs (a list of ids) is needed')
            found = self.jobs.status(args['job'], int(args.get('lines', 40)))
            if args.get('brief'):
                from azimuth import headless_brief

                return headless_brief.brief(found)
            return found
        if name == 'azimuth_stop':
            return self.jobs.stop(args['job'])
        if name == 'azimuth_jobs':
            return self.jobs.listing(args.get('text', ''), args.get('since', ''), args.get('kind', ''))
        if name == 'azimuth_result':
            return headless.result(args['path'])
        if name == 'azimuth_server':
            from azimuth import headless_server

            return headless_server.state(settings_store(), args.get('server'))
        if name == 'azimuth_run_server':
            return self.jobs.start_server(args['program'], args['molecule'], args.get('settings'), settings_store(),
                                          args.get('server'), args.get('cores'), args.get('memory_mb'), args.get('hours'),
                                          qtaim=args.get('qtaim'))
        if name == 'azimuth_run_server_batch':
            return self.jobs.start_server_batch(args['program'], args.get('items'), args.get('settings'),
                                                settings_store(), args.get('server'), args.get('cores'),
                                                args.get('memory_mb'), args.get('hours'), args.get('at_once') or 4,
                                                qtaim=args.get('qtaim'))
        if name == 'azimuth_run_chain':
            return self.jobs.start_chain(args['molecule'], args.get('stages'), args.get('where') or 'server',
                                         settings_store(), args.get('server'), args.get('cores'), args.get('memory_mb'),
                                         args.get('hours'), qtaim=args.get('qtaim'), configured=self.configured)
        if name == 'azimuth_qtaim_server':
            if not args.get('resume') and not (args.get('paths') and args.get('out_folder')):
                raise ValueError('paths and out_folder are needed (or resume: the folder of a job sent before)')
            return self.jobs.start_qtaim(args.get('paths') or [], args.get('out_folder'), args.get('cores') or 8,
                                         args.get('metals', True) is not False, server=args.get('server') or '',
                                         hours=args.get('hours'), resume=args.get('resume'),
                                         slurm_job=args.get('slurm_job'))
        if name == 'azimuth_server_resume':
            return self.jobs.resume_server(args['folder'], settings_store())
        if name == 'azimuth_server_extend':
            return self.jobs.extend_server(args['job'], args['hours'])
        if name == 'azimuth_server_restart':
            return self.jobs.restart_server(args['job'], settings_store(), args.get('cores'), args.get('memory_mb'),
                                            args.get('hours'))
        if name in ('azimuth_structure_molecule', 'azimuth_structure_crystal', 'azimuth_structure_catalogue'):
            from azimuth import headless_structure

            if name == 'azimuth_structure_catalogue':
                return headless_structure.catalogue()
            if name == 'azimuth_structure_molecule':
                return headless_structure.build_molecule(args['molecule'], args.get('operations') or (), args.get('out'))
            return headless_structure.build_crystal(args['crystal'], args.get('operations') or (), args.get('out'))
        if name == 'azimuth_tests':
            return self.jobs.start_tests(args['profile'], args.get('area'), args.get('options') or ())
        if name == 'azimuth_qtaim':
            return self.jobs.start_qtaim(args['paths'], args['out_folder'], args.get('cores') or 7,
                                         args.get('metals', True) is not False)
        if name == 'azimuth_qtaim_collect':
            from azimuth import headless_qtaim

            return headless_qtaim.collect(args.get('folders'), args.get('out_file'), args.get('table') or 'contacts',
                                          args.get('metal_only', True) is not False)
        raise ValueError(f'unknown tool {name!r}')

    def wavefunction(self, name, args):
        """azimuth_orbitals at once; azimuth_wavefunction as a task, answered when it ends within `seconds`."""
        from azimuth import headless_wavefunction as hw

        orca = (self.configured or {}).get('orca')
        if name == 'azimuth_orbitals':
            return hw.orbitals(args['path'], int(args.get('around') or 10), configured=orca)
        action = args.get('action')
        pick = lambda *keys: {k: args[k] for k in keys if args.get(k) is not None}  # noqa: E731
        common = dict(path=args['path'], out=args.get('out'))
        if action == 'surface':
            call = hw.surface, dict(common, what=args.get('what') or 'orbital', configured=orca,
                                    **pick('orbital', 'iso', 'step', 'view', 'cores', 'scale'))
        elif action == 'plane':
            call = hw.plane_map, dict(common, field=args.get('field') or 'rho', configured=orca,
                                      **pick('atoms', 'orbital', 'half', 'points', 'cps', 'cores', 'range'))
        elif action == 'graph':
            call = hw.graph, dict(common, configured=orca, **pick('view'))
        elif action == 'nci':
            call = hw.weak, dict(common, kind=args.get('kind') or 'nci', configured=orca,
                                 **pick('grid', 'cores', 'view', 'scale'))
        elif action == 'esp':
            call = hw.esp_surface, dict(common, configured=orca, **pick('cores', 'view', 'scale', 'range'))
        elif action == 'spectrum':
            call = hw.spectrum, dict(common, kind=args.get('kind') or 'ir', **pick('width'))
        else:
            raise ValueError('action: surface, plane, graph, nci, esp or spectrum')
        started = self.jobs.start_task(f'{action}', call[0], call[1], request={'tool': name, 'arguments': args})
        found = self.jobs.wait(started['job'], int(args.get('seconds') or 120))
        if found['state'] == 'failed':
            raise ValueError(found['error'])
        return found

    def handle(self, message):
        """The answer to one JSON-RPC message (None for a notification)."""
        ident = message.get('id')
        method = message.get('method', '')
        if ident is None:  # a notification: notifications/initialized, cancelled …
            return None
        if method == 'initialize':
            version = (message.get('params') or {}).get('protocolVersion') or '2025-06-18'
            return self._ok(ident, {'protocolVersion': version, 'capabilities': {'tools': {}},
                                    'serverInfo': {'name': NAME, 'version': VERSION},
                                    'instructions': 'Azimuth (quantum chemistry): preview an input before running it; '
                                                    'calculations and tests are jobs — azimuth_wait waits for one, '
                                                    'azimuth_status shows it; a batch goes by azimuth_run_queue, '
                                                    'one after another.'})
        if method == 'ping':
            return self._ok(ident, {})
        if method == 'tools/list':
            return self._ok(ident, {'tools': TOOLS})
        if method == 'tools/call':
            params = message.get('params') or {}
            name, args = params.get('name', ''), params.get('arguments') or {}
            try:
                with contextlib.redirect_stdout(io.StringIO()) as said:  # stdout is the channel: prints go aside
                    value = self.call(name, args)
                text = value if isinstance(value, str) else headless.dumps(value)
                if said.getvalue().strip():
                    print(said.getvalue(), file=sys.stderr)
                return self._ok(ident, {'content': [{'type': 'text', 'text': text}], 'isError': False})
            except (ValueError, KeyError, OSError) as exc:
                return self._ok(ident, {'content': [{'type': 'text', 'text': f'{type(exc).__name__}: {exc}'}],
                                        'isError': True})
            except Exception as exc:  # noqa: BLE001 — the server goes on; the model sees what broke
                traceback.print_exc(file=sys.stderr)
                return self._ok(ident, {'content': [{'type': 'text', 'text': f'{type(exc).__name__}: {exc}'}],
                                        'isError': True})
        return {'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32601, 'message': f'unknown method {method}'}}

    @staticmethod
    def _ok(ident, value):
        return {'jsonrpc': '2.0', 'id': ident, 'result': value}


def main(stdin=None, stdout=None):
    stdin = stdin or io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
    stdout = stdout or io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', write_through=True)
    server = Server()
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            answer = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': str(exc)}}
        else:
            answer = server.handle(message) if isinstance(message, dict) else None
        if answer is not None:
            stdout.write(json.dumps(answer, ensure_ascii=False) + '\n')
            stdout.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main())
