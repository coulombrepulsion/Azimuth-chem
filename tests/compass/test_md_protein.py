"""The analysis of a protein along a trajectory (md_protein.py): ubiquitin 1UBQ turned and shaken as frames."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from azimuth.core import Atom, Molecule
from modules.compass.chemistry import md_protein as mp
from modules.compass.chemistry.formats import read_pdb

DATA = Path(__file__).resolve().parents[1] / 'data' / 'protein' / '1ubq.pdb'


def ubiquitin():
    m = read_pdb(DATA.read_text())
    keep = [k for k, r in enumerate(m.residues) if r.residue != 'HOH']
    return Molecule(m.title, tuple(m.atoms[k] for k in keep), None, tuple(m.residues[k] for k in keep))


def rotation(rng):
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    return q * np.sign(np.linalg.det(q))


def frames_of(molecule, count=12, noise=0.3, seed=7, loose=()):
    """The structure turned and moved at random, every atom shaken by noise Å (the atoms loose by 5 × noise)."""
    rng = np.random.default_rng(seed)
    xyz = np.array([a.position for a in molecule.atoms])
    scale = np.full(len(xyz), noise)
    scale[list(loose)] = 5 * noise
    out = []
    for _ in range(count):
        moved = (xyz + rng.normal(size=xyz.shape) * scale[:, None] / np.sqrt(3)) @ rotation(rng).T + rng.normal(size=3) * 5
        out.append(replace(molecule, atoms=tuple(Atom(a.symbol, *p) for a, p in zip(molecule.atoms, moved))))
    return out


def test_rmsf_of_the_residues():
    m = ubiquitin()
    alpha = [k for k, r in enumerate(m.residues) if r.name == 'CA']
    tail = [k for k, r in enumerate(m.residues) if r.number >= 72]  # the C-terminal tail moves most
    xyz = mp.coordinates(frames_of(m, count=40, loose=tail))
    values = mp.rmsf(xyz, alpha)
    by_residue = mp.residue_rmsf(values, m.residues, [a.symbol for a in m.atoms])
    assert len(by_residue) == 76 and by_residue[0][0] == 'A:Met1'
    core = np.mean([v for label, v in by_residue[:70]])
    assert 0.2 < core < 0.4  # the noise of 0.3 Å, the turns of the frames taken away
    assert all(v > 2 * core for _, v in by_residue[71:])


def test_secondary_structure_of_ubiquitin():
    m = ubiquitin()
    keys, strings = mp.secondary(mp.coordinates([m]), m.residues)
    assert len(keys) == 76
    s = strings[0]
    helix = s[22:34]  # α1: residues 23–34
    assert helix.count('H') >= 10
    for start, stop in ((1, 7), (11, 17), (40, 45), (65, 72)):  # the strands of the β-sheet
        assert s[start:stop].count('E') >= stop - start - 2, (start, s[start:stop])
    shares = mp.shares(strings)
    assert shares[25] == (1.0, 0.0)


def test_hydrogen_bonds_of_two_waters():
    def frame(distance):
        return Molecule('2 H2O', (Atom('O', 0, 0, 0), Atom('H', 0.96, 0, 0), Atom('H', -0.24, 0.93, 0),
                                  Atom('O', 0.96 + distance, 0, 0), Atom('H', 1.2 + distance, 0.93, 0),
                                  Atom('H', 0.72 + distance, -0.93, 0.0)))

    frames = [frame(1.9), frame(2.0), frame(3.2), frame(1.95)]  # H···O 1.9–2.0 Å in three frames of four
    found = mp.hbonds(mp.coordinates(frames), [a.symbol for a in frames[0].atoms])
    assert found[0][:3] == (0, 1, 3) and found[0][3] == pytest.approx(0.75)
    assert mp.hbonds(mp.coordinates(frames), [a.symbol for a in frames[0].atoms], among=[0, 1, 2]) == []


def test_clusters_of_two_conformations():
    m = ubiquitin()
    alpha = [k for k, r in enumerate(m.residues) if r.name == 'CA']
    first = frames_of(m, count=6, noise=0.2, seed=1)
    moved = replace(m, atoms=tuple(Atom(a.symbol, a.x + (3.0 if r.number > 60 else 0.0), a.y, a.z)
                                   for a, r in zip(m.atoms, m.residues)))
    second = frames_of(moved, count=4, noise=0.2, seed=2)
    found = mp.clusters(mp.coordinates(first + second), alpha, cutoff=1.0)
    assert [len(members) for _, members in found] == [6, 4]
    assert set(found[0][1]) == set(range(6)) and found[1][0] in range(6, 10)
    rmsd = mp.pair_rmsd(mp.coordinates(first[:2]), alpha)
    assert rmsd[0, 1] == pytest.approx(0.2 * np.sqrt(2), abs=0.05) and rmsd[0, 0] == 0.0


def gro_of(frames, residues):
    """A .gro of the frames (nm), the residues of a PDB."""
    out = []
    for k, frame in enumerate(frames):
        out.append(f'ubiquitin t= {float(k):.1f}')
        out.append(f'{len(frame.atoms):5d}')
        for n, (atom, info) in enumerate(zip(frame.atoms, residues), start=1):
            out.append(f'{info.number % 100000:5d}{info.residue:<5s}{info.name:>5s}{n % 100000:5d}'
                       f'{atom.x / 10:8.3f}{atom.y / 10:8.3f}{atom.z / 10:8.3f}')
        out.append('   9.00000   9.00000   9.00000')
    return '\n'.join(out) + '\n'


def test_a_gro_keeps_the_residues():
    from modules.compass.chemistry.formats_md import read_gro_frames

    m = ubiquitin()
    frames = read_gro_frames(gro_of(frames_of(m, count=2, noise=0.05), m.residues))
    first = frames[0][0]
    assert len(first.residues) == len(m.atoms)
    assert (first.residues[1].name, first.residues[1].residue, first.residues[1].number) == ('CA', 'MET', 1)
    keys, strings = mp.secondary(mp.coordinates([f for f, _, _ in frames]), first.residues)
    assert len(keys) == 76 and strings[0][22:34].count('H') >= 10  # nm → Å kept the helix
