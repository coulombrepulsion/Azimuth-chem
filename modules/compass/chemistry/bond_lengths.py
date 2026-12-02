"""The lengths of the bonds of a molecule against the mean lengths of the same bonds in crystal structures — the check
of a geometry «как Mogul», without the CSD: «Инструменты → Длины связей по CSD…» — the organic bonds
after Allen et al. 1987, the bonds of the d- and f-metals to the common ligands after Orpen et al. 1989.

§1 THEORY
    Allen, Kennard, Watson, Brammer, Orpen, Taylor, «Tables of bond lengths determined by X-ray and neutron
    diffraction. Part 1. Bond lengths in organic compounds», J. Chem. Soc., Perkin Trans. 2, 1987, S1–S19
    (doi:10.1039/P298700000S1): the mean d, the standard deviation σ and the number n of each of 682 kinds of bonds in
    the organic structures of the CSD of 1985 (R ≤ 0.07, no disorder, outliers beyond 4σ dropped). C* there is an sp³
    carbon bearing C or H only, C# any sp³ carbon, Car a carbon of a six-membered aromatic ring; the lengths of bonds
    to hydrogen are those of neutron diffraction (note 21) — an X-ray structure gives C–H some 0.1 Å shorter. A bond
    of a structure is compared with the row of its kind: z = (r − d)/σ; |z| ≥ 3 is unusual (a misplaced atom, a
    wrong element, a disorder of a crystal structure; for an optimised geometry — what the method does to the bond).
§2 ALGORITHM
    The orders of the bonds as editing.perceived_orders and aromatize give them (Kekulé six-membered rings 1.5); the
    kind of an atom from its element, its number of neighbours and its terminal oxygens: C(4) — sp³, C(3) — sp² (Car
    when it has a bond of order 1.5), C(2) — sp; a carbonyl carbon has one terminal O (a carboxylate two), its function
    from its third neighbours (O–H acid, O–C ester, N amide, H aldehyde, C ketone); N(4) — ammonium, N with two
    terminal O — nitro; S with two terminal O — sulfone, with one — sulfoxide; P with one — phosphine oxide.
    kind() walks the rules from the most particular (a C–C in a cyclopropane, the C–O of an ester) to the overall
    row of the pair; a bond with no row is listed apart. The rows of TABLE are those of the paper, its page in the
    last field; a group of rows split there by substitution (C–Cl of CH₂Cl, CHCl, CCl …) is kept split.
    The metals (METALS) are set apart: the orders of the rest are perceived without them (a pyridine on a metal stays
    aromatic, a CO keeps its C≡O), and a metal is bound to an atom closer than METAL_BOND × the sum of their covalent
    radii (Cordero 2008, coordination.radius). The ligand of such an atom: a halide or oxide by the number of metals
    on it (terminal, μ), water, ammonia, a tertiary amine, a nitrile, a pyridine (2,2′-bipyridyl when the next ring's
    N is on the same metal, phenanthroline when the rings are fused), PMe₃, PEt₃, PPh₃, a terminal or μ CO, a terminal
    isocyanide, an η⁵ ring of five carbons all on the metal (C₅H₅, C₅Me₅), an η⁶ ring of six (C₆H₆, C₆R₆); an O with
    one neighbour — acac (both O of RC(O)CRC(O)R on the metal), a carboxylate by its R (acetate, R sp³, R sp²) and its
    other O (free — terminal, on another metal — μ; on the same metal — chelating, no class), an alkoxide (O–C sp³,
    terminal or μ); an S with one neighbour — a thiolate (R sp³ or aryl, terminal or μ). Its row is the first line of
    the metal in Table 3 of Orpen et al. 1989 (Dalton Trans., S1–S83) — all the bonds of that metal to that ligand; the bonds inside such a ligand (C≡O, the ring of Cp, N–C of a
    pyridine by its place, P–C, N≡C, the O–C, C=O, C–C of a carboxylate, the ring of acac …) have the rows of that
    paper too.
§4 SPECIFICATION
    TABLE {key: Row(label, d, sigma, n, page)} — the metal rows keyed «class:metal», their page «S65/1989»;
    METAL_CLASSES {class: (label, pages, rows)}; METALS; Found(i, j, r, key, z); check(molecule) -> (found, missing) —
    missing [(i, j, r)] the bonds with no row; UNUSUAL = 3; text(molecule, found, missing) -> str.
§6 NOTES
    Of the 325 kinds of metal–ligand bonds of the 1989 paper only the ligands above are here (not: η²-alkenes,
    alkynes, chelating carboxylates, phenoxides, oxalate, the rest) (the rows of a
    metal there by co-ordination number and oxidation state are not split: the first line is taken); a metal with
    fewer than four bonds of a kind there has no row. Bonds in five-membered heteroaromatic rings (pyrrole, furan,
    imidazole …) are split by position in the 1987 paper: those of the paper's «selected non-fused heterocycles»
    (pyrrole, furan, thiophene, pyrazole, imidazole, isoxazole) have their rows by position (FIVE, _number_ring); a
    fused ring (indole, benzimidazole) and other rings (oxazole, thiazole, triazoles) have none; so do rare kinds
    (azides, imines other than C=N–C, B–X) and M–M bonds.
§7 TESTS tests/compass/test_bond_lengths.py.
"""

from __future__ import annotations

from collections import namedtuple
from math import dist

from azimuth.i18n import tr

Row = namedtuple('Row', 'label d sigma n page')
Found = namedtuple('Found', 'i j r key z')
UNUSUAL = 3.0

