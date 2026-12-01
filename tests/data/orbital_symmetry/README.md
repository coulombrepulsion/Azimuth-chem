# Симметрия орбиталей по геометрии (0.273.0)

Выводы ORCA 6.0.1, HF/def2-SVP, посчитаны на компьютере владельца 2026-12-01 через Азимут; входные файлы рядом.
Геометрии идеально симметричные (заданы вручную), орбитали напечатаны `%output print[p_mos] 1 print[p_basis] 2 end`.

- Без `UseSym` — орбитали подписывает Азимут (`modules/spectrum/analysis/orbital_symmetry.from_geometry`):
  `H2O`, `CH2O` (C2v), `NH3` (C3v), `CH4` (Td), `BF3` (D3h), `C6H6` (D6h), `SF6` (Oh), `XeF4` (D4h, ECP у Xe).
- С `UseSym` и `print[P_OrbEn] 2` (ORCA подписывает все орбитали) — сверка подписей Азимута с подписями ORCA:
  `CH2O_usesym` (только таблица энергий, без орбиталей), `CH2Cl2_usesym` (неплоская C2v, с орбиталями).

Читает `tests/spectrum/test_orbital_symmetry_geometry.py`.
