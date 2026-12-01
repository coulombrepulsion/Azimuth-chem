"""Characteristic infrared frequencies of functional groups and reference NMR shifts — the tabs «Частоты групп (ИК)» and
«Сдвиги ЯМР» of «Справка → Справочник» (azimuth/handbook_window.py).

§1 PURPOSE
    What a student compares a computed (scaled) IR spectrum or computed NMR shifts with: where the bands of a group lie
    and where its protons and carbons resonate, and the residual signals of the deuterated solvents.
§2 RULES
    1. The ranges are those of the textbooks, rounded as they give them: Pretsch, Bühlmann, Badertscher, «Structure
       Determination of Organic Compounds» (4th ed., 2009) and Silverstein, Webster, Kiemle, Bryce, «Spectrometric
       Identification of Organic Compounds» (8th ed., 2014). A band or a shift outside a range is not forbidden —
       conjugation, ring strain, hydrogen bonds and the solvent move them.
    2. The residual signals of the solvents are those of Fulmer et al., Organometallics 29, 2176 (2010), the shifts
       from TMS at 298 K.
    3. A number typed into «Найти» shows the rows whose range holds it (matching).
§3 INTERFACE
    IR [(group, vibration, low, high, intensity)] in cm⁻¹; NMR [(nucleus, environment, low, high)] in ppm;
    SOLVENTS [(solvent, ¹H, ¹³C)] — ¹³C possibly two signals; matching(rows, value, low=2, high=3) -> rows whose
    [low, high] holds value.
§7 TESTS tests/core/test_group_frequencies.py.
"""

IR = (  # (group, vibration, low, high, intensity)
    ('O–H спирта, свободная', 'валентное', 3590, 3650, 'средняя, узкая'),
    ('O–H спирта, фенола, с водородной связью', 'валентное', 3200, 3550, 'сильная, широкая'),
    ('O–H карбоновой кислоты (димер)', 'валентное', 2500, 3300, 'сильная, очень широкая'),
    ('N–H аминов, амидов', 'валентное', 3100, 3500, 'средняя'),
    ('≡C–H', 'валентное', 3250, 3340, 'сильная, узкая'),
    ('=C–H алкенов, аренов', 'валентное', 3000, 3100, 'средняя'),
    ('C–H алканов', 'валентное', 2850, 2970, 'сильная'),
    ('C–H альдегида', 'валентное (две полосы, ~2820 и ~2720)', 2700, 2900, 'слабая'),
    ('S–H', 'валентное', 2550, 2600, 'слабая'),
    ('N=C=O', 'асимметричное валентное', 2250, 2275, 'сильная'),
    ('C≡N', 'валентное', 2210, 2260, 'средняя'),
    ('C≡C', 'валентное', 2100, 2260, 'слабая'),
    ('C=O ангидрида', 'валентное (две полосы)', 1740, 1850, 'сильная'),
    ('C=O хлорангидрида', 'валентное', 1785, 1815, 'сильная'),
    ('C=O сложного эфира', 'валентное', 1735, 1750, 'сильная'),
    ('C=O альдегида', 'валентное', 1720, 1740, 'сильная'),
    ('C=O кетона', 'валентное', 1705, 1725, 'сильная'),
    ('C=O карбоновой кислоты (димер)', 'валентное', 1700, 1725, 'сильная'),
    ('C=O α,β-ненасыщенного кетона', 'валентное', 1665, 1685, 'сильная'),
    ('C=O амида (амид I)', 'валентное', 1630, 1690, 'сильная'),
    ('C=C алкена', 'валентное', 1620, 1680, 'переменная'),
    ('N–H амида (амид II)', 'деформационное', 1515, 1570, 'сильная'),
    ('C=C ароматического кольца', 'валентные кольца (несколько)', 1450, 1600, 'переменная'),
    ('NO₂', 'асимметричное валентное', 1500, 1570, 'сильная'),
    ('NO₂', 'симметричное валентное', 1300, 1370, 'сильная'),
    ('CH₂', 'ножничное', 1450, 1470, 'средняя'),
    ('CH₃', 'симметричное деформационное («зонтик»)', 1370, 1380, 'средняя'),
    ('SO₂ сульфона', 'асимметричное и симметричное валентные', 1120, 1350, 'сильная'),
    ('C–O спиртов, эфиров', 'валентное', 1000, 1300, 'сильная'),
    ('C–F', 'валентное', 1000, 1400, 'сильная'),
    ('=C–H аренов', 'внеплоскостное деформационное', 675, 900, 'сильная'),
    ('C–Cl', 'валентное', 550, 850, 'сильная'),
    ('C–Br', 'валентное', 515, 690, 'сильная'),
)