TABLE = {
    # five-membered heteroaromatic rings, not fused (S7, S8, S10–S12, S14, S15): «in selected non-fused heterocycles»,
    # the atoms numbered from the heteroatom (N1 the one with three neighbours)
    'pyrrole N1-C2': Row('1H-пиррол: N1–C2, N1–C5', 1.372, 0.016, 58, 'S10'),
    'pyrrole C2-C3': Row('1H-пиррол: C2–C3, C4–C5', 1.375, 0.018, 58, 'S8'),
    'pyrrole C3-C4': Row('1H-пиррол: C3–C4', 1.412, 0.016, 29, 'S7'),
    'furan O1-C2': Row('фуран: O1–C2, O1–C5', 1.368, 0.015, 125, 'S12'),
    'furan C2-C3': Row('фуран: C2–C3, C4–C5', 1.341, 0.021, 125, 'S8'),
    'furan C3-C4': Row('фуран: C3–C4', 1.423, 0.016, 62, 'S7'),
    'thiophene S1-C2': Row('тиофен: S1–C2, S1–C5', 1.712, 0.013, 60, 'S14'),
    'thiophene C2-C3': Row('тиофен: C2–C3, C4–C5', 1.362, 0.025, 60, 'S8'),
    'thiophene C3-C4': Row('тиофен: C3–C4', 1.424, 0.015, 40, 'S7'),
    'pyrazole N1-N2': Row('пиразол: N1–N2', 1.366, 0.019, 20, 'S15'),
    'pyrazole N2-C3': Row('пиразол: N2=C3', 1.329, 0.014, 20, 'S11'),
    'pyrazole C3-C4': Row('пиразол: C3–C4', 1.410, 0.016, 20, 'S7'),
    'pyrazole C4-C5': Row('пиразол: C4–C5', 1.369, 0.019, 20, 'S8'),
    'pyrazole N1-C5': Row('пиразол: N1–C5', 1.357, 0.012, 20, 'S10'),
    'imidazole N1-C2': Row('имидазол: N1–C2', 1.349, 0.018, 44, 'S10'),
    'imidazole C2-N3': Row('имидазол: C2=N3', 1.313, 0.011, 44, 'S11'),
    'imidazole N3-C4': Row('имидазол: N3–C4', 1.376, 0.011, 44, 'S10'),
    'imidazole C4-C5': Row('имидазол: C4–C5', 1.360, 0.014, 44, 'S8'),
    'imidazole N1-C5': Row('имидазол: N1–C5', 1.370, 0.010, 44, 'S10'),
    'isoxazole O1-N2': Row('изоксазол: O1–N2', 1.425, 0.010, 9, 'S15'),
    'isoxazole N2-C3': Row('изоксазол: N2=C3', 1.314, 0.009, 9, 'S11'),
    'isoxazole C3-C4': Row('изоксазол: C3–C4', 1.425, 0.016, 9, 'S7'),
    'isoxazole C4-C5': Row('изоксазол: C4–C5', 1.341, 0.012, 9, 'S8'),
    'isoxazole O1-C5': Row('изоксазол: O1–C5', 1.354, 0.010, 9, 'S12'),
    # C–C single (S6–S8)
    'C3-C3': Row('Csp³–Csp³: C*–C*', 1.530, 0.015, 5777, 'S6'),
    'C3-C3 r3': Row('Csp³–Csp³ в циклопропане', 1.510, 0.026, 888, 'S6'),
    'C3-C3 r4': Row('Csp³–Csp³ в циклобутане', 1.554, 0.021, 679, 'S6'),
    'C3-C=C': Row('Csp³–Csp²: C*–C=C', 1.507, 0.015, 1456, 'S7'),
    'C3-CHO': Row('C*–CH=O (альдегиды)', 1.510, 0.008, 7, 'S7'),
    'C3-CO ketone': Row('(C*)₂–C=O (кетоны)', 1.511, 0.015, 952, 'S7'),
    'C3-COOH': Row('C*–COOH (кислоты)', 1.502, 0.014, 176, 'S7'),
    'C3-COO-': Row('C*–COO⁻ (карбоксилат)', 1.520, 0.011, 57, 'S7'),
    'C3-COOC': Row('C*–C(=O)(–OC*) (сложные эфиры)', 1.497, 0.018, 553, 'S7'),
    'C3-CONH2': Row('C*–C(=O)(–NH₂) (амиды)', 1.514, 0.016, 32, 'S7'),
    'C3-CONHC': Row('C*–C(=O)(–NHC*) (амиды)', 1.506, 0.012, 78, 'S7'),
    'C3-CONC2': Row('C*–C(=O)[–N(C*)₂] (амиды)', 1.505, 0.011, 15, 'S7'),
    'C3-Car': Row('Csp³–Car: C*–Car', 1.513, 0.014, 1813, 'S7'),
    'C3-C#C': Row('C*–C≡C', 1.466, 0.010, 21, 'S7'),
    'C3-C#N': Row('C*–C≡N', 1.470, 0.013, 106, 'S7'),
    'C=C-C=C': Row('Csp²–Csp²: C=C–C=C', 1.460, 0.015, 38, 'S7'),
    'C=C-CO': Row('C=C–C(=O)–C*', 1.465, 0.018, 226, 'S7'),
    'C=C-COOH': Row('C=C–COOH', 1.475, 0.015, 22, 'S7'),
    'C=C-COOC': Row('C=C–COOC*', 1.488, 0.014, 113, 'S7'),
    'C=C-Car': Row('Csp²–Car: C=C–Car', 1.483, 0.015, 124, 'S8'),
    'Car-CO-C3': Row('Car–C(=O)–C*', 1.488, 0.016, 84, 'S8'),
    'Car-CO-Car': Row('Car–C(=O)–Car', 1.480, 0.017, 58, 'S8'),
    'Car-COOH': Row('Car–COOH', 1.484, 0.014, 75, 'S8'),
    'Car-COOC': Row('Car–C(=O)(–OC*)', 1.487, 0.012, 218, 'S8'),
    'Car-COO-': Row('Car–COO⁻', 1.504, 0.014, 26, 'S8'),
    'Car-CONH2': Row('Car–C(=O)–NH₂', 1.500, 0.020, 19, 'S8'),
    'C=C-C#C': Row('C=C–C≡C', 1.431, 0.014, 11, 'S8'),
    'Car-Car': Row('Car–Car (бифенилы, в орто-положениях H)', 1.487, 0.007, 30, 'S8'),
    'Car-Car o': Row('Car–Car (бифенилы, есть орто-заместитель)', 1.490, 0.010, 212, 'S8'),
    'Car-C#C': Row('Car–C≡C', 1.434, 0.006, 37, 'S8'),
    'Car-C#N': Row('Car–C≡N', 1.443, 0.008, 31, 'S8'),
    'C#C-C#C': Row('C≡C–C≡C', 1.377, 0.012, 21, 'S8'),
    # C=C, C≈C, C≡C (S8–S9)
    'C=CH2': Row('C*–CH=CH₂', 1.299, 0.027, 42, 'S8'),
    'C=C': Row('(C*,H)₂C=C(C*,H)₂', 1.322, 0.014, 493, 'S8'),
    'Car~Car': Row('C≈C в фенильных кольцах', 1.384, 0.013, 3264, 'S8'),
    'C#C': Row('X–C≡C–X', 1.183, 0.014, 119, 'S9'),
    # C–halogen (S6, S9)
    'C3-Cl 1': Row('X–CH₂–Cl', 1.790, 0.011, 37, 'S9'),
    'C3-Cl 2': Row('X₂–CH–Cl', 1.803, 0.014, 26, 'S9'),
    'C3-Cl 3': Row('X₃–C–Cl', 1.843, 0.014, 7, 'S9'),
    'C3-Cl2': Row('X₂–C–Cl₂', 1.779, 0.015, 18, 'S9'),
    'C3-Cl3': Row('X–C–Cl₃', 1.768, 0.011, 33, 'S9'),
    'C2-Cl': Row('C=C–Cl', 1.734, 0.019, 63, 'S9'),
    'Car-Cl': Row('Car–Cl (нет Cl в орто-положении)', 1.739, 0.010, 340, 'S9'),
    'Car-Cl o': Row('Car–Cl (o-Cl₂)', 1.720, 0.010, 364, 'S9'),
    'C3-F H': Row('C–CH₂–F, C₂–CH–F', 1.399, 0.017, 25, 'S9'),
    'C3-F 3': Row('C₃–C–F', 1.428, 0.009, 11, 'S9'),
    'C3-F2': Row('(C*,H)₂–C–F₂', 1.349, 0.012, 58, 'S9'),
    'C3-F3': Row('X–C–F₃', 1.322, 0.015, 309, 'S9'),
    'C2-F': Row('C=C–F', 1.340, 0.013, 34, 'S9'),
    'Car-F': Row('Car–F (нет F в орто-положении)', 1.363, 0.008, 38, 'S9'),
    'Car-F o': Row('Car–F (o-F₂)', 1.340, 0.009, 167, 'S9'),
    'C3-Br': Row('C*–Br', 1.966, 0.029, 100, 'S6'),
    'C2-Br': Row('Csp²–Br', 1.883, 0.015, 31, 'S6'),
    'Car-Br': Row('Car–Br (нет Br в орто-положении)', 1.899, 0.012, 119, 'S6'),
    'Car-Br o': Row('Car–Br (o-Br₂)', 1.875, 0.011, 8, 'S6'),
    'C3-I': Row('C*–I', 2.162, 0.015, 15, 'S9'),
    'Car-I': Row('Car–I', 2.095, 0.015, 51, 'S9'),
    # X–H, neutron diffraction (S9, S15)
    'C3-H 3': Row('C–CH₃ (нейтроны)', 1.059, 0.030, 83, 'S9'),
    'C3-H 2': Row('C₂–CH₂ (нейтроны)', 1.092, 0.013, 100, 'S9'),
    'C3-H 1': Row('C₃–CH (нейтроны)', 1.099, 0.004, 14, 'S9'),
    'C2-H': Row('C=C–H (нейтроны)', 1.077, 0.012, 14, 'S9'),
    'Car-H': Row('Car–H (нейтроны)', 1.083, 0.011, 218, 'S9'),
    'N4-H': Row('X₃–N⁺–H (нейтроны)', 1.033, 0.022, 87, 'S15'),
    'N3-H': Row('X₂–N–H (нейтроны)', 1.009, 0.019, 95, 'S15'),
    'O-H alcohol': Row('C*–O–H (нейтроны)', 0.967, 0.010, 63, 'S15'),
    'O-H acid': Row('O=C–O–H (нейтроны)', 1.015, 0.017, 16, 'S15'),
    # C–N (S9–S11)
    'C3-N4': Row('C*–N⁺', 1.499, 0.018, 1370, 'S9'),
    'C3-N3': Row('C*–N(sp³)', 1.469, 0.014, 1201, 'S10'),
    'C3-N amide': Row('C*–NH–C=O (амиды, C*–N)', 1.454, 0.011, 78, 'S10'),
    'C3-NO2 1': Row('C–CH₂–NO₂', 1.485, 0.020, 8, 'S10'),
    'C3-NO2 2': Row('C₂–CH–NO₂', 1.509, 0.011, 12, 'S10'),
    'C3-NO2 3': Row('C₃–C–NO₂', 1.533, 0.013, 17, 'S10'),
    'CO-NH2': Row('NH₂–C=O (амиды)', 1.325, 0.009, 32, 'S10'),
    'CO-NH': Row('C*–NH–C=O (амиды, N–C=O)', 1.334, 0.011, 78, 'S10'),
    'CO-N': Row('(C*)₂N–C=O (амиды)', 1.346, 0.011, 5, 'S10'),
    'Car-N4': Row('Car–N⁺(C,H)₃', 1.465, 0.007, 23, 'S10'),
    'Car-NH2': Row('Car–NH₂', 1.375, 0.025, 98, 'S10'),
    'Car-NHC': Row('Car–NH–C#', 1.380, 0.032, 31, 'S11'),
    'Car-NC2': Row('Car–N(C#)₂', 1.390, 0.030, 69, 'S11'),
    'Car-NO2': Row('Car–NO₂', 1.468, 0.014, 556, 'S11'),
    'C=N': Row('Car–C=N–C#', 1.279, 0.008, 75, 'S11'),
    'C=N-OH': Row('(C,H)₂C=N–OH (оксимы, C=N)', 1.281, 0.013, 67, 'S11'),
    'C~N': Row('C≈N в шестичленном N-ароматическом кольце', 1.336, 0.014, 204, 'S11'),
    'C3-C#N N': Row('C*–C≡N (C≡N)', 1.136, 0.010, 140, 'S11'),
    'Car-C#N N': Row('Car–C≡N (C≡N)', 1.138, 0.007, 31, 'S11'),
    # C–O (S11–S13)
    'C3-OH': Row('C*–OH (спирты)', 1.432, 0.013, 464, 'S11'),
    'C3-O-C3': Row('C*–O–C* (простые эфиры)', 1.426, 0.019, 236, 'S11'),
    'C3-O-Car': Row('C*–O–Car', 1.429, 0.018, 917, 'S11'),
    'C3-O-CO': Row('C*–O–C(=O)–C* (сложные эфиры)', 1.450, 0.014, 314, 'S11'),
    'C3-O r3': Row('C–O в оксиране (эпоксиды)', 1.446, 0.014, 498, 'S11'),
    'C=C-OH': Row('C=C–OH (енолы)', 1.333, 0.017, 53, 'S12'),
    'C3-CO-OH': Row('C*–C(=O)–OH (C–OH)', 1.308, 0.019, 174, 'S12'),
    'C=C-CO-OH': Row('C=C–C(=O)–OH (C–OH)', 1.293, 0.019, 22, 'S12'),
    'Car-CO-OH': Row('Car–C(=O)–OH (C–OH)', 1.305, 0.020, 75, 'S12'),
    'C3-CO-OC': Row('C*–C(=O)–O–C* (C–O)', 1.336, 0.014, 551, 'S12'),
    'C=C-CO-OC': Row('C=C–C(=O)–O–C* (C–O)', 1.332, 0.011, 112, 'S12'),
    'Car-CO-OC': Row('Car–C(=O)–O–C* (C–O)', 1.337, 0.013, 219, 'S12'),
    'Car-OH': Row('Car–OH (фенолы)', 1.362, 0.015, 551, 'S12'),
    'Car-O-C3': Row('Car–O–C*', 1.370, 0.011, 920, 'S12'),
    'Car-O-Car': Row('Car–O–Car', 1.384, 0.014, 132, 'S13'),
    'Car-O-CO': Row('Car–O–C(=O)–C*', 1.401, 0.010, 40, 'S13'),
    'CH=O': Row('C*–CH=O (альдегиды, C=O)', 1.192, 0.005, 7, 'S13'),
    'C3-C=O ketone': Row('(C*)₂C=O (кетоны)', 1.210, 0.008, 474, 'S13'),
    'C=C-C=O ketone': Row('C=C–C=O (кетоны)', 1.222, 0.010, 225, 'S13'),
    'Car-C=O ketone': Row('Car–C=O (кетоны)', 1.221, 0.014, 85, 'S13'),
    'Car2-C=O': Row('(Car)₂C=O', 1.230, 0.015, 66, 'S13'),
    'C3-CO2-': Row('C*–C≈O₂⁻ (карбоксилат)', 1.254, 0.010, 114, 'S13'),
    'C=C-CO2-': Row('C=C–C≈O₂⁻', 1.250, 0.017, 52, 'S13'),
    'Car-CO2-': Row('Car–C≈O₂⁻', 1.255, 0.010, 22, 'S13'),
    'C3-C(=O)OH': Row('C*–C(=O)–OH (C=O)', 1.214, 0.019, 175, 'S13'),
    'C=C-C(=O)OH': Row('C=C–C(=O)–OH (C=O)', 1.229, 0.017, 22, 'S13'),
    'Car-C(=O)OH': Row('Car–C(=O)–OH (C=O)', 1.226, 0.020, 75, 'S13'),
    'C3-C(=O)OC': Row('C*–C(=O)–O–C* (C=O)', 1.196, 0.010, 551, 'S13'),
    'C=C-C(=O)OC': Row('C=C–C(=O)–O–C* (C=O)', 1.199, 0.009, 113, 'S13'),
    'Car-C(=O)OC': Row('Car–C(=O)–O–C* (C=O)', 1.202, 0.009, 218, 'S13'),
    'C(=O)NH2': Row('NH₂–C(–C*)=O (амиды)', 1.234, 0.012, 32, 'S13'),
    'C(=O)N': Row('(C*)(C*,H)N–C(–C*)=O (амиды)', 1.231, 0.012, 378, 'S13'),
    # P, S, Si (S13–S14, S16–S17)
    'C3-P4': Row('C₂–P(=O)–C*', 1.813, 0.017, 84, 'S13'),
    'Car-P4': Row('C₂–P(=O)–Car', 1.801, 0.011, 98, 'S13'),
    'C3-P3': Row('C₂–P–C*', 1.855, 0.019, 23, 'S13'),
    'Car-P3': Row('C₂–P–Car', 1.836, 0.010, 102, 'S13'),
    'C3-SO2': Row('C*–SO₂–C', 1.779, 0.020, 94, 'S13'),
    'C3-SO': Row('C*–S(=O)–C', 1.809, 0.025, 88, 'S13'),
    'C3-SH': Row('C*–SH', 1.808, 0.010, 6, 'S13'),
    'C3-S-C3': Row('C*–S–C*', 1.819, 0.019, 242, 'S14'),
    'C3-S-S': Row('C*–S–S–X', 1.833, 0.022, 59, 'S14'),
    'C=C-S': Row('C=C–S–C*', 1.751, 0.017, 61, 'S14'),
    'Car-SO2': Row('Car–SO₂–C', 1.763, 0.009, 96, 'S14'),
    'Car-SO': Row('Car–S(=O)–C', 1.790, 0.010, 41, 'S14'),
    'Car-S-C3': Row('Car–S–C*', 1.773, 0.009, 44, 'S14'),
    'Car-S-Car': Row('Car–S–Car', 1.768, 0.010, 158, 'S14'),
    'C3-Si': Row('C*–Si–X₃', 1.863, 0.024, 681, 'S14'),
    'Car-Si': Row('Car–Si–X₃', 1.868, 0.014, 178, 'S14'),
    'S=O2': Row('C–SO₂–C (S=O)', 1.436, 0.010, 316, 'S16'),
    'S=O': Row('C–S(=O)–C (S=O)', 1.497, 0.013, 90, 'S16'),
    'C3P=O': Row('C₃–P=O', 1.489, 0.010, 72, 'S16'),
    '(CO)3P=O': Row('(C–O)₃–P=O', 1.449, 0.007, 18, 'S16'),
    'S-S': Row('C–S–S–C', 2.048, 0.026, 99, 'S17'),
    # N–N, N–O, O–O (S15–S16)
    'N-N': Row('(C)(C,H)N–N(C)(C,H)', 1.425, 0.027, 139, 'S15'),
    'N=N': Row('C#–N=N–C#', 1.240, 0.012, 27, 'S15'),
    'Car-N=N': Row('Car–N=N–Car', 1.255, 0.016, 13, 'S15'),
    'N-OH': Row('(C,H)₂C=N–OH (оксимы, N–O)', 1.394, 0.018, 67, 'S15'),
    'NO2 C3': Row('C#–NO₂ (N=O)', 1.210, 0.011, 251, 'S15'),
    'NO2 Car': Row('Car–NO₂ (N=O)', 1.217, 0.011, 1116, 'S15'),
    'O-O': Row('C*–O–O–C*', 1.469, 0.012, 17, 'S16'),
}


