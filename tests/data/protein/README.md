# Белки из Protein Data Bank (0.106.3)

| Файл | Белок | Источник |
|---|---|---|
| `1crn.pdb` | крамбин, 46 остатков (Teeter & Hendrickson); CONECT — только три мостика S–S | https://files.rcsb.org/download/1CRN.pdb |
| `1ubq.pdb` | убиквитин, 76 остатков, 58 молекул воды (Vijay-Kumar, Bugg, Cook) | https://files.rcsb.org/download/1UBQ.pdb |

Скачаны пользователем 2026-11-08, без изменений. Данные PDB распространяются под CC0 1.0
(https://www.rcsb.org/pages/usage-policy). Проверяется: цепи остатков, вторичная структура против записей HELIX/SHEET
авторов, лента (`tests/compass/test_protein.py`, `tests/gui/test_gui_compass_view.py::test_protein_ribbon`).

`1crn.cif` (0.346.0) и `../nucleic/1BNA.cif` — те же записи в формате PDBx/mmCIF: блок `_atom_site` записан из
`1crn.pdb` и `1BNA.pdb` по образцу файлов wwPDB (свои label_* и auth_*: вода 1BNA — label_asym_id C и D при
auth_asym_id A и B; label_seq_id «.» у HETATM; имена со штрихом в двойных кавычках). Скачать .cif из PDB в этом
окружении было нельзя; проверяется, что mmCIF читается так же, как PDB той же записи (`tests/compass/test_mmcif.py`).