NMR = (  # (nucleus, environment, low, high), ppm from TMS
    ('¹H', 'CH₃, CH₂, CH алканов', 0.8, 1.7),
    ('¹H', 'R–OH, R–NH₂ (зависит от концентрации)', 0.5, 5.0),
    ('¹H', 'аллильный H–C–C=C', 1.6, 2.2),
    ('¹H', 'H–C–C=O', 2.0, 2.6),
    ('¹H', 'бензильный H–C–Ar', 2.2, 2.9),
    ('¹H', '≡C–H', 2.0, 3.1),
    ('¹H', 'H–C–N', 2.2, 2.9),
    ('¹H', 'H–C–Hal', 2.5, 4.0),
    ('¹H', 'H–C–O (спирты, эфиры)', 3.3, 4.0),
    ('¹H', 'H–C–O–C(=O) (сложные эфиры)', 3.7, 4.8),
    ('¹H', 'Ar–OH', 4.0, 8.0),
    ('¹H', '=C–H алкенов', 4.5, 6.5),
    ('¹H', 'N–H амидов', 5.0, 9.0),
    ('¹H', 'H аренов', 6.5, 8.5),
    ('¹H', 'H–C=O альдегидов', 9.5, 10.5),
    ('¹H', 'COOH', 10.0, 13.0),
    ('¹³C', 'C алканов', 0.0, 50.0),
    ('¹³C', 'C–N', 30.0, 65.0),
    ('¹³C', 'C–O', 50.0, 90.0),
    ('¹³C', 'C≡C', 65.0, 90.0),
    ('¹³C', 'C=C алкенов', 100.0, 150.0),
    ('¹³C', 'C≡N', 110.0, 125.0),
    ('¹³C', 'C аренов', 110.0, 160.0),
    ('¹³C', 'C=O кислот, сложных эфиров, амидов', 160.0, 185.0),
    ('¹³C', 'C=O альдегидов', 190.0, 205.0),
    ('¹³C', 'C=O кетонов', 195.0, 220.0),
)

SOLVENTS = (  # Fulmer et al. 2010, residual ¹H of the solvent and its ¹³C, ppm
    ('CDCl₃', '7.26', '77.16'),
    ('(CD₃)₂SO', '2.50', '39.52'),
    ('(CD₃)₂CO', '2.05', '206.26, 29.84'),
    ('CD₃OD', '3.31', '49.00'),
    ('C₆D₆', '7.16', '128.06'),
    ('CD₃CN', '1.94', '118.26, 1.32'),
    ('D₂O', '4.79', '—'),
)
SOURCE_IR = 'E. Pretsch et al., Structure Determination of Organic Compounds, 4th ed. (2009); Silverstein et al. (2014)'
SOURCE_IR_URL = 'https://doi.org/10.1007/978-3-540-93810-1'
SOURCE_SOLVENTS = 'G. R. Fulmer et al., Organometallics 29, 2176 (2010)'
SOURCE_SOLVENTS_URL = 'https://doi.org/10.1021/om100106e'


def matching(rows, value, low=2, high=3):
    return [row for row in rows if min(row[low], row[high]) <= value <= max(row[low], row[high])]