# -- metals: Orpen, Brammer, Allen, Kennard, Watson, Taylor, J. Chem. Soc., Dalton Trans. 1989, S1–S83 -----------------
# (class: (label, pages, 'metal d sigma n; …')) — the first line of each metal in Table 3 there (all the bonds of that
# metal to that ligand; a metal with fewer than four bonds there has no row)
METAL_CLASSES = {
    'CO': ('M–C карбонила, концевой CO (3.7.1.1)', 'S11/1989',
           'Ti 2.003 0.030 5; V 1.946 0.037 60; Cr 1.866 0.037 925; Mn 1.808 0.034 789; Fe 1.782 0.030 2572; '
           'Co 1.780 0.034 662; Ni 1.771 0.029 34; Cu 1.787 0.019 18; Nb 2.073 0.028 26; Mo 1.978 0.041 748; '
           'Tc 1.884 0.021 4; Ru 1.896 0.036 1453; Rh 1.847 0.040 238; W 2.002 0.043 508; Re 1.936 0.050 370; '
           'Os 1.902 0.036 1443; Ir 1.870 0.042 148; Pt 1.853 0.056 29'),
    'mu-CO': ('M–C карбонила, мостиковый μ-CO (3.7.1.2)', 'S11/1989',
              'Mn 1.940 0.031 8; Fe 1.941 0.041 104; Co 1.914 0.046 114; Ni 1.882 0.021 14; Cu 1.861 0.015 6; '
              'Mo 2.127 0.095 6; Ru 2.072 0.047 66; Rh 2.040 0.055 180; Pd 2.004 0.039 14; Re 2.073 0.009 6; '
              'Os 2.081 0.057 6; Ir 2.065 0.039 30; Pt 2.044 0.032 6'),
    'Cp': ('M–C η⁵-циклопентадиенила (3.18.1)', 'S19–S20/1989',
           'Sc 2.494 0.023 10; Ti 2.374 0.031 832; V 2.281 0.026 226; Cr 2.225 0.033 295; Mn 2.166 0.094 321; '
           'Fe 2.080 0.035 1309; Co 2.068 0.031 740; Ni 2.116 0.033 315; Cu 2.211 0.018 5; Zn 2.348 0.080 15; '
           'Y 2.649 0.040 75; Zr 2.529 0.031 649; Nb 2.408 0.037 353; Mo 2.336 0.042 1363; Ru 2.236 0.041 284; '
           'Rh 2.239 0.037 256; Pd 2.344 0.050 5; Pr 2.778 0.026 15; Gd 2.738 0.025 15; Er 2.667 0.005 5; '
           'Yb 2.657 0.047 25; Lu 2.600 0.018 5; Hf 2.505 0.020 60; Ta 2.392 0.036 60; W 2.337 0.042 566; '
           'Re 2.296 0.039 103; Os 2.235 0.032 10; Ir 2.263 0.030 35; U 2.759 0.031 63'),
    'Cp*': ('M–C η⁵-пентаметилциклопентадиенила (3.18.2)', 'S20–S21/1989',
            'Ti 2.403 0.028 61; V 2.334 0.054 30; Cr 2.209 0.017 10; Mn 2.146 0.027 25; Fe 2.116 0.026 25; '
            'Co 2.098 0.035 155; Ni 2.102 0.027 5; Cu 2.271 0.051 5; Zr 2.545 0.031 55; Mo 2.365 0.047 78; '
            'Ru 2.268 0.012 5; Rh 2.217 0.057 367; Pd 2.341 0.073 5; Sm 2.809 0.063 40; Eu 2.815 0.019 5; '
            'Yb 2.608 0.052 127; Lu 2.710 0.090 10; Ta 2.439 0.039 53; Re 2.297 0.041 30; Os 2.244 0.043 5; '
            'Ir 2.158 0.043 56; Th 2.817 0.026 15; U 2.752 0.033 58'),
    'py': ('M–N пиридина (4.15.1)', 'S31–S32/1989',
           'Cr 2.178 0.076 11; Fe 2.224 0.102 14; Co 2.082 0.084 50; Ni 2.111 0.059 33; Cu 2.070 0.072 32; '
           'Zn 2.095 0.063 16; Mo 2.300 0.078 25; Ru 2.124 0.049 28; Rh 2.119 0.090 13; Pd 2.089 0.061 4; '
           'Ag 2.299 0.056 7; Cd 2.381 0.042 5; W 2.284 0.098 11; Re 2.235 0.114 13; Os 2.165 0.053 6; '
           'Pt 2.085 0.078 11; Hg 2.164 0.054 6'),
    'bipy': ('M–N 2,2′-бипиридила, хелат (4.15.2)', 'S32/1989',
             'V 2.186 0.075 12; Cr 2.085 0.037 20; Fe 2.008 0.089 23; Co 2.098 0.093 10; Ni 1.956 0.044 12; '
             'Cu 2.031 0.057 108; Zn 2.088 0.034 4; Mo 2.260 0.074 32; Ru 2.064 0.028 34; Pd 2.088 0.087 8; '
             'Cd 2.369 0.033 14; Ir 2.071 0.042 20; Hg 2.307 0.057 8; U 2.627 0.018 4'),
    'NH3': ('M–N аммиака (4.22.1)', 'S35/1989',
            'Cr 2.069 0.008 5; Co 1.965 0.021 119; Ni 2.074 0.093 7; Cu 1.987 0.017 11; Ru 2.126 0.024 37; '
            'Rh 2.114 0.018 7; Pt 2.050 0.021 102'),
    'NR3': ('M–N третичного амина (4.22.6)', 'S37–S38/1989',
            'Ti 2.296 0.025 6; V 2.277 0.056 12; Cr 2.152 0.106 20; Mn 2.306 0.120 9; Fe 2.215 0.112 36; '
            'Co 2.080 0.135 91; Ni 2.112 0.109 95; Cu 2.098 0.093 260; Zn 2.159 0.071 24; Mo 2.372 0.094 33; '
            'Tc 2.196 0.029 5; Rh 2.087 0.066 9; Pd 2.111 0.052 66; Ag 2.372 0.031 9; Cd 2.437 0.074 18; '
            'Sm 2.715 0.059 4; Eu 2.606 0.062 4; Dy 2.602 0.031 4; Yb 2.571 0.054 4; Ir 2.095 0.049 5; '
            'Pt 2.137 0.083 18'),
    'oxo': ('M=O, концевой оксо (5.1.1.1)', 'S38/1989',
            'V 1.607 0.026 79; Cr 1.616 0.041 11; Nb 1.720 0.030 17; Mo 1.693 0.021 346; Tc 1.676 0.051 14; '
            'W 1.692 0.020 22; Re 1.709 0.032 54; Os 1.718 0.022 17; U 1.763 0.026 161'),
    'mu-O': ('M–O, мостиковый μ-оксо (5.1.1.2)', 'S38/1989',
             'Ti 1.820 0.028 44; Fe 1.794 0.065 22; Zr 1.957 0.008 11; Nb 1.946 0.036 21; Mo 1.924 0.028 239; '
             'Tc 1.914 0.008 6; Ta 1.924 0.027 4; W 1.916 0.023 64; Re 1.926 0.026 16; Os 1.859 0.061 5'),
    'aqua': ('M–O воды, концевой аква-лиганд (5.22.1)', 'S50/1989',
             'Ti 2.066 0.052 8; V 2.129 0.131 14; Cr 1.997 0.070 33; Mn 2.189 0.040 88; Fe 2.085 0.066 29; '
             'Co 2.085 0.064 121; Ni 2.079 0.038 126; Cu 2.186 0.215 219; Zn 2.090 0.061 56; Y 2.398 0.068 9; '
             'Nb 2.248 0.137 6; Mo 2.201 0.094 37; Ru 2.074 0.051 12; Rh 2.190 0.096 14; Cd 2.318 0.065 73; '
             'La 2.556 0.062 17; Ce 2.565 0.063 5; Pr 2.518 0.038 13; Nd 2.533 0.058 25; Sm 2.459 0.050 24; '
             'Eu 2.441 0.055 8; Gd 2.443 0.074 13; Dy 2.409 0.074 12; Ho 2.407 0.069 10; Er 2.404 0.083 15; '
             'Yb 2.353 0.066 12; Lu 2.404 0.116 4; W 2.115 0.065 14; Re 2.199 0.091 4; Hg 2.690 0.083 5; '
             'Th 2.483 0.032 4; U 2.455 0.047 15'),
    'F': ('M–F, концевой фторид (6.1.1.1)', 'S52/1989',
          'V 1.856 0.059 8; Cr 1.870 0.027 5; Zr 2.043 0.037 22; Nb 1.957 0.069 11; U 2.240 0.077 5'),
    'PMe3': ('M–P триметилфосфина (8.5.1)', 'S54–S55/1989',
             'V 2.510 0.010 4; Cr 2.389 0.069 5; Mn 2.455 0.164 8; Fe 2.246 0.042 20; Co 2.217 0.043 38; '
             'Ni 2.204 0.031 37; Mo 2.462 0.046 46; Ru 2.307 0.050 65; Rh 2.266 0.036 22; Pd 2.287 0.018 6; '
             'Ta 2.589 0.044 32; W 2.485 0.039 40; Re 2.369 0.065 29; Os 2.328 0.029 15; Ir 2.323 0.028 30; '
             'Pt 2.295 0.036 36'),
    'PEt3': ('M–P триэтилфосфина (8.5.2)', 'S55/1989',
             'Cr 2.374 0.061 6; Co 2.208 0.039 18; Ni 2.196 0.036 10; Mo 2.507 0.042 9; Ru 2.356 0.006 4; '
             'Rh 2.338 0.029 13; Pd 2.315 0.022 18; W 2.537 0.015 4; Ir 2.334 0.013 6; Pt 2.296 0.047 100'),
    'PPh3': ('M–P трифенилфосфина (8.5.3)', 'S55–S56/1989',
             'Mn 2.305 0.044 9; Fe 2.237 0.038 31; Co 2.243 0.096 52; Ni 2.225 0.069 21; Cu 2.252 0.044 53; '
             'Mo 2.524 0.042 15; Ru 2.370 0.044 59; Rh 2.314 0.050 85; Pd 2.308 0.038 51; Ag 2.419 0.046 27; '
             'W 2.535 0.069 6; Re 2.432 0.048 41; Os 2.388 0.037 42; Ir 2.345 0.039 91; Pt 2.294 0.032 151; '
             'Au 2.303 0.043 62; Hg 2.453 0.034 8'),
    'Cl': ('M–Cl, концевой хлорид (10.1.1.1)', 'S65–S67/1989',
           'Ti 2.305 0.058 98; V 2.294 0.074 31; Cr 2.335 0.055 9; Mn 2.445 0.087 33; Fe 2.262 0.070 119; '
           'Co 2.272 0.048 191; Ni 2.339 0.117 63; Cu 2.276 0.092 362; Zn 2.255 0.035 183; Zr 2.470 0.061 31; '
           'Nb 2.395 0.053 94; Mo 2.410 0.072 193; Tc 2.359 0.077 29; Ru 2.416 0.049 115; Rh 2.377 0.052 139; '
           'Pd 2.331 0.067 248; Cd 2.499 0.085 45; Ta 2.399 0.068 119; W 2.408 0.059 124; Re 2.389 0.062 116; '
           'Os 2.368 0.077 54; Ir 2.390 0.051 83; Pt 2.324 0.038 354; Au 2.301 0.094 54; Hg 2.423 0.120 101; '
           'Th 2.728 0.039 8; U 2.646 0.046 61'),
    'mu-Cl': ('M–Cl, мостиковый μ-хлорид (10.1.1.2)', 'S67–S68/1989',
              'Ti 2.520 0.039 24; V 2.476 0.006 8; Mn 2.539 0.066 18; Fe 2.306 0.027 6; Co 2.397 0.026 4; '
              'Ni 2.372 0.093 36; Cu 2.337 0.098 66; Zn 2.364 0.019 6; Y 2.710 0.042 4; Zr 2.588 0.053 6; '
              'Nb 2.531 0.048 26; Mo 2.486 0.040 40; Ru 2.428 0.056 12; Rh 2.444 0.064 34; Pd 2.419 0.065 50; '
              'Cd 2.629 0.043 52; Ta 2.513 0.049 26; W 2.514 0.097 6; Re 2.456 0.060 35; Os 2.430 0.023 4; '
              'Ir 2.442 0.060 12; Pt 2.455 0.073 12; Hg 2.757 0.122 20; U 2.900 0.014 6'),
    'Br': ('M–Br, концевой бромид (13.1.1.1)', 'S69/1989',
           'Mn 2.588 0.094 8; Co 2.416 0.086 14; Ni 2.410 0.098 47; Cu 2.412 0.109 60; Zn 2.390 0.029 17; '
           'Mo 2.616 0.071 32; Ru 2.521 0.035 6; Rh 2.530 0.039 13; Pd 2.458 0.061 11; Cd 2.611 0.064 6; '
           'W 2.619 0.042 8; Re 2.573 0.065 15; Ir 2.580 0.054 8; Pt 2.460 0.054 22; Au 2.413 0.028 9; '
           'Hg 2.539 0.089 14; U 2.797 0.030 13'),
    'mu-Br': ('M–Br, мостиковый μ-бромид (13.1.1.2)', 'S69/1989',
              'Ni 2.494 0.047 6; Cu 2.494 0.061 20; Mo 2.667 0.047 6; Ru 2.572 0.031 6; Rh 2.594 0.029 6; '
              'Cd 2.776 0.055 6; Re 2.651 0.027 20; Ir 2.570 0.006 4; Pt 2.629 0.007 4; Hg 2.762 0.047 4'),
    'I': ('M–I, концевой иодид (15.1.1.1)', 'S70/1989',
          'Fe 2.593 0.050 10; Co 2.640 0.094 8; Ni 2.673 0.150 22; Cu 2.594 0.077 12; Zn 2.574 0.036 12; '
          'Mo 2.867 0.135 35; Ru 2.744 0.028 6; Rh 2.715 0.071 12; Pd 2.624 0.040 15; Cd 2.750 0.082 12; '
          'W 2.840 0.063 7; Re 2.718 0.079 13; Os 2.774 0.055 6; Ir 2.729 0.089 10; Pt 2.658 0.082 28; '
          'Hg 2.702 0.059 20'),
    'mu-I': ('M–I, мостиковый μ-иодид (15.1.1.2)', 'S70–S71/1989',
             'Mn 2.719 0.014 4; Cu 2.675 0.107 28; Mo 2.830 0.056 10; Rh 2.730 0.014 4; Ag 2.907 0.019 4; '
             'Re 2.817 0.015 6; Ir 2.710 0.005 6; Pt 2.559 0.003 4; Hg 2.927 0.039 6'),
    # the further ligands (0.282.0): the first line of each metal, read off the pages as the classes above
    'phen': ('M–N фенантролина, хелат (4.15.3)', 'S32–S33/1989',
             'Mn 2.106 0.070 6; Fe 2.059 0.122 25; Co 2.027 0.096 16; Ni 2.053 0.047 16; Cu 2.059 0.069 51; '
             'Zn 2.063 0.007 4; Mo 2.276 0.076 4; Rh 1.934 0.009 4; Cd 2.369 0.018 5; Hg 2.486 0.147 11'),
    'NCR': ('M–N нитрила (4.4.1)', 'S24/1989',
            'Fe 2.029 0.153 7; Co 1.971 0.068 4; Cu 2.121 0.249 11; Nb 2.322 0.083 8; Mo 2.147 0.041 9; '
            'Ru 2.090 0.037 5; Rh 2.139 0.091 11; Re 2.107 0.040 13; Os 2.098 0.028 10; Pt 2.003 0.048 8'),
    'CNR': ('M–C изоцианида, концевой (3.6.1.1)', 'S10–S11/1989',
            'Cr 1.996 0.038 21; Mn 1.927 0.028 15; Fe 1.862 0.048 12; Ni 1.853 0.021 6; Cu 1.896 0.009 7; '
            'Nb 2.241 0.036 6; Mo 2.107 0.040 61; Ru 1.986 0.040 7; Rh 1.968 0.036 21; Pd 1.985 0.036 18; '
            'W 2.102 0.035 11; Re 2.002 0.022 12; Pt 1.936 0.059 13'),
    'C6H6': ('M–C η⁶-бензола (3.19.1)', 'S21–S22/1989',
             'Ti 2.228 0.009 12; Cr 2.180 0.044 20; Fe 2.059 0.025 12; Mo 2.279 0.051 18; Ru 2.187 0.042 21; '
             'Re 2.217 0.034 30; Os 2.166 0.055 30'),
    'C6R6': ('M–C η⁶-арена C₆R₆ (3.19.2)', 'S22/1989',
             'Ti 2.330 0.125 18; V 2.192 0.010 6; Cr 2.216 0.045 412; Fe 2.101 0.036 82; Co 2.167 0.060 13; '
             'Ni 2.209 0.041 10; Zr 2.590 0.030 9; Nb 2.404 0.096 28; Mo 2.320 0.057 93; Ru 2.247 0.051 78; '
             'Rh 2.327 0.052 22; Hf 2.481 0.041 6; W 2.291 0.038 46; Re 2.327 0.005 6; Os 2.213 0.053 18'),
    'OR': ('M–O алкоксида, концевой (5.3.1.1)', 'S39/1989',
           'Ti 1.847 0.055 6; Cr 1.816 0.045 5; Co 1.921 0.026 9; Cu 1.899 0.025 17; Zr 1.924 0.020 5; '
           'Nb 1.869 0.048 15; Mo 1.911 0.046 114; W 1.900 0.044 85; Re 1.890 0.028 8; Os 1.914 0.047 8; '
           'Pt 2.028 0.031 4; U 2.122 0.084 4'),
    'mu-OR': ('M–O алкоксида, мостиковый μ (5.3.1.2)', 'S39/1989',
              'Cr 1.980 0.026 4; Cu 1.929 0.018 20; Zn 1.958 0.027 4; Zr 2.156 0.026 6; Nb 2.149 0.023 4; '
              'Mo 2.094 0.054 12; Pd 1.996 0.010 4; W 2.081 0.057 16; Re 2.113 0.021 4'),
    'OAc': ('M–O ацетата, концевой (5.5.2.1)', 'S41/1989', 'Co 1.990 0.059 10; Cu 1.957 0.015 10; '
            'Zn 1.966 0.019 4; W 2.124 0.100 6'),
    'mu-OAc': ('M–O ацетата, мостиковый μ (5.5.2.3)', 'S42/1989',
               'Cr 2.010 0.014 26; Co 1.927 0.014 6; Cu 1.971 0.013 38; Mo 2.110 0.021 97; Tc 2.068 0.009 10; '
               'Ru 2.036 0.033 22; Rh 2.038 0.025 97; Pd 2.095 0.051 18; W 2.092 0.029 22; Re 2.025 0.009 10; '
               'Pt 2.087 0.081 18'),
    'O2CR': ('M–O алкилкарбоксилата, концевой (5.5.3.1)', 'S42–S43/1989',
             'Ti 2.000 0.043 15; V 2.019 0.042 36; Cr 1.963 0.019 52; Mn 2.059 0.121 35; Fe 2.033 0.069 40; '
             'Co 1.938 0.071 195; Ni 2.051 0.056 72; Cu 2.015 0.145 123; Zn 2.038 0.059 29; Mo 2.130 0.063 38; '
             'Tc 2.050 0.070 8; Ru 2.091 0.014 8; Rh 2.023 0.018 9; Pd 2.023 0.024 16; Cd 2.372 0.048 8; '
             'La 2.503 0.019 6; Ce 2.483 0.021 7; Pr 2.458 0.027 4; Sm 2.421 0.021 4; Eu 2.394 0.096 5; '
             'Gd 2.399 0.022 4; Dy 2.363 0.064 8; Yb 2.286 0.035 10; Ir 2.066 0.032 6; Pt 2.031 0.040 13; '
             'Th 2.402 0.012 5; U 2.356 0.032 7'),
    'mu-O2CR': ('M–O алкилкарбоксилата, мостиковый μ (5.5.3.3)', 'S43/1989',
                'Cr 2.018 0.003 5; Cu 1.966 0.014 95; Nb 2.151 0.014 10; Mo 2.114 0.018 126; Ru 2.134 0.009 8; '
                'Rh 2.035 0.010 90; Pd 2.040 0.022 4; Cd 2.266 0.020 8; Nd 2.422 0.018 4; W 2.092 0.016 66; '
                'Os 2.014 0.010 8'),
    'O2CAr': ('M–O карбоксилата RC(sp²)O₂, концевой (5.5.4.1)', 'S43–S44/1989',
              'Ni 2.049 0.084 14; Cu 1.992 0.170 38; Zn 2.033 0.053 5'),
    'mu-O2CAr': ('M–O карбоксилата RC(sp²)O₂, мостиковый μ (5.5.4.3)', 'S44/1989',
                 'Co 2.037 0.021 8; Cu 1.972 0.016 28; Mo 2.110 0.017 22; Rh 2.038 0.011 16; W 2.079 0.012 12; '
                 'Re 2.015 0.010 8'),
    'acac': ('M–O ацетилацетоната, хелат (5.7)', 'S45/1989',
             'Sc 2.070 0.010 6; Ti 1.979 0.052 12; V 1.981 0.015 8; Cr 1.959 0.008 39; Mn 2.034 0.119 20; '
             'Fe 2.002 0.024 8; Co 1.939 0.074 64; Ni 1.999 0.050 10; Cu 1.961 0.068 42; Y 2.324 0.017 4; '
             'Zr 2.164 0.066 16; Nb 2.132 0.009 8; Mo 2.096 0.052 24; Tc 2.015 0.006 4; Ru 2.031 0.011 8; '
             'Rh 2.041 0.032 32; Pd 2.049 0.051 49; La 2.472 0.024 6; Pr 2.443 0.032 6; Sm 2.392 0.027 6; '
             'Eu 2.348 0.024 24; Er 2.285 0.073 10; Re 2.007 0.009 4; Ir 2.064 0.063 6; Pt 2.042 0.039 10; '
             'Th 2.402 0.019 8; U 2.387 0.031 26'),
    'SR': ('M–S алкантиолата, концевой (9.2.1.1)', 'S59/1989',
           'V 2.378 0.007 13; Mn 2.366 0.054 11; Fe 2.271 0.028 72; Co 2.254 0.025 18; Ni 2.187 0.007 8; '
           'Mo 2.401 0.050 66; Tc 2.302 0.015 8; Pt 2.320 0.015 5; Hg 2.402 0.065 4'),
    'mu-SR': ('M–S алкантиолата, мостиковый μ (9.2.1.2)', 'S59/1989',
              'V 2.438 0.052 24; Cr 2.342 0.022 23; Fe 2.298 0.059 109; Co 2.294 0.037 20; Ni 2.201 0.024 16; '
              'Cu 2.278 0.020 12; Nb 2.555 0.017 8; Mo 2.460 0.047 60; Ru 2.400 0.063 8; Pd 2.328 0.007 16; '
              'W 2.466 0.051 14; Os 2.414 0.011 10; Ir 2.413 0.050 32; Pt 2.337 0.046 8; Hg 2.494 0.115 8'),
    'SAr': ('M–S арентиолата, концевой (9.2.2.1)', 'S60/1989',
            'Mn 2.376 0.006 4; Fe 2.302 0.027 45; Co 2.247 0.019 7; Ni 2.215 0.017 6; Cu 2.292 0.111 6; '
            'Mo 2.408 0.056 31; Ru 2.238 0.067 6; Ir 2.382 0.032 4; Hg 2.413 0.088 7'),
    'mu-SAr': ('M–S арентиолата, мостиковый μ (9.2.2.2)', 'S60/1989',
               'Mn 2.462 0.016 10; Fe 2.318 0.052 26; Co 2.312 0.029 14; Cu 2.288 0.026 12; Zn 2.351 0.021 16; '
               'Mo 2.513 0.044 12; Rh 2.352 0.038 12; Pd 2.294 0.084 6; Ag 2.454 0.047 8; W 2.484 0.048 14; '
               'Ir 2.407 0.009 4'),
}
for _cls, (_label, _pages, _rows) in METAL_CLASSES.items():
    for _part in _rows.split('; '):
        _metal, _d, _s, _n = _part.split()
        TABLE[f'{_cls}:{_metal}'] = Row(_label, float(_d), float(_s), int(_n), _pages)
# the bonds inside a ligand bound to a metal (the same paper)
TABLE.update({
    'CO C-O': Row('C≡O концевого карбонила (3.7.1.1)', 1.145, 0.020, 10022, 'S11/1989'),
    'mu-CO C-O': Row('C=O мостикового карбонила (3.7.1.2)', 1.171, 0.022, 279, 'S11/1989'),
    'Cp C-C': Row('C–C η⁵-циклопентадиенила (3.18.1)', 1.397, 0.028, 6804, 'S19/1989'),
    'Cp* C-C': Row('C–C кольца η⁵-C₅Me₅ (3.18.2)', 1.417, 0.024, 1164, 'S20/1989'),
    'Cp* C-Me': Row('C–CH₃ η⁵-C₅Me₅ (3.18.2)', 1.512, 0.025, 1239, 'S20/1989'),
    'py N-C2': Row('N–C2 координированного пиридина (4.15.1)', 1.341, 0.018, 612, 'S31/1989'),
    'py C2-C3': Row('C2–C3 координированного пиридина (4.15.1)', 1.382, 0.020, 613, 'S31/1989'),
    'py C3-C4': Row('C3–C4 координированного пиридина (4.15.1)', 1.372, 0.021, 610, 'S31/1989'),
    'bipy N-C': Row('N–C хелатного бипиридила (4.15.2)', 1.352, 0.017, 329, 'S32/1989'),
    'bipy C2-C2': Row('C2–C2′ хелатного бипиридила (4.15.2)', 1.471, 0.021, 166, 'S32/1989'),
    'NR3 N-C': Row('N–C координированного третичного амина (4.22.6)', 1.487, 0.021, 2246, 'S37/1989'),
    'PMe3 P-C': Row('P–C координированного PMe₃ (8.5.1)', 1.824, 0.023, 1243, 'S54/1989'),
    'PEt3 P-C': Row('P–C координированного PEt₃ (8.5.2)', 1.832, 0.021, 557, 'S55/1989'),
    'PPh3 P-C': Row('P–C координированного PPh₃ (8.5.3)', 1.828, 0.014, 2239, 'S55/1989'),
    'phen N-C': Row('N–C хелатного фенантролина (4.15.3)', 1.361, 0.014, 157, 'S32/1989'),
    'phen C-C': Row('C2–C2′ хелатного фенантролина (4.15.3)', 1.428, 0.017, 84, 'S32/1989'),
    'NCR N-C': Row('N≡C координированного нитрила (4.4.1)', 1.133, 0.020, 102, 'S24/1989'),
    'CNR C-N': Row('C≡N концевого изоцианида (3.6.1.1)', 1.149, 0.016, 220, 'S10/1989'),
    'C6H6 C-C': Row('C–C η⁶-бензола (3.19.1)', 1.399, 0.023, 105, 'S21/1989'),
    'C6R6 C-C': Row('C–C кольца η⁶-арена (3.19.2)', 1.411, 0.021, 818, 'S22/1989'),
    'OR O-C': Row('O–C концевого алкоксида (5.3.1.1)', 1.426, 0.030, 287, 'S39/1989'),
    'mu-OR O-C': Row('O–C мостикового алкоксида (5.3.1.2)', 1.433, 0.029, 42, 'S39/1989'),
    'OAc O-C': Row('(M)O–C концевого ацетата (5.5.2.1)', 1.264, 0.028, 46, 'S41/1989'),
    'OAc C=O': Row('C=O концевого ацетата (5.5.2.1)', 1.236, 0.031, 46, 'S41/1989'),
    'OAc C-C': Row('C–CH₃ концевого ацетата (5.5.2.1)', 1.512, 0.026, 46, 'S41/1989'),
    'mu-OAc O-C': Row('O–C мостикового ацетата (5.5.2.3)', 1.263, 0.019, 373, 'S42/1989'),
    'mu-OAc C-C': Row('C–CH₃ мостикового ацетата (5.5.2.3)', 1.509, 0.023, 187, 'S42/1989'),
    'O2CR O-C': Row('(M)O–C концевого алкилкарбоксилата (5.5.3.1)', 1.278, 0.021, 769, 'S42/1989'),
    'O2CR C=O': Row('C=O концевого алкилкарбоксилата (5.5.3.1)', 1.234, 0.017, 768, 'S42/1989'),
    'O2CR C-C': Row('C–C(sp³) концевого алкилкарбоксилата (5.5.3.1)', 1.521, 0.019, 768, 'S42/1989'),
    'mu-O2CR O-C': Row('O–C мостикового алкилкарбоксилата (5.5.3.3)', 1.258, 0.020, 434, 'S43/1989'),
    'mu-O2CR C-C': Row('C–C(sp³) мостикового алкилкарбоксилата (5.5.3.3)', 1.519, 0.026, 222, 'S43/1989'),
    'O2CAr O-C': Row('(M)O–C концевого карбоксилата RC(sp²)O₂ (5.5.4.1)', 1.277, 0.017, 74, 'S43/1989'),
    'O2CAr C=O': Row('C=O концевого карбоксилата RC(sp²)O₂ (5.5.4.1)', 1.234, 0.015, 73, 'S43/1989'),
    'O2CAr C-C': Row('C–C(sp²) концевого карбоксилата (5.5.4.1)', 1.508, 0.014, 74, 'S43/1989'),
    'mu-O2CAr O-C': Row('O–C мостикового карбоксилата RC(sp²)O₂ (5.5.4.3)', 1.267, 0.018, 97, 'S44/1989'),
    'mu-O2CAr C-C': Row('C–C(sp²) мостикового карбоксилата (5.5.4.3)', 1.493, 0.024, 49, 'S44/1989'),
    'acac O-C': Row('O–Cα ацетилацетоната (5.7)', 1.270, 0.019, 484, 'S45/1989'),
    'acac C-C': Row('Cα–Cβ ацетилацетоната (5.7)', 1.387, 0.020, 488, 'S45/1989'),
    'acac C-R': Row('Cα–R ацетилацетоната (5.7)', 1.518, 0.025, 489, 'S45/1989'),
    'SR S-C': Row('S–C концевого алкантиолата (9.2.1.1)', 1.829, 0.026, 213, 'S59/1989'),
    'mu-SR S-C': Row('S–C мостикового алкантиолата (9.2.1.2)', 1.840, 0.028, 194, 'S59/1989'),
    'SAr S-C': Row('S–C концевого арентиолата (9.2.2.1)', 1.761, 0.020, 127, 'S60/1989'),
    'mu-SAr S-C': Row('S–C мостикового арентиолата (9.2.2.2)', 1.782, 0.018, 66, 'S60/1989'),
})
METAL_BOND = 1.25  # × (r_M + r_L), the covalent radii of Cordero et al. 2008: a metal–ligand bond


def _radius(symbol):
    from modules.compass.chemistry.coordination import radius

    try:
        return radius(symbol)
    except ValueError:
        return 1.9  # a lanthanide without a radius there: Cordero 2008 gives 1.87–2.03


METALS = frozenset(
    'Sc Ti V Cr Mn Fe Co Ni Cu Zn Y Zr Nb Mo Tc Ru Rh Pd Ag Cd La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu '
    'Hf Ta W Re Os Ir Pt Au Hg Ac Th Pa U'.split())


class _Atoms:
    """The kinds of the atoms of a molecule (§2)."""

    def __init__(self, molecule):
        from azimuth.core import Molecule
        from modules.compass.chemistry.editing import aromatize, perceived_orders

        self.symbols = [a.symbol for a in molecule.atoms]
        self.xyz = [(a.x, a.y, a.z) for a in molecule.atoms]
        n = len(self.symbols)
        metal = [s in METALS for s in self.symbols]
        self.metal_bonds = []
        if any(metal):  # the orders of the rest without the metals: a ligand keeps its own valences
            keep = [i for i in range(n) if not metal[i]]
            index = {i: k for k, i in enumerate(keep)}
            given = None if molecule.bonds is None else tuple(
                (index[i], index[j], o) for i, j, o in molecule.bonds if i in index and j in index)
            rest = Molecule(molecule.title, tuple(molecule.atoms[i] for i in keep), given)
            self.order = {(min(keep[i], keep[j]), max(keep[i], keep[j])): float(o)
                          for i, j, o in aromatize(len(keep), perceived_orders(rest))}
            self.metal_bonds = sorted((min(i, j), max(i, j)) for i in range(n) if metal[i] for j in keep
                                      if dist(self.xyz[i], self.xyz[j]) <= METAL_BOND * (_radius(self.symbols[i])
                                                                                        + _radius(self.symbols[j])))
        else:
            self.order = {(min(i, j), max(i, j)): float(o) for i, j, o in aromatize(n, perceived_orders(molecule))}
        self.near = [[] for _ in range(n)]
        for i, j in self.order:
            self.near[i].append(j)
            self.near[j].append(i)
        self.mnear = [[] for _ in range(n)]  # the metals of a ligand atom; the ligand atoms of a metal
        for i, j in self.metal_bonds:
            self.mnear[i].append(j)
            self.mnear[j].append(i)

    def el(self, i):
        return self.symbols[i]

    def degree(self, i):
        return len(self.near[i])

    def bond(self, i, j):
        return self.order.get((min(i, j), max(i, j)), 0.0)

    def terminal_o(self, i):
        return [j for j in self.near[i] if self.symbols[j] == 'O' and self.degree(j) == 1]

    def hydrogens(self, i):
        return sum(1 for j in self.near[i] if self.symbols[j] == 'H')

    def kind(self, i):
        """'C3', 'C2', 'Car', 'C1' for carbon; the element otherwise."""
        s = self.symbols[i]
        if s != 'C':
            return s
        d = self.degree(i)
        if d == 4:
            return 'C3'
        if d == 3:
            return 'Car' if any(self.bond(i, j) == 1.5 for j in self.near[i]) else 'C2'
        return 'C1' if d == 2 else 'C?'

    def carbonyl(self, c):
        """The function of a carbonyl carbon c: 'ketone', 'aldehyde', 'acid', 'ester', 'amide', 'carboxylate' or
        '' (not a carbonyl); with the oxygen (or nitrogen) of the function and the rest — the other neighbour."""
        if self.symbols[c] != 'C' or self.degree(c) != 3:
            return '', None, None
        oxygens = self.terminal_o(c)
        if len(oxygens) == 2:
            rest = next(j for j in self.near[c] if j not in oxygens)
            return 'carboxylate', None, rest
        if len(oxygens) != 1:
            return '', None, None
        others = [j for j in self.near[c] if j != oxygens[0]]
        for j in others:
            if self.symbols[j] == 'O':
                rest = next(k for k in others if k != j)
                if self.hydrogens(j):
                    return 'acid', j, rest
                if any(self.symbols[k] == 'C' for k in self.near[j] if k != c):
                    return 'ester', j, rest
        for j in others:
            if self.symbols[j] == 'N':
                return 'amide', j, next(k for k in others if k != j)
        if any(self.symbols[j] == 'H' for j in others):
            return 'aldehyde', None, next(k for k in others if self.symbols[k] != 'H') if any(
                self.symbols[k] != 'H' for k in others) else None
        if all(self.symbols[j] == 'C' for j in others):
            return 'ketone', None, others
        return '', None, None

    def alkene(self, c):
        return self.kind(c) == 'C2' and any(self.symbols[j] == 'C' and self.bond(c, j) == 2 for j in self.near[c])

    def nitro(self, n):
        return self.symbols[n] == 'N' and self.degree(n) == 3 and len(self.terminal_o(n)) == 2

    def cycle(self, start, size):
        """A ring of `size` atoms through start with every bond aromatic (1.5), in its order from start, or None."""
        stack = [(start, (start,))]
        while stack:
            node, path = stack.pop()
            for nxt in self.near[node]:
                if self.bond(node, nxt) != 1.5:
                    continue
                if nxt == start and len(path) == size:
                    return path
                if nxt not in path and len(path) < size:
                    stack.append((nxt, path + (nxt,)))
        return None

    def rings(self, size):
        """Every ring of `size` atoms (a tuple in its order), once."""
        found = set()
        out = []
        for start in range(len(self.symbols)):
            stack = [(start, (start,))]
            while stack:
                node, path = stack.pop()
                for nxt in self.near[node]:
                    if nxt == start and len(path) == size:
                        key = frozenset(path)
                        if key not in found:
                            found.add(key)
                            out.append(path)
                    elif nxt > start and nxt not in path and len(path) < size:
                        stack.append((nxt, path + (nxt,)))
        return out

    def heteroaromatic(self):
        """{(i, j): key of TABLE} of the bonds of the five-membered heteroaromatic rings that are not fused (§2)."""
        if getattr(self, '_five', None) is not None:
            return self._five
        self._five = {}
        fused = set()
        for size in range(3, 9):
            if size != 5:
                for ring in self.rings(size):
                    fused |= set(ring)
        fives = self.rings(5)
        for ring in fives:
            if any(a in fused for a in ring) or sum(1 for other in fives if set(other) & set(ring)) > 1:
                continue
            numbered = _number_ring(self, ring)
            if numbered is None:
                continue
            name, atoms = numbered
            for k in range(5):
                a, b = atoms[k], atoms[(k + 1) % 5]
                p, q = sorted((k + 1, (k + 1) % 5 + 1))
                self._five[(min(a, b), max(a, b))] = FIVE[name].get((p, q))
        return self._five

    def ring(self, i, j, size):
        """Whether the bond i–j closes a ring of `size` atoms."""
        if size == 3:
            return bool(set(self.near[i]) & set(self.near[j]))
        if size == 4:
            return any(set(self.near[a]) & set(self.near[j]) - {i} for a in self.near[i] if a != j)
        return False


_RANK = {'H': 0, 'C3': 1, 'C2': 2, 'Car': 3, 'C1': 4}

# the rows of the bonds of a five-membered ring by the positions of their atoms (1 … 5)
FIVE = {
    'pyrrole': {(1, 2): 'pyrrole N1-C2', (1, 5): 'pyrrole N1-C2', (2, 3): 'pyrrole C2-C3', (4, 5): 'pyrrole C2-C3',
                (3, 4): 'pyrrole C3-C4'},
    'furan': {(1, 2): 'furan O1-C2', (1, 5): 'furan O1-C2', (2, 3): 'furan C2-C3', (4, 5): 'furan C2-C3',
              (3, 4): 'furan C3-C4'},
    'thiophene': {(1, 2): 'thiophene S1-C2', (1, 5): 'thiophene S1-C2', (2, 3): 'thiophene C2-C3',
                  (4, 5): 'thiophene C2-C3', (3, 4): 'thiophene C3-C4'},
    'pyrazole': {(1, 2): 'pyrazole N1-N2', (2, 3): 'pyrazole N2-C3', (3, 4): 'pyrazole C3-C4', (4, 5): 'pyrazole C4-C5',
                 (1, 5): 'pyrazole N1-C5'},
    'imidazole': {(1, 2): 'imidazole N1-C2', (2, 3): 'imidazole C2-N3', (3, 4): 'imidazole N3-C4',
                  (4, 5): 'imidazole C4-C5', (1, 5): 'imidazole N1-C5'},
    'isoxazole': {(1, 2): 'isoxazole O1-N2', (2, 3): 'isoxazole N2-C3', (3, 4): 'isoxazole C3-C4',
                  (4, 5): 'isoxazole C4-C5', (1, 5): 'isoxazole O1-C5'},
}


def _number_ring(A, ring):
    """(name, the atoms in the order 1 … 5) of an aromatic five-membered ring, or None: every carbon with three
    neighbours (none sp³), a pyrrole-type N with three, a pyridine-type N, O, S with two; one heteroatom — pyrrole,
    furan, thiophene; N–N pyrazole, N–C–N imidazole, O–N isoxazole (N1 the one with three neighbours)."""
    ring = list(ring)
    el = [A.el(a) for a in ring]
    deg = [A.degree(a) for a in ring]
    for e, d in zip(el, deg):
        if (e == 'C' and d != 3) or (e in ('O', 'S') and d != 2) or (e == 'N' and d not in (2, 3)) or \
                e not in ('C', 'N', 'O', 'S'):
            return None
    hetero = [k for k, e in enumerate(el) if e != 'C']

    def order(first, step):
        return [ring[(first + step * k) % 5] for k in range(5)]

    if len(hetero) == 1:
        k = hetero[0]
        name = {('N', 3): 'pyrrole', ('O', 2): 'furan', ('S', 2): 'thiophene'}.get((el[k], deg[k]))
        return None if name is None else (name, order(k, 1))
    if len(hetero) != 2:
        return None
    a, b = hetero
    adjacent = (b - a) % 5 in (1, 4)
    pair = sorted((el[a], el[b]))
    if adjacent and pair == ['N', 'N']:  # pyrazole: N1 the NH (three neighbours), N2 the other
        one = a if deg[a] == 3 else b
        two = b if one == a else a
        if deg[one] != 3 or deg[two] != 2:
            return None
        return 'pyrazole', order(one, 1 if (two - one) % 5 == 1 else -1)
    if adjacent and pair == ['N', 'O']:  # isoxazole: O1, N2
        one = a if el[a] == 'O' else b
        two = b if one == a else a
        if deg[two] != 2:
            return None
        return 'isoxazole', order(one, 1 if (two - one) % 5 == 1 else -1)
    if not adjacent and pair == ['N', 'N']:  # imidazole: N1 the NH, C2 between, N3
        one = a if deg[a] == 3 else b
        three = b if one == a else a
        if deg[one] != 3 or deg[three] != 2:
            return None
        return 'imidazole', order(one, 1 if (three - one) % 5 == 2 else -1)
    return None


def _cc(A, a, b):
    """A C–C bond: a, b ordered C3 < C2 < Car < C1."""
    ka, kb, order = A.kind(a), A.kind(b), A.bond(a, b)
    if order == 1.5:
        return 'Car~Car' if ka == kb == 'Car' else None
    if order == 3:
        return 'C#C'
    if order == 2:
        if ka == kb == 'C2':
            return 'C=CH2' if A.hydrogens(b) == 2 and A.hydrogens(a) == 1 or A.hydrogens(a) == 2 and \
                A.hydrogens(b) == 1 else 'C=C'
        return None
    fb, _, _ = A.carbonyl(b)
    fa, _, _ = A.carbonyl(a)
    nitrile = lambda c: any(A.el(k) == 'N' and A.bond(c, k) == 3 for k in A.near[c])  # noqa: E731
    if ka == 'C3':
        if kb == 'C3':
            return 'C3-C3 r3' if A.ring(a, b, 3) else 'C3-C3 r4' if A.ring(a, b, 4) else 'C3-C3'
        if kb == 'Car':
            return 'C3-Car'
        if kb == 'C1':
            return 'C3-C#N' if nitrile(b) else 'C3-C#C'
        if kb == 'C2':
            if fb == 'amide':
                _, n, _ = A.carbonyl(b)
                return {2: 'C3-CONH2', 1: 'C3-CONHC'}.get(A.hydrogens(n), 'C3-CONC2')
            return {'aldehyde': 'C3-CHO', 'ketone': 'C3-CO ketone', 'acid': 'C3-COOH', 'carboxylate': 'C3-COO-',
                    'ester': 'C3-COOC'}.get(fb) or ('C3-C=C' if A.alkene(b) else None)
    if ka == 'C2' and kb == 'C2':
        if A.alkene(a) and A.alkene(b):
            return 'C=C-C=C'
        for x, y, fy in ((a, b, fb), (b, a, fa)):
            if A.alkene(x):
                return {'ketone': 'C=C-CO', 'acid': 'C=C-COOH', 'ester': 'C=C-COOC'}.get(fy)
        return None
    if ka == 'C2' and kb == 'Car':
        if A.alkene(a):
            return 'C=C-Car'
        if fa == 'ketone':
            _, _, rest = A.carbonyl(a)
            return 'Car-CO-Car' if all(A.kind(k) == 'Car' for k in rest) else 'Car-CO-C3' if any(
                A.kind(k) == 'C3' for k in rest) else None
        if fa == 'amide':
            _, n, _ = A.carbonyl(a)
            return 'Car-CONH2' if A.hydrogens(n) == 2 else None
        return {'acid': 'Car-COOH', 'ester': 'Car-COOC', 'carboxylate': 'Car-COO-'}.get(fa)
    if ka == 'C2' and kb == 'C1':
        return 'C=C-C#C' if A.alkene(a) else None
    if ka == kb == 'Car':
        ortho = [k for c in (a, b) for r in A.near[c] if r not in (a, b) and A.bond(c, r) == 1.5
                 for k in A.near[r] if k != c and A.bond(r, k) != 1.5]
        return 'Car-Car o' if any(A.el(k) != 'H' for k in ortho) else 'Car-Car'
    if ka == 'Car' and kb == 'C1':
        return 'Car-C#N' if nitrile(b) else 'Car-C#C'
    if ka == kb == 'C1':
        return 'C#C-C#C'
    return None


def _c_halogen(A, c, x):
    k, s = A.kind(c), A.el(x)
    if k == 'Car' and s in ('Cl', 'F', 'Br'):
        ortho = any(A.el(h) == s for r in A.near[c] if A.bond(c, r) == 1.5 for h in A.near[r] if h != c)
        return f'Car-{s}' + (' o' if ortho else '')
    if s == 'Cl':
        if k == 'C3':
            many = sum(1 for j in A.near[c] if A.el(j) == 'Cl')
            if many == 3:
                return 'C3-Cl3'
            if many == 2:
                return 'C3-Cl2'
            return 'C3-Cl {}'.format(4 - A.hydrogens(c) - 1) if A.hydrogens(c) < 3 else None
        return 'C2-Cl' if k == 'C2' else None
    if s == 'F':
        if k == 'C3':
            many = sum(1 for j in A.near[c] if A.el(j) == 'F')
            if many == 3:
                return 'C3-F3'
            if many == 2:
                return 'C3-F2'
            return 'C3-F H' if 0 < A.hydrogens(c) < 3 else 'C3-F 3' if A.hydrogens(c) == 0 else None
        return 'C2-F' if k == 'C2' else None
    if s == 'Br':
        return {'C3': 'C3-Br', 'C2': 'C2-Br'}.get(k)
    if s == 'I':
        return {'C3': 'C3-I', 'Car': 'Car-I'}.get(k)
    return None


def _x_h(A, x, h):
    k = A.kind(x)
    if k == 'C3':
        return {3: 'C3-H 3', 2: 'C3-H 2', 1: 'C3-H 1'}.get(A.hydrogens(x))
    if k in ('C2', 'Car'):
        return 'C2-H' if k == 'C2' and A.alkene(x) else 'Car-H' if k == 'Car' else None
    if k == 'N':
        return 'N4-H' if A.degree(x) == 4 else 'N3-H' if A.degree(x) == 3 else None
    if k == 'O' and A.degree(x) == 2:
        other = next(j for j in A.near[x] if j != h)
        if A.carbonyl(other)[0] == 'acid':
            return 'O-H acid'
        return 'O-H alcohol' if A.kind(other) == 'C3' else None
    return None


def _cn(A, c, n):
    k, order = A.kind(c), A.bond(c, n)
    if order == 3:
        return 'C3-C#N N' if any(A.kind(j) == 'C3' for j in A.near[c]) else \
            'Car-C#N N' if any(A.kind(j) == 'Car' for j in A.near[c]) else None
    if order == 1.5:
        return 'C~N' if k == 'Car' else None
    if order == 2:
        if A.degree(n) == 2:
            other = next(j for j in A.near[n] if j != c)
            if A.el(other) == 'O' and A.hydrogens(other):
                return 'C=N-OH'
            car = any(A.kind(j) == 'Car' for j in A.near[c])
            return 'C=N' if car and A.kind(other) == 'C3' else None
        return None
    function, of, _ = A.carbonyl(c)
    if function == 'amide' and of == n:
        return {2: 'CO-NH2', 1: 'CO-NH'}.get(A.hydrogens(n), 'CO-N')
    if A.nitro(n):
        if k == 'Car':
            return 'Car-NO2'
        return {2: 'C3-NO2 1', 1: 'C3-NO2 2', 0: 'C3-NO2 3'}.get(A.hydrogens(c)) if k == 'C3' else None
    if A.degree(n) == 4:
        return {'C3': 'C3-N4', 'Car': 'Car-N4'}.get(k)
    if A.degree(n) != 3:
        return None
    amide_n = any(A.carbonyl(j)[0] == 'amide' and A.carbonyl(j)[1] == n for j in A.near[n] if j != c)
    if k == 'C3':
        return 'C3-N amide' if amide_n else 'C3-N3'
    if k == 'Car' and not amide_n:
        return {2: 'Car-NH2', 1: 'Car-NHC'}.get(A.hydrogens(n), 'Car-NC2')
    return None


def _co(A, c, o):
    k = A.kind(c)
    function, of, rest = A.carbonyl(c)
    if A.degree(o) == 1:  # C=O
        if function == 'carboxylate':
            return {'C3': 'C3-CO2-', 'C2': 'C=C-CO2-', 'Car': 'Car-CO2-'}.get(A.kind(rest))
        if function == 'aldehyde':
            return 'CH=O' if rest is not None and A.kind(rest) == 'C3' else None
        if function == 'ketone':
            kinds = sorted(A.kind(j) for j in rest)
            return {('C3', 'C3'): 'C3-C=O ketone', ('C2', 'C3'): 'C=C-C=O ketone', ('C3', 'Car'): 'Car-C=O ketone',
                    ('Car', 'Car'): 'Car2-C=O'}.get(tuple(kinds))
        if function == 'amide':
            return 'C(=O)NH2' if A.hydrogens(of) == 2 else 'C(=O)N'
        if function in ('acid', 'ester'):
            side = {'C3': 'C3', 'C2': 'C=C', 'Car': 'Car'}.get(A.kind(rest))
            return side and '{}-C(=O){}'.format(side, 'OH' if function == 'acid' else 'OC')
        return None
    if function in ('acid', 'ester') and of == o:  # the single C–O of the function
        side = {'C3': 'C3', 'C2': 'C=C', 'Car': 'Car'}.get(A.kind(rest))
        return side and '{}-CO-{}'.format(side, 'OH' if function == 'acid' else 'OC')
    other = next((j for j in A.near[o] if j != c), None)
    if other is None:
        return None
    if A.el(other) == 'H':
        return {'C3': 'C3-OH', 'Car': 'Car-OH'}.get(k) or ('C=C-OH' if A.alkene(c) else None)
    ko = A.kind(other)
    esterified = A.carbonyl(other)[0] == 'ester'
    if k == 'C3':
        if A.ring(c, o, 3):
            return 'C3-O r3'
        return 'C3-O-CO' if esterified else {'C3': 'C3-O-C3', 'Car': 'C3-O-Car'}.get(ko)
    if k == 'Car':
        return 'Car-O-CO' if esterified else {'C3': 'Car-O-C3', 'Car': 'Car-O-Car'}.get(ko)
    return None


def _cs(A, c, s):
    k, oxygens = A.kind(c), len(A.terminal_o(s))
    if oxygens == 2 and A.degree(s) == 4:
        return {'C3': 'C3-SO2', 'Car': 'Car-SO2'}.get(k)
    if oxygens == 1 and A.degree(s) == 3:
        return {'C3': 'C3-SO', 'Car': 'Car-SO'}.get(k)
    if A.degree(s) != 2:
        return None
    other = next(j for j in A.near[s] if j != c)
    ko = A.kind(other)
    if k == 'C3':
        return 'C3-SH' if ko == 'H' else 'C3-S-S' if ko == 'S' else 'C3-S-C3' if ko == 'C3' else None
    if k == 'C2':
        return 'C=C-S' if A.alkene(c) and ko == 'C3' else None
    if k == 'Car':
        return {'C3': 'Car-S-C3', 'Car': 'Car-S-Car'}.get(ko)
    return None


def _other(A, a, b):
    """The bonds between heteroatoms and of C with P and Si."""
    pair = tuple(sorted((A.el(a), A.el(b))))
    if pair == ('O', 'S'):
        s = a if A.el(a) == 'S' else b
        o = b if s == a else a
        carbons = sum(1 for j in A.near[s] if A.el(j) == 'C')
        if A.degree(o) == 1 and carbons == 2:
            return {2: 'S=O2', 1: 'S=O'}.get(len(A.terminal_o(s)))
        return None
    if pair == ('O', 'P'):
        p = a if A.el(a) == 'P' else b
        o = b if p == a else a
        if A.degree(o) != 1 or A.degree(p) != 4:
            return None
        rest = [A.el(j) for j in A.near[p] if j != o]
        return 'C3P=O' if rest == ['C'] * 3 else '(CO)3P=O' if rest == ['O'] * 3 and all(
            any(A.el(k) == 'C' for k in A.near[j] if k != p) for j in A.near[p] if j != o) else None
    if pair == ('S', 'S'):
        return 'S-S' if all(A.degree(x) == 2 and any(A.el(j) == 'C' for j in A.near[x]) for x in (a, b)) else None
    if pair == ('N', 'N'):
        if A.bond(a, b) == 2:
            ends = [next(j for j in A.near[x] if j not in (a, b)) for x in (a, b) if A.degree(x) == 2]
            if len(ends) == 2:
                kinds = {A.kind(j) for j in ends}
                return 'Car-N=N' if kinds == {'Car'} else 'N=N' if kinds == {'C3'} else None
            return None
        return 'N-N' if A.degree(a) == A.degree(b) == 3 and not (A.nitro(a) or A.nitro(b)) else None
    if pair == ('N', 'O'):
        n = a if A.el(a) == 'N' else b
        o = b if n == a else a
        if A.nitro(n) and A.degree(o) == 1:
            c = next(j for j in A.near[n] if j != o and A.el(j) == 'C') if any(
                A.el(j) == 'C' for j in A.near[n]) else None
            return None if c is None else 'NO2 Car' if A.kind(c) == 'Car' else 'NO2 C3' if A.kind(c) == 'C3' else None
        if A.degree(n) == 2 and A.hydrogens(o) and any(A.bond(n, j) == 2 and A.el(j) == 'C' for j in A.near[n]):
            return 'N-OH'
        return None
    if pair == ('O', 'O'):
        return 'O-O' if all(A.degree(x) == 2 and any(A.kind(j) == 'C3' for j in A.near[x]) for x in (a, b)) else None
    if pair in (('C', 'P'), ('C', 'Si')):
        c = a if A.el(a) == 'C' else b
        x = b if c == a else a
        k = A.kind(c)
        if pair[1] == 'Si':
            return {'C3': 'C3-Si', 'Car': 'Car-Si'}.get(k) if A.degree(x) == 4 else None
        if A.degree(x) == 4 and len(A.terminal_o(x)) == 1:
            return {'C3': 'C3-P4', 'Car': 'Car-P4'}.get(k)
        if A.degree(x) == 3 and all(A.el(j) == 'C' for j in A.near[x]):
            return {'C3': 'C3-P3', 'Car': 'Car-P3'}.get(k)
    return None


def _cp(A, c, m, size=5):
    """The `size` carbons of an η⁵ (η⁶) ring of c on the metal m, or None."""
    ring, todo = {c}, [c]
    while todo:
        a = todo.pop()
        for b in A.near[a]:
            if b not in ring and A.el(b) == 'C' and m in A.mnear[b]:
                ring.add(b)
                todo.append(b)
    if len(ring) != size or any(sum(1 for b in A.near[a] if b in ring) != 2 for a in ring):
        return None
    return ring


def _cp_kind(A, ring):
    exo = [next((b for b in A.near[a] if b not in ring), None) for a in ring]
    if any(x is None for x in exo) or any(A.degree(a) != 3 for a in ring):
        return None
    if all(A.el(x) == 'H' for x in exo):
        return 'Cp'
    if all(A.el(x) == 'C' and A.hydrogens(x) == 3 for x in exo):
        return 'Cp*'
    return None


def _arene_kind(A, ring):
    """'C6H6', 'C6R6' (R = C, H, not all H) for the six carbons of an η⁶ ring, or None."""
    exo = [next((b for b in A.near[a] if b not in ring), None) for a in ring]
    if any(x is None for x in exo) or any(A.degree(a) != 3 for a in ring):
        return None
    if all(A.el(x) == 'H' for x in exo):
        return 'C6H6'
    return 'C6R6' if all(A.el(x) in ('C', 'H') for x in exo) else None


CARBOXYLATES = ('OAc', 'mu-OAc', 'O2CR', 'mu-O2CR', 'O2CAr', 'mu-O2CAr')


def _o_ligand(A, o, m):
    """The class of an oxygen with one neighbour on the metal m: acac (both O of RC(O)CRC(O)R on m), a carboxylate
    (acetate, alkyl, sp² R; terminal — the other O free, μ — on another metal; a chelating one has no class here), an
    alkoxide (O–C sp³), or None."""
    bridges = len(A.mnear[o])
    c = A.near[o][0]
    if A.el(c) != 'C':
        return None
    if A.degree(c) == 3 and bridges == 1 and A.terminal_o(c) == [o]:
        for beta in A.near[c]:
            if beta == o or A.el(beta) != 'C' or A.degree(beta) != 3:
                continue
            for other in A.near[beta]:
                if other != c and A.el(other) == 'C' and A.degree(other) == 3 and any(
                        m in A.mnear[x] for x in A.terminal_o(other)):
                    return 'acac'
    function, _, rest = A.carbonyl(c)
    if function == 'carboxylate':
        if bridges != 1 or rest is None:
            return None
        other = next(x for x in A.terminal_o(c) if x != o)
        if m in A.mnear[other]:
            return None  # chelating: no class here
        mode = 'mu-' if A.mnear[other] else ''
        if A.el(rest) == 'C' and A.degree(rest) == 4 and A.hydrogens(rest) == 3:
            return f'{mode}OAc'
        if A.kind(rest) == 'C3':
            return f'{mode}O2CR'
        if A.kind(rest) in ('C2', 'Car'):
            return f'{mode}O2CAr'
        return None
    if A.kind(c) == 'C3':
        return 'OR' if bridges == 1 else 'mu-OR' if bridges == 2 else None
    return None


def _n_ligand(A, n, m):
    """'NH3', 'NR3', 'NCR', 'py', 'bipy', 'phen' or None for a nitrogen on the metal m; with the ring for py, bipy
    and phen."""
    if len(A.mnear[n]) != 1:
        return None, None
    if A.degree(n) == 1:  # a nitrile N≡C–R
        c = A.near[n][0]
        return ('NCR', None) if A.el(c) == 'C' and A.degree(c) == 2 and A.bond(n, c) == 3 else (None, None)
    if A.degree(n) == 3:
        if A.hydrogens(n) == 3:
            return 'NH3', None
        if all(A.kind(j) == 'C3' for j in A.near[n]):
            return 'NR3', None
        return None, None
    ring = A.cycle(n, 6) if A.degree(n) == 2 else None
    if ring is None:
        return None, None
    for alpha in (ring[1], ring[-1]):
        for x in A.near[alpha]:
            if x in ring or A.el(x) != 'C':
                continue
            # the next ring's N on the same metal, bound to x itself (2,2′: bipy; C10a–C10b: phen, whose x has
            # more than one six-membered ring and A.cycle may give the middle one)
            if any(A.el(k) == 'N' and m in A.mnear[k] for k in A.near[x]):
                return ('bipy', ring) if A.bond(alpha, x) == 1 else ('phen', ring)  # 1.5 — fused: phenanthroline
    return 'py', ring


def _phosphine(A, p):
    if A.degree(p) != 3 or any(A.el(j) != 'C' for j in A.near[p]):
        return None
    carbons = A.near[p]
    if all(A.hydrogens(c) == 3 for c in carbons):
        return 'PMe3'
    if all(A.hydrogens(c) == 2 and any(A.el(k) == 'C' and A.hydrogens(k) == 3 for k in A.near[c]) for c in carbons):
        return 'PEt3'
    if all(A.kind(c) == 'Car' and A.cycle(c, 6) for c in carbons):
        return 'PPh3'
    return None


def _ligand(A, m, a):
    """The class of METAL_CLASSES of the ligand atom a on the metal m, or None."""
    s, bridges = A.el(a), len(A.mnear[a])
    if s in ('F', 'Cl', 'Br', 'I') and A.degree(a) == 0:
        return s if bridges == 1 else f'mu-{s}' if bridges == 2 and s != 'F' else None
    if s == 'O':
        if A.degree(a) == 0:
            return 'oxo' if bridges == 1 else 'mu-O' if bridges == 2 else None
        if A.degree(a) == 1:
            return _o_ligand(A, a, m)
        return 'aqua' if bridges == 1 and A.degree(a) == 2 and A.hydrogens(a) == 2 else None
    if s == 'S' and A.degree(a) == 1:  # a thiolate SR: R sp³ or aryl
        c = A.near[a][0]
        mode = '' if bridges == 1 else 'mu-' if bridges == 2 else None
        if mode is None or A.el(c) != 'C':
            return None
        return f'{mode}SR' if A.kind(c) == 'C3' else f'{mode}SAr' if A.kind(c) == 'Car' else None
    if s == 'C':
        if A.degree(a) == 1:
            o = A.near[a][0]
            if A.el(o) == 'O' and A.degree(o) == 1 and not A.mnear[o]:
                return 'CO' if bridges == 1 else 'mu-CO' if bridges == 2 else None
            if A.el(o) == 'N' and A.degree(o) == 2 and bridges == 1 and not A.mnear[o]:
                return 'CNR'  # an isocyanide C≡N–R
            return None
        ring = _cp(A, a, m)
        if ring:
            return _cp_kind(A, ring)
        ring = _cp(A, a, m, 6)
        return _arene_kind(A, ring) if ring else None
    if s == 'N':
        return _n_ligand(A, a, m)[0]
    if s == 'P' and bridges == 1:
        return _phosphine(A, a)
    return None


def _metal_bond(A, m, a):
    found = _ligand(A, m, a)
    key = f'{found}:{A.el(m)}'
    return key if found and key in TABLE else None


def _inside(A, i, j):
    """A bond inside a ligand bound to a metal (the rows of the 1989 paper), or None."""
    for a, b in ((i, j), (j, i)):
        for m in A.mnear[a]:
            kind = _ligand(A, m, a)
            if kind in ('CO', 'mu-CO') and A.el(b) == 'O':
                return f'{kind} C-O'
            if kind in ('Cp', 'Cp*'):
                ring = _cp(A, a, m)
                if b in ring:
                    return f'{kind} C-C'
                if kind == 'Cp*' and A.el(b) == 'C':
                    return 'Cp* C-Me'
                return ''  # the C–H of a ring on a metal: no row (not an alkene C–H)
            if kind == 'NR3' and A.el(b) == 'C':
                return 'NR3 N-C'
            if kind in ('PMe3', 'PEt3', 'PPh3') and A.el(b) == 'C':
                return f'{kind} P-C'
            if A.el(a) == 'N' and kind in ('py', 'bipy', 'phen'):
                _, ring = _n_ligand(A, a, m)
                if kind in ('bipy', 'phen'):
                    return f'{kind} N-C' if b in ring else None
                return 'py N-C2' if b in ring else None
            if kind == 'NCR' and A.el(b) == 'C':
                return 'NCR N-C'
            if kind == 'CNR' and A.el(b) == 'N':
                return 'CNR C-N'
            if kind in ('C6H6', 'C6R6'):
                return f'{kind} C-C' if b in _cp(A, a, m, 6) else ''  # C–H, C–R of the ring: no row
            if kind in CARBOXYLATES + ('acac', 'OR', 'mu-OR', 'SR', 'mu-SR', 'SAr', 'mu-SAr') and A.el(b) == 'C':
                return f'{kind} {A.el(a)}-C'
    for a, b in ((i, j), (j, i)):  # the C=O and C–C of a carboxylate, the C–C of acac — the class of its bound O
        bound = [o for o in A.terminal_o(a) if A.mnear[o]] if A.el(a) == 'C' else []
        if not bound:
            continue
        cls = _ligand(A, A.mnear[bound[0]][0], bound[0])
        if cls in CARBOXYLATES:
            if A.el(b) == 'O':  # the free O of a terminal one; both O of a μ one are bound (above)
                return f'{cls} C=O' if f'{cls} C=O' in TABLE and not A.mnear[b] else None
            return f'{cls} C-C' if A.el(b) == 'C' else None
        if cls == 'acac' and A.el(b) == 'C':
            beta = any(A.el(x) == 'C' and x != a and A.terminal_o(x) for x in A.near[b])
            return 'acac C-C' if beta else 'acac C-R'
    if A.el(i) == A.el(j) == 'C':  # C10a–C10b of a phenanthroline: each C on an N of it
        ns = [[n for n in A.near[c] if A.el(n) == 'N' and len(A.mnear[n]) == 1] for c in (i, j)]
        if all(ns) and all(_n_ligand(A, n[0], A.mnear[n[0]][0])[0] == 'phen' for n in ns) and ns[0][0] != ns[1][0]:
            return 'phen C-C'
    for a, b in ((i, j), (j, i)):  # the C–C of a pyridine or bipyridyl: by the place of its N
        if A.el(a) != 'C' or A.el(b) != 'C':
            continue
        for n in [k for k in A.cycle(a, 6) or () if A.el(k) == 'N' and A.mnear[k]]:
            kind, ring = _n_ligand(A, n, A.mnear[n][0])
            if kind == 'py' and b in ring:
                place = {ring.index(a), ring.index(b)}
                return 'py C2-C3' if place in ({1, 2}, {4, 5}) else 'py C3-C4' if place in ({2, 3}, {3, 4}) else None
            other = A.cycle(b, 6) or ()
            if kind == 'bipy' and ring.index(a) in (1, 5) and b not in ring and A.bond(a, b) == 1 and any(
                    A.el(k) == 'N' and A.mnear[k] for k in other):
                return 'bipy C2-C2'
    return None


def kind(A, i, j):
    """The key of TABLE for the bond i–j, or None."""
    if A.metal_bonds:
        inside = _inside(A, i, j)
        if inside is not None:
            return inside or None
    five = A.heteroaromatic().get((min(i, j), max(i, j)))
    if five:
        return five
    a, b = (i, j) if _RANK.get(A.kind(i), 9) <= _RANK.get(A.kind(j), 9) else (j, i)
    ea, eb = A.el(a), A.el(b)
    if ea == eb == 'C':
        return _cc(A, a, b)
    if 'H' in (ea, eb):
        h = a if ea == 'H' else b
        return _x_h(A, b if h == a else a, h)
    if 'C' in (ea, eb):
        c = a if ea == 'C' else b
        x = b if c == a else a
        s = A.el(x)
        if s in ('F', 'Cl', 'Br', 'I'):
            return _c_halogen(A, c, x)
        if s == 'N':
            return _cn(A, c, x)
        if s == 'O':
            return _co(A, c, x)
        if s == 'S':
            return _cs(A, c, x)
    return _other(A, a, b)


def check(molecule):
    """(found [Found], missing [(i, j, r)]) — every bond of the molecule with the row of its kind, or without."""
    A = _Atoms(molecule)
    found, missing = [], []
    for i, j in sorted(list(A.order) + A.metal_bonds):
        r = dist(A.xyz[i], A.xyz[j])
        if (i, j) in A.order:
            key = kind(A, i, j)
        else:
            m, a = (i, j) if A.el(i) in METALS else (j, i)
            key = _metal_bond(A, m, a)
        if key is None:
            missing.append((i, j, r))
            continue
        row = TABLE[key]
        found.append(Found(i, j, r, key, (r - row.d) / row.sigma))
    return found, missing


def unusual(found):
    return [f for f in found if abs(f.z) >= UNUSUAL]


def text(molecule, found, missing):
    symbols = [a.symbol for a in molecule.atoms]
    name = lambda i: f'{symbols[i]}{i + 1}'  # noqa: E731
    odd = sorted(unusual(found), key=lambda f: -abs(f.z))
    lines = [tr('Связей сверено: {}; необычных (|z| ≥ {:g}): {}; нет в таблице: {}.').format(
        len(found), UNUSUAL, len(odd), len(missing)), '']
    head = f'{tr("Связь"):<12} {"r, Å":>7} {"d, Å":>7} {"σ":>6} {"z":>6} {"n":>5}  ' + tr('Тип связи (страница)')
    for title, rows in ((tr('Необычные'), odd), (tr('Все сверенные'), sorted(found, key=lambda f: (f.i, f.j)))):
        if not rows:
            continue
        lines += [title + ':', head]
        for f in rows:
            row = TABLE[f.key]
            lines.append(f'{name(f.i) + "–" + name(f.j):<12} {f.r:7.3f} {row.d:7.3f} {row.sigma:6.3f} {f.z:+6.1f} '
                         f'{row.n:5d}  {tr(row.label)} ({row.page})')
        lines.append('')
    if missing:
        lines.append(tr('Нет в таблице: ') + ', '.join(f'{name(i)}–{name(j)} {r:.3f}' for i, j, r in missing))
        lines.append('')
    lines.append(tr('d, σ, n — средняя длина, стандартное отклонение и число связей этого типа в кристаллических '
                    'структурах CSD: Allen et al., J. Chem. Soc., Perkin Trans. 2, 1987, S1–S19 (номер страницы — в '
                    'скобках); z = (r − d)/σ. Длины связей с водородом — по нейтронографии: в рентгеновской '
                    'структуре C–H, N–H, O–H короче примерно на 0,1 Å.'))
    if any('/1989' in TABLE[f.key].page for f in found):
        lines.append(tr('Связи металлов и связи внутри их лигандов (страница с пометкой /1989) — по Orpen et al., '
                        'J. Chem. Soc., Dalton Trans. 1989, S1–S83: первая строка таблицы 3 для металла — все его '
                        'связи с этим лигандом, при любом координационном числе и степени окисления.'))
    return '\n'.join(lines)
