# Azimuth User Manual

## Introduction

### What Azimuth is

Azimuth is a teaching program for quantum chemistry. It leads you along the whole path of quantum-chemical work: **understand the theory → build the molecule → prepare and run the calculation → read the result**. Each step has a section of its own, and the data pass from section to section without intermediate files: a molecule built in Compass goes to Sextant, and the result of the calculation comes back onto the model in Compass and into the plots of Spectrum.

The calculations themselves are done by external programs – ORCA, xtb, MOPAC, Psi4, NWChem and others. Azimuth prepares their input files, runs them on this computer or on a computing server, follows the course of the calculation and reads the results. Sextant installs some of these programs by itself; ORCA is downloaded from the site of its developers (see «Installing the calculation programs»).

The program is meant for students who are just starting with quantum-chemical calculations and for teachers who run a practical course. An experienced user will find it a convenient shell: it brings together building structures, projects with sets of molecules, calculation queues, work with a SLURM cluster and wavefunction analysis.

### Sections of the program

Table: The sections of Azimuth

| Section | Purpose | Chapter |
|---|---|---|
| **Atlas** | 56 interactive topics of theory – from the postulates of quantum mechanics to DFT, thermochemistry and spectra; self-check exercises | 5 |
| **Compass · Molecule** | Building and editing molecules, symmetry and name, conformers, reaction path, projects; the result of a calculation on the 3D model | 6 |
| **Compass · Crystal** | Crystals from CIF files: cell, symmetry, contacts, Hirshfeld surface, powder pattern, (hkl) surfaces | 7 |
| **Sextant** | Preparing the input file and running the calculation on this computer or on a server, queues and chains of calculations | 8 |
| **Spectrum** | Reading the result: energies, convergence, vibrations and IR, UV-Vis, NMR, thermochemistry, orbitals, electron density analysis | 9 |

The Atlas is the site [azimuth-chem.com](https://www.azimuth-chem.com/?lang=en); the program opens it in the browser, and the molecules of Atlas pages open in Compass with one click.

### How this manual is organized

Chapters 1–4 are for everyone: what the program is, how to install it, how to walk the whole path on one example and how the interface works. Chapters 5–9 describe the sections of the program in the order of work. Each chapter begins with an overview, followed by procedures – numbered «how to» steps – and reference information. Chapter 10 is for those who control the program from a language model, chapter 11 tells what to do when something does not work. The appendices gather into tables the file formats, the keyboard shortcuts and the capabilities of each calculation program.

The same manual opens in the program itself: «Help → Manual».

**Links into the program** (0.286.0). The menu paths in quotes underlined with dots are links: a click opens the section in the installed Azimuth and shows the item where it is – the menus open one after another and the item is highlighted. The item itself is not run: choose it yourself. The links work when Azimuth is installed and has been started at least once (then the system knows where to send the addresses `azimuth://`). Preview on a Mac opens them at once, Acrobat asks for permission, the PDF viewer of a browser may not let them through.

### Conventions

- **«File → Open…»** – a menu item: the arrow leads from a menu to a submenu and to the item. The menus of the sections are in the header of the window above the working area.
- **«Run calculation»** – the label of a button, field or tab in a window of the program.
- `Ctrl+S` – a keyboard shortcut. On macOS press `⌘` (Cmd) instead of `Ctrl` and `⌥` (Option) instead of `Alt`; the text gives the Windows and Linux variant. The `Delete` key on a Mac is `⌫`.
- `C:\ORCA`, `examples/README.md` – names of files, folders, commands and text typed as it is.
- **Click** – a press of the left mouse button; a **right-click** opens the context menu (a two-finger click on a Mac trackpad).

> **Note.** Explanations and details that can be skipped on first reading look like this.

> **Tip.** Techniques that save time look like this.

> **Warning.** Warnings look like this: the action cannot be undone or may spoil the result.

### Calculation programs and how they were checked

Azimuth supports several calculation programs, but not all of them have been checked equally. Programs whose input files have never been run by the real program are marked **«not checked»** in the program list of Sextant: check the input file yourself before a calculation with them. For crystal calculations in CP2K the same mark means something else: the program has been run both on this computer and on a server, but its numbers are not yet compared with the literature for known crystals – compare the result yourself. Calculations in Quantum ESPRESSO are compared on six crystals and carry no mark.

Table: Calculation programs

| Program | What Azimuth does | Status |
|---|---|---|
| ORCA | Input file, run, progress, reading the result | Checked |
| xtb | Run, reading, conformer search, quick calculation from Compass | Checked |
| CREST | Conformer search | Checked |
| MOPAC | Input file, run, reading | Checked |
| NWChem | Input file, run, reading | Checked |
| Psi4 | Input file, run, reading | Checked |
| PySCF | Python script, run, progress, reading | Checked (PySCF 2.15.1; the frequencies and IR of water compared with ORCA) |
| VeloxChem | Python script, run, progress, reading | Checked (VeloxChem 1.0rc4 on a Mac; the frequencies of water compared with PySCF and ORCA) |
| GPAW | Python script (ASE), run, progress, reading | Checked (GPAW 26.11.0, Linux; the frequencies and IR of water, an optimization with a fixed bond) |
| SIESTA | Python script (fdf and runs of SIESTA), progress, reading | Checked (SIESTA 5.4.2, Linux; the frequencies of water compared with the force constants of SIESTA itself) |
| DFTB+ | Job (a shell script), run, progress, reading | Checked (DFTB+ 25.1; the frequencies compared with the modes program) |
| SCINE Sparrow | Python script, run, progress, reading | Checked (Sparrow 3.1.0; the frequencies compared with DFTB+ and the program itself) |
| Gaussian | Reading outputs only | No calculations are run in Gaussian (since 0.358.0) |
| GAMESS (US) | Input file, run, reading | Checked (own build 2024.2.1 on a Mac; water: energy, optimization, frequencies, MP2, TD-DFT, 4 processes); no solvent written |
| Quantum ESPRESSO | Crystal calculations | Runs checked (macOS, Linux, a server); lattice parameters, gaps and magnetic moments compared with the literature on six crystals (Si, MgO, SrTiO₃, TiO₂, graphene, NiO) |
| CP2K | Crystal calculations | Runs checked (macOS, Linux, Windows, a server); the numbers are not compared with the literature – marked «not checked» |
| GPAW (crystal) | Crystal calculations (0.368.0) | Run checked (macOS, Linux); the lattice parameter of Si (5.47 Å) and the gaps of Si, NaCl as those of PBE in the literature; marked «not checked» |
| SIESTA (crystal) | Crystal calculations (0.369.0) | Run checked (Linux); the lattice parameter of Si 5.48 Å and the gap 0.60 eV (PBE/DZP), the gap of NaCl 5.15 eV; marked «not checked» |
| CRYSTAL | Input file and reading the result (no run) | Not checked |
| Q-Chem, Firefly | Reading the result only | – |
| OpenMolcas, Dalton, CFOUR | Reading the result only (0.364.0): energies, optimization, frequencies and IR, correlated energies; for Dalton excited states | Compared with cclib (OpenMolcas, Dalton) |
| Multiwfn | Wavefunction analysis (charges, surfaces, QTAIM) | Checked (version 2026.7.15) |

## Installation and first start

### System requirements

Table: Supported systems

| System | Requirements |
|---|---|
| macOS | A Mac with an Apple Silicon processor (M1 or newer); Python 3.13 |
| Windows | Windows 10 or 11, 64-bit; Python 3.12 or 3.13 (64-bit) |
| Linux | x86_64, glibc 2.34 or newer (Ubuntu 22.04+, Debian 12+, Fedora 35+, Linux Mint 21+); Python 3.12 or 3.13 |

The first start needs the internet: the program installs its libraries (Qt, VTK, NumPy) once into the folder `.venv` inside the program folder. The Python of the system is not changed. After that, the internet is needed only by the Atlas (unless it is saved for offline work), by the search of molecules by name in PubChem, the search of crystals in COD and the installation of calculation programs.

Put the program folder on a path **without Cyrillic or other non-Latin letters and without spaces** – for example `~/Azimuth` on a Mac or `C:\work\Azimuth` on Windows: many calculation programs cannot open files on such paths.

### Installing on macOS

1. Unpack the archive of the program into a convenient folder (or get it with `git clone`).
2. Double-click `Azimuth.app` in the program folder. The application must stay in this folder next to the other files; for convenience make an alias of it in «Applications» or in the Dock.
3. The first start installs the dependencies and takes a few minutes. Then the program window opens.

The program is not signed with a paid Apple certificate, so on the first start macOS may say: «“Azimuth” Not Opened – Apple could not verify…». Nothing is wrong with the program – you only need to allow it to start once.

- **For the whole folder at once.** Open «Terminal» (Applications → Utilities), type `xattr -dr com.apple.quarantine ` (with a space at the end), drag the program folder into the Terminal window and press Return. The «downloaded from the internet» mark is removed from all files.
- **Through the system settings.** Try to open `Azimuth.app` and close the message. Open «System Settings → Privacy & Security» and at the bottom, next to the line about «Azimuth» being blocked, click «Open Anyway»; confirm with your password.

> **Note.** In macOS 15 (Sequoia) and newer, right-click → «Open» no longer bypasses this check. A folder obtained with `git clone` gets no such mark, and there are no warnings.

The file `Launch-macOS.command` in the program folder is for installation and diagnostics from the Terminal. After the first start of `Azimuth.app`, `.qcc` projects open with a double click in the Finder, and Azimuth appears in «Open With» for CIF, XYZ, MOL, SDF, PDB, Molden and CUBE files and the files of calculations.

### Installing on Windows

1. If the archive was downloaded from the internet, unblock it before unpacking: right-click the archive → «Properties» → the «Unblock» check box → «OK».
2. Unpack the program folder to a short Latin path, for example `C:\work\Azimuth`.
3. Run `windows_first_run.bat`. It finds a 64-bit Python 3.13 or 3.12 (Anaconda's too), installs the dependencies and checks the installation. If there is no suitable Python, the installer itself installs Python 3.13 for the current user only, without administrator rights.
4. After a successful check, start the program with `Launch-Windows.bat`.

If a blue window «Windows protected your PC» (SmartScreen) appears, click «More info» → «Run anyway»: the program is not signed with a paid Microsoft certificate.

> **Note.** The first loading of VTK after the installation may take several minutes while the antivirus checks its files. Do not interrupt it.

### Installing on Linux

**The ready program (since 0.249.61).** The release page has the file `Azimuth-Linux-x86_64.AppImage` – the whole program in one file, without Python. Allow it to run (“Allow executing” in the properties of the file, or `chmod +x Azimuth-Linux-x86_64.AppImage`) and open it with a double click. If it does not start, FUSE is missing: on Ubuntu 22.04 `sudo apt install libfuse2`, on 24.04 `libfuse2t64`; or run it with `--appimage-extract-and-run`. The same program as a folder is the archive `Azimuth-…-Linux-x86_64.tar.gz`: unpack it and run `Azimuth/Azimuth`. It installs the calculation programs into `~/.local/share/Azimuth`.

**From the source code** (the folder of the program from the release page):

1. Install Python 3.13 (3.12 also works) with the venv module. Ubuntu 24.04: `sudo apt install python3 python3-venv`; Fedora: `sudo dnf install python3.13`.
2. Install the Qt system libraries missing from a minimal installation. Ubuntu and Debian: `sudo apt install libxcb-cursor0 libegl1 libxkbcommon-x11-0`; Fedora: `sudo dnf install xcb-util-cursor`.
3. Unpack the program folder and run `./Launch-Linux.sh` in a terminal. The first start installs the dependencies, then the window opens.
4. To have the program in the application menu and to open the «Open in Compass» links of the Atlas site, run `./Launch-Linux.sh --install-desktop`. To remove the shortcut – `--remove-desktop`. After moving the program folder, repeat the command.

> **Tip.** If under Wayland the window or the model is drawn incorrectly, start the program under X11: `QT_QPA_PLATFORM=xcb ./Launch-Linux.sh`.

### Checking the installation

«Help → Check the installation…» checks Python and the libraries, the teaching files, the Atlas and the VTK 3D graphics. The same from a terminal: `.venv/bin/python verify_install.py` (on Windows `.venv\Scripts\python.exe verify_install.py`). Exit code 0 means that all checks passed.

### Installing the calculation programs

The calculation programs are not part of Azimuth. Sextant installs some of them itself; the others are installed separately.

Table: How the calculation programs are installed

| Program | How to install |
|---|---|
| xtb, CREST, MOPAC | «Sextant → Calculation → Install calculation programs…» (CREST – not on Windows) |
| Open MPI | The same, or the «Install Open MPI…» button in the run card (macOS, Linux) |
| NWChem | «Install calculation programs…» (macOS and Linux) |
| Psi4 | «Install calculation programs…» (macOS, Linux; Windows – since 0.361.0, the conda-forge build) |
| Quantum ESPRESSO | «Install calculation programs…» (macOS, Linux, Windows) |
| ORCA | By hand from the developers' site (see below) |
| MS-MPI (Windows) | The installer `msmpisetup.exe` from the Microsoft site; the «Install MS-MPI…» button opens the page |
| Multiwfn | comes with the installer of «Azimuth» (since 0.293.0): the program uses its own Multiwfn and does not look for one on the computer; another one can be chosen in «Settings». In a copy of the code from GitHub – macOS: `brew install multiwfn`, Windows and Linux – the noGUI build from sobereva.com/multiwfn |
| CP2K | Linux and Windows – «Install calculation programs…» (on Windows – the MSYS2 build, ≈ 390 MB to download); macOS – `brew install cp2k`; on a server – the cp2k module |
| PySCF | «Install calculation programs…» (macOS, Linux, Windows; on Windows without D3/D4 dispersion) |
| VeloxChem | «Install calculation programs…» (macOS, Linux, Windows) |
| GPAW | «Install calculation programs…» (macOS, Linux) |
| g-xTB | «Install calculation programs…» (macOS, Linux x86_64, Windows): the ready program from GitHub (grimme-lab/g-xtb) |
| SIESTA | «Install calculation programs…» (macOS, Linux) |
| AIMNet2 | «Install calculation programs…» (macOS, Linux, Windows; about 1 GB: PyTorch for the processor and the weights of the models) |
| critic2 | «Install calculation programs…»: on Linux x86_64 and Windows – the ready program from GitHub (1.7), on macOS – built from the sources with the compilers of conda-forge (a few minutes) |
| DFTB+ | «Install calculation programs…» (macOS and Linux) – together with the parameter sets 3ob and mio |
| SCINE Sparrow | «Install calculation programs…» (macOS and Linux) |
| GAMESS (US) | Free after a registration on the site of its authors. Windows – their ready program; macOS – «Install calculation programs…» → «Build from folder…» builds the downloaded sources (conda-forge compilers, about half an hour) into `.tools/gamess` |

If xtb, CREST or MOPAC is not found, the run card of Sextant has an «Install into the program folder…» button next to the program. The «Install calculation programs…» window checks xtb and MOPAC at once if they are not there yet and says «already here» for programs it found. Each program has a «?» button – what the program is and where it is installed from (0.285.0). The ORCA line installs nothing: «Open the ORCA site» leads to the forum of its authors, where the program is downloaded after a registration. The GAMESS (US) row is the same – «Open the GAMESS site»; on a Mac it also has «Build from folder…»: choose the unpacked folder of the sources, and Azimuth builds GAMESS with the conda-forge compilers into `.tools/gamess` and sets up its script `rungms` (0.374.2). For big programs (Quantum ESPRESSO, NWChem, Psi4) the download size and the disk space are given. The programs are installed from conda-forge through the conda of the computer if there is one, otherwise through a small micromamba installer – without administrator rights and without changing the terminal settings. They go into the program folder, into the hidden folder `.tools` (for a built application – into `~/Library/Application Support/Azimuth` on a Mac and `%LOCALAPPDATA%\Azimuth` on Windows).

An installed program has a bin icon in the same window – «Remove from the computer» (0.357.0). It removes only what Azimuth installed itself into its `.tools` folder: a program folder of its own as a whole (Quantum ESPRESSO, NWChem, Psi4, CP2K) or a package of the shared `.tools/calc` folder (xtb, CREST, MOPAC, MPI). Before the removal the window asks, saying what exactly goes and how much room it frees. Programs installed otherwise (Homebrew, your own conda, ORCA) are not removed – their icon is off and its tip says where they come from.

#### How to install ORCA

ORCA is free for teaching and research, but it is downloaded only from its developers' site after registration.

1. Register on the ORCA forum (orcaforum.kofo.mpg.de) and in the Downloads section download the archive for your system: for a Mac on Apple Silicon – «macOS arm64, Open MPI 4.1.1», for Windows – «Windows x64». ORCA 6.0.1 (macOS) and 6.1.1 (Windows) have been checked.
2. Unpack the archive: on a Mac – into «Applications» or the home folder, on Windows – into a folder with a Latin path without spaces, for example `C:\ORCA`.
3. On a Mac, remove the «from the internet» mark from the ORCA files once: type `xattr -dr com.apple.quarantine ` in the Terminal and drag the ORCA folder into the window.
4. Open Sextant. If ORCA has a green check mark in the «Run the calculation» card, the program is found. If not, click «Choose…» and select the file `orca` (`orca.exe` on Windows) in its folder.
5. To run on several processes ORCA needs MPI: Open MPI on a Mac and Linux (the «Install Open MPI…» button in the same card), Microsoft MPI on Windows. On one process no MPI is needed.

> **Note.** Sextant looks for the programs in PATH, in the usual installation folders (ORCA folders in «Applications» and in the home folder, Homebrew, conda) and in `.tools`. Where each program was found is shown in «File → Settings… → Programs»; there you can also set the file of a program by hand, for example one of two versions of ORCA.

### Where the program keeps its files

Table: The folders of Azimuth

| What | macOS and Linux | Windows |
|---|---|---|
| Calculations | `~/Documents/Azimuth/Расчёты` | `Documents\Azimuth\Calculations` |
| Projects | `~/Documents/Azimuth/Проекты` | `Documents\Azimuth\Projects` |
| Crystals from COD | `~/Documents/Azimuth/COD` | `Documents\Azimuth\COD` |
| Crystals from Materials Project and OQMD | `~/Documents/Azimuth/Materials` | `Documents\Azimuth\Materials` |
| Logs | `~/Library/Logs/Azimuth` (Linux – `~/.local/state/Azimuth`) | `%LOCALAPPDATA%\Azimuth\Logs` |
| Programs installed by Sextant | the `.tools` folder of the program | the `.tools` folder of the program |

Every calculation has a folder of its own named `<date>_<formula>_<program>`: it holds the input file, the whole output of the program and the subfolder «Анализ» with the tables of analyses. The folders of calculations and projects can be changed in «File → Settings… → Calculations».

> **Note.** If the Windows user name contains Cyrillic or other non-Latin letters, calculations go by default to `C:\Users\Public\Documents\Azimuth\Calculations`: calculation programs on Windows cannot open files on paths with non-Latin letters.

## Quick start: from theory to result

This chapter walks the whole path on one example – the geometry optimization and frequency calculation of ethanol. The details of every step are in chapters 5–9.

### Step 1. Theory in the Atlas

1. Click «Atlas» on the left panel – an Atlas topic opens in the browser.
2. Open the topic «Geometry optimization», watch the demonstration («▶ Demonstration» at the bottom right) and move the sliders.
3. Answer the «Check your knowledge» exercises at the end of the page.

Pages with molecules have «Open in Compass» buttons: the browser passes the molecule to the program, and it opens in Compass.

### Step 2. The molecule in Compass

1. Go to «Compass · Molecule» (`Ctrl+2`).
2. Open ethanol from the library: «File → Examples → Alcohols and ethers → Ethanol · C₂H₆O». Or build it from SMILES: «File → Molecule from SMILES…» and the line `CCO`.
3. Rotate the molecule with the mouse, zoom with the wheel. «View → Atom labels → Element and number · C1» labels the atoms.
4. Click an oxygen atom and a hydrogen atom – the O–H bond length (about 0.96 Å) appears under the model.
5. Click the symmetry button under the model: ethanol in the zigzag conformation has the group Cs.

![Compass · Molecule: the model, the tool panel on the left, the menus and view buttons above the field, the summary and the «To the calculation settings» button under the model](img/compass-ethanol-en.jpg)

### Step 3. The calculation in Sextant

1. Click «To the calculation settings» under the model – Sextant opens with this molecule.
2. Choose the program (for example ORCA or xtb), the task «Optimization + frequencies», the method B3LYP and the basis set def2-SVP. The D3(BJ) dispersion correction is already on.
3. The input file is shown on the right – you can read it and correct it if needed.
4. Click «Run calculation» (`Ctrl+Enter`). The progress of the calculation takes the place of the input file: the stages, the optimization cycles, the last energy.

![Sextant: the task setup on the left, the calculation card and the input file on the right](img/sextant-ethanol-en.jpg)

### Step 4. The result in Compass and Spectrum

When the calculation ends, the buttons «Go to Compass» and «Go to Spectrum» appear in the calculation window.

- In **Compass** the result opens as the optimization steps: the ☰ button at the top left of the model shows the energy plot and plays the steps. The vibrational frequencies can be viewed right on the model.
- In **Spectrum** – the final energy, the convergence of the optimization, the IR spectrum with animated vibrations and the thermochemistry (enthalpy and Gibbs free energy).

![Spectrum: the «Vibrations and IR» tab – the table of modes, the IR spectrum and the animation of the chosen vibration](img/spectrum-vibrations-en.jpg)

> **Tip.** If the result of an optimization with frequencies has an imaginary frequency, the structure is not at a minimum. The calculation doctor offers the button «Shift along the imaginary mode and optimise again» (section «Calculation doctor»).

### Teaching examples

«File → Open an example…» opens the `examples` folder of the program: real outputs of ORCA, Gaussian, xtb and Psi4 (properties, optimizations, scans, vibrations, UV-Vis and NMR, orbitals), pairs of structures to compare, molecules for rotation about a bond, CIF crystals (CsCl, NaCl, graphite, benzoic acid, silicon) and a file of custom fragments. What to open and what to look at is described in the table `examples/README.md`. The «File» menu of Spectrum also has teaching ORCA results that open without files.

## Interface and settings

### The main window

The Azimuth window consists of the left panel and the working area of a section.

- **The left panel.** At the top – the program icon, which opens the home page; under it – the «Back» and «Forward» buttons. Below – the sections: the Atlas (set apart by a line; the arrow ↗ reminds you that it opens in the browser), «Compass · Molecule», «Compass · Crystal», Sextant and Spectrum. At the bottom – the choice of language (Russian, English, Chinese), the theme, the settings and «About». The keys `Ctrl+1` … `Ctrl+5` also switch the sections.
- **The section header** – the name of the section and its menus: «File», «Edit», «View», «Calculation» and the menus of the section itself (Compass has «Tools», «Project», «Server», the crystal has «Project» and «Crystal»); the last one is always «Help».
- **The working area** – the content of the section. At its top right there is a pale azimuth gyroscope on the background, at the bottom left – the picture of the section (a compass, a sextant, a spectrum). Since 0.245.0 the background has depth: the light falls from the upper left corner, the panels cast a soft shadow, and the pictures of the background are seen through the panels as through thick glass – slightly blurred and shifted; the left panel shows them the same way. On the home page the isolines of the electron density of a nitro group lie behind the panels (a model, not a calculation), and the gyroscope turns slowly: the outer ring, the inner ring and the needle. When you go to another section it comes smoothly to rest in the flat position with the needle to the north. The picture of a section in the lower left corner comes alive when the section opens (0.246.0): the needle of the compass swings and settles, the index arm of the sextant swings and stops, the bands of the spectrum rise one after another.
- **Panels and tables** (0.249.33–0.249.34). The left and right panels of a section (in Sextant — «Task setup» and the column on the right, in Spectrum — the cards of «Vibrations and IR», «Energies and frequencies», «Experiment») are moved apart by the handle between them; the widths are kept until the next start. The same by height (0.249.37): the spectrum and the modes, the plots and tables of UV-Vis, NMR and convergence, the panels of delocalization. Any table is sorted by a click on a column header (a second click — descending, a third — as it was); a right click on the header filters by the column: a text the cell must contain, or a condition on the number («> 1.5», «<= 0», «2..5»). The header of a filtered column is underlined. «Help → Keyboard shortcuts…» (0.249.38) shows the keys of all the menu items of the section and of the window in one table; the «Section:» list above the table (0.365.0) shows the keys of another section. The width of the columns of any table can be changed by dragging the border of a header (0.365.0); the widths are remembered. Long tooltips are shown as a column, and the explanations of windows sit behind a «?» button. In Spectrum «File → Export» saves the plot of the tab (SVG, PDF or PNG), its table (CSV, in the order and with the filter set on the headers) or all the tables of the result into a folder.

![The home page: the «Continue» cards and the cards of the sections](img/home-en.jpg)

**The home page** tells what Azimuth is and gives a quick way into work. The «Continue» cards bring back the last molecule and the last crystal; the arrow on a card unfolds a stack of five more recent projects of the same kind. Below are the cards of the sections.

### Structure tabs

A tab is the whole work on one structure: the structure itself, the settings of its calculation and its result. The tabs are shared by «Compass · Molecule», Sextant and Spectrum: a tab chosen in one section is chosen in all of them. «Compass · Crystal» keeps its own tabs; Sextant and Spectrum return from it to the molecules.

- «+» above the model opens a new tab, the cross closes it (if there are unsaved changes, the program asks).
- The result of a calculation opens in the tab from which the calculation was started; a result from a file opens in an empty or a new tab.
- A result is shown where there is something to look at: vibrations, UV-Vis and NMR in Spectrum, the rest in Compass. Properties (charges, bond orders, dipole) appear on the model at once.

### The «File» and «Help» menus

The «File» menu is in every section. The main items:

- «Save» (`Ctrl+S`) writes the project into the same file without asking, «Save as…» (`Ctrl+Shift+S`) under a new name.
- «Close the tab» (`Ctrl+W`) and «Close the other tabs».
- «Clear» – an empty structure in the tab and nothing on top of the model (properties, surfaces, critical points, measurements, custom labels, an overlaid structure).
- «Molecule by name…» – an English name (aspirin, caffeine, 2-butanol); the structure is taken from PubChem – its 3D model (MMFF94 force field), or, when there is none, built from SMILES. The internet is needed.
- «Paste a structure from the clipboard» (`Ctrl+Shift+V`) – copied XYZ coordinates (whole or only the «C x y z» lines), a molfile or SMILES.
- «Show the file in its folder» – the Finder or Explorer with the file of the tab.
- «Settings…» – the window of the program settings (section «Program settings»).

A structure by name or from the clipboard goes into an empty tab, otherwise into a new one.

**Menu search** is the field at the top of the «Help» menu, in every section. Type a word, and the menu items and window buttons whose name or tooltip contains it appear below the field, with the path to them («Crystal ▸ Intermolecular interactions ▸ Hirshfeld surface…»), the buttons with their icons. The chosen item is shown in its place: the menus open one after another, the item is highlighted, `Enter` runs it; `Enter` in the field takes the first one found. `Ctrl+?` opens «Help» with the cursor in the field. In 0.248.0–0.367.x the search was also a magnifier on the left panel; since 0.368.0 it is only in «Help». **The «Help» menu** has «Manual», «What's new» (the change journal), «Periodic table», «Handbook», the installation check, the folder of logs, the error report and «About».

**Changelog** (0.284.0). «About → Changelog» shows the latest ten versions; the «Whole history» button opens the whole journal. The program has one version – Compass, Sextant and Spectrum no longer have numbers of their own.

**Updates** (0.225.0). At the start the program asks GitHub once for the number of the latest release – the one the site gives out. If a version newer than yours is out, a window appears: «Download» opens the «Download» section of the site, «What’s new» the page of the release, «Later» puts it off till the next start, «Don’t remind me of this version» keeps silent till the next one. Without a network the program says nothing. To check at any time: «Help → Check for updates…». To switch the check off: «File → Settings… → Appearance → Check for updates at start». None of your data is sent. Since 0.285.0 the window lists what the update brings: the entries of the journal newer than your version, in the language of the program (the whole text – «Show Details»). The latest version is shown on the site too, above the download cards.

### Handbook and periodic table

«Help → Handbook» gathers data needed during work. The field at the top searches the table of the open tab.

- **Units and constants** – conversion of energy (Eh, eV, kcal/mol, kJ/mol, cm⁻¹, K, THz and the wavelength of a photon in nm), length and dipole moment; the fundamental constants of CODATA 2018 – those the program computes with.
- **Solvents** – the dielectric constant ε at 20–25 °C and the name of the solvent in ORCA, Gaussian, xtb and CREST, Psi4, MOPAC. The «?» sign next to the solvent in Sextant opens this table.
- **Frequency scaling factors** – the NIST CCCBDB table by methods and basis sets. From Spectrum («Tools → Frequency scaling factors…») a factor is put into the IR spectrum with the «Apply to the spectrum» button or a double click.
- **Experimental data** – databases of measured spectra, geometries and thermochemistry (NIST WebBook and CCCBDB, ATcT, SDBS, nmrshiftdb2, NIST atomic spectra, COD, PubChem) with a search by the formula of the molecule.
- **Keywords and the cards of methods** (0.249.45). In the editor of the input file of Sextant a right click on a word of ORCA (TightSCF, CPCM, %geom, MaxIter…) gives the item «What is …?» — what the word does and when to put it, with a link to the page of the manual of the program the text was checked against. A method and a basis set in the line show their card: the type, what it is for, the common mistake and (for methods) the dispersion. The same cards are the tooltip of every method and basis set in their menus and of the button of the chosen one.
- **Calculation errors** (0.249.44; also «Help → Handbook → Calculation errors») – the frequent errors of ORCA, Gaussian, Psi4, xtb, MOPAC and other programs: what happened, in which programs, why and what to do, and which repeat the window of a calculation offers with one button. These are the texts the window of a calculation shows when it recognises the error in the output.
- **Character tables** (0.267.0; «Help → Handbook → Character tables») – the character tables of 18 point groups with real characters (C1, Cs, Ci, C2, C2v, C3v, C4v, C2h, D2, D3, D2h, D3h, D2d, D3d, D4h, D6h, Td, Oh; axes, classes and their labels as in Cotton, «Chemical Applications of Group Theory», 3rd ed., appendix IIA – every table compared with the book; σv(xz) for C2v): the classes with their numbers of operations, the characters, the representations x, y, z and the rotations Rx, Ry, Rz transform as, and the group order. In the field «Characters of the representation» type the characters one per class (for example 9 -1 3 1 – the Cartesian coordinates of the atoms of water in C2v); «Calculate» reduces the representation into irreducible ones: Γ = 3A1 + A2 + 3B1 + 2B2. If the numbers do not form a representation (a fractional n), the window says so. Since 0.280.0 there are 41 groups: C3, C4, C5, D4, D5, D6, C5v, C6v, C3h, D5h, D7h, D8h, D4d, D5d, S4, S6, T, Th, O, I, Ih and the linear C∞v, D∞h are added, in Cotton's order. A pair of complex conjugate representations (in C3, C4, C5, S4, S6, C3h, T, Th) is shown as in Cotton, two rows with ε = exp(2πi/n); in the reduction it is one real E with the sum of the characters (as real orbitals carry it): 3 0 0 in C3 gives Γ = A + E. The linear groups have infinitely many classes – the table is given as in the book, without reduction. Where Cotton's printed table differs from the one built from the matrices of the operations, the built one is kept: in Th χ(i) of Tg and Tu is ±3 (±1 in the book), in D8h the columns S₈ and S₈³ and the planes σv, σd. D7h is not in Cotton. Since 0.297.0 there are 49 groups: C6, C7, C8, C4h, C5h, C6h, S8 and D6d are worked out from the structure of the groups (the cyclic ones by the powers of their generator, C_nh as C_n with σh, D6d as the dihedral group of order 24) and checked by the same relations; their classes are in the order of the powers, not always Cotton's.
- **Group frequencies (IR) and NMR shifts** (0.268.0; «Help → Handbook») – the characteristic frequencies of functional groups (O–H, N–H, C–H, C≡N, C=O of various classes, NO₂, C–O, C–Hal and others; cm⁻¹, with the kind of vibration and the intensity) and the chemical shifts of ¹H and ¹³C relative to TMS by environment, after the tables of Lange's Handbook of Chemistry (15th ed., 1999; the table number in the last column, since 0.268.1); the NMR tab also gives the residual signals of deuterated solvents (Fulmer et al., 2010; since 0.268.2 – 12 solvents, all signals of those with several, and the signal of the water dissolved in each, compared with the paper). A number typed into «Find» keeps the rows whose range holds it: 2230 – Si–H, C≡N and internal C≡C, 217.5 – C=O of ketones. These are guides for comparison with a scaled IR spectrum or computed shifts: conjugation, ring strain, hydrogen bonds and the solvent move bands and signals outside the ranges.

«Help → Periodic table» opens the cards of the elements: an animation of the atom, the atomic mass, the isotopes from NIST data, the electron configuration, the Pauling electronegativity and the radii – covalent (Cordero et al., 2008) and van der Waals (Bondi, 1964, completed by Mantina et al., 2009); these are the same tables the program uses to find bonds and contacts. «Colouring» above the transition metals colours the table by the families of elements or by the electronegativity, the covalent or the van der Waals radius: lighter – smaller, darker – larger, grey – no value; the trends along a period and down a group are seen at once.

### The button panel above the model

Above the Compass model there is a row of view buttons, and at the right edge of the field – a column of «Snapshot» and of the buttons for what is overlaid from a calculation. The set of buttons can be changed.

1. Right-click any item or submenu in a menu of the window and choose «Add to the row above the field» or «Add to the column on the right». An item can also simply be dragged from the menu onto the row or the column.
2. The buttons of the row and the column are dragged with the mouse to another place. Dropped between the buttons of a group, a button joins the group; dropped after the last one, it stands behind a new divider.
3. Right-click a button – «Remove from the panel», a move to another place, or «Put the buttons back as they were». The standard buttons can be removed too – they stay in the menu.

The set of buttons is remembered and does not depend on the language of the program. «Compass · Crystal» has its own layout: changes there do not touch the panel of the molecule.

### The background work indicator

When long work goes on behind a window put away – a Sextant calculation while you are in another section, or a conformer search collapsed with the «Collapse» button – an icon appears at the bottom of the left panel above the languages: a compass on a «breathing» blue circle with a swinging needle. When the share of work done is known, a ring fills around it; when not, a comet runs around the circle. The tooltip shows the time.

- A click opens the window of the work without leaving the section. If there are several, the icon shows their number, and a click gives a list.
- When the work ends, the needle stops and a sign appears next to it: a check mark – success, a cross – an error, a dash – the work was stopped. Opening the window removes the sign.
- When you return to Sextant, the calculation window closes by itself, and the progress of the calculation stands in place of the input file.

### Theme, language and tooltips

The theme (light or dark) and the language are shared by all sections, the Atlas included. «Settings → Theme → As in the system» follows the appearance of macOS or Windows and changes with it until a theme is chosen by hand. The program icon in the Dock and the left panel follow the theme.

Questions and dialogs («Save changes?», choosing a file, entering a name) speak the language of the program, buttons «Yes», «No», «Save», «Cancel» included. The file dialogs on macOS are the system's own; their buttons follow the language of macOS.

Tooltips appear only where they tell something new: on icons without a label, on settings fields, on cut text. Icon buttons unfold on hover and show their label. Longer explanations are behind the «?» sign next to a field.

**Atoms in input fields.** Where atom numbers are needed (the plane and line of Spectrum maps, the fragments of charge transfer and CDA, «Select by numbers»), atoms are shown as «H1», «C3–C8». They can be entered either so or by numbers: «1-4, 7», «N1, H2–H4», and a plain «H» means all hydrogen atoms. A symbol that does not match the element of the atom with that number is not accepted – this protects against mixed-up numbers.

**Changing the theme** (0.375.4) is a smooth animation, without a pause.

### Program settings

«File → Settings…» in any section (or the gear icon on the left panel) opens one window for the settings of the whole program. Since 0.365.0 the sections lie on five tabs: «General» (appearance, files, units), «Model», «Pictures and spectra» (with the analysis tables), «Calculations and programs» (with Multiwfn), «Errors and transfer»; each section has an icon at its heading and its own fields. Changes act at once and are kept until the next start. Most sections have a «Defaults» button.

Table: Sections of the «Settings» window

| Section | What is set |
|---|---|
| Appearance | Language; theme – light, dark or as in the system |
| Files | «Add hydrogens to files without H» |
| Bonds and steps | The factor applied to the sum of covalent radii (Cordero 2008, of all elements; of metals too since 0.300.0) for bonds by distance (1.22; «Find bonds again» applies it to the open structure); the order threshold for «Bonds by Mayer bond orders» (0.5); «Optimization and scan steps in one orientation» |
| Model view | The display scheme at start («As last time» or any from the menu); fast drawing of big models – from N atoms |
| Snapshots | The magnification of the «High-resolution snapshot» (×2–×6), transparent background, cropping to the molecule; the pictures folder («Choose…», «Open»), the format of plots (SVG, PDF or PNG), «Ask where to save» |
| Spectra | IR as sticks or a curve, the width of IR and UV-Vis bands, the frequency scaling factor on at once |
| Units | Coordinates in the Compass table (Å or bohr); the ΔE energies of steps, scans, IRC and conformers (kcal/mol, kJ/mol, eV) |
| Analysis tables (CSV) | The column separator («;», «,» or tab) and the decimal mark; a sample line next to them |
| Calculations | The calculations folder, the projects folder, the default conformer search method |
| Programs | Where ORCA, Psi4, xtb, CREST, MOPAC and others were found; «Choose…» the program file and «Find it myself» |
| Multiwfn | The calculation grid (coarse, medium, fine) and the Multiwfn program file |
| Errors | The folder of logs, «Save the report…», «Send to the author…» |
| All settings | «Save to a file…» (JSON, without passwords and keys), «Load from a file…» (for example on another computer), «Reset all settings…» |

> **Tip.** By default the columns of the CSV tables are separated by a semicolon and the fraction of a number by a comma (1,5). Excel and Numbers open such tables with a double click on a computer with Russian settings. If a table is for a program that expects a comma between the columns and a point in the numbers (1.5), choose «,» and a point.

**Small things of «Settings»** (0.375.8). Changes are saved at once and stay after a restart. When the tabs do not fit in the row, scroll buttons appear at its two ends. The list «Conformer search method» is grey until the search for the best conformer before a queue is ticked.

### Files from the Finder and Explorer

- A double click on a `.qcc` project opens it in Azimuth. For CIF, XYZ, MOL, SDF, PDB, the outputs and input files of calculations, Molden and CUBE, Azimuth is offered in «Open With». A structure and a crystal open in Compass, the result of a calculation in Spectrum.
- Files can be dragged onto the window. While they are held over it, the window turns grey and a hint for the section on the screen appears in the middle: in Compass – structure files (XYZ, MOL, SDF, MOL2, PDB, CIF, Molden, QCC), in Sextant – input files or structures, in Spectrum – calculation files.

### Errors and the report for the author

When something breaks, the program does not keep silent: the error is written into the log, and a window says «Something went wrong» (the program goes on working) and offers «Save the report…». If the program closed after a crash, it offers to save the report at the next start.

The report is one `.zip` archive: the logs of errors, crashes and starts, the versions of Azimuth, Python, Qt, NumPy, VTK, information on the system and the settings without passwords. The **«Send to the author…»** button (in the error window, in the question after a crash and in «Settings → Errors») saves the report on the desktop and opens in the mail program a letter to contact@azimuth-chem.com with the version, the system and the last error. You only need to drag the report file into the letter and add what you were doing. The same – «Help → Error report…».

### Pictures of states

Since 0.247.0 the windows of the program show small pictures in thin lines instead of Quail: a running, finished, stopped and failed calculation, the questions before quitting, deleting and replacing, errors, no connection to the server, a program not found, the input file check, empty fields and tabs. A gold mark on a picture is a state, a red-orange one an error. An empty Compass field itself tells how to begin: build a molecule or open a file, and in the Crystal – open a CIF or an example. Quail stays in the Atlas on the site: she leads the demonstrations of the topics.

## Atlas

The Atlas is an interactive textbook of theory: 56 topics in 13 sections, from the postulates of quantum mechanics and the hydrogen atom to DFT, perturbation theory, solvation, the choice of method, NMR, conformers, heavy elements, crystals, Walsh diagrams and machine learning in quantum chemistry. The numbers on the pages are computed right in the browser (Python on the page) – without calculation programs and without a server.

### How to open the Atlas

The Atlas lives on a site: the main address is [www.azimuth-chem.com](https://www.azimuth-chem.com/?lang=en), a mirror for Russia is [ru.azimuth-chem.com/atlas](https://ru.azimuth-chem.com/atlas/?lang=ru). The «Atlas» item on the left panel and its card on the home page open it in the browser in the theme of the program (light or dark): in Russian on the mirror, in English and Chinese at the main address. The language of an Atlas opened from the program is the language of the program; the theme and the language on the site are switched in its left panel.

> **Tip.** To read the Atlas without the internet (for example in a classroom without a network), click «Save the Atlas for offline work» in the left panel of the site.

### Sections of the Atlas

Basics of quantum mechanics · The molecule and the nuclei · Symmetry · Crystals · Many-electron functions · Hartree–Fock · Correlation · Density and DFT · Choosing the method and basis set · MOs and reactions · Thermochemistry and kinetics · Properties and spectra · Dynamics and machine learning. A section has from two to six topics. «Point groups» includes the reduction of representations and SALCs, «SCF iterations» – Koopmans' theorem, «The Hückel method» – reactivity indices, Fukui functions and semiempirical methods.

### The page of a topic

- **«What to understand»** and **the limits of the model** – at the beginning of the page: what you will learn and where the model stops working.
- **Sections with sliders, buttons and plots.** Change the parameters and watch how the result changes. Key concepts are highlighted, formulas are in the text; the caption under a plot explains what it shows.
- **Demonstration** – the «▶ Demonstration» button at the bottom right. A step-by-step show: Quail presses the buttons herself and explains what is seen. The `←` `→` arrows turn the steps, `Esc` ends the show. The animations of a topic run only while the topic is open – on another topic they stop and later go on from the same place.
- **Check your knowledge** – exercises at the end of the page: do something on the page and choose one answer of four. The answer is checked at once, and a wrong one hints where to look.
- **Glossary** – terms underlined with dots (there are 132). Hover or click – a definition appears with a link to the topic that explains the term.
- **«Open in Compass»** – on pages with molecules: the buttons with the names of molecules open them in the program (on a computer where Azimuth is installed).
- **What next** – a question at the end of the page that leads to the next topic.

### How to find a topic

1. The home page of the Atlas has all topics grouped by sections – click a topic.
2. Or click the magnifier icon (or press `/`) and start typing: the search covers titles, key concepts, section headings and exercises. The cross in the field clears what was typed, and closes the search when the field is empty.
3. The tabs under the header switch the topics of one section; the ‹ › arrows at the right of the topic row turn all topics in order. The `←` and `→` keys do the same, and `↑` and `↓` scroll the topic.
4. The «Continue» line at the beginning of the Atlas overview returns to the last topic opened, and «Where to start» offers the first topics.

Every time the Atlas home page opens, Quail tells a textbook fact on one of the topics – the «Psst, did you know?» corner (129 facts, three per topic). «Open the topic» goes to it, «One more fact» shows another, «Hide» removes the card until the next start.

### How to work through a topic

1. Read «What to understand».
2. Start the «▶ Demonstration».
3. Move the sliders yourself: each block answers one question.
4. Answer the «Check your knowledge» exercises.
5. Open the molecule of the topic in Compass and calculate it in Sextant – compare with what the Atlas showed.

### The Atlas in class

**Presentation mode** (a button on the topic page) enlarges fonts and plots for a projector. The demonstration of a topic suits a lecture: the steps are turned with the arrows like slides.

In this manual many sections end with «Theory – in the Atlas» links: they lead to the topics that explain what exactly the program computes.

## Compass · Molecule

Compass is the section for building, editing and viewing molecules. Here the result of a calculation is laid onto the 3D model as well: optimization steps, vibrations, charges, orbitals and electron density surfaces.

### The Compass window

![The «Compass · Molecule» window](img/compass-en.jpg)

- **Structure tabs** above the model. The result of a calculation (optimization steps, a scan, an IRC or NEB path, XYZ frames) opens in a tab of its own, the molecule stays in its tab; if the open tab is empty, the result takes it.
- **The tool panel** on the left: building modes and tools – the element, the bond order, «Bond», «Break», «Delete», «Add hydrogens», «Tidy the geometry».
- **Modes above the model**: «View and select» (the arrow – rotate the model and select atoms; the structure does not change), «Edit the structure» (the pencil – atoms, fragments, molecules) and «Move atoms». The button of the active mode is pressed.
- **Buttons above the model**: the view (centre, isometric or perspective, axes, «Best view»), atom labels, optimization constraints (the lock), the chevron of the view panel.
- **The column at the right edge of the field**: «Snapshot» and below it what is overlaid from a calculation – «Atoms», «Bonds», «Dipole and forces» and the eraser «Remove everything overlaid from the model».
- **Under the model** – the summary (the formula and the number of atoms), the name button (IUPAC), the symmetry button and «To the calculation settings».
- **The «Coordinates» tab** – the table of coordinates (ångströms or bohrs), the format and copying. `Delete` deletes the atoms of the selected rows.

The Compass menus: «File» (open, save, picture), «Edit» (selection, atoms, bonds, geometry, coordinate system), «Build» (the two-dimensional editor, «Make 3D», a peptide, a coordination centre, a nanotube, the solvent, protons and tautomers), «View» (projection, camera, axes, labels, measurements on the model, protein ribbons), «Display» (model, bonds, schemes), «Tools» (symmetry, stereochemistry, moments of inertia, statistics of atoms and bonds, mass, fragments, comparison of structures), «Calculation», «Project» and «Server».

### Building a molecule

1. «File → New molecule» (`Ctrl+N`) or «+» above the model. If a project is open, an empty «New molecule» row appears in its list of molecules; with the first atom it becomes a molecule of the project.
2. Turn on the «Edit the structure» mode (the pencil). Choose an element on the panel and click the field – an atom appears; a click on an atom attaches a new one to it.
3. To place a group, choose a fragment (methyl, phenyl, carbonyl, rings…) and click the field, an atom or a hydrogen – the fragment takes its place.
4. «Add hydrogens» adds the missing H atoms, «Tidy the geometry» arranges the atoms by the VSEPR rules.

A ready molecule can be taken from the library – «File → Examples» (106 molecules in 7 sections) – or built from SMILES: «File → Molecule from SMILES…», for example `CC(=O)O` for acetic acid.

**Building switches** (icons in the pencil menu and in «Edit → Atoms, fragments and molecules»):

- **«Add hydrogens while building»** (off by default) – an atom placed on an empty field comes with its hydrogens at once (C → CH₄), a click on a saturated atom removes a hydrogen to make room for the new bond, and new atoms are filled with hydrogens by valence.
- **«Tidy while building»** («Edit → Geometry», on by default) – a new atom or group takes its VSEPR place at once, a chain is stretched into a zigzag, and the part of the molecule already drawn does not move.
- **«Tidy with UFF»** – while building, new atoms are aligned by the UFF force field instead of the simple VSEPR field.
- **«Tidy with MMFF94 (RDKit)»** (0.326.0) – the same with the MMFF94 force field of RDKit, more accurate than UFF for organic molecules. It needs a Python with RDKit: «Optimize (MMFF94, RDKit)» finds it; without one the simple field tidies, and the program says so. RDKit is started once (the first atom takes about a second) and answers at once after that. One of the two items or neither can be on. There is no GAFF on the fly: its AM1-BCC charges take a semi-empirical calculation of about a second at every step; GAFF2 is in the GROMACS molecular dynamics.

**«Tidy the geometry»** – a simple force field for the whole molecule or the selection: bond lengths, VSEPR angles, planar multiple bonds and aromatic rings, repulsion of atoms and torsion terms (bonds between tetrahedral atoms become staggered). It gives a neat starting structure, not an optimized one: its energy is arbitrary and cannot be used to compare conformers.

### Opening and saving

**Open** – «File → Open…» (`Ctrl+O`) or drag a file onto the window. Compass reads XYZ, Azimuth projects (`.qcc`), Molfile and SDF, MOL2, PDB and PDBx/mmCIF, ChemDraw XML (`.cdxml`), ORCA and Gaussian input files, the outputs of calculations, Molden and fchk files (the full list is in Appendix A). A CIF of a crystal opens in «Compass · Crystal», the result of a calculation – as steps in Compass or in Spectrum.

- An SDF with several molecules opens as a set of structures (the «Structures» panel), a PDB with several models (MODEL … ENDMDL, for example molecular dynamics frames) – as steps in the result panel.
- **Residues and chains of a PDB** (0.328.0). For a structure from a PDB file Compass keeps the atom name, the residue, its number, the chain and HETATM; they survive edits and optimizations and are saved in the project and in a PDB written. A right click on an atom names it («C2 · A:Thr1 CA») and offers «Select residue A:Thr1» and «Select chain A». «Edit → Selection → Select whole residues» completes the selected atoms to their residues. Entries of the PDB in the PDBx/mmCIF format (`.cif`, `.mmcif`; the PDB gives every entry so, and large ones only so) open the same way (0.346.0): the `_atom_site` atoms of the first model (an NMR ensemble as steps), the names, residues and chains of the authors (auth_*, as in the PDB file of the same entry), of alternative positions the first one. A `.cif` with fractional coordinates still opens as a crystal.
- **Select by rule…** («Edit → Selection», `Ctrl+Shift+F`) – a selection by a rule, as in PyMOL: `chain A and resi 10-50`, `within 5 of ligand`, `byres within 4 of ligand`, `backbone`, `sidechain`, `protein`, `water`, `ions`, `ligand`, `resn HOH`, `name CA`, `elem Fe`, `index 1-20`, `hydrogens`, `metals`, `selected`; `and`, `or` (and a comma), `not`, brackets; `resn ALA+GLY`. The same rules can be written in Russian. The window shows how many atoms and residues the rule selects while it is typed; the first button replaces the selection, «Add to selection» adds to it. The last rules are remembered. For a structure not from a PDB file the elements, numbers, distances and `selected` work.
- Molecular dynamics trajectories of GROMACS (`.gro`, frames with the time «t=») and LAMMPS (a text dump `.lammpstrj` or `.dump`: coordinates x y z, xu or scaled xs) open as steps in the result panel, like an optimization: play, measure, take a frame. A `.gro` writes no chains – Compass finds them by the backbone (0.346.0): residues of a protein joined by a peptide bond C–N shorter than 2 Å, or of a nucleic acid joined by O3′–P, make one chain A, B, …; water, ions and ligands get no chain. The element in `.gro` comes from the atom name (OW – O, HW1 – H, the ions NA, CL, K, CA… – by the residue name); in a LAMMPS dump from the column element (`dump_modify … element …`), without it the atoms are shown as X: LAMMPS types are not elements. The message after opening says how many frames and atoms there are and what time they cover. Binary DCD trajectories (CHARMM, NAMD, OpenMM, LAMMPS `dump dcd`) open the same way; a DCD has no elements – they come from a PSF, PDB or GRO file of the same system next to it (in a PSF the element is told by the name and mass of the atom): of the same name, or if there is none, the only one with the same number of atoms. The cell of every frame and the time (from the time step of the header) are taken from the DCD. The binary trajectories of GROMACS – the compressed `.xtc` (coordinates to 0.001 nm, the usual output of `gmx mdrun`) and the full `.trr` (0.315.0) – open the same way: the atoms from a `.gro` or `.pdb` beside, the cell and the time from every frame; `.trr` frames with only velocities or forces are skipped.
  «Calculation → Calculation steps → RDF and MSD of the trajectory…» draws for such a trajectory the radial distribution function g(r) of a pair of elements A–B (with the box of every frame, by the minimum image; up to half the smallest side of the box) and gives the position of the first peak and the number of atoms B in the first shell – up to the first minimum of g(r); «MSD of atoms A» gives the mean square displacement (the trajectory unwrapped through the walls of the box) and the self-diffusion coefficient D from the slope of the second half of the curve: MSD = 6Dτ, for GROMACS also in cm²/s. The data are saved as CSV, the plot as a picture. A molecule in vacuum (xtb, ORCA) has no box – RDF and MSD are not computed.
- If the name line of an SDF record is empty (as RDKit and many databases write it), the name is taken from its data fields – `<Name>`, `<Title>`, `<PUBCHEM_IUPAC_NAME>`, `<chembl_id>`.
- From ChemDraw XML the atoms and bonds of the fragments of the first page are taken, with bond orders, formal charges and the caption of the drawing. The flat drawing is converted into ångströms, hydrogens are added, «Make 3D» gives the volume. Expand abbreviations (Ph, OMe…) in ChemDraw; save a binary `.cdx` there as `.cdxml`.

**Large structures** (0.332.0, 0.335.0). Compass opens structures of up to 600 000 atoms – a protein in water, a box of solvent from GROMACS (the limit was 2000; the builders – a block of cells and a shell of a crystal, a nanotube, 3D from SMILES – are still limited to 2000 atoms). From 30 000 atoms the model is drawn simplified: bonds as lines in the colours of their atoms, atoms without bonds as dots, no labels and no hydrogen bonds; a note in the corner of the field says so. Measured on a Mac (a box of water): 10 thousand atoms – opened in 0.5 s, turned at 0.13 s a frame; 50 thousand – 2 s and 0.1 s; 200 thousand – 4 s and 0.5 s, about 0.9 GB of memory; 500 thousand – 14 s and 1.1 s, about 2 GB. Above 50 000 atoms the table of coordinates is not filled (it is grey, its tooltip says why): the structure is edited on the model, the coordinates are saved as a file. A selection by rule («within 5 of ligand») on 200 thousand atoms takes 0.2 s. Quantum-chemical calculations of such systems are of course not set up – this is for viewing, selecting and preparing (cutting out the pocket of a protein, a ligand with the water around it).

**Files without hydrogens.** If an opened file has not a single H atom, Compass adds them by valence (C – 4, N – 3, O – 2, halogens – 1) and says how many it added. `Ctrl+Z` returns the file as it was. Double and triple bonds written in the file (MOL/SDF, MOL2, PDB CONECT) are taken into account; in XYZ the bond order is found from the length. A file with at least one H is not changed. To turn the completion off: «File → Add hydrogens to files without H».

> **Warning.** An ion or a radical without H gets the hydrogens of a neutral molecule – check the charge and the multiplicity before the calculation.

**Save.**

- «File → Save project…» – the molecule together with the calculation settings.
- «File → Export» – XYZ in ångströms or another format.
- The «Snapshot» button at the model – PNG (×1 and ×3; the magnification is in «Settings → Snapshots», a transparent background optional), a GIF of rotation and a GIF of optimization steps, vector SVG and PDF (0.308.0): atoms are circles with a highlight, bonds are strips shaded across, all made of lines and gradients, so the picture stays sharp at any magnification and can be edited in Illustrator or Inkscape. The submenu «Model as an image (as on screen)» saves SVG and PDF the old way: atoms and bonds as the renderer's image (exact sphere intersections, soft shadows), labels as vectors. «File → Export → Save picture → POV-Ray scene…» writes the model as it is seen now (the turn, the colours and sizes of the atoms, the bonds, the cell of a crystal) as a scene for the free program POV-Ray (povray.org): there a picture with shadows and highlights – «for a cover» – is rendered at any size with `povray +W2400 +H1800 +A scene.pov`.
- **The pictures folder** (0.309.0). Snapshots of the model and pictures of plots («Save picture…» of IR, UV-Vis, maps, bands, NCI and other windows) go straight, without a save window, into «Documents/Azimuth/Pictures» under their name (a repeat gets the time added), and a message at the bottom of the window says where. «Open the pictures folder» is at the end of the menu of the «Snapshot» button. In «Settings → Snapshots» you can choose another folder, the format of plots (vector SVG by default; PDF or PNG) and turn on «Ask where to save» – then the save window opens every time, as before. An export that also offers a CSV table still asks, but its window opens in the pictures folder.
- «File → Export → Model for 3D printing…» – what is on the screen as balls and sticks: STL in one colour for any printer or VRML in the colours of the elements. The scale is millimetres per ångström (10 by default: water is about 2.5 cm); bonds are not thinner than the thickness set, so that they do not break.

### Projects

A project gathers the molecules of one piece of work and all their calculations in one folder: the list of molecules, their structures, charges, settings and calculation attempts. A project appears when a set of molecules is opened (an SDF, several files) or when saving.

- **The project folder** – «Documents/Azimuth/Проекты/<name>»: `project.qcc` (the pointer), `project.sqlite` (molecules, settings and calculation history) and the calculation folders of the molecules. Every change is written into the database completely or not at all.
- **The «Project» menu** gathers the actions with a project: a new and an open project, the list of molecules, adding and removing molecules, bringing removed ones back, single or batch mode, the history and the files of the project.
- **Removing molecules.** In the list of molecules of the project choose one or several (`Shift`, `Ctrl`) and press `Delete` or right-click – «Remove from project…». The check box «Also delete the files of their calculations» deletes their folders too – irreversibly. Without it the files stay, and the molecules come back with `Ctrl+Z` in the list or «Restore removed».
- **The optimized geometry** after a converged optimization (or transition state search) becomes the structure of the project's molecule, so that a chain such as MOPAC → ORCA → QTAIM goes on without carrying anything by hand. The previous structure stays in the input of the attempt and in the undo history.
- **A result for earlier data.** If the geometry, charge, multiplicity, method or program of a molecule was changed after its calculation, its row in the list is marked «≠», and the tooltip names what changed. The result is not recomputed: it remains the result of its own calculation.
- **Reaction and equilibrium constant** (0.350.0). Right-click a molecule in the project list – «Role in the reaction» (reactant, transition state, product) and «Coefficient…». «Project → ΔG of the reaction…» builds the reaction diagram from them. «Project → Equilibrium constant…» makes the equation «reactants ⇌ products» (transition states are left out) and from the current results of the molecules computes ΔE, ΔE₀, ΔH°, −TΔS°, ΔG° and lg K = −ΔG°/(RT ln 10). It needs «Optimization + frequencies» calculations with one method, basis set and solvent. The standard state is a 1 mol/L solution (+1.89 kcal/mol to G of each species at 298 K) or a 1 atm gas; water as the solvent is the pure liquid, its G gets RT ln 55.34 more and it does not enter K. Grimme's quasi-RRHO (on by default) softens the contribution of low frequencies. The window checks the balance of atoms and charge, imaginary frequencies and differing levels of theory; for a bare metal ion in a continuum it suggests ligand exchange with the aqua complex. The «Experiment» field compares with a measured lg K; «Table over temperature» – from 250 to 400 K, «Save CSV…». 1 kcal/mol in ΔG° is 0.73 units of lg K, so an absolute constant is reliable to 1–2 units.
- **Reaction from an equation** (0.351.0). «Project → Reaction from an equation…»: write the equation – «2 NO2 ⇌ N2O4», «CH3COOH + H2O ⇌ CH3COO- + H3O+». Each species is looked for in the project by name or formula; what is missing is built from the «Structure» column: a molecule of «File → Examples» (by name or formula), a SMILES or a PubChem name (needs the network). A formula such as CO is first looked up as a name, because the SMILES «CO» is methanol; when in doubt write a SMILES ([C-]#[O+], [N](=O)=O) – the row is built again. The «Found» column shows the formula, the charge (from the [brackets] of a SMILES or from the notation Sr2+, CH3COO-) and the multiplicity. «Add to the project and mark for calculation» adds the missing molecules, sets the roles and coefficients (the others lose their role; fractional coefficients are multiplied to whole numbers – K is then raised to the same power) and turns on the batch mode with ticks on the species without a result. Choose one method for all in Sextant – «Optimization + frequencies» – and run the queue on the computer or on a server; then «Equilibrium constant…».
- **A metal ion in solution and a reference reaction** (0.352.0). A bare metal ion in a continuum solvent (CPCM, SMD) gives a solvation energy error of tens of kcal/mol. So «Reaction from an equation…» has the button «Metal ion → aqua complex»: Sr2+ + L ⇌ SrL2+ becomes [Sr(H2O)6]2+ + L ⇌ SrL2+ + 6 H2O (ligand exchange). The aqua complex with 4–7 water molecules is built by «Coordination centre»: an ideal polyhedron, M–O lengths from covalent radii – it must be optimized. If water remains in the complex with the ligand, write it into the name and formula of the complex and reduce the number of H2O on the right. In «Equilibrium constant…» the field «Reference reaction, lg K» takes the calculated and the experimental lg K of a similar reaction computed with the same method (the same ion with a related ligand): their difference is subtracted, and the systematic errors of the method and of the solvent model largely cancel.
- **How accurate lg K is** (0.352.0). Gas-phase equilibria, B3LYP-D3BJ/def2-TZVP, against the NIST-JANAF tables (298 K, 1 bar):

| Reaction | lg K, calculated | lg K, experiment |
|---|---|---|
| N2 + 3 H2 ⇌ 2 NH3 | 4.76 | 5.73 |
| CH4 + H2O ⇌ CO + 3 H2 | −23.25 | −24.91 |
| 2 NO2 ⇌ N2O4 | 0.01 | 0.83 |
| CO + H2O ⇌ CO2 + H2 | 11.18 | 5.02 |
| 2 SO2 + O2 ⇌ 2 SO3 | 19.19 | 24.84 |
| 2 H2 + O2 ⇌ 2 H2O | 69.20 | 80.09 |

Where the bonds do not change drastically, the error is 1–2 units of lg K (1–2.5 kcal/mol in ΔG°). B3LYP describes reactions with O2 and CO2 worse by tens of kJ/mol – a known weakness of the functional, not of the program; they need a more accurate method (DLPNO-CCSD(T) on the DFT geometry) or a reference reaction. The calculation files are in `tests/data/equilibrium`.

- **«Calculation folder»** in the right-click menu of the list opens the folder of the current result of the molecule or of its last attempt.
- **«Save all structures»** writes all molecules of the project into one XYZ or SDF file.
- **A project from calculations.** «File → Project from calculations…» gathers into a project the calculations made outside Azimuth from a chosen folder: the outputs of ORCA, Gaussian, Psi4, xtb, MOPAC, GAMESS, NWChem and Q-Chem together with their files. One molecule calculated in different ways becomes one molecule of the project with the history of these calculations.
- **Draft.** A molecule drawn on an empty tab and not saved to a file becomes a draft in the «Проекты» folder when the program closes (or when you go to another tab); the draft is named after its molecule at once. The same happens before its first calculation, a search of conformers and «Save»: the calculation goes into the folder of the draft and stays in the project when it is saved. In «Continue» and in «Recent files» it is marked «· draft»; «Save» asks for the name of the project.
- **A file opened just to look at it** gets a project tab, but its folder stays in «Проекты» only if the project changed (the molecule was edited, calculated, or the project was saved under a name).
- **One project in two windows.** Only the first window writes into the project; the second shows it «read-only».

> **Warning.** Do not copy `project.sqlite` apart from the project folder. To get a copy, use «Save as…» or copy the whole project folder while the program is closed.

### Viewing, selecting and measuring

- **Rotate** – drag with the mouse, **zoom** – the wheel, **pan** – the arrow buttons. On a trackpad: a drag rotates, two fingers move, a pinch zooms.
- **Select** – click an atom; with a frame – drag with `Shift`. «Edit → Selection»: all, invert, by element, one step wider (`Ctrl+]`), the whole molecule (`Ctrl+Shift+]`), by numbers and by a range of coordinates.
- **Measurements.** Select 2, 3 or 4 atoms – the length, the bond angle or the dihedral angle appears under the model. «View → Measurements on the model» labels all bond lengths and bond angles; the ruler pins chosen distances and angles on the model. When no atom is selected and there are pinned measurements, the ruler icon shows a small cross: pressing it removes them all from the model (0.244.0). «Measurement style…» sets the text size and the number of digits.
- **Standard view** («View → Standard view»): along the x, y, z axes, along the selected bond or straight onto the plane of three selected atoms. «Rotation centre – selected atoms» rotates and zooms the model around them. «Camera → Camera position…» sets the angles and the scale as numbers – one viewpoint for several structures.
- **Model** («Display»): balls and sticks, sticks, space-filling; «Van der Waals spheres» – translucent spheres of Bondi radii.
- **Atom labels**: element, number, «Element and number · C1», «Number within the element · C1, H1», bond numbers and orders, labels of the selected atoms only; the size – «Label style…».
- **Custom labels** (the tag button next to «1», «H», «H1»): select atoms, press it and type a label; «#» becomes the number in the order of selection. The labels follow the atoms when editing and are kept in the project. In a PDB with residues (a protein, DNA) the residues are labelled by themselves.
- **Hide atoms**: the selected ones, dummy atoms X; «Show all atoms» brings them back. Hidden atoms stay in the structure and in the calculation.
- **Protein ribbons** («View → Protein ribbon»): α-helices – red ribbons, β-sheets – yellow arrows, the rest – a grey tube; the atoms of the chains are hidden, ligands and water stay.
- **The ghost atom X** (in the periodic table under the lanthanides, or X in the coordinate table) – a point without nucleus and electrons for a Z-matrix, the centre of a ring or an axis; it does not go into the input files of Sextant.

**Vectors and planes** («Edit → Vectors and planes»): «Vector between selected atoms», «Normal to the plane of selected atoms» (a 1.5 Å arrow from the centre of the mean plane) and «Plane through selected atoms» – a translucent sheet. Each object on the model has its own number. «Angles between vectors and planes…» gives the angle of every pair. «Vectors and planes as text…» – a line per object («vector 1 2», «normal 1-6», «plane C1–C6»); the list can be edited and applied. «Remove vectors and planes» removes them. «Geometry → Planes of groups of atoms…» – the mean plane of a group (for example the ring C1–C6) and the deviations of the atoms from it; for two groups – the angle between the planes, the distance between the centres and the offset (π-stacking).

### Editing the geometry

- **Undo and redo** – `Ctrl+Z` and `Ctrl+Shift+Z`.
- **Bonds.** Select two atoms and press «Bond» or «Break» (or `Ctrl+B`); the bond order is on the panel. A right-click on a bond gives single, double, triple, aromatic, partial (dashed) and «Bond colour…».
- **Moving atoms.** In the «Move atoms» mode drag an atom with the mouse. Next to it – what else can be dragged: a fragment around an anchor atom; rotation about a bond (select two bonded atoms and drag an atom of one side); the whole molecule; an unbranched chain; the selection.
- **Rotation about a bond** («Edit → Geometry → Rotate about a bond…» or right-click a bond): the exact dihedral angle with a field and a slider, a turn by a given angle, a sweep with a given step (the frames go to the steps panel or to an XYZ file). The closest contact of the two sides is shown. Ring bonds do not rotate.
- **Delete a molecule.** If there are several molecules on the model, right-click an atom – «Delete the molecule (N atoms)».
- **Two-dimensional editor of formulas…** («Build», 0.341.0) – a skeletal formula on the plane, as in ChemDraw or MarvinSketch. A click on an empty place puts an atom of the element chosen (carbon by default), a drag from an atom draws a bond (its angles are multiples of 30°, so a chain goes as a zig-zag), a click on a bond sets its order and, when the same order is pressed again, cycles single → double → triple → aromatic; the templates put a ring (of three to seven atoms, benzene with aromatic bonds) where the click is, at an atom (spiro or hanging) or on a bond (fused). The hydrogens of a carbon are not drawn – that is what a skeletal formula is – and on every other atom they are counted by its valence and charge and written in its label (OH, NH, NH₂); «Charge +» and «Charge −» set a charge, and the label follows it (N⁺ takes four bonds). The «wedge» and the «hash» mark a stereocentre. The wheel of the mouse changes the scale, «Undo» takes back the last steps, «Clear» the whole drawing. The structure of the tab is laid out on the plane when the window opens: the rings as regular polygons (fused ones reflected over the shared bond, spiro turned about the shared atom), the chains as a zig-zag of 120°, and the bonds that crossed turned to their other side; a triple bond and an allene are straightened to 180°. A bridged system (norbornane, adamantane, camphor, quinuclidine, cubane) is drawn in perspective, as in ChemDraw (0.347.0): its own 3D shape is projected, with its substituents, on the plane where its atoms crowd least and its bonds cross least, and the rest of the molecule grows from it. «From the tab» takes the structure of the tab shown now into the editor (the drawing before it comes back with «Undo»), and «To a new tab» opens the drawing in a new tab as a flat structure with its hydrogens completed: «Make 3D (RDKit)…» or an optimization raises it into 3D. «Save the picture…» gives an SVG, a PDF or a PNG on white – for a paper or a handout. «Save CDXML…» writes the drawing in the format of ChemDraw (ChemDraw, MarvinSketch and RDKit read it), «Open CDXML…» takes a drawing of ChemDraw into the editor; the wedges and hashes are kept both ways (0.345.0). A wedge and a hash reach 3D too: in the new tab the substituent on a wedge stands above the plane, on a hash below it, the hydrogen of the centre on the other side, so that R/S («Tools → Stereochemistry»), an optimization and «Make 3D (RDKit)…» get the configuration drawn. The other way, «From the tab» puts a wedge at every stereocentre of a 3D structure itself and checks that the drawing gives the same R/S (and the r/s of pseudo-asymmetric centres).
- **Scheme of a reaction…** («Tools», 0.342.0) – several formulas with arrows and the conditions over them, as a scheme in a paper. «From the tabs of the project» puts the structures of every tab in a row and joins them with arrows (each laid out on the plane, its caption the name of the tab); «A formula of a tab» adds one, «An empty formula» a clean place that the two-dimensional editor draws. The arrows: of a reaction (the labels over and under it — the reagent, the solvent, the temperature), an equilibrium (two against each other), a retrosynthesis (a double one) and the arrows of a mechanism — curved: «a pair of electrons» with a full head, «a single electron» with a fishhook, as a homolysis is written. The piece chosen is moved with the mouse, the labels typed in the fields of the window, «Delete» takes it away, the wheel of the mouse and «Fit» change the scale. «Save the picture…» gives an SVG, a PDF or a PNG on white. «Save the scheme…» writes the scheme itself as an .azscheme file (the formulas with their wedges, the arrows, the labels), and «Open a scheme…» brings it back for editing (0.345.0). The energy profile of a reaction is another thing: it is in Spectrum («Tools → Reaction diagram…»).
- **Z-matrix editor** («Edit → Geometry → Z-matrix editor…»): lengths, angles and dihedrals as numbers; the model changes at once.
- **Move and rotate…** – the selected atoms are rotated by an angle about the X, Y, Z axis or an axis through two atoms and shifted by a vector. **Reflect** – in the XY, XZ or YZ plane.
- **Coordinate frame** («Edit → Coordinate frame») – the coordinates of the structure in another frame, the molecule itself unchanged: «Origin at the selected atom» (the orientation kept); «Axes on three selected atoms» – the first atom at the origin, the X axis towards the second, the third in the XY plane (as in a Z-matrix); «Two selected atoms along the X (Y, Z) axis» – the first at the origin, the second on the positive half-axis by the smallest turn; «Turn to the principal axes of inertia» – the origin at the centre of mass, the axes along the principal axes A, B, C; «Invert coordinates (r → −r)» – the inversion through the origin (for a chiral molecule, its enantiomer); «Small random displacement of atoms» – every atom moved by up to 0.01 Å along each axis, so that an optimization leaves a symmetric saddle point. The selection is in «Edit → Selection»: all, by element, by numbers, by a condition, in a range of coordinates, a whole molecule or residue, «Expand selection by one step» (`Ctrl+]`), «Invert the selection» (all the atoms not selected become selected) and «Clear the selection». «View → Where the axes are» puts the X, Y, Z triad in the corner of the field, at the origin or at the centre of the molecule; «Display → Bond display → Single color» draws the bonds in one colour instead of the colours of the atoms. «File → Export → Save several files» writes all the structures of the project into one SDF, one XYZ, each into its own XYZ, or each as a PNG picture.
- **All bonds at once**: «Edit → Bonds → Remove all bonds»; «Find bonds again» builds them by distances.
- **Copying**: «Edit → Copy and paste» – atoms, coordinates and «Copy SMILES».
- **Atom order**: «Selected atoms first» (select atoms by clicks in the order wanted – they get the numbers 1, 2, 3…) and «Hydrogens after their atoms».
- **Symmetrise** («Edit → Geometry») fits the structure to the point group found; the second action also turns it into the standard orientation.
- **Optimise (UFF)** – the selected atoms or the whole molecule down to the minimum of the universal force field (Rappé et al., 1992; the parameters as in RDKit). The status line shows the energy before and after and its terms. The structure needs its hydrogens. For big molecules – «Calculation → Quick xtb calculation → GFN-FF optimization».
- **Optimize (MMFF94, RDKit)** – the selected atoms (the others stay in place) or the whole molecule to a minimum of MMFF94 (Halgren, 1996) – the Merck force field for organic and drug-like molecules: their conformations and hydrogen bonds come out better than in UFF; it has no metals – then the window says MMFF94 does not apply to the structure. RDKit computes it – the same Python as for «Make 3D (RDKit)…»; the bond orders and formal charges are taken from the structure. The energy before and after is in the status line; «Undo» returns the previous geometry.
- **Build a peptide…** – the sequence in one-letter codes (up to 30 residues) and the conformation: α-helix (φ −57°, ψ −47°), β-sheet (−139°, +135°) or an extended chain. All amino acids are L, the ends are NH₂ and COOH.
- **Coordination centre…** – the metal, the oxidation state, the geometry (from linear to pentagonal bipyramid) and the ligands: one for all positions, a comma-separated list or «4 Cl, 2 NH3». Ligands: H2O, NH3, PH3, OH, CO, CN, F, Cl, Br, I, H. The M–L length is the sum of covalent radii (Cordero, 2008); the charge of the complex and the lowest multiplicity are put into the fields of the tab.
- **Nanotube…** – a single-walled carbon nanotube by its indices (n, m), 3 ≤ n ≤ 30, 0 ≤ m ≤ n, and the number of periods along the axis. The window gives at once the type ((n, n) – armchair, (n, 0) – zigzag, the rest chiral), the diameter D = a√(n² + nm + m²)/π, the period T, the number of atoms in a period, the chiral angle and whether it is a metal or a semiconductor (a metal when n − m is a multiple of 3, in the simple zone-folding picture). The open tube lies along z; edge atoms with one neighbour are removed, and atoms with two neighbours get hydrogens (C–H 1.09 Å). «Periodic – open as a crystal» opens the cell of the tube (P 1, 10 Å of vacuum around it) in «Compass · Crystal» – for Quantum ESPRESSO and CP2K. C–C is 1.42 Å, a little shorter after rolling; the geometry is worth optimizing.

> **Note.** Set a high-spin state of a coordination compound in Sextant yourself: the program puts the lowest multiplicity.

### Name and symmetry

- **The symmetry button** under the model (bottom right) finds the point group with a tolerance that can be changed; a second press symmetrises the structure. The group is found for one molecule of up to 150 atoms. The same is in «Tools»: «Find the point group», «Symmetrise», «Symmetrise and turn to the standard orientation».
- **The name button** (IUPAC) gives the name by the IUPAC rules (acyclic and monocyclic compounds with C, H, N, O and halogens, in three languages) or from the program's dictionary. If no rule applies, Compass asks PubChem (the internet is needed; the name is in English).

Theory – in the Atlas: [«Point groups»](https://www.azimuth-chem.com/atlas/?lang=en#sym).

### Custom fragments and molecules

**Fragment.**

1. Select a group of atoms together with the atom by which it attaches (for example CF₃ and the carbon).
2. «Edit → Atoms, fragments and molecules → Save the selection as a fragment…» and give it a name.
3. The fragment appears in «My fragments» and is placed like the built-in ones. The same place has deletion, export and import as a JSON file (to carry fragments to another computer).

**Molecule.**

1. Right-click an atom – «Save the molecule to «My molecules»…» (all atoms connected to this one are saved). Or the same item in the «Molecule» menu of the building mode: the selected atoms, without a selection – the whole structure.
2. The molecule appears in «File → My molecules» and in the «Molecule» menu when building (it is placed with a click on the field next to the others). The same place has «Delete my molecule».

### Structure check, solvent, protons and isotopes

- **«Tools → Check the structure…»** before a calculation compares the charge and the multiplicity with the number of electrons and looks for atoms too close to each other, atoms with too many neighbours, a neutral N with four bonds and an O with three, unfilled valences and disconnected parts. The remarks come as a list (✕ – the program will not accept it, ! – looks like a mistake, · – check your intention), their atoms are selected on the model. «Run calculation» in Sextant makes the same check itself and asks «Start all the same?» when there are errors.
- **«Build → Surround with a solvent…»** – explicit solvation by water, methanol, ethanol, ammonia, DMSO, dichloromethane, chloroform, THF or benzene. «The first coordination shell» puts a solvent molecule by a hydrogen bond on every free place; «Round the whole molecule, at random» – a given number of molecules without overlaps. «Remove the solvent» – in the same window.
- **«Build → Protons»**: add a proton to the selected atom (charge +1), remove one (−1) or move a hydrogen to another atom (a tautomer).
- **«Build → Protons → Protonate at pH…»** (0.331.0) – the acidic and basic groups of the structure take their form at the pH given (7.4 by default), as Dimorphite-DL and Open Babel do: carboxylic acids, phenols, thiols, phosphates, sulfonic acids, amines (primary, secondary, tertiary), anilines, amidines and guanidines, pyridines, imidazoles. A group is protonated when the pH is below its pKa; the pKa are the typical values of the groups in water (the residues of a protein from a PDB file have their own: Asp 3.9, Glu 4.3, His 6.5, Cys 8.6, Tyr 9.8, Lys 10.4, Arg 12.3). The window lists the groups, their pKa and what happens to them, flags those whose pKa is within one unit of the pH (their form is uncertain – compute the pKa in Sextant), and puts on and takes off the protons in one action; the charge of the molecule changes with them, «Undo» takes it all back. Amides, indole and pyrrole are not taken as bases.
- **«Build → Protons → Tautomers (RDKit)…»** (0.334.0) – the tautomers of the structure by the rules of RDKit (Sitzmann et al., 2010: keto ⇄ enol, amide ⇄ imidic acid, 2-pyridone ⇄ 2-hydroxypyridine, the N–H of azoles…), up to 20, each in 3D (ETKDG and MMFF94), open as a set of structures of the project – the canonical one by the rules of RDKit first. Their properties hold the SMILES and the MMFF94 energy, but that is only a guide: which tautomer is more stable, a calculation with a solvent in Sextant will tell (all of them can go as a queue). The same Python with RDKit as for «Make 3D (RDKit)…» is needed.
- **Isotopes.** Right-click an atom → «Isotope»: the stable isotopes of all elements with their abundance (NIST), T and ¹⁴C or «A mass of one’s own…»; several atoms at once – «Tools → Isotopes of the selected atoms…». The mass number appears at the symbol on the model; isotopes go into the input files of ORCA, Gaussian and Psi4.

### Comparing structures

1. «Tools → Structure comparison» or «File → Overlay a structure for comparison…».
2. Choose the file of another structure of the same composition (a conformer, the result of another program, a file with another numbering).
3. The atoms are matched automatically. The RMSD (with all atoms and without H) and the largest deviation are shown. The model can be renumbered as in the file, and the structure from the file can be saved in the numbering of the model.

Enantiomers are distinguished: a mirror reflection is not allowed without asking. A quick comparison with another open tab – «Tools → Compare with a tab».

### Conformer search

«Calculation → Conformer search…» opens the search window. On the left – the «Search method» card: the method is chosen in a list, with its description and settings below it; further down – the common energy window and temperature. On the right – the conformers found. A method suited to the molecule is chosen at once.

Table: Conformer search methods

| Method | When it is chosen | How it works |
|---|---|---|
| Enumeration | Up to 4 rotatable bonds | Turns the rotatable bonds in 120° steps (or 60°, 180°) in all combinations (at most 200) or at random; discards structures with clashing atoms; refines the candidates in xtb |
| Bee search (ABC) | 5–10 rotatable bonds | An artificial bee colony: the turns of the bonds are «nectar sources», the energy is a short xtb (GFN2) optimization; first the lowest conformer, then low ones unlike those already found |
| CREST | More than 10 rotatable bonds | A full search by the CREST program (iMTD-GC; «quick» – the `--quick` key); the energy window is passed to it (`--ewin`) |

Single bonds outside rings count as rotatable; CH₃ groups and amide C–N bonds are not rotated.

**Sorting.** «Refine with xtb (GFN2)» optimizes every candidate and sorts them by the rules of CREST: the energy window (6 kcal/mol by default), duplicates (ΔE < 0.05 kcal/mol and RMSD < 0.125 Å) are removed, identical structures with differently numbered atoms count as rotamers of one conformer. The Boltzmann population at the chosen temperature (298.15 K by default) is shown. If the window discarded something, a line at the bottom says how many structures and how much higher the nearest one is.

**Method settings.** «Energy window» (6 kcal/mol by default, as in CREST) and the temperature are common. The bee search has «ABC: conformers» (how many to find, 10 by default) and «ABC: iterations» (the length of the search; each iteration is 2 × the number of rotatable bonds xtb runs); all its runs lie in one ABC_… folder among the calculations. CREST has «quick» and «CREST: metadynamics length». «Run CREST» is available if CREST is installed. During the search the line at the bottom shows the progress: for xtb – «conformer 5 of 20», for the bee search – the global or local search and the number of the xtb run.

**Result.** The conformers found are on the «Conformers» page of the result panel (☰): «Take the selected one» puts the conformer into Compass, «Save XYZ…» – all frames with their energies. If the molecule is in a project, the conformers within the energy window go into «Project molecules» as a group under it (numbers 1.1, 1.2…, each with its ΔE); each conformer is a molecule of the project with calculations of its own.

> **Tip.** A typical path: run the conformers found by xtb as a queue in MOPAC (PM7), then the best ones of the new sorting as a queue in ORCA (section «Calculation queue»).

> **Note.** CREST treats small conjugated molecules as rigid and gives them a short metadynamics, so it finds one conformer. Then increase «CREST: metadynamics length» (the `--mdlen` key).

Theory – in the Atlas: [«Conformers: which minima to look for»](https://www.azimuth-chem.com/atlas/?lang=en#conf).

### Reaction path

1. Open the starting structure. «Calculation → Path between structures…».
2. Choose the end structure – from a file or from the comparison. It is renumbered like the starting one and overlaid on it.
3. The intermediate structures (1–50) are built by IDPP (bonds are not shortened when groups rotate) or linearly; the frames go to the steps panel and to an XYZ file.
4. «To Sextant: ORCA NEB-CI» prepares a calculation of the path and the transition state: Sextant chooses the task «Reaction path (NEB-CI)», and `end.xyz` is written next to the input file.
5. A transition state found is checked with the task «Path from the transition state (IRC)» (0.223.0): ORCA goes down from it both ways, to the reactant and to the product. «Task settings» have «Steps each way» and a numerical Hessian for the methods without an analytic one. Start from a geometry with one imaginary frequency computed with the same method and basis. The result opens in Compass: the «Optimization» panel shows the profile of ΔE from the transition state and the structures step by step; the end steps are the minima this TS connects.

> **Tip.** A quick draft of the path (0.228.0). A path at the DFT level takes long: every image is optimized. Find it first with GFN2-xTB: in Sextant choose the program ORCA and the method «GFN2-xTB» of the group «Semiempirical (xtb through ORCA)». No basis set is needed, and the calculation takes seconds. The program xtb must be installed («Calculation → Install calculation programs…»): ORCA drives the calculation, xtb computes the energies and forces. Take the highest point of the path as the starting guess for the task «Transition state + frequencies» with a DFT functional. The barrier of GFN2-xTB itself does not go into the report: it may differ from DFT by tens of kcal/mol. The same method in ORCA also does «Energy» and «Optimization»; compute frequencies and the rest with the program xtb or with DFT.

Theory – in the Atlas: [«Potential energy surface»](https://www.azimuth-chem.com/atlas/?lang=en#pes).

### Constraints in an optimization

Select atoms (1 – an atom, 2 – a length, 3 – an angle, 4 – a dihedral angle) and choose «Calculation → Fix the selection for the optimization» or press the lock button above the model. A small lock appears on the model, and the constraint goes into the input file of the optimization. Constraints also serve as the coordinates of a potential energy surface scan (section «Calculation tasks»).

### Quick xtb calculation and calculation tools

The «Calculation» menu of Compass:

- **«Charge and multiplicity…»** – the fields of Sextant right from Compass.
- **«Quick xtb calculation»**: «Energy», «Optimization», «Optimization + frequencies», «GFN-FF optimization» and «Scan along the selected atoms…» (a length, an angle or a dihedral angle is changed to the final value in a given number of points, the rest is optimized). A GFN2-xTB calculation with the charge and multiplicity of the tab starts at once, whatever program is set in Sextant, and comes to the tab like an ordinary one.
- **g-xTB** (0.370.0) is the submenu «Quick xtb calculation → g-xTB»: the same «Energy», «Optimization» and «Optimization + frequencies» with g-xTB (Grimme, 2025). It is notably more accurate than GFN2-xTB for reaction energies, barriers and geometries at the same speed and is defined for H–Lr; its absolute energy is close to DFT (water −76.44 Eh). It is a preliminary version of its authors (a modified xtb 6.7.1), so no solvent is chosen with it. It is installed separately: «Calculation → Install calculation programs… → g-xTB» (about 40 MB, macOS, Linux x86_64 and Windows). In the batch mode of a project the quick calculation — xtb and g-xTB alike — runs as a queue over the ticked molecules.
- **«Calculation steps»**: «Save the steps as one XYZ…», «Coordinates of all steps (CSV)…» and «Parameter along the steps…» – a length, angle or dihedral of the selected atoms along the steps of an optimization, a scan or an IRC.
- **«Modes involving the selected atoms…»** – vibrations sorted by the share of the selected atoms in the displacements; this is how, for example, the C=O stretch is found quickly.

The «Tools» menu of Compass: «Table of internal coordinates…» (all lengths, angles and dihedrals; «Save CSV…»), «Volume and surface area…», the moments of inertia and the rotational constants, the mass of the molecule, the statistics of atoms and bonds.

**Volume and surface area…** («Tools») – the van der Waals volume, the surface area, the area open to the solvent (SASA) and the effective diameter. Since 0.389.0 a table of the atoms stands below: the radius, SASA and «Open, %» – the share of the sphere of the atom that the probe reaches. 0 % for a metal means that its ligands close it completely. The rows chosen select the atoms on the model, the atoms selected on the model – the rows; their total area is given below. «Probe radius» is 1.4 Å for water; for another solvent set the radius of its molecule. The radii of the atoms are those of Bondi (1964), of the f elements and those he has none for – of Alvarez (Dalton Trans. 2013, 42, 8617); with no radius in either, 1.8 Å is taken and the window names the element. The area depends on the geometry: conformers differ in it.

**Table of compounds of the project…** («Tools», 0.329.0) – the molecules of the project as rows, as in DataWarrior: the name, formula, molar mass, number of atoms, charge, the energies of the current results (E, G, the method) and ΔE – how many kcal/mol the molecule lies above the lowest one of the same formula (isomers, conformers), and the fields of the SDF file the molecules came from (pKa, logK, source…). A click on a header sorts (numbers as numbers). «Filter» – conditions «column operator value» joined by «and» or «;»: «logP < 3 and M < 500», «TPSA ≤ 140», «dE < 2», «name ~ amide» (~ – contains); a column can be named briefly (M, E, G, dE, logP, TPSA, SASA, HBD, HBA). «SASA» adds the area open to the solvent (a probe of 1.4 Å) from the geometry of every molecule – it needs no RDKit (0.389.0). «Descriptors (RDKit)» adds logP, TPSA, hydrogen-bond donors and acceptors, rotatable bonds, the number of violations of Lipinski's rule and SMILES – one run of RDKit for all the molecules. «Substructure» searches a SMARTS (or SMILES) pattern: «c1ccccc1» – a benzene ring, «C(=O)N» – an amide, «[OX2H]» – a hydroxyl; the table gets a column of the number of matches and the filter «Substructure > 0». «Similar to the chosen one» adds the Tanimoto coefficient of the Morgan fingerprints (radius 2, ECFP4) to the chosen row and sorts by it: 1 – the same fingerprint, from 0.4 – a close analogue. Below is a scatter plot of two numeric columns (a click on a point chooses its row); «Save CSV…» saves the rows shown. A double click on a row opens the molecule with the substructure found selected. RDKit is needed only for the descriptors and the search – the same Python as for «Make 3D (RDKit)…».

**Stereochemistry (R/S, E/Z)…** («Tools → Stereochemistry», 0.327.0) – the stereocentres and double bonds of the structure with their configuration by the Cahn – Ingold – Prelog rules (IUPAC 2013, P-92): substituents ranked by atomic number sphere by sphere, multiple bonds and ring closures by duplicate atoms, isotopes by mass; R/S and E/Z are found from the 3D geometry of the model (centres with a lone pair – S of sulfoxides, P of phosphines – too; E/Z for C=C and C=N bonds outside rings of fewer than 8 atoms). The atoms of the centres and bonds are selected on the model. Pseudoasymmetric centres – between two branches of the same constitution but mirror images (the middle atom of pentane-2,3,4-triol) – get r or s by CIP rule 5 (0.335.0); such centres in a ring (cis- and trans-1,4-dimethylcyclohexane, inositols) are labelled by the auxiliary descriptors of the hierarchical digraph (0.336.0, rules 4b and 5; checked against the CIP labeler of RDKit on 12 ring molecules). «Tools → Stereochemistry → Invert the stereocentre» (or «Invert the centre (S → R)» in the menu of an atom) turns the chosen centre over: the atom and its smallest substituent (usually the H) go mirrored through the plane of the other three, the other centres stay; a centre whose substituents are all in rings with one another cannot be inverted. After it the angles at the centre are worth an optimization. The labels were checked against the CIP labeler of RDKit on 39 molecules (amino acids, sugars, steroids, terpenes, drugs). «View → R/S and E/Z stereodescriptors» writes them on the model (violet tags) and keeps them up to date while editing. If an optimization (xtb, MMFF94, UFF) or a move of atoms turned a configuration over – the same atoms and bonds, but R became S or E became Z – the status line warns «⚠ Configuration changed», and «Edit → Undo» brings the previous structure back.

**Descriptors (RDKit)…** («Tools») – as in Spartan: logP (octanol/water) and molar refractivity by Crippen (Wildman, Crippen, 1999), the topological polar surface area TPSA by Ertl (2000, contributions of N and O), hydrogen-bond donors (NH and OH) and acceptors (N and O), rotatable bonds, molecular weight, rings – and Lipinski's rule of five (M ≤ 500, logP ≤ 5, donors ≤ 5, acceptors ≤ 10): whether it holds or which points are broken. RDKit computes them – the same Python with RDKit as for «Make 3D (RDKit)…» (found in conda on the computer or chosen once). The descriptors are two-dimensional: they depend on the bonds, their orders and the formal charges, not on the geometry – for a structure from XYZ the bond orders are guessed, check them first.

**Python scripts** («Tools», 0.318.0) – your own actions in Python, like the macros of Chemcraft and the commands of Avogadro. A script is a `.py` file in the folder «Scripts» next to the folder of calculations («Open the scripts folder»; the first time it gets the example «Центр масс в начало координат») with a function `run(azimuth)`. Through `azimuth` the script sees the structure of the tab (`azimuth.molecule`, the atoms with coordinates in Å) and the numbers of the selected atoms (`azimuth.selected`), shows a new structure (`azimuth.show(molecule)` – it can be undone like any edit), writes a message (`azimuth.message(text)`) and opens a file (`azimuth.open(path)`); the modules of the program are at hand as usual (`from azimuth.core import Atom, Molecule`). A text returned by `run` is shown in the message, a returned molecule on the model. The list of scripts is read anew every time the menu opens, and a script every time it runs: edit it in an editor and run it at once. An error of a script is shown with the last lines of the Python message, and the structure stays as it was. A script runs inside the program – run only your own or checked ones. In «Compass · Crystal» the same scripts are in «Crystal → Python scripts» (0.375.1): there `azimuth.crystal` is the crystal of the tab (the cell `cell` with a, b, c, the angles and the volume, the atoms of the asymmetric unit `sites`, the symmetry operations `operations`, the group `space_group`), and `azimuth.show_crystal(a crystal or the text of a CIF, name)` opens a crystal in a new tab; `show(molecule)` does not work there.

**Bond lengths against the CSD…** («Tools»; before 0.270.0 – «Bond lengths against the CSD (Allen, 1987)…») – a check of the geometry «as Mogul» without access to the CSD: every bond is compared with the mean length of bonds of the same kind in organic crystal structures after the tables of Allen et al., J. Chem. Soc., Perkin Trans. 2, 1987, S1–S19 (about 150 kinds of the 682: C–C by hybridisation and environment – ketones, acids, esters, amides, cyclopropane, biphenyls; aromatic C≈C and C≈N; C–N, C–O, C=O by functional group; C–halogen with ortho substituents taken into account; C–S, S=O, C–P, P=O, C–Si, N–N, N=N, N–O, the nitro group, O–O, S–S, bonds to hydrogen). For each bond – r, the mean d, the standard deviation σ, the number n of bonds in the sample, z = (r − d)/σ and the page of the paper; bonds with |z| ≥ 3 come first and their atoms are selected on the model. The kind of a bond is found from the bond orders, the numbers of neighbours and the terminal O atoms (carbonyl, nitro, sulfone). The lengths of bonds to hydrogen in the table are from neutron diffraction: in an X-ray structure C–H, N–H, O–H are about 0.1 Å shorter, which is not an error. Since 0.270.0 the bonds of metals (d- and f-elements) to common ligands are checked too, after Orpen et al., J. Chem. Soc., Dalton Trans. 1989, S1–S83: terminal and bridging halides, oxo and μ-oxo, water, ammonia, tertiary amines, pyridine and chelating 2,2′-bipyridyl, PMe₃, PEt₃, PPh₃, terminal and bridging CO, η⁵-C₅H₅ and η⁵-C₅Me₅ – for each metal the first line of Table 3 is taken (all its bonds to that ligand), and the bonds inside a coordinated ligand (C≡O, the Cp ring, N–C of pyridine by position, P–C) come from the same paper; their page is marked /1989. The program sees a metal–ligand bond when the distance is at most 1.25 times the sum of covalent radii (Cordero, 2008). Bond orders of the ligands are found without the metal, so a coordinated pyridine stays aromatic. Since 0.282.0 chelating phenanthroline, nitriles, terminal isocyanides, η⁶-benzene and η⁶-arenes, terminal and bridging alkoxides, acetates, alkyl and aryl carboxylates (terminal – the other O free, bridging – on another metal), acetylacetonate and terminal and bridging alkane- and arenethiolates are added, with their inner bonds (N≡C, C≡N, ring C–C, O–C, C=O, Cα–Cβ …). Since 0.283.0 also η²-alkenes (by the substituents on the double bond: ethene, CH₂=CHR, CH₂=CR₂, CHR=CHR, CHR=CR₂, CR₂=CR₂) and η²-alkynes with their C=C (C≡C), terminal and bridging aryloxides, chelating carboxylates. Metal–metal bonds and valence angles are not in Allen's and Orpen's tables – they are not checked; nor are allenes, μ-alkynes, oxalate and other ligands; rare kinds are listed as «not in the table». Since 0.281.0 the bonds of non-fused five-membered heteroaromatic rings are checked too – pyrrole, furan, thiophene, pyrazole, imidazole, isoxazole: Allen splits them by position in the ring (for pyrazole N1–N2, N2=C3, C3–C4, C4–C5, N1–C5), the atoms are numbered from the heteroatom (N1 is the one with three neighbours). Fused rings (indole, benzimidazole) and oxazole, thiazole, triazoles have no rows in the paper – «not in the table».

**MP4 video** («Snapshot → MP4 video: steps or trajectory», 0.319.0) – the steps of the open trajectory or optimisation, one frame per step, 10 frames a second, H.264 (`yuv420p` – plays in any player and in presentations), without transparency (white background). It needs ffmpeg, taken from PATH or from the folders of Homebrew (on a Mac: «brew install ffmpeg»).

### The result of a calculation on the model

![The result of an optimization in Compass: the steps panel with the energy plot to the left of the model](img/compass-optimization-en.jpg)

**The result panel** is opened by the ☰ button at the top left of the model; it is visible only when the tab has something to show. The pages of the panel:

- **«Optimization»** – the steps of an optimization, a scan, an IRC or a NEB: the energy plot, playback, GIF. After an optimization the last step is chosen; the chosen step remains the structure of the tab when the panel is collapsed. When a scan is turned through, its coordinate is labelled on the model in orange. A two-dimensional scan has the «Scan map» button: ΔE in colour with contour lines and the «valley» dashed. The button «Energy profile» (0.239.0) opens the same plot for a report: the axes are labelled, the units are those of the settings, a scan of one coordinate has the coordinate itself on the x axis, the energy of an IRC path is counted from the transition state; the table is saved as CSV.
- **«Structures»** – when several files or an SDF database are open at once: the chosen structure on the model, «Take this structure».
- **«Conformers»** – after a conformer search.
- **«Frequencies»** – frequencies and IR intensities (imaginary ones in orange); the chosen vibration moves right on the model (space – pause, arrows – another vibration).
- **«Orbitals»**, **«Surfaces»** and **«QTAIM»** – wavefunction analysis (section «Properties and electron density on the model»).
- **«On the model»** – on a crystal tab (then ☰ is always shown): everything drawn over the model of the crystal, in one place. «Polyhedra» – the coordination polyhedra of metals and the Voronoi – Dirichlet polyhedra of the ticked atoms (several at once); «Symmetry» – symmetry elements, Bravais lattice nodes, molecules coloured by symmetry; «Contacts» – hydrogen bonds and short contacts as dashed lines, rings with π–π and C–H···π; «Experiment» – displacement ellipsoids; «Channels» – the voids for a probe of a given radius or the path of an ion (the moving ion and its radius), one surface at a time; «Net of the crystal» – the nodes and edges of the underlying net as gold lines over the atoms, with its RCSR name and point symbol (nodes – atoms, ligands, or ligands and clusters, as in «Topology of the net…»).

The header of the panel has the «Go to Spectrum» icon: Spectrum opens on the tab with the same content (convergence, vibrations, maps, topology). A click on an empty place of the field collapses the panel.

![A potential energy surface scan: the energy plot over the points of the scan](img/compass-scan-en.jpg)

### Properties and electron density on the model

**Properties** («Calculation → Properties from the calculation» and three buttons of the column on the right):

- **«Atoms»** – charges (Mulliken, Löwdin, Hirshfeld, CM5, ADCH, RESP, AIM, APT, xtb, MOPAC), spin populations and Fukui functions; the kind shown is marked «•». Analyses that give new values are in the «Compute from the wavefunction» submenu.
- **«Bonds»** – Mayer, Wiberg, FBO and LBO bond orders; «Bonds by orders…».
- **«Dipole and forces»** – the dipole moment and the forces on the atoms at the chosen optimization step.

The eraser next to them removes everything overlaid from the model; the structure, its labels and measurements stay.

**Wavefunction analyses.** If the result has a file with orbitals (Molden, fchk or ORCA `.gbw`), the Multiwfn program computes in the background:

- ADCH and CM5 charges, Hirshfeld charges (for Gaussian and Molden, which do not have them in the output) and AIM charges by Bader basins, for an open shell – spin populations as well;
- RESP charges – fitted to the electrostatic potential (two-stage RESP), as in the AMBER and GAFF force fields; the status line shows the RRMSE, the «Анализ» folder gets a file `<name>_resp.chg` for molecular dynamics programs;
- bond orders by four definitions.

**Fukui functions** – for the result of the «Fukui functions» queue of Sextant: from the Hirshfeld charges of three calculations, f⁺ (nucleophilic attack), f⁻ (electrophilic attack), f⁰ (radical attack) and the dual descriptor Δf = f⁺ − f⁻ on the model; a window with a table, likely sites of attack and global indices (ionization potential, electron affinity, electronegativity, hardness, electrophilicity index). At the bottom of the window – the same functions as a surface on the model: the program builds the densities of the three calculations on one grid and subtracts them.

**Orbitals and surfaces.** If the result has orbitals, the result panel has the pages «Orbitals», «Surfaces» and «QTAIM» (the same – «Calculation → Surface on the model»).

- **«Orbitals»** – the table of orbitals and the buttons «Orbital», «Spin» (for open shells) and «Composition» (contributions of atoms by Hirshfeld). Above the table – canonical, localized orbitals or **NBO** (0.309.1; the item «NBO», for an open shell «NBO · α» and «NBO · β»): the natural bond orbitals of the result labelled BD, LP, CR, BD* – choosing the item computes the analysis when it is not yet there, Multiwfn is not needed for it; a double click on a row – the orbital on the model. Canonical or localized orbitals: Pipek–Mezey, its «Becke» variant (for basis sets with diffuse functions) or Boys; localized orbitals are labelled as cores, lone pairs, bonds and delocalized ones. `Shift`+click on another orbital overlays it on the one shown in its own pair of colours.
- **«Surfaces»** – the tree of Multiwfn surfaces by groups: the density and its derivatives (ρ, |∇ρ|, the Laplacian ∇²ρ, spin density, RDG), electron localization (ELF, LOL, entropy), energy (G, K, ALIE), potential (ESP), weak interactions (NCI, IRI, IGMH) and functions on the molecular surface ρ = 0.001 (ESP, ALIE, LEA, LEAE) with minima and maxima. A double click puts a surface on the model. Below – «Difference density Δρ» by fragments: blue – electrons gained, red – lost.
- **«QTAIM»** – «Find points»: the critical points of the density are searched for by Multiwfn, so bonds that Compass does not draw (hydrogen bonds, van der Waals contacts), rings and cages are found too. The list: type, atoms, ρ, ∇²ρ, the energy density H; at the bottom – the Poincaré–Hopf check n − b + r − c = 1. «On the model» draws the points (nuclei – grey, bonds – green, rings – orange, cages – violet) and the bond paths.

The calculation grid (coarse – seconds, medium, fine – minutes for big molecules) is common to all fields; when the grid is changed, what is shown is rebuilt. What was built is remembered: showing it again does not start the calculation anew. While a field is computed, the cursor and the icon at the button turn into a spinning ring.

**Weak interactions.** NCI from the wavefunction of the result, NCI from the promolecular density – for any structure on the model, without a calculation – and IRI: the RDG = 0.5 surface coloured by sign(λ₂)ρ: blue – hydrogen bonds, green – van der Waals contacts, red – repulsion. IGMH between molecules shows only the intermolecular part of the interaction. Plots and tables of domains are in the «NCI» tab of Spectrum.

**Tables.** With every surface a CSV table of its extrema (`<name>_<function>_extrema.csv`) is written into the «Анализ» subfolder of the calculation folder, for the molecular surface also a summary (`<name>_esp_summary.csv`: area, volume, averages, σ²tot, ν, Π, MPI), as well as the Multiwfn output.

> **Note.** Multiwfn is installed separately (section «Installing the calculation programs»). Without it the analysis items are grey, and the tooltip explains how to install it or point to it. If an old Multiwfn (before 3.8) is in use, the program warns once: some analyses do not work in it.

Theory – in the Atlas: [«Atomic charges: comparing the schemes»](https://www.azimuth-chem.com/atlas/?lang=en#chg), [«Electron density»](https://www.azimuth-chem.com/atlas/?lang=en#dens).

### The look for a paper and a presentation

«Display → Display scheme» changes at once the model, bonds, labels, projection, axes, atom size, colours, background and grid. The built-in schemes: «Azimuth», «Publication · white background», «Black and white», «Jmol colours», «Sticks», «Space filling», «Presentation». The white or black background of a scheme goes into snapshots too. «Save the current look as a scheme…» adds a scheme of your own.

- **«Display → Display scheme → Own look…»** – all view parameters in one window, each change at once on the model: the model kind, atom size and bond thickness, bond colour, double bonds, labels, perspective, axes, background, grid, palette and your own element colours. «Save the scheme» – under your own name (a check box – start the program with it); «Export schemes…» and «Import schemes…» – as a `.json` file for colleagues.
- **«Bond style…»** («Display → Bond display»): bond colour (by atoms smoothly, with a sharp border or in one colour), thickness, multiple bonds as several cylinders or one, the look of aromatic bonds, long bonds dashed, bonds of a metal to its ligands dashed (on by default: the Fe–C of ferrocene, Zn–O, Cu–N are told from covalent bonds without QTAIM; metal–metal stays a stick), hydrogen bonds.
- The colour of one element – «Element colour…» in the atom menu.

**Soft shadows** (0.308.0). «Display → Soft shadows»: the crevices between atoms, the insides of rings and the niches of the model are darker – its volume reads better, especially for proteins and dense complexes. The shadows are in saved pictures too. Works with the built-in graphics (not VTK); the choice is remembered. **Shadows (ray tracing)** (0.326.0), «Display → Shadows (ray tracing)»: the atoms and bonds cast shadows from the light at the upper left. From every visible point of the model a ray goes to the light; if it meets an atom or a bond, the point keeps only the ambient light, with no highlight. The edge of a shadow is smoothed like the silhouettes. Together with the soft shadows it makes a picture «for a cover». While the model turns the shadows are not computed; the saved pictures have them. There are no reflections or refraction; for those – the POV-Ray scene export.

### VTK 3D graphics

«Display → 3D graphics by VTK (trial)»: atoms, bonds and surfaces are drawn by the VTK library (OpenGL) on the graphics card – a surface passes between the atoms by real depth, the transparency is honest. The choice is remembered and acts after the program restarts. If VTK does not work, Compass says so and returns to the built-in graphics. While the model is turned, zoomed or moved, the atoms and bonds are drawn coarser (0.286.1) – a molecule of hundreds of atoms then moves smoothly; the full picture comes as soon as the model stops. If the movement is still slow, the log slow.log («Help → Folder of the program logs») says where the time of a frame went – send it to the author.

## Compass · Crystal

«Compass · Crystal» works with crystals from CIF files: the cell and a block of cells, symmetry, intermolecular contacts, the Hirshfeld surface, the energies of molecule pairs, the powder pattern and (hkl) surfaces. Periodic calculations in Quantum ESPRESSO and CP2K are also set up from here. The crystal has its own tabs and menus; a molecule or the result of a molecular calculation opened here goes to «Compass · Molecule» by itself.

> **Note.** Crystal analysis and calculations are still marked as not checked in the program (section «Calculation programs and how they were checked»): compare their results with independent data.

![«Compass · Crystal»: the NaCl cell, the cell edges a, b, c in red, green and blue](img/crystal-en.jpg)

### Opening a crystal

1. «File → Open CIF…» (or open a CIF from «Molecules» – the program comes here by itself). Teaching crystals – «File → Open an example…»: CsCl, NaCl, graphite, benzoic acid, silicon.
2. The crystal is built at once: one cell, whole molecules, with disorder – one part. The atoms of the asymmetric unit are multiplied by the symmetry operations of the file (repeats on special positions are merged). The space group and Z are in the line under the model, the density is in the status line.
3. The crystal button above the model or «Crystal → Rebuild the crystal (cells, surface)…» opens the «Crystal» panel to the right of the model.

While the field is empty, it tells you to open a crystal from a CIF file («File → Open CIF…») or take an example («Open example…»).

**A new crystal.** «Build → New crystal…» (in «Compass · Crystal», 0.330.0; before 0.375.0 – in «File») builds a crystal without a file, as VESTA does: the space group (a number 1–230 or a symbol – «225», «F m -3 m», «P 21/c»; the setting after a colon – «227:1» for origin choice 1, «166:R» for rhombohedral axes; the completer offers all 530 settings), the cell parameters and the atoms of the asymmetric unit in fractional coordinates («1/3» is fine). The crystal system decides which parameters are free: cubic – a only, tetragonal and hexagonal – a and c (γ = 120°), monoclinic – a, b, c and the angle at the unique axis; the other fields are grey and filled in. For each atom the window shows its Wyckoff position – the multiplicity and the letter of the International Tables: how many atoms of the cell the operations of the group make of it and on which special position it stands (Na in NaCl – 4a, Cl – 4b, an atom on the general position of F m -3 m – 192l; 0.335.0, the table of positions from pyxtal; in a non-standard setting of the group – the multiplicity only); below are the content of the cell and its volume. Two atoms falling on one point and an unknown group are seen at once. Examples: NaCl, CsCl, diamond, rutile, α-quartz, perovskite SrTiO₃. «Build the crystal» opens it in a tab as a CIF file – with all the crystal tools; «Save the crystal as CIF…» writes it.

**A molecular crystal** (0.375.0). «Build → Molecular crystal…» – in «Compass · Molecule» for the molecule shown, in «Compass · Crystal» with a choice of a tab with a molecule; in the «New crystal» window – the «Molecule from a tab…» button. The molecule becomes the asymmetric unit: its centre (the mean of its atoms) is put at the «Centre of the molecule» point (fractional coordinates, ¼ ¼ ¼ by default – a general position of most groups), its orientation as in the tab; the operations of the group (P 21/c by default, the most frequent for organic crystals) add the other molecules. In this mode the rows of the atom table follow the cell and the centre. Under the table – the number of molecules in the cell Z and the shortest contact between molecules; if the contact is shorter than 0.7 of the sum of the van der Waals radii (Bondi), the window says that the molecules overlap. «Fit the cell» stretches or shrinks the free lengths of the cell by one factor until the shortest contact is 0.8 of the sum of the radii (as usual in organic crystals); if the cell of the example is too small for the molecule, it is fitted by itself. A molecule on a symmetry element it does not have (water at the inversion centre 0, 0, 0 of P 21/c) lies on its own copy – the window shows it; a centrosymmetric molecule at an inversion centre gives half the Z (benzene in P‾1 – Z = 1). Such a cell is a start, not a structure: next comes a cell optimization in Sextant (CP2K or Quantum ESPRESSO).

**Crystals from COD.** «File → Find a crystal in COD…» searches the Crystallography Open Database – an open database of about half a million structures. The search conditions: words (the name of a substance or mineral, authors, the title of a paper), a formula (C7H6O2, TiO2 – the program puts the elements in Hill order), elements separated by spaces and «only these elements»; the second line has the cell parameters with a tolerance (±1 % of the length and ±1° by default). «As the open one» fills in the cell of the crystal from Compass – this is how the same structure is found in other works, and close phases. The result is up to 500 records: the COD number, formula, name, group, cell and year. «Open in Compass» (or a double click) downloads the CIF into the folder «Documents/Azimuth/COD» and opens it. The internet is needed; COD receives only the search conditions.

**Crystals from Materials Project and OQMD** (0.310.0). «File → Find a crystal in Materials Project or OQMD…» searches calculated structures: both databases hold crystals relaxed by DFT (PBE, PBE+U) with their formation energy ΔHf (eV/atom) and the distance to the convex hull – 0 for a stable phase, a few hundredths of eV/atom for a metastable one (such phases can often be made), more – the phase decomposes into its neighbours. OQMD also gives the band gap (PBE underestimates it) and the structure prototype. The conditions are a formula (TiO2, SrTiO3) or elements, «only these elements»; the results come stable first, and «Stable only» keeps the phases within 0.05 eV/atom of the hull. A double click opens the structure in «Compass · Crystal» (a CIF in space group P 1 – Compass finds the symmetry itself) and saves it to the «Materials» folder; «Page in the database» opens its page on the site. This is handy for checking your own calculation: the lattice constant, the gap, which polymorph is more stable. The requests use the open OPTIMADE standard, no key is needed; only the formula and the elements are sent. Materials Project gives no space group through OPTIMADE – the table shows «—» for it.

**The choice of origin** (0.376.4). Twenty-four space groups have two choices of origin. When a CIF has no symmetry operations and the symbol of the group has no suffix (`:1`, `:2`), the program takes the choice that gives fewer atoms in the cell (silicon at 0 0 0 – the first choice, 8 atoms in the cell); with equal numbers – the second. The notes of the structure say which choice was taken. The old symbols of cubic groups without the bar («F d 3 m») are recognised too.

### The «Crystal» panel

The panels «Crystal», «Contacts», «Hirshfeld surface» and «Calculation results» open to the right of the model (one at a time); the button of the open panel is highlighted, a second press or a click on the field away from the atoms closes it. The «Crystal» panel is divided into collapsible sections.

- **«Cell and packing»** – the content of the cell, the space group (with its number if the file has it), the crystal system, the point group, the lattice type (P, A, B, C, I, F, R), the cell parameters and volume, Z, Z′, the density and Kitaigorodsky's packing coefficient – the share of the cell inside the van der Waals spheres of the atoms (usually 0.65–0.77 for molecular crystals). The «What the symbol … means» button parses the Hermann–Mauguin symbol into parts: the Bravais lattice, and for each position which axis and which plane along which direction.
- **«Block of cells»** – one cell or a block n₁ × n₂ × n₃ (up to 10 × 10 × 10, at most 2000 atoms), the range of coordinates in fractions of the cell, «Atoms on the faces, edges and corners», «Whole molecules» (molecules cut by a face of the cell are built whole, the centre of each inside the cell) and «One part of the disorder». The model is rebuilt right after a short pause – there is no «Build» button.
- **«Symmetry operations»** – the list of operations of the file with labels: the axis or plane, its direction and position in the cell.
- **«Surface (hkl)»** – cutting a slab (section «Surface (hkl)»).
- **«View»** – the viewing direction and what to draw on the model (section «View of the crystal»).

For crystals without separate molecules (salts, metals, frameworks) «Whole molecules» is not available, and the panel says that the structure is infinite (a chain, a layer or a framework).

**Disorder.** If the CIF has disorder groups (`_atom_site_disorder_group`), the «One part of the disorder» check box is on: the cell, the molecules, the surface and the contacts are built from the ordered atoms and part 1. Clear the check box to see all parts together.

### View of the crystal

The menu of the «View of the crystal» button above the model and the «View» section of the panel:

- **«Along a», «Along b», «Along c»** and **«Along the normal to (hkl)»** set the line of sight along an edge of the cell or perpendicular to the planes.
- **«Symmetry elements»** are drawn in the first cell: rotation axes (solid) and screw axes (dashed) in green, mirror and glide planes in blue, inversion centres as brown rings, each element with its symbol. If there are more than 400 elements (cubic groups with F centring), they are not drawn.
- **«Displacement ellipsoids (50 %)»** – projections of the thermal displacement ellipsoids of the atoms, as in ORTEP drawings (if the CIF has Uᵢⱼ, Bᵢⱼ, U_iso or B_iso).
- **«Coordination polyhedra»** – the polyhedra of the nearest neighbours of metal atoms (up to 1.12 × the shortest distance, from 4 to 12 atoms).
- **«Bravais lattice nodes»** – the lattice nodes of the block: small rhombi at the vertices of the cells, bigger ones at the centring nodes.
- **«Molecules coloured by symmetry»** – each molecule has the colour of the symmetry operation that generates it.
- **«Rings, π–π and C–H···π on the model»** – the planes of rings, centroids, π–π stacks and C–H···π contacts.
- «View → Show the cell» hides and shows the cell edges.

### The crystal menus

The «Crystal» menu is arranged in groups: «Block of cells», «View of the crystal», «Labels on the model», then the submenus «Intermolecular interactions» (contacts, Hirshfeld surface, pair energies, shell), «Structure and packing», «Cell and lattice» and the powder pattern. The «Calculation» menu: a calculation in Sextant and a CRYSTAL input file, then what the calculation gave – the submenus «Atomic charges», «Bonds and critical points (AIM)», «Fields on the model». Grey items say in their tooltip why they are not available.

### Crystal coordinates

The «Coordinates» tab of a crystal opens in the «Independent atoms (fractions)» format: label, element, x, y, z, occupancy and U of the independent atoms of the file; above the table – the group, the cell and the volume. A row of the table selects all copies of the atom on the model. The «Fractional (CIF)» format shows the atoms of the model in fractions of the cell. The same place has «CIF of the crystal», «POSCAR (VASP)» and «Extended XYZ» of one cell.

The arrow in the lower right corner of the field moves the selected molecules (one atom of each is enough) into a new tab of «Compass · Molecule» – for a molecular calculation.

### Contacts and hydrogen bonds

![The hydrogen bond network of benzoic acid: acid dimers on the model](img/crystal-contacts-en.jpg)

The «Contacts» panel shows the contacts between the atoms of the cell and of neighbouring cells:

- **hydrogen bonds** D–H···A (an angle of at least 120°);
- **halogen, chalcogen, pnictogen and tetrel** (σ-hole) bonds R–E···Y: the angle R–E···Y (θ1) at least 150°; the d/Σr column is the distance divided by the sum of van der Waals radii; for a contact of two halogens – the second angle θ2 and the type: type I (θ1 ≈ θ2) is a van der Waals contact, type II (θ1 ≈ 180°, θ2 ≈ 90°) is a halogen bond;
- **van der Waals contacts** – closer than the sum of radii plus 0.2 Å.

Contacts repeated by symmetry are gathered into one row with the «Count» column. A row of the table draws its contacts on the model and selects their atoms; a click on the dashed line of a hydrogen bond on the model selects its row.

**Search criteria** – a line above the table: the margin to the sum of van der Waals radii, the smallest angles of hydrogen and σ-hole bonds; «Search again» searches with them, «Defaults» returns 0.20 Å, 120° and 150°.

**Graph sets** (Etter's notation) – the «Graph set» column: D – one bond between two molecules, S(n) – a ring inside a molecule, C(n) – an infinite chain, Rᵃ_d(n) – a ring of several molecules; n is the number of atoms in the ring or in the repeat unit of the chain, a and d are the numbers of acceptors and hydrogens. A separate table under the contacts gives the second level: for each pair of kinds of hydrogen bonds – the smallest ring and the smallest chain that contain bonds of both kinds.

**π–π stacks and C–H···π.** Under the contact table – planar rings (5–7 atoms) and pairs of rings of different molecules lying in a stack (centroids closer than 4.0 Å, the planes almost parallel): the Cg···Cg distance, the angle between the planes, the distance from the centroid to the plane of the other ring and the offset. C–H···π contacts: H···Cg up to 3.0 Å, the C–H···Cg angle at least 120°.

**Network.** «Show the network» builds the network of hydrogen and σ-hole bonds, π–π stacks and C–H···π (the choice is next to the button); «layers: N» (1–6) grows the network from the added molecules N times. Select rows of the table – the network is built only from these contacts, for example from one hydrogen bond, to see its chain or layer.

**Table for a paper…** shows the hydrogen bonds the way they are published: D–H···A, the lengths D–H, H···A, D···A, the angle and the symmetry code of the acceptor (for example «-x+1, -y, -z+1», i). «Copy» puts the table with tabs on the clipboard (it is pasted as a table into Word and into a spreadsheet), «Save CSV…» – into a file.

**Molecular shell** («Crystal → Intermolecular interactions → Molecular shell…») – the neighbours of a molecule: molecules with an atom closer than R Å (4.0 by default) or touching it with their van der Waals spheres with a margin. The window gives the molecular coordination number (12–14 for most organic crystals) and for each neighbour – its formula, symmetry code and the shortest contact, and in the column «Touch» which atoms touch the central molecule: the pairs not farther apart than the sum of the van der Waals radii (Bondi), with their distances. Above the table – how many molecules touch the central one and the contacts by pairs of elements (O···H, H···H …) with their shares. A click on a row selects that neighbour on the model when the shell is shown.

**Find a contact** («Crystal → Intermolecular interactions → Find a contact…») – the contacts of a given pair of elements at any distance up to the one set, not only shorter than the sum of the van der Waals radii: Cl···Cl and other halogens, S···O, C···C of stacks, O···O of hydrogen-bonded dimers. Atoms not joined by three bonds or fewer are taken; rows equal by symmetry are merged (the column «Number» – how many of them in the cell), the row chosen is drawn on the model. In frameworks (salts, metals) neighbouring atoms are bonded – there are no contacts between them. For benzoic acid O···O up to 3 Å is one row O1···O2, 2.617 Å: the carboxylic dimers.

**Find a fragment** («Crystal → Intermolecular interactions → Find a fragment…») – a group or the atoms selected on the model, in the whole crystal: by elements and bonds, as the bonds are drawn on the model. The list has the carboxyl group, carboxylate, amide, nitro group, hydroxyl, amino group, water, benzene and pyridine rings; the groups also fix the number of bonds of their atoms (the O of a hydroxyl has two, that of a carbonyl one), the atoms selected only the bonds between them (up to 30 bonded atoms). Places equal by symmetry are one row with the labels of their atoms and their number in the cell; the row chosen is selected on the model. For benzoic acid the carboxyl group is one row C7, H2A, O1, O2, four in the cell. «Find pairs» under the table counts the pairs of places nearer than a given distance by their nearest atoms (places sharing atoms are no pair): benzoic acid has two pairs of COOH nearer than 2.2 Å – the two carboxylic dimers, H2A···O1. The fragment can also be drawn apart – «By SMILES» (0.317.0): without the tick «with H atoms» the heavy atoms and the bonds between them are searched, and the atoms may have other bonds too (a substructure: `OC=O` finds the carboxyl, `c1ccncc1` a pyridine ring); with the tick – all the atoms of the SMILES with their hydrogens and exactly their number of bonds (the whole molecule; the CIF must have its H atoms). `OC(=O)c1ccccc1` with hydrogens is one row of 15 atoms in benzoic acid, four in the cell.

> **Note.** In X-ray structures the H atoms stand closer to their atoms than they really are (C–H about 0.95 Å instead of 1.09), so the H···A distances come out about 0.1 Å longer.

![Molecular shell: the neighbours of the central molecule of benzoic acid, their symmetry codes and shortest contacts](img/crystal-shell-en.jpg)

### Hirshfeld surface

«Crystal → Intermolecular interactions → Hirshfeld surface…» builds the surface of a molecule where its spherical atoms give half of the density of the crystal. The molecule is the one selected on the model, otherwise the first in the cell; the grid is coarse, medium or fine.

- The window gives the area, the volume, the globularity (1 – a sphere) and the shortest d_norm.
- **«Fingerprint»** – the share of the surface area for each pair of distances d_i (to the nearest nucleus inside) and d_e (outside), 0.4–2.6 Å, and a table of contact shares. The chosen pair of elements colours its part of the fingerprint, the rest is grey. «Save the picture…» – SVG, PDF or PNG.
- **On the model** the surface is coloured: d_norm – red where the contact is shorter than the sum of van der Waals radii (hydrogen bonds), white at the sum, blue farther; d_i and d_e – from red (close) to blue; the shape index (blue – convex, red – concave, «bow ties» are a sign of a π–π stack) and the curvedness (flat patches and the edges between them).

### Pair energies and the energy framework

«Crystal → Intermolecular interactions → Pair energies and framework (xtb)…»: for a molecule and its neighbours closer than 3.8 Å the interaction energy E = E(pair) − E(A) − E(B) is computed in GFN2-xTB at the geometry of the crystal – single points, seconds per pair; pairs identical by symmetry are computed once.

- The table: the symmetry code of the neighbour, the distance between the centres, the shortest contact, E in kJ/mol and its GFN2 terms – electrostatics, dispersion, repulsion and the rest: a hydrogen bond shows in the electrostatics, a stack in the dispersion.
- The lattice energy ≈ ½ Σ E over the neighbours; its absolute value is close to the sublimation enthalpy without vibrations.
- «Show the framework on the model» draws lines between the centres of the molecules whose thickness grows with |E|: blue – attraction, red – repulsion. One sees where the strong columns, layers or a three-dimensional framework are.
- For salts the window shows the components of the cell and their charges: common ions (NH₄⁺, NO₃⁻, ClO₄⁻, SO₄²⁻ and others) are recognized by their formula; the charges can be corrected.

> **Note.** The accuracy of GFN2-xTB for pair energies is about 10–20 %. The lattice energy of a salt from the nearest neighbours is only a rough estimate: the long-range electrostatics is not in it. The xtb program is needed.

### Voids, crystal shape, packing and topology

Six windows of the submenu «Crystal → Structure and packing»: three like «Display Voids», «BFDH Morphology» and «Crystal Packing Similarity» in Mercury, three like the topological analysis of ToposPro and Zeo++.

**Voids** («Voids…») – where a solvent molecule fits in the crystal. A void is the space a probe sphere enters without touching the van der Waals spheres of the atoms (Bondi radii). «Probe radius»: 1.2 Å is the usual value, as in Mercury; 1.4 Å – a water molecule; smaller – any gaps. The grid is coarse (0.3 Å, fast), medium (0.2 Å) or fine (0.12 Å). «Compute the voids» gives the void volume per cell and its share of the cell, and the table lists each separate void: its volume, share of the cell and type (a cavity or a channel along a, b, c). «Show on the model» draws the surface of the voids. Densely packed crystals (a salt, benzoic acid) have no voids; in solvates, zeolites and metal–organic frameworks they show at once.

**Structure analysis** («Crystal → Structure and packing → Madelung energy…», «Bond valences (BVS)…», «Ionic radii and Pauling's rules…», «Density and packing…», «Calculation and experiment…») – one window, a tab for each item, the ionic picture of the crystal. The oxidation states are chosen by the program (the usual ones of an element, then those of the ICSD; the cell neutral, the anions more electronegative than the cations), and can be replaced by the CM5 or Hirshfeld charges of the last CP2K run of the project. **Madelung energy** – the electrostatic energy of point charges, the lattice sum by Ewald's method; for a binary salt also the Madelung constant (NaCl 1.7476, CsCl 1.7627, CaF₂ 2.5194 – as in textbooks). **Bond valences** after Brown and Altermatt: s = exp((R₀ − R)/b) over the counter-ions, their sum at an ion should equal its oxidation state; a GII below 0.1 v.u. means an unstrained structure, above 0.2 a strained or wrong one. **Ionic radii** of Shannon by charge and coordination number, Pauling's first and second rules and Goldschmidt's tolerance factor of perovskites ABX₃. **Density and packing** – the density and the share of the volume taken by the ions. **Calculation and experiment** – the cell of the last optimization of the project against the cell of the file. For a molecular crystal (C and H) no ionic picture is built – the window says so. «Crystal → Cell and lattice → Brillouin zone…» shows the first Brillouin zone of the crystal with its points of high symmetry and the path of the band structure (where the letters under the bands of Spectrum are), turned with the mouse; «Cell setting…» rebuilds the crystal in another setting of its group (P2₁/c ⇄ P2₁/n) or in the reduced cell – as in Mercury, to compare two files of one crystal.

**Channels for ions** («Crystal → Structure and packing → Channels for ions…») – whether an ion can pass through the crystal and along which axes. The window finds the largest cavity – the diameter Di of the sphere that fits somewhere between the atoms – and for each axis a, b, c the diameter Df of the largest sphere that passes through the whole crystal along it. Df is limited by the narrowest place of the path – the «window» between cavities. An ion of radius r passes along an axis if r ≤ Df/2 (Di and Df of the program Zeo++ and the channels of ToposPro are found the same way). The «Moving ion» is taken out of the framework: in the cathode of a Li-ion battery it is Li, in a solid electrolyte Na or Ag; the radius of the ion is then filled in from Shannon. For ionic crystals choose ionic radii, for molecular and porous ones (zeolites, MOFs) van der Waals radii. For example, in NaCl without Na the cavity at the Na site is a/2 − r(Cl⁻), and a Na⁺ ion does not pass through the dense packing of Cl⁻. This is geometry: the window does not give the migration barrier, but shows whether there is a path at all. «Show the path of the ion on the model» draws the surface of the region where the centre of the ion can be on its way through the crystal; cavities the ion cannot leave are not part of it.

**Crystal shape (BFDH)** («Crystal shape (BFDH)…») – the faces of a crystal from the cell and the space group alone. By the law of Bravais, Friedel, Donnay and Harker the faces of a crystal are the planes with the largest interplanar spacing d, and a face stands from the centre at a distance proportional to 1/d. Systematic absences of the group (centring, screw axes, glide planes) are taken into account: the {100} faces of an fcc lattice grow as {200}, marked «(as 200)» in the table. The shape turns with the mouse and can be viewed along a, b, c; the table gives the forms {hkl}, d, the number of faces and the share of the surface. «Save the picture…» writes an image. The model ignores the solvent and the bond energies, but it explains why salt grows as cubes and octahedra and benzoic acid as plates.

**Packing comparison** («Compare the packing…») – whether two crystals of one compound are packed alike: two polymorphs, two files of one form, the experimental structure and a calculation. The second crystal comes from «Compare with another CIF…» or «Compare with the last optimization of the project». A cluster is a molecule and its 14 nearest neighbours by centroid. The clusters are laid on each other by the central molecule; a neighbour «matched» when the other cluster has a molecule at its place within 20 % of its distance from the centre and turned by at most 20° (the tolerances of COMPACK). H atoms are left out. The result is «n of 15 molecules matched» and the RMSD of the atoms of the matched molecules: 15 of 15 with an RMSD below 0.5 Å – the same packing, at least two thirds – similar packings, otherwise different. The table gives each molecule's distance from the central one, its shift, its rotation and whether it matched.

**Topology of the net** («Crystal → Structure and packing → Topology of the net…», as in ToposPro) – what net links the framework of a crystal. The atoms are nodes, the bonds edges; lengths and angles do not matter, only what is bonded to what. For each kind of node the window gives the coordination sequence N₁…N₁₀ – how many nodes lie 1, 2, …, 10 bonds away from it, – their sum td10 and the point symbol: for each pair of bonds of the node, the shortest cycle through both ({6⁶} of diamond – all six pairs in six-membered cycles). From these the net gets its RCSR name: dia (diamond, silicon, sphalerite), lon (lonsdaleite), qtz (quartz), sod (sodalite), nbo (NbO), pcu, bcu, fcu (primitive, body- and face-centred cubic), srs (SrSi₂), the nets of two kinds of nodes rtl (rutile), flu (fluorite), pts (PtS), nia (NiAs), and for layers hcb (graphene), sql and hxl. Nodes of different elements with the same surroundings count as one kind: sphalerite ZnS is dia too, wurtzite lon. «Underlying net» simplifies the structure as ToposPro does: atoms with one bond are removed and atoms with two are replaced by a bond between their neighbours – in quartz the bridging O atoms go and the qtz net of the Si atoms is left. «Not nodes» – the elements that are not part of the net (H by default). For salts tick «Bonds only between different elements»: then in NaCl every ion is bonded to six ions of the other sign (pcu), in CsCl to eight (bcu). The bonds are those of the model (the factor of covalent radii in the settings). A molecular crystal has no framework, and the window says so. Metal–organic frameworks are reduced to their underlying net through building units, as in the standard and cluster representations of ToposPro: «Ligands — nodes» collapses every organic ligand (bonded non-metal atoms containing carbon) into one point, «Ligands and clusters — nodes» also every inorganic cluster: the metal atoms together with bridging O, OH, halides and water. A ligand joining two clusters then becomes an edge. In this way MOF-5 (Zn₄O clusters with terephthalates) gives the pcu net, and Cu₂(COO)₄ «paddle wheels» with linear linkers the square net sql; the node is named in the table by its formula (Cu2). A unit that is infinite itself (a rod, a layer) stays as atoms. «Selected atoms — a node» lets you choose the node: select the bonded atoms of a secondary building unit on the model (a metal cluster with its bridging atoms), and it and all the same groups of the crystal (with the same elements and bonds, as in «Find a fragment…») become nodes, while the organic ligands collapse as in «Ligands — nodes».

**Voronoi – Dirichlet polyhedra** («Crystal → Structure and packing → Voronoi – Dirichlet polyhedra…», as in ToposPro) – the surroundings of an atom without radii or distance cutoffs. The polyhedron of an atom is the part of space nearer to it than to any other atom; its faces lie on the planes bisecting the segments to its neighbours. The upper table lists the independent atoms: the number of faces (the Voronoi coordination number), the volume V per atom, the radius R_sd of the sphere of the same volume and G3 – how close the polyhedron is to a sphere (0.0770 for a sphere, 0.0833 for a cube, 0.0787 for the rhombic dodecahedron of an fcc metal). The lower one lists the faces of the chosen atom: neighbour, distance, solid angle Ω in per cent of 4π and face area. Large faces are bonds and strong contacts, small ones (fractions of a per cent) are distant neighbours that barely touch the polyhedron. In NaCl every atom is a cube of six faces of 16.67 % each to the ions of the other sign, in copper a rhombic dodecahedron of twelve faces of 8.33 %. The polyhedra fill the cell without gaps, so the volumes of all the atoms add up to the volume of the cell. «Show on the model» draws the polyhedron of the chosen atom on its copy nearest the centre of the model – translucent faces in the colour of the atom, like the coordination polyhedra.

![The BFDH shape of a benzoic acid crystal: the faces (hkl), interplanar spacings and shares of the surface](img/crystal-bfdh-en.jpg)

### Powder pattern

![Powder pattern: the curve, the line marks and the table of reflections](img/crystal-powder-en.jpg)

«Powder pattern…» computes the powder X-ray pattern from the atoms of the cell: the atomic scattering factors of neutral atoms, the thermal parameters from the file, the Lorentz–polarization factor. The window has the curve, the line marks under the axis and a table (hkl, 2θ, d, multiplicity, intensity in % of the strongest).

- The radiation – Kα₁ of copper, molybdenum, cobalt, iron, chromium or silver; the 2θ range, the step and the line width.
- «Kα₂» adds the second line of the tube with half the intensity; «Caglioti width» – FWHM² = U tan²θ + V tanθ + W; η is the share of the Lorentzian in the peak shape (pseudo-Voigt).
- «Preferred orientation along» hkl with the parameter r (March–Dollase): r < 1 – plates, r > 1 – needles, r = 1 – no texture.
- «Anomalous scattering» adds the f′ and f″ corrections at the line of the chosen tube (tables of Henke et al., 1993) – noticeable for heavy atoms and near an absorption edge.
- An experimental pattern (two columns: 2θ and intensity) can be overlaid, and the calculation saved to `.xy` or the list of lines to `.csv`.

If the CIF has no list of symmetry operations but has the symbol or the number of the group, the operations are taken from the tables of the 230 groups.

### Surface (hkl)

1. In the «Crystal» panel, section «Surface (hkl)», set the Miller indices (h k l), the number of layers, the number of cells in the plane and the vacuum (Å).
2. Click «Build the surface».
3. You get a slab turned so that the surface lies in the xy plane, with the slab cell on the model. For example, NaCl (111) lies with its face in the plane of the screen.

### Slice between planes (hkl)

«Crystal → Cell and lattice → Slice between planes (hkl)…» leaves on the model the atoms of the block of cells between two parallel planes (hkl): a layer of a layered crystal, a sheet of hydrogen-bonded molecules, a face from the inside. The depth is measured along the normal from the plane (hkl) through the origin of the cell; the window offers a layer 0.9 d thick in the middle of the block (at least 2 × 2 × 2 cells). «Whole molecules» takes a molecule whole when its centre is in the slice. Both planes are drawn on the model. It is the same window as «Planes (hkl) in the cell…».

![A slice of rock salt between two (1 0 0) planes: only the layer between them stays on the model](img/crystal-slice-en.jpg)

### Defect in a supercell

«Crystal → Cell and lattice → Defect in a supercell…» builds a point defect in a supercell n₁ × n₂ × n₃ of the crystal and opens it as a crystal of its own (group P 1) – for a calculation in Quantum ESPRESSO or CP2K.

- **Vacancy** – the atom of the chosen site is removed; **substitution** – its element is changed to the one entered; **interstitial atom** – a new atom is put at the given position (fractions of the supercell). «The emptiest place» finds the point of the cell farthest from the atoms – the centre of the largest void (for rock salt the tetrahedral hole (¼, ¼, ¼), 2.44 Å from the atoms). An interstitial is not put closer than 1 Å to an atom.
- The atom of the cell is its place in the first cell of the supercell. Take the supercell large enough for 8–12 Å between the copies of the defect, and check that the energy does not change with the size.
- **Formation energy**: E_f = E(with the defect) − E(without the defect) − Σ Δnᵢ μᵢ, Δnᵢ – how many atoms of the element were added (+1) or removed (−1), μᵢ – its chemical potential (the energy of an atom in its elementary substance by the same method). Enter the two energies in eV – of the same supercell with and without the defect – and μ («Na -1.30, K -1.03»): the window computes E_f of the neutral defect.

![The window «Defect in a supercell»: a Na vacancy in a 2 × 2 × 2 supercell and the fields of the formation energy](img/crystal-defect-en.jpg)

### Adsorption on a surface

«Crystal → Cell and lattice → Adsorption on a surface…» works with a slab built by «Surface (hkl)» (or a crystal whose cell is a slab): it finds the sites on the upper face and puts an atom or a small molecule on the one chosen.

- **Sites**: over an atom (top), a bridge between two nearest atoms, a hollow of three atoms – fcc (no atom of the second layer under it) or hcp (there is one), a four-fold hollow (the (100) and (110) faces). One site of each kind with the same elements.
- **Adsorbate**: an atom (an element symbol) or CO, NO, OH, H₂O, NH₃ – with the bonding atom down, upright. The height makes the bonding atom stand at the sum of the covalent radii (Cordero, 2008) from the atoms of the site; it can be set by hand.
- The slab with the adsorbate opens as a crystal of its own (P 1). Optimize it with the lower layers fixed; for the copies of the adsorbate not to see each other, build a 2 × 2 slab or larger.
- **Adsorption energy** E_ads = E(slab + adsorbate) − E(slab) − E(adsorbate) – from three energies in eV (the molecule in the same cell); negative means the adsorbate is bound. Compare the sites by E_ads.

![The window «Adsorption on a surface»: the site, the adsorbate, the height and the adsorption energy](img/crystal-adsorption-en.jpg)

### Crystal calculations

A periodic calculation of a crystal is set up in Sextant: the «To the crystal calculation» arrow at the bottom of «Compass · Crystal» opens Sextant with this crystal and the Quantum ESPRESSO program; CP2K can be chosen in the «Program» line. The calculation page is arranged as for a molecule (chapter 8): «Calculation setup» – the task, the method, the basis set (CP2K) or the cutoffs (Quantum ESPRESSO), dispersion, resources, the k grid, the cell, the supercell and the optimization thresholds; the cell charge, spin, DFT+U, occupations and convergence are in «Additional settings…».

![Sextant with a crystal calculation](img/sextant-crystal-en.jpg)

Table: Programs for periodic calculations

| | Quantum ESPRESSO | CP2K | GPAW | SIESTA |
|---|---|---|---|---|
| Basis | Plane waves, SSSP efficiency pseudopotentials | MOLOPT Gaussian basis sets and plane waves for the density, Γ point | PAW and plane waves (the gpaw-data datasets) | PseudoDojo pseudopotentials and numerical atomic orbitals DZP |
| Good for | Small cells, solids | Big cells (from ~10 Å), molecular crystals | Small cells on this computer (macOS, Linux) | Small cells on this computer (macOS, Linux); fast for insulators |
| Tasks | Energy, atom optimization, optimization with the cell, band structure, density of states, frequencies at Γ, phonon branches and density of states | Energy, atom optimization, optimization with the cell, frequencies at Γ | Energy, optimization of the atoms, optimization with the cell, phonon branches and density of states (Phonopy) | Energy, optimization of the atoms, optimization with the cell |
| Methods | PBE, PBEsol, LDA, vdW-DF2, rev-vdW-DF2, vdW-DF-cx, rVV10, PBE0, HSE06 | PBE, PBEsol, revPBE, BLYP, GFN1-xTB | PBE, LDA | PBE |
| Where to run | This computer (macOS, Linux) or a server | This computer or a server | This computer (macOS, Linux) | This computer (macOS, Linux) |

**Features of the methods.**

- PBEsol needs its own pseudopotentials – the «Download pseudopotentials» button (about 60 MB, once).
- The nonlocal functionals vdW-DF2, rev-vdW-DF2, vdW-DF-cx and rVV10 take dispersion into account themselves – do not choose the D3 correction with them. The list of corrections also has Tkatchenko–Scheffler (TS) and many-body dispersion (MBD).
- The hybrids PBE0 and HSE06 give the band gap more accurately than PBE (HSE06 is the standard for semiconductors), but take tens of times longer and work only in the «Energy» task: optimize the geometry with PBE or PBEsol, then compute the energy and the gap with a hybrid.
- GFN1-xTB in CP2K is hundreds of times faster than DFT: it is convenient for a preliminary optimization of big cells, with the geometry refined with PBE afterwards.
- CP2K basis sets: DZVP-MOLOPT-SR – for all elements and for solids; the full DZVP, TZVP and TZV2P exist only for H, C, N, O, F, Si, P, S, Cl.
- The density grid of CP2K (CUTOFF) is proposed by the elements of the crystal (0.240.0): 400 Ry for Si, 450 Ry for C, H, O, 950 Ry with Na and 1250 Ry with Mg – these two keep the 2s and 2p shells in the valence, and on a coarse grid the energy of the cell changes with its size more than the lattice itself costs: an optimization of the cell wanders. A number typed by hand is kept. To check the grid for your crystal, compute «Energy» with CUTOFF one and a half times larger.
- GPAW (0.368.0) computes a crystal in plane waves with PAW datasets: the cut-off comes from the ecutwfc row (Ry converted to eV; «auto» – 500 eV), the k-points from the spacing of the grid, as in Quantum ESPRESSO; it optimizes the whole cell (FrechetCellFilter of ASE). It is there on macOS and Linux; there is no build for Windows, and GPAW is not run on a server yet.
- The phonons of GPAW (0.372.0) are computed by Phonopy with finite displacements: the atoms are displaced by 0.01 Å in a supercell with edges of 10 Å at least (the displacements the symmetry leaves), GPAW computes the forces, Phonopy builds the force constants and gives the branches along the same path as Quantum ESPRESSO and the density of states – the same window, thermodynamics and heat capacity. A supercell of dozens of atoms takes notably longer than the cell itself; the status line shows the progress («displacement 1 of 2»). There is no LO–TO splitting for ionic crystals (no Born charges). Phonopy is installed with GPAW; if GPAW was installed before 0.372.0, install it again. Checked on silicon: the optical mode at Γ is 512 cm⁻¹ (experiment 517), at X – 138, 406 and 460 cm⁻¹ (experiment 150, 410 and 463).
- SIESTA (0.369.0) computes a crystal in DZP atomic orbitals with the PseudoDojo pseudopotentials (those of the molecules), PBE; the density mesh is 300 Ry, the k-points come from the spacing of the grid (Monkhorst–Pack). The optimization is SIESTA's own Broyden, with the cell MD.VariableCell; the pressure is given for an «Energy» too. The rows of the cut-off and of the functional are hidden for SIESTA. It is there on macOS and Linux; SIESTA is not run on a server yet.

**Electronic state** («Additional settings… → Electronic state»):

- **Cell charge** removes or adds electrons; the charge is compensated by a uniform background, so the energies of charged cells of different sizes are not compared directly.
- **DFT+U** – U in eV for a d or f shell, for example «Ni 6.2» or «Fe 5.3, Co 3.3» (the shell can be given explicitly: «Ni-3d 6.2»). It is needed for oxides and fluorides of transition metals and for cerium and uranium compounds. U depends on the program and the projectors – take a value obtained for the same program.
- **Magnetic order** – a spin-polarized calculation, ferromagnetic or antiferromagnetic order. For an antiferromagnet the cell must hold both sublattices: for NiO and MnO set a 2 × 1 × 1 supercell. If the cell contains usually magnetic atoms (V, Cr, Mn, Fe, Co, Ni, Cu, lanthanides, uranium) and spin is off, the program asks before the run whether to turn on antiferromagnetic order.

**Frequencies and phonons in Quantum ESPRESSO.** «Frequencies (Γ point)» – scf, then ph.x at q = 0 and dynmat.x with the acoustic sum rule; for an insulator also the dielectric constant ε∞ and the Born effective charges, and from them the IR intensities of the modes. «Phonon branches and density of states» is computed on a q grid and takes noticeably longer (NaCl – about half an hour on 6 processes). Negative frequencies mean that the structure is not at a minimum or the q grid is too small. The modes at Γ are shown on the crystal model – «Calculation → Frequencies (Γ point)», the branches with the «Show the phonon branches» button.

**Band structure and density of states.** The program sets up the steps of the calculation itself: scf, then the bands along a path through the high-symmetry points of the Brillouin zone or the density of states on a dense grid. «Show the bands» and «Show the density of states» open the plots (energies from the top of the valence band, for a metal from the Fermi level); «Save the data…» – CSV. «Save the picture…» (a button in the window of the plot, or the right mouse button on the plot, the tabs «Bands» and «Density of states» of Spectrum included) – SVG, PDF or PNG on white whatever the theme, with the axes and units labelled: the picture goes straight into a report.

**The band gap** (0.229.0). Under the plot of the bands and in the summary of the calculation the program says whether the gap is direct or indirect, its size and where its edges are: the top of the valence band and the bottom of the conduction band are named by a point of the path («at Γ») or by its place («between Γ and X, 85 % of the way»). For an indirect gap the smallest direct one is given too. The edges are marked on the plot with dots: red for the top of the valence band, green for the bottom of the conduction band. The gap is searched only over the points of the path. A calculation without a hybrid functional usually underestimates it: silicon with PBE gives 0.57 eV against the measured 1.17 eV. For a spin-polarized calculation this line is not shown.

**Heat capacity from phonons** (0.239.0). After the task «Phonon branches and density of states» a third window opens – «Heat capacity»: C_V(T) from 10 to 1000 K from the phonon density of states, the curve of the Debye model with the fitted temperature Θ_D, and the Dulong–Petit limit. The table («Save data…») has C_V, the entropy, the internal and the free energy per mole of formula units and Θ_D(T) – the Debye temperature that gives the same C_V at that T. The calculation is harmonic and gives C_V; experiment measures C_P, a few per cent larger. An example, NaCl: C_V(300 K) = 47.8 J/(mol·K), S = 72.1 J/(mol·K), Θ_D(10 K) = 325 K (experiment: C_P = 50.5, S° = 72.1, Θ_D = 321 K).

**Monolayer of a layered crystal** (0.239.0). «Crystal → Monolayer of a layered crystal» in «Compass · Crystal» cuts out one layer (MoS₂, graphite, h-BN) and opens it as a crystal of its own with 15 Å of vacuum. The layers are recognized by an empty gap of 2.4 Å or more along the c axis.

**Body-centred tetragonal lattice** (0.238.0). For crystals like anatase the band structure now follows the standard path of this lattice (for c > a: Γ–X–Y–Σ–Γ–Z–Σ₁–N–P–Y₁–Z and X–P); before, it had only the general path along the axes. An example, anatase in PBE: an indirect gap of 2.11 eV, the top of the valence band at 87 % of the way Γ–X, the bottom of the conduction band at Γ.

**Optical properties** (0.312.0). The Quantum ESPRESSO task «Optical properties» computes the dielectric function ε(ω) = ε₁ + iε₂: scf, then nscf with empty bands (about three times the occupied ones – transitions up to ~20 eV) on a denser k grid, and epsilon.x – the sum over the transitions between the occupied and the empty bands in the independent-particle approximation, without local fields and excitons. The button «Show ε(ω)» plots ε₁ and ε₂ (the mean of x, y, z); «Save data…» adds the refractive index n and the extinction k (n + ik = √ε), the absorption α = 2ωk/c (cm⁻¹) and the reflectivity R. The summary gives ε∞ = ε₁(0), n₀ = √ε∞, the maximum of ε₂ and the measured ε∞ for known solids. For an insulator the task also computes ε∞ with ph.x (linear response, with local fields) – a check of the scale: epsilon.x of Quantum ESPRESSO 7.6 overestimates ε₂ and ε₁ − 1 exactly four times (silicon: 51.4 against 13.6 of ph.x; NaCl: 7.85 against 2.51 – with any pseudopotentials), and the program divides the spectrum by 4 only when the ratio to ph.x confirms it; a build without the error is kept as it is. Reference values (PBE): silicon ε∞ ≈ 13.6 (11.7 measured), the peak of ε₂ at 3.7 eV (4.2 eV measured – PBE underestimates the gap); NaCl 2.7 (2.34 measured). epsilon.x does not support hybrid functionals.

**Bader charges** (0.311.0). The Quantum ESPRESSO task «Bader charges» runs scf, then pp.x writes the density of the cell on its grid (a Gaussian cube), and Azimuth divides it into basins itself: an atom in Bader's theory (QTAIM) is the region from every point of which the ascent along the gradient of the density leads to its maximum. The charge of an atom is the valence of its pseudopotential minus the electrons of the basin. The division is done right on the grid (Henkelman's method), stepping to the neighbour with the steepest rise; all the density of the cell is shared out, the error from the directions of the grid is hundredths of e. What matters is which density the basins are built from. A cation that gave away its valence electrons has no maximum of its own in the valence density: for MgO magnesium then gets an almost empty basin and +1.98. So for PAW pseudopotentials (the SSSP library uses them for many elements) pp.x also writes the density with the cores, and the basins are built from it while the electrons are counted from the valence one: MgO gives Mg +1.60 (about +1.7 in the literature on finer grids – the grid is set by the density cutoff), NaCl ±0.86. The result is in the summary of the run (the charge and the basin volume per element, the grid, which density the basins came from) and on the model: «Atoms → Charges → Bader charges (Quantum ESPRESSO) on the model»; per atom – bader.csv in the folder of the run. The atoms of an element with different charges (inequivalent sites) get no label on the model – see the table. For CP2K the Bader charges are computed together with CM5 and Hirshfeld («Atoms → Charges → Compute the charges in Multiwfn…»): Multiwfn writes the density of the cell on a grid of 0.25 bohr twice – the valence one and the one with the cores of its library – and Azimuth divides the basins the same way; CsCl gives Cs +0.91. They are in the table of charges and on the model («Bader charges on the model»).

**Topology of the density in critic2** (0.373.0). After the task «Bader charges» the button «Topology of the density (critic2)» appears under the summary when critic2 is installed. critic2 (A. Otero-de-la-Roza) takes the same cube of the valence density, adds the density of the cores of the free atoms (the valence of each element from the output of pw.x), finds all the critical points of the cell – nuclei, bonds, rings and cages – and divides it into basins. The bonds are shown in the same window as for CP2K with Multiwfn: the elements, the length, the bonds per atom, ρ and ∇²ρ at the bond point, H and |V|/G (the kinetic energy G by Abramov, V = ∇²ρ/4 − 2G) and the kind of interaction; below – the charges of the basins. Silicon: Si–Si 2.35 Å, ρ = 0.085, ∇²ρ < 0 (shared); NaCl: Na–Cl 2.82 Å, ρ = 0.012, ∇²ρ > 0 (ionic), six per atom, and weak Cl–Cl paths as in the literature; charges ±0.86 – the same as Azimuth gives. The check of completeness is nuclei − bonds + rings − cages = 0; if not, rings were found twice or missed on the grid of the cube, and the bonds usually do not depend on it. The table is critic2-bonds.csv, the output critic2.cro in the folder of the run.

**Elastic constants** (0.237.0). The task «Elastic constants (a cubic crystal)» computes the cell as it is and 18 strained ones: a stretch along x, a stretch along x with a squeeze along y, and a shear xy, six amplitudes each from −1.5 to +1.5 %. The curvatures of the three curves ΔE/V₀ give C₁₁, C₁₂ and C₄₄, and these give the bulk modulus B = (C₁₁ + 2C₁₂)/3, the anisotropy A = 2C₄₄/(C₁₁ − C₁₂) and the deviation from the Cauchy relation C₁₂ = C₄₄. «Show the plot» draws the three curves with their fits. Compute in the equilibrium cell: optimize it first with the same functional. The atoms are relaxed in every strained cell – in silicon they move under a shear. An example, MgO in PBE: C₁₁ = 276, C₁₂ = 92, C₄₄ = 143 GPa, B = 153 GPa (experiment: 297, 96, 156 and 163 GPa).

**LDA** (0.236.0). The list «Functional» of Quantum ESPRESSO has LDA (Perdew–Zunger). It needs pseudopotentials of its own: the button «Download pseudopotentials» takes from the site of Quantum ESPRESSO the files of the pslibrary library for the elements of your crystal only, and reads the cutoffs from the header of the file. Not every element has an LDA file there – then the program says which one lacks it. An example, silicon: LDA gives a₀ = 5.399 Å, B₀ = 96.7 GPa and an indirect gap of 0.47 eV; PBE – 5.470 Å, 88.8 GPa and 0.57 eV; experiment – 5.431 Å, 99 GPa and 1.17 eV.

**Layers and graphene** (0.235.0). The program recognizes a layer with vacuum (graphene, a slab) by itself – by an empty gap of 7 Å or more along one of the axes. Along the vacuum it takes one k-point, and the band path of a hexagonal lattice stays in the plane: Γ–M–K–Γ. The task «Convergence in the vacuum (a layer)» computes the same layer with a vacuum of 8, 10, 12, 15, 18 and 20 Å. The task «Convergence in the k-point grid» of a layer takes the grids N × N × 1 with N = 6, 8, 9, 10, 12, 15, 18, 24; the table has a column of the Fermi level. Grids with N a multiple of 3 contain the corner K of the zone, where the π and π* bands of graphene touch: such points are green on the plot, and the energy of the two families of grids converges along different curves. If the bands touch at K, a second window opens after a band-structure run – «Dirac cone»: the neighbourhood of K enlarged, the Fermi velocity from the slope of the bands and the hopping integral t of the tight-binding model, which is drawn dashed. An example, graphene in PBE: v_F = 0.83·10⁶ m/s, t = 2.57 eV (experiment: about 1.0·10⁶ m/s).

**Quantum ESPRESSO on Windows** (0.234.0). «Calculation → Install calculation programs…» puts on Windows the build of Quantum ESPRESSO 7.5 from the MSYS2 repository: about 90 MB to download, 140 MB on disk; neither administrator rights nor MSYS2 itself are needed. This build has no MPI: the number of processes in the settings becomes the number of OpenMP threads, so on the same laptop a calculation may run slower than on macOS or Linux. If the computer already has MSYS2 with the Quantum ESPRESSO package, the program finds it by itself. Since 0.244.0 version 7.5 is installed, not the latest 7.6: the 7.6 build of this repository computes the energy on Windows but does not read the files it has saved itself, so the band structure, the density of states and phonons do not run on it. The programs of version 7.5 were run on Windows 11 on silicon: the energy, the bands, the density of states and the phonons at Γ passed. The files are taken from several mirrors of the repository in turn; if none answers, check the network and repeat the installation with the VPN switched on or off. Since 0.241.0 the installer widens the stack of the programs of this build: without it the very first calculation stopped with the code 3221225725. If Quantum ESPRESSO was installed on Windows earlier, install it once more.

**Magnetic crystals: the order and a series in U** (0.231.0). For transition-metal oxides (NiO, MnO, Fe₂O₃) two things matter: which magnetic order is lower in energy and how the U correction changes the gap. The task «Magnetic order (no spin, FM, AFM)» computes the same cell three times: without spin, with the ferromagnetic order and with the antiferromagnetic order chosen in the settings (it needs a supercell that holds it). The task «Series in U (DFT+U)» computes the crystal at U = 0, 2, 4, 6 and 8 eV on the elements given in the DFT+U field. When the run ends the summary opens with a table: the state or U, the energy difference per cell (for the magnetic series only – energies with different U are not compared with each other), the gap, the largest magnetic moment of an atom and the absolute magnetization. A dash in the gap column means a run with smearing: the program does not print the levels of the gap edges there. The summary of any spin-polarized run now shows the magnetization of the cell and the moments of the atoms. An example, NiO in the measured cell (PBE): a nickel moment of 1.33 μB and a gap of 0.8 eV without U, 1.68 μB and 3.1 eV at U = 6 eV; experiment – 1.6–1.9 μB and 4.3 eV.

**What the cell optimization changes** (0.231.0). The task «Optimization with the cell» has a choice: the whole cell, in the ab plane only, the volume only or the shape only. For a layer with vacuum (graphene, a slab) choose «in the ab plane only»: otherwise the program squeezes the vacuum.

**Convergence series** (0.230.0). A plane-wave result depends on two numerical parameters: the cutoff energy and the density of the k-point grid. The tasks «Convergence in the cutoff energy» and «Convergence in the k-point grid» compute the energy of the crystal for several values of one parameter, everything else as in the settings: six or seven cutoffs in steps of 10 Ry around the current one, or six grids from half as dense to twice as dense. «Show the convergence» opens the plot of ΔE per atom from the most accurate point, with a green band of ±1 meV, and a table of ΔE, the pressure and the gap. The summary says from which value the energy is converged to 1 meV per atom and from which the pressure is converged to 1 kbar. The pressure usually converges more slowly: for a cell optimization and the equation of state take the value by the pressure. This table is what a report needs as its convergence check.

**The equation of state** (0.229.0). The task «Equation of state (a series of volumes)» computes the crystal at seven volumes, from 0.94 to 1.06 of the starting one, and fits the E(V) curve with the Birch–Murnaghan equation. The summary gives the equilibrium volume V₀, the parameters of the equilibrium cell, the bulk modulus B₀ and its pressure derivative B₀′. «Show E(V)» opens the points and the curve; «Save data…» writes a CSV with the volumes, energies and pressure. Silicon with PBE gives a₀ = 5.470 Å and B₀ = 88.8 GPa (measured: 5.431 Å and 99 GPa). If the energy minimum lies outside the series, the program says so: the starting cell is far from equilibrium, optimize it first with the task «Optimization with the cell». B₀ is sensitive to the cutoff energy: check it at a higher value.

**Quick xtb calculation of a crystal** – «Calculation → Quick xtb calculation» computes the crystal of the tab at once with GFN1-xTB in CP2K (energy, atom optimization or optimization with the cell), without the Sextant page. CP2K must be installed.

**The crystal project** (0.374.6). The crystal has a «Project» menu too: «List of the crystals of the project», «Add a crystal from CIF…» (a CIF opened while a crystal project is shown joins that project), «Single mode» and «Batch mode» (in batch mode «Run calculation» of Quantum ESPRESSO or CP2K computes all the checked crystals one after another), «Project history and files…». «Remove from project…» (and the Delete key in the list, 0.375.1) takes a crystal out of the list: its file and calculations stay in the folder of the project, «Restore removed» brings them back; the last crystal of a project is not removed.

**After the calculation.** «Calculation → Calculation results…» – the table of crystal calculations in the project (program, task, time, energy, pressure, outcome) and the details of the chosen one: the cell energy, the band gap or the Fermi level, the number of steps, the cell of the last step; the buttons «Calculation folder», «Optimization steps», «Charges…», «AIM bonds…», «To Spectrum». The optimized cell opens in a crystal tab with the «Open the optimized cell» button. CM5 and Hirshfeld charges and AIM bonds (Multiwfn, CP2K calculations) are shown on the crystal model and in the tabs of Spectrum.

For simple solids (Si, Ge, C, SiC, GaAs, NaCl, LiF, MgO, metals – 30 substances; 0.249.25) the summary compares the result with experiment and with PBE of the literature: the lattice constant of the optimized cell («here 5.469 Å – +1.0 % from experiment, +0.1 % from PBE of the literature»), a₀ and B₀ of the equation of state, the gap of the band structure. The measured lattice constant is given without the zero-point vibrations – as a calculation with fixed nuclei gives it (Csonka et al., PRB 79, 155107 (2009)); the gaps – Tran, Blaha, PRL 102, 226401 (2009). The difference from experiment is the error of the method, the difference from PBE of the literature – that of the calculation itself (pseudopotentials, cutoffs, k grid).

**CRYSTAL.** «Calculation → CRYSTAL input file…» writes a CRYSTAL input file (`.d12`): the task (energy, optimization, elastic constants, frequencies at Γ), the functional (PBE0, B3LYP, HSE06, PBE, PBEsol, Hartree–Fock), a basis set from the CRYSTAL library (pob-TZVP, pob-DZVP and others), the pressure and the k grid. Next to it – «Save .d3 for TOPOND…» (a search for all critical points of the density). The program does not run CRYSTAL itself. A CRYSTAL output (`.out`) opens as a crystal with optimization steps, energy and elastic constants; a TOPOND output (`.outp`) – as a table of the critical points of the density.

**The axes of the cell for Quantum ESPRESSO** (0.376.5). The cell is written to the input file so that the symmetry axes of the lattice lie along x, y, z: pw.x finds the whole symmetry of a primitive cell (48 operations instead of 12 for a face-centred cubic one) and computes fewer k-points. The atoms are given in fractions of the cell and do not change.

**MPI processes and SCF mixing** (0.376.6). On this computer pw.x runs on no more processes than the processor has performance cores: a process on an efficiency core holds all the others back. The field «SCF mixing» of the calculation panel sets `mixing_beta`; an empty field – the default of pw.x (0.7).

**The path of a cell in the group P1** (0.378.1). For a cell without recorded symmetry the lattice is found from the cell itself (cubic P, F, I, tetragonal P, I, hexagonal, orthorhombic P), and the path through the Brillouin zone for bands and phonons is that of this lattice. The cell is taken as primitive: a supercell saved in P1 gets the path of its own large cell.

**MACE** (0.377.0). «Sextant → Calculation → Install calculation programs…» installs the machine-learned potential MACE-MP-0 «small» (about 1.5 GB). For now it computes only through a language model (the chapter «Control from a language model»): energy, optimisation, equation of state, phonons, NVT molecular dynamics. The window of the program has no MACE calculations.

### Saving and export

«File → Save the crystal as CIF…» writes the crystal from the file with its symmetry or the slab built. «File → Export» – POSCAR, extended XYZ, a block of cells in CIF (P 1) and a picture. «File → Export → Model for 3D printing…» saves a block of cells or a shell for a printer together with the cell edges.

Theory – in the Atlas: [«Crystals: lattice and cell»](https://www.azimuth-chem.com/atlas/?lang=en#cryst).

## Sextant

Sextant prepares the input file of a calculation and runs it – on this computer or on a computing server. The geometry, the charge and the constraints come from Compass; the result returns to the tab from which the calculation was started.

![Sextant: «Calculation setup» on the left, the calculation card and the input file on the right](img/sextant-en.jpg)

### The Sextant window

- **«Calculation setup»** (on the left) – the program, the task, the method, the basis set and the most common fields (solvent, processes and memory), as well as what the task cannot do without (the scan coordinate, the atoms of a CDA fragment). Under the fields – the «Task settings» of the chosen task. At the bottom of the card – «Additional settings…» and the «Fields…» button: it chooses which fields to keep in the card and which to move into the additional settings («As by default» returns the original set). Since 0.324.0 the fields of that menu are in sections: «General», «Optimization», «Frequencies and thermochemistry», «Properties», «Excited states», «PES scan», «CDA decomposition», «QM/QM2». Since 0.353.0 the menu shows only the fields of the current task; the choice of the others is kept and comes back in a task that has them. All the fields are listed in the task «Custom»: there a field its main task and properties do not use is marked «— not for this task» – it can be ticked in advance. The same menu opens from the button «Fields in the task setup…» in the section «Task» of the additional settings – the fields can be marked right there.
- **The task «Custom»** (0.353.0, ORCA). The calculation is assembled from parts: «Composition» – the main task (energy, optimization or transition state) and ticks for the properties computed with it in one file: frequencies and thermochemistry, NMR, polarizability; with the main task «Energy» also a TD-DFT spectrum and the stability of the SCF solution (with an optimization ORCA would optimize the excited state, and it checks the stability of a single point only – those ticks are then disabled). For example, «Optimization» + «Frequencies» + «NMR» gives «! … Opt Freq NMR»: the frequencies and the shielding at the last geometry. Under «Composition» are the settings of the chosen parts (convergence, temperature, number of states). «Custom» is not for multiconfigurational and coupled-cluster methods – compute those as separate tasks.
- **The calculation card** (top right) – a small model of the molecule (it can be rotated with the mouse), the formula, the number of electrons and the multiplicity; the arrow in the corner leads to the molecule in Compass, and under it, when the tab has a result, the arrow «To the result in Spectrum» (0.309.0). Under the line – where to run («This computer» or «Server»), the program icon with a green check mark if the program is found, the estimated time and «Run calculation».
- **The input file** – under the card. «Expand» gives it the whole column. During a calculation its place is taken by the progress of the calculation.

The buttons of Sextant are icons; what each does is shown in its tooltip.

### Preparing a calculation

1. In Compass build or open a molecule and click «To the calculation settings» (or go to Sextant: `Ctrl+4`).
2. **Program** – ORCA, Psi4, PySCF, VeloxChem, GPAW, SIESTA, AIMNet2, DFTB+, Sparrow, xtb, CREST, MOPAC, GAMESS (US) or NWChem. Programs whose input files have not been checked by a run are marked «not checked». Gaussian is not in the list since 0.358.0: Azimuth reads its outputs but does not run calculations in it.
3. **Title** – the first line of the input file and the name of the calculation files. If the field is empty, the title is made up by itself: formula_method_basis_solvent, for example `H2O_B3LYP_def2-SVP_water.inp`. A title of your own can be typed in Russian – in the file name it becomes Latin letters.
4. **Task** – energy, optimization, frequencies, a spectrum and others (section «Calculation tasks»). The list has only the tasks of the chosen program. When a task is chosen, Sextant itself sets the method, basis set, dispersion and settings recommended for it (for example tight optimization convergence before frequencies, a fine grid for NMR); a hint at the bottom says what was set – everything can be changed.
5. **Method** and **basis set** are chosen by families: click the field – a list of families opens (Hartree–Fock, MP2, GGA, meta-GGA, hybrids, range-separated, double hybrids, coupled clusters; Pople, def2, cc, pcseg basis sets). The lists contain only what the chosen program knows. The tooltip of the button shows the recommendation for this molecule and task; the «★ Recommended: …» item sets it.
6. **Solvent** – CPCM or SMD (SMD – for solvation energies; ORCA), ALPB in xtb, PCM in Psi4, COSMO in MOPAC. **COSMO-RS** (ORCA 6, the task «Energy» only, 0.313.0) – the free energy of solvation by openCOSMO-RS on a ready geometry: ORCA itself computes BP86/def2-TZVPD in the gas and in CPCM, the method and basis of the form are not used. Spectrum does the last step itself from the `.orcacosmo` files and the `.json` job beside the output – so it works with the ORCA build for macOS too, which has no program openCOSMORS. ΔG of solvation (1 mol/L → 1 mol/L) is in the result line. So are ΔG in octanol and logP (octanol/water, 0.316.0): in COSMO-RS the surface of the molecule does not depend on the solvent, so one run in water gives octanol too (the surface of dry 1-octanol is kept with the program). On eight molecules from methanol to hexane logP differs from experiment by 0.1 on average. **Dispersion** – D3(BJ), D3(0) or D4.
7. **Processes and memory per process.** Sextant finds out the number of cores and the memory of the computer or of the chosen server and offers values. Values set by hand stay.
8. **Charge and multiplicity** («Additional settings… → Electronic state»; their values are shown in a line next to the button) are computed from the molecule: N and P with four bonds – +1, B with four – −1, an atom – by Hund's rules, O₂ – a triplet, otherwise the lowest multiplicity for the number of electrons. If changed values do not agree with the number of electrons, Sextant explains what to correct.

A new window starts with B3LYP-D3(BJ)/def2-SVP: without a dispersion correction B3LYP describes stacks, conformers and weak complexes poorly. For a method without D3 parameters (HF, MP2, ωB97X-D) and for xtb the correction is turned off by itself.

> **Note.** Coupled clusters – CCSD(T) in ORCA and Psi4 and DLPNO-CCSD(T) in ORCA – compute only the «Energy»: optimize the geometry with a DFT functional first. CCSD(T) grows as N⁷ and suits molecules of up to about ten heavy atoms; DLPNO gives almost the same (0.1 kcal/mol for water in cc-pVTZ) for molecules of tens of atoms.

> **Tip.** Extrapolation to the complete basis set (0.226.0). The energy of coupled clusters and of MP2 converges slowly with the basis. In ORCA the «Basis» list has the group «Extrapolation to the complete basis set (CBS)»: for instance, «CBS(cc-pVDZ/TZ)» computes the energy in cc-pVDZ and cc-pVTZ and extrapolates the SCF part and the correlation part separately (`Extrapolate(2/3,cc)`). It is offered only for an «Energy» with MP2, CCSD(T) and DLPNO-CCSD(T). Spectrum shows both parts next to the last energy. The TZ/QZ pair is more accurate and much more expensive.

Theory – in the Atlas: [«The hierarchy of methods and Jacob's ladder»](https://www.azimuth-chem.com/atlas/?lang=en#lad), [«Basis sets»](https://www.azimuth-chem.com/atlas/?lang=en#basis).

### Calculation tasks

Table: Sextant tasks

| Task | What it computes |
|---|---|
| Energy | The energy at the given geometry; for ORCA optionally a check of the stability of the wavefunction |
| Optimization | The energy minimum; in «Task settings» – transition state search, convergence, cycle limit, exact Hessian |
| Optimization + frequencies | An optimization and frequencies at its geometry; thermochemistry at the given temperature and pressure |
| Frequencies and thermochemistry | Frequencies at the current geometry without optimization (it must have been optimized by the same method) |
| Transition state + frequencies | A search for a saddle point and its frequencies (there must be one imaginary) |
| UV-Vis spectrum (TD-DFT) | Excited states: the number of states, TDA or full TD-DFT, triplets, natural transition orbitals (ORCA) |
| NMR (shielding) | Shielding constants; in ORCA optionally spin–spin coupling constants |
| Excited state optimization | The geometry of the chosen excited state (ORCA) |
| Relaxed PES scan | A coordinate from the Compass constraints is changed to the final value in a given number of points, the rest is optimized; in ORCA also a second coordinate (a two-dimensional scan) |
| Reaction path (NEB-CI) | The path between the starting and the end structures and the transition state (ORCA) |
| Path from the transition state (IRC) | The descent from a transition state to both minima and the energy profile (ORCA) |
| Fukui functions (N, N+1, N−1) | Three energy calculations as a queue: the molecule, the anion and the cation (ORCA) |
| Donor–acceptor bond CDA | The Dapprich–Frenking charge decomposition analysis: the complex and two fragments (ORCA) |
| Interaction energy with BSSE | Five energy calculations of a pair of molecules with the Boys–Bernardi correction (ORCA) |

Which tasks each program has is in Appendix C. Only the task settings the program writes into its input file are shown; fields the program does not have (a basis set for MOPAC, a method for xtb) are hidden.

**Notes on the tasks.**

- **Relaxed PES scan.** The coordinate is a length, an angle or a dihedral angle from the optimization constraints of Compass (shown in the list with its current value). The points of the scan open in the ☰ panel of Compass with the energy plot; a two-dimensional scan has a ΔE map. In xtb a two-dimensional scan is not made as a grid: two scans go one after the other.
- **NMR with coupling constants.** The «Spin–spin coupling constants» check box of ORCA computes all J between H, C, F, P. Multiplets appear in Spectrum (section «NMR»).
- **Fukui functions.** The ions have a multiplicity one lower (doublets for a singlet). def2-SVPD is recommended: the anion needs diffuse functions, and the geometry must be optimized. At the end Compass opens the N result with the Fukui functions on the model.
- **CDA.** In «Task settings» – the atoms of fragment 1 (the donor) by numbers or with the «From selection» button, its charge and multiplicity; fragment 2 is the remaining atoms. Sextant sets up a queue of three single-point calculations: the complex, fragment 1, fragment 2. Then Multiwfn computes the donation d, the back-donation b, d − b and the repulsion r; a window explains the numbers.
- **QM/QM2 (two layers, ORCA).** For the energy, optimization and frequencies of ORCA a part of the atoms can be computed by the chosen method and basis set, and the rest by a cheap low level: GFN2-xTB (needs xtb; Azimuth passes it to ORCA itself), HF-3c or PBEh-3c. The fields «High level» (the atom numbers or «From selection» of Compass), its charge and multiplicity, and «Low level» are in «Additional settings…» («Fields…» brings them to the card). The charge and multiplicity of the tab are those of the whole system (Charge_Total, Mult_Total in ORCA), the charge of the high level is its own (the * xyz line); the program checks that its electron count allows its multiplicity. The energy of the result is that of the whole system, the line «FINAL SINGLE POINT ENERGY (QM/QM2)»; the plain line above it is the high level alone. ORCA caps the bonds cut between the layers with hydrogens itself.
- **Interaction energy with BSSE.** The structure must consist of exactly two molecules, the pair neutral and closed-shell. Five calculations give ΔE, the BSSE and ΔE(CP) – the interaction energy at frozen geometry; the table `interaction.csv` is in the queue folder.
- **CASSCF and NEVPT2** (0.251.0, ORCA). Methods of the group «Multiconfigurational». The active space is in «Additional settings → Electronic state → Active space»: n electrons in m orbitals around the border of the occupied and vacant ones (a broken π bond, a diradical – CAS(2,2)); the multiplicity is the one of «Electronic state». CASSCF computes «Energy», «Optimization» and «Relaxed PES scan», NEVPT2 «Energy» only (the dynamic correlation correction to CASSCF). Spectrum gives in the line above the tabs the occupation numbers of the active natural orbitals (1.91 and 0.09 – nearly one determinant, 1.00 and 1.00 – a pure diradical), for NEVPT2 also the CASSCF energy and the correction.
- **Broken symmetry** (0.251.0, ORCA, HF and DFT). «Electronic state → Broken symmetry» – «M,N», for example 1,1 for two unpaired electrons on two centres; the multiplicity is set to the high-spin one, M + N + 1 (3 for 1,1). ORCA finds the high-spin state, flips the spins and computes the broken-symmetry solution; Spectrum gives E(HS) − E(BS) and the exchange constant J by Yamaguchi (H = −2J·S_A·S_B), ⟨S²⟩ of both states. There is no spin-contamination warning for such a solution: it is contaminated on purpose.
- **Polarizability** (0.250.0). The box «Polarizability (ORCA)» under the task «Energy» adds `%elprop Polar 1`: ORCA computes the static dipole polarizability analytically (coupled-perturbed equations). Spectrum gives in the line above the tabs the mean α in bohr³ and Å³ and the three principal values of the tensor, next to the dipole moment in debye. The polarizability needs diffuse functions: def2-SVPD, aug-cc-pVDZ – without them α is clearly smaller than experiment.
- **Finite-field method** (0.252.0). The task «Finite field: dipole and polarizability» (ORCA) is a queue of energies at one geometry: without a field (with the analytic polarizability tensor) and in a homogeneous field ±F along x, y and z for the steps 0.0005, 0.001, 0.002, 0.005 and 0.02 a.u. (31 calculations, the block `%scf EField`, VeryTightSCF convergence). At the end μᵢ = −[E(+F) − E(−F)]/2F and αᵢᵢ = −[E(+F) + E(−F) − 2E(0)]/F² of every step, ᾱ and its difference from the analytic value are in the table `finite_field_steps.csv` of the folder of the queue («Анализ»); the bottom of the window names the step whose ᾱ is nearest the analytic one. A large step spoils α by the hyperpolarizabilities, a too small one by the noise of the SCF divided by F²: that is how the step is chosen.
- **Molecular dynamics** (0.253.0). The task «Molecular dynamics» for ORCA and xtb: under it the time (ps) and the step (fs); the temperature of the thermostat is in the row «Temperature and pressure», the same as for thermochemistry (by default in «Additional settings…»; the button «Fields…» brings it to the card). ORCA gets `! MD` and the block `%md` (initial velocities of that temperature, the CSVR thermostat with a 10 fs constant, frames in `trajectory.xyz`), xtb gets `--md` and the block `$md` of the file xcontrol (its own SHAKE of the bonds to hydrogen and heavier hydrogen). At most 2000 frames are written. After the run the frames are the steps of the result: Compass plays them as an optimization, with the energy of every frame; the assessment of the result gives the number of frames, the time and the mean temperature. xtb does thousands of steps in seconds; ORCA starts its modules again at every step (water, B3LYP/def2-SVP — about 6 s a step), so keep DFT dynamics short or use GFN2-xTB in ORCA.
- **Slice between planes (hkl)** (0.254.0). The atoms or whole molecules of the block between two planes (hkl) at a given depth and thickness, the planes on the model (section «Slice between planes (hkl)»).
- **Surroundings of a molecule** (0.255.0). «Molecular shell» gives which atoms of each neighbour touch the central molecule, how many molecules touch it and the contacts by elements; a row of the table selects the neighbour on the model.
- **Nanotube** (0.256.0). «Build → Nanotube…»: a carbon nanotube by (n, m) – open with hydrogens on its ends or periodic as a crystal; the diameter, the period, the chiral angle and metal/semiconductor are in the window.
- **Molecular descriptors** (0.257.0). «Tools → Descriptors (RDKit)…»: Crippen logP, TPSA, hydrogen-bond donors and acceptors, rotatable bonds and Lipinski's rule of five.
- **Properties of the elements** (0.258.0). The «Periodic table» gives the Pauling electronegativity, the covalent and van der Waals radii of an element and colours the table by any of these properties.
- **MMFF94** (0.259.0). «Edit → Geometry → Optimize (MMFF94, RDKit)»: the MMFF94 force field by RDKit for the selected atoms or the whole molecule, next to UFF.
- **GROMACS and LAMMPS trajectories** (0.260.0). `.gro` files and LAMMPS dumps open as steps in the result panel; the elements come from the atom names or the column element.
- **RDF and MSD** (0.261.0). «Calculation → Calculation steps → RDF and MSD of the trajectory…»: g(r) with the number of neighbours in the first shell and the mean square displacement with the diffusion coefficient for GROMACS and LAMMPS trajectories.
- **Defects in a supercell** (0.262.0). «Crystal → Cell and lattice → Defect in a supercell…»: a vacancy, a substitution and an interstitial atom (with a search for the largest void), the formation energy from two calculations and the chemical potentials.
- **Adsorption** (0.263.0). «Crystal → Cell and lattice → Adsorption on a surface…»: the top, bridge, fcc, hcp and four-fold hollow sites of the face of a slab, an atom or a molecule over the site chosen, the adsorption energy from three calculations.
- **Find a contact** (0.264.0). «Crystal → Intermolecular interactions → Find a contact…»: the contacts of a pair of elements (Cl···Cl, S···O…) up to a given distance – as a list and on the model.
- **Kinetics of a mechanism** (0.265.0). «Kinetics…» of the reaction diagram: the concentrations of the minima against time from the Eyring constants, the half-life and the rate-determining transition state.
- **QM/QM2** (0.266.0). Two layers of ORCA: the atoms of the high level by the chosen method, the rest by GFN2-xTB, HF-3c or PBEh-3c; the energy of the result is that of the whole system.
- **Bond lengths against the CSD** (0.269.0). «Tools → Bond lengths against the CSD…»: every bond against the mean length of bonds of the same kind in crystals, z = (r − d)/σ, unusual ones selected on the model.
- **Bonds of metals against the CSD** (0.270.0). «Tools → Bond lengths against the CSD…» also checks the bonds of metals to common ligands (halides, oxo, water, amines, pyridine, bipyridyl, phosphines, CO, Cp, Cp*) after the tables of Orpen et al. 1989.
- **Symmetry of the orbitals** (0.271.0). The irreducible representations of the orbitals of ORCA with `UseSym` – in the table and on the level diagram of the orbitals window; «Character table…» opens the group in the Handbook.
- **Symmetry of all orbitals** (0.272.0). The orbitals ORCA did not label are labelled by their behaviour under the operations of the group (checked against ORCA's labels); the box «Symmetry of the molecule – UseSym (ORCA)» in Sextant.
- **What the update brings; «?» by the calculation programs; a link to ORCA** (0.285.0). The update window lists what is new after your version; the version on the site.
- **Changelog: the latest ten versions** (0.284.0). The «Whole history» button; one version of the program, no versions of the sections.
- **η²-Alkenes and alkynes, aryloxides, chelating carboxylates** (0.283.0). In «Bond lengths against the CSD…».
- **More ligands of Orpen** (0.282.0). Phenanthroline, nitriles, isocyanides, η⁶-arenes, alkoxides, carboxylates, acetylacetonate, thiolates in «Bond lengths against the CSD…».
- **Five-membered heteroaromatic rings against the CSD** (0.281.0). «Bond lengths against the CSD…» checks the bonds of pyrrole, furan, thiophene, pyrazole, imidazole, isoxazole by their position in the ring.
- **Character tables: 41 groups** (0.280.0). Groups with complex characters (two rows with ε), C5v, C6v, D4–D6, D5h–D8h, D4d, D5d, O, I, Ih and the linear ones are added; «Character table…» in the orbitals window opens for them.
- **Approximate symmetry of the orbitals** (0.279.0). A checkbox in the orbitals window: labels «≈» in the group the geometry is off by up to 0.3 Å.
- **Symmetry of the orbitals of large molecules** (0.278.0). More than 150 atoms (up to 1000) – by a fast search of the group of its own.
- **Composite labels of linear molecules** (0.277.0). A mixed set of σ and π – 3σg+1πu.
- **Accidentally degenerate orbitals** (0.276.0). A set of mixed orbitals of different kinds – a composite label 5e₁+5e₃.
- **Symmetry of the orbitals of linear molecules** (0.275.0). σ, π, δ … with g/u in D∞h: 1πg of CO₂, 5σ of CO.
- **Symmetry of the orbitals in every group** (0.274.0). Labels in the groups with complex characters (C₃, S₄, C₃h, T) and outside the Handbook (C₅ᵥ, C₆ᵥ, D₅h, D₅d, D₄d, Ih) as well.
- **Symmetry of the orbitals of any program** (0.273.0). Without UseSym and for Gaussian, Molden: the point group of the molecule, axes after Mulliken, the representations from the orbitals themselves, degenerate ones too (e, t).
- **Start from the orbitals of a previous calculation** (ORCA, MORead) – after a broken calculation, for another method or a close geometry: «Additional settings → Initial guess».

**Chains of calculations.** «Calculation → Chain of calculations» (and chains in the «Task» list): «Optimization + frequencies → UV spectrum (TD-DFT)», «… → NMR», «… → energy in a bigger basis set», «… → UV spectrum → NMR». Each step is computed at the geometry of the previous one; the following steps can have their own method and basis set. A chain runs as a queue; if a step fails, the following ones are not computed.

**Hyperfine coupling** (0.378.0). The tick «Hyperfine coupling (A iso, ORCA)» under the task «Energy» adds the isotropic constants A iso of all the nuclei of a radical (`%eprnmr`); the values in MHz are in the output file. An open shell is needed: a singlet is refused. The basis sets EPR-II and EPR-III (H, B–F) are there for such calculations; def2-QZVPP is added too. The H atom, UKS B3LYP: EPR-III gives 1449 MHz, def2-TZVP – 1327 MHz against the experimental 1420 MHz.

**GFN2-xTB in ORCA** (0.378.0). With the method GFN2-xTB in ORCA the frequencies, «Optimisation + frequencies» and the search for a transition state (with a numerical Hessian) are available too.

### Additional settings

«Calculation → Additional settings…» (or the icon with sliders) – a window with sections on the left and the page of the section on the right.

![«Additional settings»: the sections on the left, the page «Electronic state» on the right](img/sextant-advanced-en.jpg)

- **Task** – the title of the calculation, dispersion and the fine settings of the task that are not kept in the card.
- **Electronic state** – charge and multiplicity (values changed by hand are marked); for crystals – the cell charge, spin, magnetic order, DFT+U.
- **SCF and integration** – SCF convergence, difficult convergence (ORCA SlowConv / VerySlowConv, damping in Psi4), the DFT grid, a calculation without RI, RIJCOSX and AutoAux (ORCA).
- **Relativistic corrections** – DKH2, ZORA or X2C (ORCA). Sextant substitutes the recontracted basis set itself: def2-TZVP becomes DKH-def2-TZVP, ZORA-def2-TZVP or x2c-TZVPall; heavy atoms (Rb–Rn, Ac–Lr) with DKH and ZORA get all-electron SARC.
- **Basis sets by element** – a basis set of its own for some elements, for example `Fe=def2-TZVP; Cl=def2-SVP`; the other atoms take the basis set of the calculation.
- **Initial guess** – the orbitals of a previous ORCA calculation (MORead) or, without them, how the SCF starts (0.250.0): the default start of ORCA (PModel), the Hückel method, atoms (PAtom) or the core only (HCore). The default is almost always the best; HCore is the crudest and may converge to another solution – this is how the ways to start the SCF are compared.
- **Properties and output** – charges (Mulliken, Hirshfeld, NBO – the NBO program is needed), orbitals in the output. «NBO (Azimuth, without the NBO program)» (0.307.0): ORCA computes as usual, and Azimuth itself does the NBO analysis from the orbitals of the result – the «NBO» tab of Spectrum computes it as soon as it is opened.

**Lanthanides and actinides without a relativistic Hamiltonian** (0.381.0). With a def2 basis and no relativistic correction, lanthanides in ORCA are computed with the pseudopotential Def2-ECP (28 core electrons), actinides Ac–Lr – with the basis def-TZVP and the pseudopotential def-ECP (60 core electrons); Sextant puts them in by itself. This is a cheap level for a geometry; with DKH and ZORA a heavy atom gets the all-electron SARC as before. The D3 correction has no parameters for elements heavier than plutonium – take D4 with them. Fr, Ra and elements heavier than Lr are not supported; Psi4 refuses f elements.

Theory – in the Atlas: [«Solvent models»](https://www.azimuth-chem.com/atlas/?lang=en#solv), [«Intermolecular interactions»](https://www.azimuth-chem.com/atlas/?lang=en#disp), [«Heavy elements»](https://www.azimuth-chem.com/atlas/?lang=en#rel).

### The input file

The text of the input file is shown to the right of the settings and changes with them. The file can be edited right there (ORCA, Psi4); xtb has a command line instead of a file, and it is not edited. Before a run Sextant checks the file: an unclosed block, an atom line without three numbers, no charge and multiplicity, an unclosed bracket – it highlights the lines and asks whether to run it so. If the settings or the molecule changed after an edit, Sextant says that the file was not rebuilt; «Rebuild the file from the settings» brings back the generated one.

**The editor** works like a programmer's text editor: line numbers, syntax highlighting of the chosen program, highlighting of the matching bracket, a find and replace panel (case, whole word, regular expression, «In selection»), a status line. A right-click opens a menu with the submenus «Find and go to», «Lines», «Case», «View»; `F1` shows all keys (Appendix B).

**The «Edit» menu** of Sextant: undo and redo, find, replace, go to line, «Insert block» (ORCA – `%pal`, `%maxcore`, `%scf`, `%geom`, `%tddft`, `%cpcm`, `%output`, `%freq`, `%moinp`; the block goes where the program expects it), «Check the input file», «Rebuild the file from the settings», «Copy the input file».

**Your own input file.** A ready ORCA input file (or a Gaussian one — then the molecule and the settings go to ORCA and the file is not kept: Azimuth no longer runs Gaussian, 0.358.0) opens with the folder icon at «Input file» or «File → Open an input file…»: the molecule, charge, multiplicity, program, method, basis set and task are taken from it, and the file itself is run as it is.

**Save and run by hand.** «File → Save the input file…» writes the file; «Edit → Copy the input file» puts the text on the clipboard.

### Running and following a calculation

1. Click «Run calculation» (`Ctrl+Enter`). The folder icon next to the button chooses where the calculation folders are created.
2. The **progress of the calculation** appears in place of the input file: the time, the stages («✓ The self-consistent field converged», «The geometry is optimized»), the cycles and the last energy. Back to the file – the «Input file» button on the card, again to the calculation – «Calculation window».
3. «Program output» opens the output file itself and follows it while the program writes (search, «Follow the end», «Open in an editor»).
4. «Stop» (`Ctrl+.`) interrupts the program together with all its processes.

In other sections the progress of a calculation is opened by the icon on the left panel (the background work indicator); in Sextant also by «View → Calculation window». **«View → Calculation in a separate window»** (0.249.47) is the second mode: in Sextant too the calculation runs in a window of its own and the input file stays in its place (handy with a large screen or a second monitor). The choice is kept; unchecked, the calculation is a card in the place of the file again.

When the calculation ends, the calculation window shows «Go to Compass» (optimization steps, frequencies, orbitals) and «Go to Spectrum» (frequencies, spectra, thermochemistry). If the calculation broke off with an error or was stopped, but there already were optimization steps, they still go to the tab: the last geometry becomes its structure (`Ctrl+Z` brings back the previous one).

After the end of any calculation the temporary files of the program are deleted from the calculation folder (ORCA `*.tmp` and others); the results, orbitals (`.gbw`, `.chk`), the Hessian and the input file stay.

### Calculation doctor

If the program ended with an error, Sextant writes under the progress what happened and what it may be connected with: the SCF did not converge, not enough memory, an error in the input file, no basis set for an element. The details are at the end of the program output.

If there is a reliable fix, a button with it appears under the description of the problem, for example:

- «Repeat with difficult SCF convergence»;
- «Continue from the last geometry, cycles: 200» – for an optimization that did not converge or was stopped;
- «Repeat: 4 processes, 2000 MB memory per process», «Repeat on one process»;
- «Repeat with the def2-SVP basis set»;
- «Shift along the imaginary mode and optimise again» – if an optimization with frequencies ended with an imaginary frequency: the molecule is shifted along the mode by 0.15 Å at the most mobile atom, and a new optimization runs with tight convergence. Above the button the card says what was found: a saddle, or a small imaginary frequency (under 30 cm⁻¹) – an almost free rotation of a group or noise of the Hessian, when the geometry is practically a minimum.

A click puts these settings into Sextant and runs the calculation again; the previous calculation and its files stay. The doctor changes the method, the basis set and the multiplicity only when the button says so. There is no button if there is no reliable fix (for example the disk is full), if the input file was edited by hand or the calculation belongs to a queue – then only advice remains.

### Calculation queue

A queue runs the same calculation for many structures: conformers after a search or a set of structures (several files, an SDF database, the molecules of a project).

1. Click the «Calculation queue for the set…» icon at «Input file». The window has the list of structures with the ΔE of the search; the lowest ones within 3 kcal/mol are checked, «How many» checks the first N, a check box adds or removes any of them.
2. «Choose for the queue» – Sextant goes into queue mode: a blue bar «Queue: N of M · …» appears in the card («Change the choice…», ✕ – back to one calculation), the button is called «Run the queue (N)».
3. Set up the calculation – the same settings for all. The charge and multiplicity are taken from the tab (for conformers) or from the bonds (for each structure of a set). A file edited by hand does not go into a queue.
4. Run the queue. The calculation window has a list (✓ done, ✗ error, ▶ running); «Skip» stops the current calculation and goes to the next one, «Stop» stops the whole queue. An error in one calculation does not stop the queue.

All calculation folders of a queue lie in one folder «…_batch_<program>». At the end – the table `Анализ/batch_energies.csv` (E, G with frequencies, ΔHf for MOPAC, differences, Boltzmann populations) and the conformers on the «Conformers» page of the Compass panel, sorted anew: by G if all had frequencies, otherwise by E, for MOPAC by the heat of formation. A queue left when the program was closed is continued by the «Resume the queue» icon; at the next start the program itself asks «Open the queue?» and opens its project in Compass. **Saved queues** (0.249.34) are opened by «Calculation → Calculation queue → Saved queues…» or the button «Queues…» of «Calculation history». On the left — the list of the queues: the name, the program, the date, done ✓ and failed ✗, «running». On the right — the summary, the filter «Show» (all, done, failed, running and waiting) and the table with ΔE, kcal/mol, from the lowest energy of the queue. Under the table two groups of buttons: for the selected rows («Open result», «Diagnostics», «Original structure to Compass», «Prepare a repeat of the selected…», «Check on the server», «Select the problems») and for the whole queue («Continue the queue», «Finished structures to Compass», «QTAIM for the whole queue», «Descriptors and logK…», «Folder»).

**Input files for a set.** The «Input files for the whole set of structures…» icon writes a file for each structure with the same settings – to compute them outside the program.

### Calculations on a server

Sextant sends calculations to a computing server over SSH: with a SLURM queue or without one. ORCA, MOPAC and xtb (0.249.29) are run on a server, and for crystals Quantum ESPRESSO and CP2K.

#### The server profile

«Server…» in the calculation card (or the «Server» menu) opens the profile window. There can be several profiles: «New profile», «Delete profile».

- **Login:** address, port, user name, password, a jump server (ProxyJump).
- **Calculations on the server:** the calculations folder on the server, environment lines, «SLURM: partition / time» and «SLURM: account / QoS».
- **VPN:** an OpenVPN Connect profile for a server behind a VPN.

The password does not go into the settings of the program: it is kept until the program is closed, and with the «Remember…» check box – in the system store: the Keychain on macOS, the Credential Manager on Windows.

> **Tip.** The most reliable way is to log in without a password. «Login without a password» creates a key of the program and writes it to the server once, with the password – after that no password is needed and it is not stored anywhere. On Windows a login by key is required: without a key the password would be asked for every command.

**Environment lines** – commands run before the program on the server, for example `module load orca-6.1.1`. Empty – ORCA is found on the server by itself. The «Environment lines for» list sets lines for all programs or for one only (ORCA, MOPAC, xtb, Quantum ESPRESSO, CP2K): so the lines of one program do not get into the jobs of another. `#SBATCH` lines (`--gres`, `--constraint`) can also be written here – they go to the beginning of the job script.

**SLURM: partition and time.** The values go into every job as `#SBATCH -p / -t / -A / --qos`; empty – the defaults of the cluster. On big clusters a job without a time limit gets little time or is not accepted.

**Check.** «Check the connection» shows whether the server answers. «Check resources» logs in to the server and shows the free cores and memory, as well as the programs – in PATH, among the modules, in conda environments, in `/opt` and in the home folder; for a program outside PATH the needed environment line is written by itself. After that the server is polled every 5 seconds: a check mark at the icon – connected, a cross – not (the reason is in the tooltip).

**VPN.** If the server is behind OpenVPN, choose an OpenVPN Connect profile (or «Import .ovpn…»): the program connects the VPN by itself when the server does not answer. The «Connect the VPN» and «Disconnect the VPN» buttons are in the VPN card; the check box «Disconnect the VPN after the calculations».

![A server profile: the address, port, login, password (in the Keychain if you wish), a jump host](img/sextant-server-en.jpg)

#### How to run on a server

1. Choose «Server» in the calculation card. The «Processes» and «Memory» fields get a recommendation from the free resources of the server.
2. Click «Run calculation». The input files are uploaded to the server, the job is put into the SLURM queue; the program follows it and downloads the result.
3. A calculation on the server goes on after the program is closed. At the next start «View → Calculation history…» → «Check on the server» follows it again and downloads the result without sending anything anew.

While a calculation runs on the server, the next one can be started: the running one goes into a window of its own, and the Sextant card takes the new one. «Server → Other calculations on the server» – the list of such windows (▶ running, ✓ finished). A calculation on this computer and calculations on the server run at the same time.

**A queue on a server** is sent as one job: one archive, one SSH command, one SLURM job (`batch.sh`) that computes the calculations in order. «Skip» ends the current calculation, «Stop» cancels the queue job.

**A server without SLURM.** The calculation starts at once (through `nohup`) and runs by itself; in the program it looks like a queue job. It can be started only when cores are free: together with the new calculation at most 80 % of the server's cores may be busy. A queue of several calculations is not sent to such a server.

**Reliable transfer.** The result files are first downloaded into a temporary folder and get into the calculation folder only when their size matches what the server reported; a broken transfer is repeated up to three times. When the connection breaks, the calculation window writes what was known last, and the watcher waits for the connection by itself. A calculation is considered successful only by the mark of the normal end of the program in the output.

**The cluster queue.** «Server → Cluster queue…» – the SLURM jobs on the server (squeue): number, name, user, state, time, nodes, cores, node or the reason for waiting; Azimuth calculations are highlighted in blue. The table is reread every 30 s («Refresh by itself»). «All users» shows other people's jobs too, «Cancel the chosen» cancels your own jobs (scancel) after a question.

**The time limit** (0.387.0). When no more than 15 minutes or a tenth of the time limit of the SLURM job is left, the window of the calculation says: «… min are left to the time limit…». A calculation the server ended at the limit is named so; its orbitals and last geometry are downloaded, and the calculation can be continued from them («Additional settings → Initial guess»). Only the administrator of SLURM can raise the limit of a running job.

**Whole cores** (0.383.0). The job asks SLURM for whole cores (`--threads-per-core=1`): on a server with two threads per core every process gets a core of its own, not one of its two threads.

#### Files on the server

The «Files on the server» icon next to «Server…» opens a two-panel window: this computer on the left, the server on the right.

- `Enter` or a double click – enter a folder or open a file in Azimuth (a file from the server is first downloaded into «<calculations folder>/from-server»).
- `F3` – view, `F4` – edit a text file (a file from the server is saved back), `F5` – copy to the other panel, `F6` – move, `F7` – new folder, `F8` – delete (with a question; irreversible on the server, to the Trash on the computer).
- Files can be dragged from the Finder or Explorer into either panel, between the panels and out of the window.
- `F1` shows all keys of the window (Appendix B).

### Calculation history

«View → Calculation history…» – the last 60 calculations started from Sextant: when, where (this computer or a server), what, and what state they are in now. «Open the result» opens the output of a finished calculation, «Folder» – its folder, «Check on the server» follows a server calculation again. If the connection broke at the moment of queuing, the calculation is marked «not known whether the server accepted it – check»: the check finds the job by the mark of the upload. A calculation closed before sending is marked «prepared, not sent» – it has to be started anew. «Clear the list» removes the entries; the calculation folders stay on the disk.

### Back to Compass

The arrow next to the heading of the input file and the arrow in the corner of the calculation card return to the molecule in Compass – for example to correct it before the calculation. The result of a calculation started from Sextant returns to the Compass tab from which it was started.

## Spectrum

Spectrum reads the result of a calculation: energies and convergence, vibrations and IR, UV-Vis, NMR, thermochemistry, orbitals and electron density analysis. It reads the outputs of ORCA, Gaussian, Psi4, xtb, MOPAC, NWChem, Q-Chem, GAMESS (US), Firefly, PySCF, VeloxChem, GPAW, SIESTA, DFTB+, Sparrow, OpenMolcas, Dalton and CFOUR, and for crystals Quantum ESPRESSO, CP2K and CRYSTAL.

### How to open a result

- The result of a calculation from Sextant opens by itself – in the tab from which the calculation was started.
- «File → Open…» – an output of ORCA (`.out`), Gaussian (`.log`), xtb, Psi4 and other programs.
- An output of Quantum ESPRESSO (`pw.out`) – «File → Open…» or dropped on the window (0.249.1): in the folder of a run of a crystal project it opens that project with this run in Spectrum; elsewhere the crystal of the output becomes a new project, the run is copied into it (without the folder `out` of the wave functions), and Spectrum shows its results.
- «File → Open orbitals…» – Molden, fchk, an ORCA output; «File → Open CUBE (3D)…».
- Teaching ORCA results (energy, vibrations, an orbital) are in the menu «File → Teaching examples» (0.249.35), without files.
- «Result → Use geometry from result» moves the final structure to Compass.

The file name, the program, the termination and the energy are in the status line at the bottom. The folder icon in this line opens the «Анализ» subfolder of the result – the CSV tables of all analyses and the outputs of Multiwfn.

**MOPAC results.** If an `.aux` file with the same name lies next to the `.out` (the `AUX` keyword), the optimization steps, charges, dipole, vibrations and orbitals are read from it. MOPAC gives the heat of formation ΔHf (kcal/mol at 298 K), not the total energy: it can be compared only with MOPAC results by the same method, so a MOPAC result does not go into the reaction diagram. MOPAC does not print IR intensities – its vibrations have only frequencies and animation; the empty IR plot says so. Its «TRANSITION DIPOLE» is not the derivative of the dipole along the mode and is not converted to km/mol.

> **Note.** MOPAC computes frequencies at the geometry it was given, without optimizing it. If the gradient norm is greater than 1 kcal/(mol·Å), Spectrum warns that the point is not stationary.

### The tabs of Spectrum

The tabs are gathered under three common ones:

- **Result** – energies and frequencies, convergence, thermochemistry, experiment;
- **Spectra** – vibrations and IR, UV-Vis, NMR;
- **Wavefunction** – maps and profiles, density of states, delocalization, electron density topology, NCI.

The tabs of the chosen group are a second row above the page; a group opens on the tab last chosen in it. Only tabs that have something to show are shown.

![Spectrum: the «Energies and frequencies» tab of an optimization result – the energy of each step; at the bottom – the information of the status line](img/spectrum-optimization-en.jpg)

### Energies, convergence and thermochemistry

- **Energies and frequencies** – the program and its version, the final energy and the method, whether the termination was normal, whether the optimization converged, warnings. The line above the tabs gives, for ORCA, the iterations of the last SCF, the dipole moment, the polarizability (when computed) and, for open shells, ⟨S²⟩ next to S(S+1) of the pure state (0.250.0); when ⟨S²⟩ exceeds S(S+1) by more than 10 %, the warnings name the spin contamination. The spin populations of the atoms are on the model of Compass (section «Properties and electron density on the model»).
- **Convergence** (for an optimization) – the energy of each step and the convergence criteria with their thresholds on a logarithmic scale: one sees which criterion holds the optimization back.
- **Thermochemistry** (for a frequency calculation) – the zero-point vibrations, the corrections to E, H and G and the total H and G at the chosen temperature and pressure; the entropy by contributions; the symmetry number σ from the point group. Grimme's «quasi-RRHO» softens the contribution of modes below 100 cm⁻¹. Imaginary frequencies are not counted, and this is said. For MOPAC instead of the total energy – ΔHf(T) = ΔHf(298 K) + H(T) − H(298 K), as MOPAC itself computes it. For a result of ORCA (0.249.44) «quasi-RRHO» is on at once – ORCA computes the entropy so; the row «G printed by the program» (ORCA «Final Gibbs free energy», Gaussian «Sum of electronic and thermal Free Energies») stands next to our G, and how much they differ is said. When the program took another σ (ORCA takes 1 when it finds no symmetry), this is said: set the same σ to compare.
- **Experiment** (0.249.25; for the 30 molecules of the course – water, ammonia, benzene, acetone and the others of the set) – the computed frequencies paired with the measured fundamentals of NIST CCCBDB (in order, a degenerate one as many times as its degeneracy), the differences, the factor for this molecule and the CCCBDB factor of the level; the bond lengths and the dipole moment next to experiment; the measured ionization energy and ΔfH°(298 K) of the gas; the link to the page of the molecule in CCCBDB. The molecule is told by its bonds. For another molecule (up to 40 atoms) «Find in CCCBDB» (0.249.27) looks for it on the network: the CAS number by the SMILES from PubChem, then the page of the molecule in CCCBDB (about two thousand molecules; some have the measured harmonic frequencies too – against them the error of the method itself shows, without the anharmonicity). What is found is kept on the computer: no network the second time. Since 0.309.0 the search starts by itself as soon as the tab is opened (once per result); while it runs, a lens glides over the computed spectrum in the middle of the tab. If there are no data, it is said in the middle of the tab with the button «Search again»; if the molecule has a page in CCCBDB but no measurements on it (as ferrocene), that is said too; without the network – «No connection to CCCBDB» and «Retry».

Theory – in the Atlas: [«Thermochemistry from frequencies»](https://www.azimuth-chem.com/atlas/?lang=en#thermo).

![The tab «Thermochemistry»: the zero-point energy, the corrections to E, H and G and the entropy by contributions](img/spectrum-thermochemistry-en.jpg)

### Vibrations, IR and Raman

![The «Vibrations and IR» tab](img/spectrum-vibrations-en.jpg)

The vibrations are numbered from 1 for every program (0.249.48); the zero modes of translation and rotation that ORCA prints are not shown, and the number of the mode in the output of the program is in the tooltip of its number.

The «Vibrations and IR» tab – the table of frequencies and intensities, imaginary frequencies, the IR spectrum and the animation of the chosen vibration.

- Displacement arrows – optionally in both directions; «GIF…» saves one period of the vibration, «XYZ frames…» – the same period as frames.
- «Displace +» and «Displace −» move to Compass the geometry shifted along the mode (section «How to leave a saddle point»).
- **The scaling factor** multiplies the frequencies of the spectrum by the scaling factor of the method and basis set from NIST CCCBDB (0.960 for B3LYP/6-31G*): harmonic frequencies are higher than the observed ones, and with the factor the spectrum is closer to experiment. The factor is set by itself from the method and basis set of the result; the table of modes stays as in the output.
- **Raman.** If the result has Raman activities (ORCA with the «Raman» check box in Sextant), a choice «IR / Raman: activity / Raman: intensity (532 nm)» appears above the plot, and the table gets the activity (Å⁴/amu) and the depolarization ratio ρ: ρ = 0.75 – a non-totally-symmetric vibration, ρ < 0.75 – a totally symmetric one. For a molecule with a centre of symmetry a vibration is seen either in the IR or in the Raman spectrum – the rule of mutual exclusion.
- **VCD.** If the output has the rotational strengths of vibrations (ORCA `%freq DoVCD true end`, Gaussian `Freq=VCD`), the «VCD» view of the spectrum shows bands going up and down from zero, and the table of modes gets an «R VCD» column.

Export – SVG, PDF, PNG and CSV.

**Choosing a mode** (0.375.8). Choosing another mode does not stop the animation: the new mode moves at once.

Theory – in the Atlas: [«Normal modes»](https://www.azimuth-chem.com/atlas/?lang=en#nm).

### UV-Vis, ECD and emission

![The «UV-Vis» tab: TD-DFT transitions and the absorption spectrum](img/spectrum-uv-en.jpg)

The «UV-Vis» tab – TD-DFT or CIS transitions and the spectrum in eV, nm or cm⁻¹; the band width.

- **Circular dichroism (ECD).** If the output has rotational strengths (ORCA prints them for TD-DFT by itself, Gaussian for `TD`), a «View» choice appears above the plot: «Circular dichroism (ECD)» shows the Δε spectrum with its sign, and the table gets an R column. The mirror isomer has a mirror spectrum, an achiral molecule has none. ECD is compared with experiment to find the absolute configuration (R or S).
- **Emission** – after an excited state optimization: the energy of the light from the relaxed geometry (fluorescence of a singlet or phosphorescence of a triplet), the absorption of the same state at the initial geometry, the Stokes shift, the oscillator strength and the radiative lifetime.
- **Natural transition orbitals (NTO)** – under the table of states, the «from → to» pairs of the chosen state with their weights; the compass icon puts the hole orbital or the particle orbital on the model.

**Excitation analysis** (a file of orbitals and Multiwfn are needed) computes for each state the distributions of the «hole» (where the electron left from) and of the «electron» (where it came) and their indices: D – the distance between the centres, Sr – the overlap, H – the size, t (t > 0 – the hole and the electron are separated), Δr – the charge transfer length, HDI and EDI – delocalization. The «Character» column says whether the excitation is local or a charge transfer. «Hole and electron on the model» shows both surfaces in Compass.

**Charge transfer…** – set the fragments by atom numbers or take the atoms selected in Compass and click «Calculate». The window shows what share of the excitation is a charge transfer between the fragments and what share is a local excitation, how many electrons moved between each pair of fragments, and a heat map of the transition matrix.

Theory – in the Atlas: [«Excited states and spectra»](https://www.azimuth-chem.com/atlas/?lang=en#exc).

### NMR

The «NMR» tab – shieldings and chemical shifts relative to the chosen reference (for example TMS by the same method); equivalent atoms are merged.

- The reference is kept for each level of calculation (method, basis set, solvent). «Compute TMS at this level» sends to Sextant a TMS input file with the settings of the result; when the TMS result opens in Spectrum, the reference is remembered by itself, and the shifts appear for all results of this level.
- **Multiplets (coupling constants)** – if spin–spin coupling constants were computed: the spectrometer frequency (¹H, MHz), «¹H decoupled» for ¹³C, the «Multiplet» column in the table («qd, J = 7.2, 1.2 Hz») and the chosen signal on a hertz scale. The splitting is first-order; when Δν/J is less than 5, the program warns about strong coupling. The J of equivalent atoms are averaged.
- **Compare with experiment…** (0.231.0) – a window for the chosen nucleus. Type the measured shifts, one signal per line. Without atom numbers the signals are matched by their order (the largest computed shift with the largest measured one): that is the assignment the calculation proposes. With atom numbers («C1 77.2», «H3 H4 H5 2.15») the match follows your assignment, and a part of the spectrum is enough. The window shows the table «computed – measured – deviation», the mean absolute error (MAE), the largest deviation and a plot. The linear correction: a straight line σ = a + b·δexp is drawn through the points, and the shifts are recomputed as δ = (σ − a)/b; it needs no reference (TMS). The line is fitted to the same signals the error is computed from, so with few signals the error after the correction is too low. If two computed signals are closer to each other than the usual error of the method (0.1 ppm for ¹H, 2 ppm for ¹³C), the window names them: the assignment of such signals from the calculation is unreliable. For 14 molecules of the course (methane, ethane, ethylene, CO₂, methanol, ethanol, acetic acid, acetone, acetonitrile, benzene, cyclohexane, furan, pyridine, toluene; 0.249.30) the window opens with the measured ¹H and ¹³C shifts of the tables of Fulmer et al., Organometallics 29, 2176 (2010) already on the atoms of the calculation, with their numbers; the solvent is chosen in the list above the field (CDCl3 first, up to twelve). The calculation is in the gas or a continuum model, the table in solution: from that alone ¹H differ by 0.1–0.3 ppm and ¹³C by 1–2 ppm; benzene-d6 and toluene-d8 shift the protons more. OH and NH are not given: their shift depends on the concentration. A text typed by hand is kept and is not replaced by the table at the next opening.
- **Computational details…** (0.237.0, the «Tools» menu of Spectrum and «Calculation» of Sextant) – a paragraph for the report: the program and its version, the method and the basis set or the functional, the pseudopotentials and the cutoffs, the k-grid, the solvent, the convergence thresholds. It is put together from the files of the calculation and holds only what they say; the text can be edited in the window. «Save the archive of input files…» puts the input files of the calculation folder and this paragraph into a zip – the appendix of the report.
- **Average over conformers…** (0.232.0) – for a flexible molecule. The conformers turn into each other faster than the spectrometer measures, so a nucleus gives one signal – the average over the conformers with their shares. Choose the NMR results of the conformers (one method, one numbering of the atoms): the window shows their energies and the Boltzmann shares at the chosen temperature. The shares are proposed by the electronic energy; more accurate – by the free energy: type the values from the calculations with frequencies into the column «ΔG» («Tools → Energies from several files»). «Show the averaged spectrum» puts the averaged shieldings on the tab; everything else then works with them – the reference, the averaging of equivalent atoms, the comparison with experiment.
- The basis sets **pcSseg-1** and **pcSseg-2** (ORCA) are made for shieldings: they reach the basis set limit faster than ordinary ones of the same size.

Theory – in the Atlas: [«NMR: from shielding to chemical shift»](https://www.azimuth-chem.com/atlas/?lang=en#nmr).

### Comparing spectra and experiment

- **«Compare with…»** on the IR or UV-Vis tab – the spectrum of another file is laid dashed over the first (for example the same calculation by another method or in another program).
- **«Experiment and conformers»** (the button with a flask on the IR and UV-Vis tabs): «Experimental spectrum…» – a measured spectrum from JCAMP-DX, text or CSV is laid in green over the calculated one, the units are converted by themselves, the legend gives the similarity of shape; «Find in NIST…» takes a measured IR or UV-Vis spectrum from the NIST Chemistry WebBook. The calculation is fitted to the experiment at once (the frequency factor for IR, a shift for UV-Vis and ECD); «Fit to the experiment» repeats the fit.
- **«Average over conformers…»** adds up the spectra of conformers with Boltzmann weights (by G if all have frequencies, otherwise by E).

### How to leave a saddle point

1. Open the result of a frequency calculation with an imaginary frequency.
2. On the «Vibrations and IR» tab choose the imaginary mode and click «Displace +» (or «Displace −»).
3. The displaced geometry opens in Compass – send it to Sextant for a new optimization.

The calculation doctor does it by itself: if an optimization with frequencies ended with an imaginary frequency, the calculation window has the button «Shift along the imaginary mode and optimise again».

Theory – in the Atlas: [«Geometry optimization»](https://www.azimuth-chem.com/atlas/?lang=en#opt).

### Orbitals

1. The «Orbitals…» button or «File → Open orbitals…».
2. The table and the level diagram, HOMO and LUMO. The isosurface of the chosen orbital, of the electron or spin density is computed right from the file – no CUBE file is needed.
3. «Show: on the Compass model» moves the orbital, density or ESP onto the model. «ESP on the surface» colours the ρ = 0.001 surface by the electrostatic potential and marks its minima and maxima.

![The orbital window of divinylbenzene: energies, occupations, symmetry labels in C2h and the level diagram](img/spectrum-orbitals-en.jpg)

The «Density analysis…» button in the orbitals window opens a detailed QTAIM table and the density difference Δρ. ORCA orbitals are taken from the `.gbw` file next to the output (by the `orca_2mkl` program of ORCA). Orbitals also open right from the outputs of GAMESS (US) and Firefly, NWChem and Q-Chem if they are printed in the output.

**Symmetry of the orbitals** (0.271.0). When the ORCA calculation uses symmetry (since 0.272.0 – the box «Symmetry of the molecule – UseSym (ORCA)» in «Additional settings…» of Sextant), the orbitals in the table and above the levels of the diagram carry their irreducible representations as chemists write them: 1a₁, 2a₁, 1b₂, 3a₁, 1b₁ for water. ORCA labels the orbitals in an abelian subgroup (C2v for linear OH), its name stands above the table, and «Character table…» opens the Handbook on that group. ORCA prints the labels of all occupied orbitals and the first ten virtual ones; the others (since 0.272.0) are labelled by the program itself: it checks how every orbital changes under the operations of the group and compares what it finds with ORCA's labels – if even one differs, nothing is added. For water and ethylene these labels matched ORCA's full list (`%output print[P_OrbEn] 2 end`). The `Sym=` labels of Molden files are written the same way. Since 0.273.0 the labels come without the program's help as well – for the orbitals of Gaussian (fchk), Molden, ORCA without UseSym and others: Azimuth finds the point group of the molecule as «Tools → Determine the point group» does, sets the axes after Mulliken (z – the principal axis; a planar C2v molecule lies in yz, a planar D2h one is perpendicular to x; for non-planar C2v and D2h – the plane and axis with more atoms) and finds the representations from the orbitals themselves, degenerate ones too: 1a₁ 2a₁ 1e 3a₁ for NH₃, 1t₂ for CH₄, 1e₁g for benzene, 1t₁g for SF₆. The table then says «found by Azimuth from the geometry». Since 0.274.0 – in every group Compass finds: with complex characters too (C₃, S₄, C₃h, T – a pair of complex conjugate representations gives one real pair of orbitals with one label e) and outside the Handbook (C₅ᵥ, C₆ᵥ, D₅h, D₅d of ferrocene, D₄d of S₈, Ih of B₁₂H₁₂²⁻); for such groups the «Character table…» button is not shown. Since 0.275.0 – for linear molecules too: σ, π, δ … (with g/u in D∞h): 1σg 1σu 2σg 2σu 3σg 1πu for N₂, HOMO 1πg for CO₂, 5σ for CO. Orbitals of different kinds that happen to be equal in energy and that the program mixed (the 2p of the eight atoms of S₈ within 10⁻⁵ Eh) get, since 0.276.0, a composite label of the set – 5e₁+5e₃: each kind takes its own number; since 0.277.0 for linear molecules as well (3σg+1πu). Since 0.278.0 molecules of more than 150 atoms (up to 1000) are labelled too: a separate fast search finds the group for the orbitals window – a fraction of a second for the graphene flake C₁₅₀H₃₀ (D6h). When the geometry is a little off the symmetric one (up to 0.3 Å) and the exact labels leave orbitals empty, there is a checkbox under the name of the group, «Label approximately in group … (the geometry is off the symmetric one by up to … Å)» (0.279.0): an orbital gets a label «≈» when the weight of one representation of the group in it is at least 0.9, and orbitals close in energy that the distortion mixed get a composite label (≈1a₁g+1e₂g+1b₁u+1e₁u for the six carbon 1s of benzene with one H moved away). Left without exact labels: a geometry symmetric only to worse than 0.1 Å, and rare sets mixed with neighbours further than 10⁻⁴ Eh away (a few of the 150 carbon 1s orbitals of C₁₅₀H₃₀). For non-planar C2v and D2h different books may swap B₁/B₂ – Azimuth follows Mulliken.

Theory – in the Atlas: [«MOs of diatomic molecules»](https://www.azimuth-chem.com/atlas/?lang=en#mo).

### Electron density analysis

Volume fields (surfaces, critical points) are shown on the Compass model (section «Properties and electron density on the model»), and tables, maps and plots in the tabs of the «Wavefunction» group. Most analyses need the orbital file of the result and the Multiwfn program.

- **Maps and profiles** – a function (ρ, ∇²ρ, |∇ρ|, ELF, LOL, ESP, ALIE, RDG, sign(λ₂)ρ and others) in the plane of three atoms – a colour map with contour lines – or along a line through two atoms (a profile; the minimum of ρ between atoms is a bond critical point). Critical points and bond paths found near the plane are seen on the map. «Save the picture…» – PNG.
- **Density topology** – a detailed table of critical points: coordinates, ρ, ∇²ρ, ellipticity ε, the energy densities G, V, H, |V|/G and the eigenvalues of the Hessian λ1–λ3. The points are numbered within their kind (n1… nuclei, b1… bonds, r1… rings, c1… cages); the number is also labelled on the model. A double click on a row opens Compass with this point. The points are written into «Анализ» as tables by type: `<name>_qtaim_nuclei.csv`, `…_bonds.csv`, `…_rings.csv`, `…_cages.csv`.
- **Bonds of a metal** (0.249.41) are named apart from covalent ones: *coordination* — a metal and a donor atom of a polyatomic ligand (O of a crown ether, a cryptand, water, nitrate; N; a π system), *ionic* — a metal and a monoatomic ion (F⁻, Cl⁻, O²⁻), *metal–metal*; an H or a saturated C of a ligand at the metal is a van der Waals contact. In brackets, the character by the critical point: |V|/G < 1 electrostatic (the bonds of the alkali and alkaline-earth ions), 1–2 partly covalent (dative, H < 0), > 2 covalent. A bond of a metal without a critical point is named by the distance: d ≤ 1.15 of the sum of the covalent radii. In `azimuth_qtaim` (0.249.42) Multiwfn integrates the AIM basins once more for a molecule with a metal: the charge of the metal, the charge of the ligand as a whole (neutral ligand, anion, cation — so an ion pair with a nitrate is told from the coordination to an ether) and the delocalization index DI of every bond — how many electron pairs the atoms share (hundredths to 0.2 for an electrostatic bond of an s-block ion, 0.3–0.6 dative, about 1 a single covalent bond). The DI here is that of the AIM basins, not of the fuzzy atoms of the tab «Delocalization»: for two atoms of very different sizes (CsF) the fuzzy boundary gives 1.13 instead of 0.55. The same analysis can be ordered with a calculation (`azimuth_run`, `azimuth_run_server` with `qtaim`, 0.249.43) or done on the server for calculations already made there (`azimuth_qtaim_server`: Multiwfn of the server, only its outputs come back).
- **Density of states** – DOS (orbital levels broadened by a Gaussian or Lorentzian line), PDOS – the Mulliken contribution of fragments (by elements, or the selected atoms and the rest), the OPDOS of two fragments (above zero – bonding orbitals, below – antibonding); the HOMO–LUMO gap under the plot.
- **NBO** – the tab appears for a result with the natural bond orbital analysis (ORCA with the NBO program – «! NBO», Gaussian – «Pop=NBO»; in Sextant – NBO charges in «Properties and output»). On the left – the second-order donor–acceptor interactions E(2) = −q·F(i,j)²/(E(j) − E(i)): the donor (a filled orbital of the Lewis structure – a bond BD, a lone pair LP), the acceptor (an empty one – BD*, LV, RY*), E(2) in kcal/mol, the energy difference and the Fock element, the strongest first, with an adjustable threshold (the program prints from 0.5 kcal/mol). Landmarks: hyperconjugation σ → σ* – 2–5 kcal/mol, conjugation π → π* – 15–30, n → π* of an amide – 50 and more. On the right – the NBOs: occupancy, energy, the hybrids of the centres (sp², sp³, «p» for a π bond) and the polarization of a bond (the share on each atom, %); the nearly empty antibonds are hidden, a check box shows all. For an open shell – the spin α or β. A row of a table marks its atoms on the model of Compass, when the model is the structure of the result. The natural charges (and spin density) are on the model: «Atoms → Charges → NBO charges (natural)». «Copy» – both tables as text. Without the NBO program, the analysis can be **computed in Azimuth** (0.304.0): for a result with orbitals (Molden, fchk, an ORCA .gbw or orbitals printed in the output) the «NBO» tab shows the button «Compute NBO from the orbitals». Azimuth builds the natural atomic orbitals and natural charges by the algorithm of Reed, Weinstock and Weinhold (1985), searches the Lewis structure (cores, lone pairs, single and multiple bonds, the Kekulé structure of a ring), the hybrids and antibonds, and computes E(2) from the Fock matrix of the orbitals – the same tables as the NBO program. Checked against NBO 3.1 and NBO 7 outputs for the same wavefunctions: charges and occupancies agree to 2·10⁻⁵ e, NBO occupancies to 3·10⁻⁴ e, E(2) to 0.07 kcal/mol (by default the scheme of NBO 5–7, which differs from NBO 3.1 by ~0.004 e). Three-centre bonds 3C (B–H–B, an allyl fragment of one spin) are searched since 0.306.0 – the orbitals 3C, 3Cn (non-bonding) and 3C* (antibonding), as in NBO. The NBOs computed here can be **seen on the model** (0.305.0): a row of the table of orbitals and the button «On the model» – the surface of that orbital in Compass (as any orbital; its level and opacity are there too); for a row of an interaction «On the model» shows the donor, «Acceptor on the model» – the acceptor: so one sees where the density flows (n → σ*, π → π*). The list of all the NBOs with their labels is on the «Orbitals» page of the «Electron density» panel of Compass; the «On the model» buttons open «Orbitals» in Compass with the item «NBO» chosen (0.309.1). **NLMO** (0.323.0) – natural localized MOs (Reed, Weinhold, 1985): the switch «NBO / NLMO» above the table of orbitals. An NLMO is an NBO of the Lewis structure with the «tail» of its delocalization; it is exactly occupied (2 e, one spin 1 e). The column «% of NBO» shows how much of the NLMO is its parent NBO, «Atomic contributions» where the rest went. The amide lone pair of nitrogen is about 90 %: 10 % went onto the C=O antibond, the amide resonance; a π bond of a benzene ring about 80 %. The NLMOs come from Jacobi rotations of pairs «Lewis – non-Lewis NBO» until no density-matrix element is left between them; the number of sweeps and the largest element left are in the summary. Checked on the example of the NBO 7 manual (formamide RHF/3-21G): «% of NBO» agrees to 0.03 %, the atomic contributions to 0.1 %. NLMOs are drawn on the model as NBOs are («On the model», the item «NLMO» of the list «Orbitals» of Compass). **Resonance (NRT)** (0.325.0, approximate) – the third item of the switch: which Lewis structures the density is a «mixture» of, with what weights, and the natural bond orders (in the summary). The reference structure is the Lewis structure of the NBO search; the others are pointed to by strong E(2) interactions from 5 kcal/mol: a lone pair of X donating into the antibond Y–Z gives the structure X=Y, Y–Z one bond less and a lone pair on Z (the amide N–C=O → N⁺=C–O⁻; with hydrogen – a «no-bond» structure with H⁻), and a ring of alternating bonds gives its other Kekulé structure; up to two such steps. Divinylbenzene gets the two Kekulé structures of its ring, 50 % each, and ring bond orders of 1.5. The density of each structure is built from the NBOs found for it, and the weights are fitted by least squares: non-negative, summing to 100 %, as in the NRT of Glendening and Weinhold. A bond order is the sum of the weights of the structures times the number of bonds of the pair. This is an approximation: the NBO program builds the density of a structure with its full search and weighs several reference structures in turn. On the example of the NBO 7 manual (formamide RHF/3-21G) it gives here the amide 57.7 % and the zwitterion 23.8 % (NBO 7: 69.4 % and 24.4 %), the bond orders C–N 1.26, C–O 1.84, C–H 0.89 (1.24, 1.79, 0.97): the leading structures and the picture of the resonance are the same, the minor structures take more weight here. **Wiberg indices** (0.374.0) – the fourth item of the switch: for each pair of atoms the sum of the squares of the elements of the density matrix between their natural atomic orbitals (Wiberg, 1968; in the NBO program – the keyword BNDIDX), from 0.05 and largest first, and the valence of each atom – the sum of its indices. A single bond is about 1, a double bond about 2, a bond of a benzene ring about 1.4; for an open shell the index is 2·Σ(Pα² + Pβ²). Checked on the example of the NBO manual (methylamine RHF/3-21G): the indices and valences agree to 10⁻⁴.
- **Delocalization** – rings of 5–7 atoms with HOMA (1 for benzene, 0 for the Kekulé structure) and, by a button, FLU, PDI and MCI; delocalization indices – how many electron pairs two atoms share (about 1 – a single bond, 1.4–1.5 – aromatic, about 2 – double).
- **NCI** – after an NCI or IRI calculation in Compass: the RDG – sign(λ₂)ρ plot (on the left, blue – hydrogen bonds; near zero, green – van der Waals; on the right, red – repulsion) and a table of weak-interaction domains – each region of the surface as a row: the type (hydrogen, halogen, chalcogen bond, C–H···π, π-stacking, van der Waals contact, repulsion), atoms, sign(λ₂)ρ, volume, distance and angle; for a hydrogen bond – an energy estimate from ρ. The number of the row stands above the dip on the plot and at the centre of the region on the model.
- **IGMH between molecules** – δg_inter: the density gradient that appears only where the densities of different molecules meet. In the «NCI» tab – the plot, the domain table and the table of atom pairs with their contribution to the interaction.

**The donor atom** (0.385.0). In the table of contacts a bond of a metal has two columns: «Donor atom» – the type of the atom itself by its neighbours (O of water, hydroxide, alcohol, carboxylate, amide, carbonyl, ether; N of an amine, an imine or aromatic, a nitrile; S of a thiolate, a thioether; P of a phosphine; halide, oxide, sulfide) – and «q(donor), e» – its AIM charge.

**The labels of NBO** (0.376.2). A hybrid with less than 0.5 % of s is labelled «p» (or «d»), not «sp» with a huge exponent. The numbers BD(1), BD(2) of a pair of atoms follow the occupancy, as in NBO 7: BD(1) of a double bond may be the π bond.

Theory – in the Atlas: [«Electron density»](https://www.azimuth-chem.com/atlas/?lang=en#dens), [«Atoms in molecules (Bader)»](https://www.azimuth-chem.com/atlas/?lang=en#aim).

### Analysis files

Every analysis writes tables into the «Анализ» subfolder of the calculation folder (next to the orbital file), so that they can be opened in a spreadsheet or put into a paper.

Table: Analysis tables

| File | What is in it |
|---|---|
| `<name>_<function>_extrema.csv` | Surface extrema: value, coordinates, nearest atom |
| `<name>_esp_summary.csv` | Molecular surface summary: area, volume, averages, σ²tot, ν, Π, MPI |
| `<name>_qtaim_nuclei.csv`, `…_bonds.csv`, `…_rings.csv`, `…_cages.csv` | Density critical points by type |
| `<name>_excitations.csv` | Excitation indices (D, Sr, H, t, Δr, HDI, EDI) |
| `<name>_charge_transfer_S<k>.csv` | Charge transfer of state k between fragments |
| `<name>_nci_domains.csv` | NCI weak-interaction domains |
| `<name>_resp.chg` | RESP coordinates and charges for molecular dynamics |
| `fukui_<field>_extrema.csv` | Extrema of the Fukui function surfaces |
| `batch_energies.csv` | Energies and Boltzmann populations of a calculation queue |
| `<name>_multiwfn_<analysis>.txt` | Output of the Multiwfn program |

### Reaction energy diagram

1. «Tools → Reaction diagram…» or the «To the reaction diagram» button above an open result (it becomes a stage).
2. «Stages from files…» – choose the results of the reactants, the transition state and the products: each file becomes a stage of its own (in the order of names; «Up» and «Down» reorder them). If a stage has two substances (A + B), choose the stage and click «Add to the stage…». Numbers from a paper or from the blackboard – «Type in…». A double click on a stage renames it.
3. At the top choose the quantity (ΔE, ΔE₀ with zero-point vibrations, ΔH, ΔG), the units, T and P and the stage to count from. ΔH and ΔG need a frequency calculation. For reactions in solution where the number of molecules changes (A + B → C), check «Standard state 1 mol/L». If the solvent itself takes part in the reaction (water in a hydrolysis), right-click that species and choose the solvent (0.312.1): its standard state is the pure liquid (water 55.3 mol/L), and RT·ln 55.3 = 2.38 kcal/mol at 298 K is added to its G as well.
4. Under the diagram – the barriers (‡ – a transition state, it has exactly one imaginary frequency) and the reaction energy. The ⚠ signs are checks: atoms or charge do not balance, different levels of theory, extra imaginary frequencies, normal termination not confirmed.
5. «Picture or table…» – SVG, PDF, PNG or CSV; «Save diagram…» – to open it later together with the results.
6. Rate constant (0.224.0). For ΔG, under every barrier there is the Eyring k, k = (k_B T/h)·(c°)^(1−n)·exp(−ΔG‡/RT), of the forward and the reverse reaction. A unimolecular step also gets its half-life t½. The order n is the number of species in the starting stage; the units of k are s⁻¹, L·mol⁻¹·s⁻¹… For a bimolecular step k is the same with either standard state: the program takes c° = 1 mol/L or P/RT, whichever is ticked. This is transition-state theory with κ = 1, without tunnelling. «Copy k(T)» puts on the clipboard a table of k from 200 to 600 K in steps of 50 K and at the chosen T, ready to paste into a report or a spreadsheet.
7. Tunnelling correction (0.239.0). If the transition state has frequencies, the coefficient κ by which k is multiplied is shown under the barrier: by Wigner, κ = 1 + (hν‡/kT)²/24, and by Eckart – for the barrier set by the imaginary frequency ν‡ and the barrier heights in both directions with zero-point energies. Wigner holds while hν‡ is under kT; Eckart is more accurate for a narrow barrier and a low temperature. Both corrections are one-dimensional: for a hydrogen transfer the true κ may be larger. The table «Copy k(T)» has the columns κ and k·κ.
8. Kinetics (0.265.0). «Kinetics…» under the table of a ΔG diagram with transition states gives the concentrations of the minima of the diagram against time (on a logarithmic scale): the minima are the states, every barrier joins its neighbours with a forward and a reverse Eyring constant at the T of the diagram, the concentrations are the exact solution of dc/dt = Kc from the first minimum. A step of order above one is taken as pseudo-first – the partner in excess at the concentration c₀ (set in the window). Under the plot: the time in which the first minimum falls by half, when the last one reaches 99 % of its final share and which transition state is rate-determining: the one with the largest G above the lowest minimum before it (the energetic span δG, Kozuch and Shaik, 2011). The data as CSV, the plot as a picture.

Theory – in the Atlas: [«Reaction rate: the transition state»](https://www.azimuth-chem.com/atlas/?lang=en#kin), [«Equilibrium: from energy to the constant»](https://www.azimuth-chem.com/atlas/?lang=en#eqm).

### Spectrum tools

The «Tools» menu of Spectrum:

- **«Isotope pattern of the molecular ion…»** – M, M+1, M+2… with exact masses and a picture (the formula of the result or your own, for example C6H5Cl; monoisotopic and average mass).
- **«Energies of several files…»** – the outputs of calculations side by side: E, G (if there are frequencies), ΔE, ΔG and Boltzmann populations. Warnings – if the composition, level of theory, charge or multiplicity differ, there are imaginary frequencies or normal termination is not confirmed.
- **«Boltzmann shares…»** – the same for a pasted column of energies (hartree, kcal/mol, kJ/mol, eV).
- **«Equilibrium of two forms…»** (0.226.0) – for two «Optimization + frequencies» results of one molecule (conformers, tautomers, isomers): the equilibrium constant K = [B]/[A], ΔG° and the shares of the forms from 200 to 600 K and at the chosen temperature. The lower table shows what K is made of: the factor exp(−ΔE₀/RT) and the ratios of the translational, rotational, vibrational and electronic partition functions. The symmetry number σ and the number of mirror forms (2 for a chiral form when both enantiomers are in the sample) are proposed from the point group and can be corrected. For soft torsions switch on «Quasi-RRHO». «Copy table» is for the report.
- **«pKa in water…»** (0.314.0) – the pKa of an acid by the thermodynamic cycle. The acid HA and its base A⁻ each need an «Optimization + frequencies» result in the gas (G at 1 atm) and a ΔG of solvation – an ORCA COSMO-RS run on the same geometry (the button «From COSMO-RS…») or a number. It is better to compute relative to a reference acid of known pKa (acetic, formic, benzoic acid, phenol, ammonium, pyridinium and others; compute its acid and base by the same method): the errors of the solvation of the two anions largely cancel, and the accuracy is about one pKa unit. The absolute pKa takes G of the proton in the gas (−6.28 kcal/mol) and its ΔG of solvation (−265.9 kcal/mol) and is off by 2–5 units. An error of 1.36 kcal/mol is one pKa unit.
- **«Hindered rotor…»** (0.227.0) – for a torsion with a low barrier, which a harmonic oscillator describes poorly. Open a relaxed scan of the dihedral angle (the task «Relaxed PES scan»): from the potential of the scan the program solves the one-dimensional problem of the rotating top and compares the partition functions – harmonic, hindered rotor and free rotor – from 200 to 600 K. ΔG is the correction to the free energy computed with the harmonic frequency; an equilibrium or rate constant is multiplied by the «factor of K» of each species. Scan the whole turn, 0–360°, if you can; for a half (0–180°) or a third of the turn choose what the scan covers. The symmetry number of the top σ: 3 for a methyl group, 2 for a phenyl. «Harmonic frequency» is the frequency of this mode from the frequency calculation; left at «from the curvature of the scan», it is taken from the shape of the potential at its minimum. The reduced moment of inertia is that of the two parts of the molecule on either side of the bond; for a bond in a ring the tool refuses.
- **«Frequency scaling factors…»** and **«Measured data for the molecule…»** – the tables of the «Handbook» (chapter 4).

Tables are saved as CSV in the form chosen in «Settings → Analysis tables».

## Control from a language model

Azimuth can be controlled from a language model – Claude or a local one – through any client that supports the MCP protocol (Model Context Protocol). The program `tools/azimuth_mcp.py` in the Azimuth folder gives the model the tools of the program.

Table: Tools of the Azimuth MCP server

| Tool | What it does |
|---|---|
| Programs | Which calculation programs are installed on this computer |
| Options | Tasks, methods and basis sets of a program |
| Input file | An input file for a molecule (SMILES, XYZ or a file) and settings – without running |
| Calculation | Runs a calculation on this computer |
| Structures (0.249.0) | Build and change a molecule or a crystal by the code of Compass: a molecule from a SMILES, a name (PubChem), the library or a file; an atom changed, a substituent, deletion, hydrogens, a bond length, an angle and a torsion, UFF, conformers; a crystal from a CIF or COD – the primitive cell, a supercell, a (hkl) surface, a monolayer, vacuum, substitution and a vacancy. The result is an XYZ, MOL or CIF file (by default in `Documents/Azimuth/Структуры`) that Compass opens, and the list of the atoms with their numbers |
| Crystal (0.243.0) | A calculation of a crystal from a CIF in Quantum ESPRESSO or CP2K on this computer: the tasks and the settings of the panel of the crystal calculation, the input files without running, the run, the result (energy, cell, pressure, the levels at the gap, the runs of a series) |
| Status and result | The progress and the result: energy, convergence, frequencies, thermochemistry, excitations, errors and the advice of the doctor |
| Queue and waiting (0.354.0) | Several calculations strictly one after another (7 cores by default) as one job; waiting for a job to end without polling; jobs are written to the journal `mcp-jobs.jsonl` next to the calculations folder and are seen again after the server restarts, an interrupted queue goes on |
| Files and pictures (0.354.0) | A list of calculation folders with their outcome (normal end, last energy), filtered by name, program and date; copying outputs into a chosen folder without overwriting, with renaming; a picture of the window – and of all open windows of the program – into a chosen file or folder |
| Projects and reactions (0.355.0) | Compass projects and their molecules with roles and results; adding molecules, setting roles from an equation, calculating a project by one protocol as a queue – the results are recorded in the project; ΔH°, −TΔS°, ΔG° and lg K of a reaction from outputs or from a project – solution or gas, water as the solvent, a reference reaction, a table over temperature; missing species are built and queued |
| Wavefunction (0.356.0) | Orbitals (HOMO/LUMO, energies, gap); surfaces – orbital, density, spin density, −∇²ρ, ELF, LOL – as a cube file and a picture; a map in the plane of three atoms (ρ, −∇²ρ, an orbital or a Multiwfn function) with critical points and bond paths; the QTAIM molecular graph; NCI/IRI – the scatter plot and a coloured surface; ESP on the molecular surface; IR, Raman, UV-Vis and NMR spectra of an output – PNG and tables in the «Анализ» folder next to the calculation |
| Server | An ORCA, MOPAC or xtb calculation on the server of a Sextant profile, with SLURM or without it – with the limits below |
| NBO (0.376.0) | The natural bond orbital analysis from the orbitals of a result, without the NBO program: hybrids, bonds (σ or π), E(2) interactions |
| MACE (0.377.0) | A crystal with the machine-learned potential MACE-MP-0 on this computer: energy, optimisation, equation of state, phonons, molecular dynamics |
| Reaction path and ghost atoms (0.378.0, 0.379.0) | A NEB-CI reaction path with a given end; ghost atoms; the interaction energy with the BSSE correction – as a queue of five calculations |
| Bond analysis on a server (0.380.0) | QTAIM of calculations made on a server by the Multiwfn of that server – by itself or as a step after a calculation; one table of the metal–donor bonds over a list of folders (0.385.0) |
| Batch and chain (0.383.0, 0.387.0) | Many calculations to a server by one call, at most N at once; a chain – every stage from the geometry of the one before, the bond analysis after the last; a calculation in two stages of the basis (0.386.0) |
| Time limit (0.387.0) | The time left to a job, a request for more time, a calculation ended at the limit continued from its orbitals and last geometry |
| Short answers (0.384.0) | A short status, the status of a list of jobs at once, the list of jobs filtered by name, kind and date |
| Tests | Runs the tests of the program |

**Connecting.** In the client settings set the command `.venv/bin/python` (on Windows `.venv\Scripts\python.exe`) from the program folder and the argument `tools/azimuth_mcp.py`. Details – `docs/features/HEADLESS.md`.

**Limits of server calculations.** The model can send an ORCA, MOPAC or xtb calculation to the server of a Sextant profile, but only:

- with an SSH key login (never with a password);
- on a server with SLURM the job goes into the queue (0.242.0): as many cores as asked for, but at most 80 % of the cores of the node for one job; when fewer are free, the job waits; the number of jobs in the queue is not limited;
- on a server without SLURM there is no queue: only onto free cores and memory, so that together with the new calculation at most 80 % of the server's cores are busy, and at most three jobs at once;
- with a time limit for every job;
- it may stop only its own jobs; nothing is deleted on the server, and no command of the model is run there.

All actions are written into a journal.

**After a restart** (0.382.0). The jobs of a server and of an analysis are written to the journal: after a restart of the MCP server Azimuth connects to them again by itself, also to an analysis on a server without SLURM (0.387.1). The answer to a sending says whether the job reached the queue.

## When something goes wrong

Table: Common problems and solutions

| Problem | What to do |
|---|---|
| The program does not open | The reason is written in the start log: `~/Library/Logs/Azimuth/startup.log` (macOS) or `%LOCALAPPDATA%\Azimuth\Logs\startup.log` (Windows). Check the installation: `verify_install.py` (section «Help → Check the installation…») |
| macOS: «“Azimuth” Not Opened» | Allow the start (section «Installing on macOS») |
| Windows: the SmartScreen window | «More info» → «Run anyway» |
| Sextant did not find ORCA | «Choose…» in the run card, «Calculation → Choose program…» or «File → Settings… → Programs» – choose the file `orca` (`orca.exe`) |
| ORCA stops on several cores | Install Open MPI with the button in Sextant (on Windows – MS-MPI) or run on one process. On macOS the error «Library not loaded: libmpi.40.dylib» means that ORCA did not find the Open MPI libraries; Sextant puts a small mpirun into the calculation folder that fixes this – install Open MPI from Sextant |
| A calculation on Windows does not open its files | The path to the calculations folder or to the program contains non-Latin letters or spaces – choose a Latin path in «Settings → Calculations» |
| SCF does not converge, not enough memory, no basis set | Follow the advice of the calculation doctor (section «Calculation doctor») |
| An imaginary frequency after an optimization | «Shift along the imaginary mode and optimise again» or section «How to leave a saddle point» |
| The server does not answer | «Check the connection» in the server window; if the server is behind a VPN – the OpenVPN Connect profile in the same window |
| The wavefunction analysis items are grey | Multiwfn is not found or the result has no orbital file – the tooltip of the item says what is missing |
| PubChem or COD does not answer | Check the internet; if a certificate is mentioned (macOS), run «Install Certificates.command» from the Python folder in «Applications» |
| The model is not drawn or drawn incorrectly | Turn off «Display → 3D graphics by VTK (trial)» and restart the program; on Linux under Wayland start it under X11 |
| The program broke or closed | Save the report and send it to the author (section «Errors and the report for the author») |

**Report an error.** The «Report an error» button in the «About» window and «Help → Error report…» open a letter to the author with the version of the program. Describe what you were doing and what you expected to see; attach the report, and if the error is connected with a file, the file itself. Address: contact@azimuth-chem.com.

## Appendix A. File formats

Table: What Azimuth opens

| Format | Extensions | Where it opens |
|---|---|---|
| XYZ (one or many frames) | `.xyz` | Compass; frames of one molecule as steps, of different molecules as a project |
| Azimuth project | `.qcc` | Compass |
| Molfile, SDF | `.mol`, `.sdf`, `.sd` | Compass; an SDF with several molecules as a set of structures |
| MOL2 | `.mol2` | Compass |
| PDB | `.pdb`, `.ent` | Compass; several models as steps; proteins with ribbons |
| PDBx/mmCIF | `.cif` (with Cartesian coordinates of the atoms), `.mmcif` | Compass, as a PDB: residues and chains, several models as steps |
| GROMACS, LAMMPS, DCD | `.gro`, `.xtc`, `.trr`, `.lammpstrj`, `.dump`, `.dcd` (with a PSF, PDB or GRO beside it) | Compass; trajectory frames as steps |
| ChemDraw XML | `.cdxml` | Compass |
| ORCA input file | `.inp` | Compass, Sextant |
| Gaussian input file | `.gjf`, `.com`, `.gjc` | Compass, Sextant |
| Calculation output | `.out`, `.log`, `.nwout`, `.qcout`, `.gamout` | Spectrum and Compass (ORCA, Gaussian, Psi4, xtb, MOPAC, NWChem, Q-Chem, GAMESS, Firefly, OpenMolcas, Dalton, CFOUR) |
| MOPAC auxiliary file | `.aux` | Read together with the MOPAC output |
| Orbitals | `.molden`, `.molf`, `.fchk`, `.fch`; for ORCA the `.gbw` next to the output | Spectrum, Compass |
| Volume data | `.cube` | Spectrum |
| Crystal | `.cif` | «Compass · Crystal» |
| CRYSTAL and TOPOND output | `.out`, `.outp` | «Compass · Crystal» |
| Experimental spectrum | JCAMP-DX, text, CSV | Spectrum (comparison with experiment) |

Table: What Azimuth saves

| What | Formats |
|---|---|
| Molecule coordinates | XYZ, MOL, SDF, MOL2, PDB; ORCA, Gaussian, NWChem input blocks, Z-matrix; SMILES and InChI |
| Crystal | CIF (with symmetry or a block in P 1), POSCAR (VASP), extended XYZ |
| Picture of the model | PNG, SVG, PDF; GIF of rotation, steps and vibrations |
| Model for 3D printing | STL, VRML |
| Spectra, diagrams, maps | SVG, PDF, PNG, CSV |
| Analysis tables | CSV (the separator and the decimal mark are in the settings) |
| Input files | The formats of the calculation programs |
| Program settings | JSON (without passwords and keys) |
| Custom fragments and display schemes | JSON |

## Appendix B. Keyboard shortcuts

On macOS press `⌘` instead of `Ctrl` and `⌥` instead of `Alt`.

Table: Common keys

| Keys | Action |
|---|---|
| `Ctrl+1` … `Ctrl+5` | Atlas, «Compass · Molecule», «Compass · Crystal», Sextant, Spectrum |
| `Ctrl+?` | Menu search (the field at the top of «Help») |
| `Ctrl+N` | New molecule |
| `Ctrl+O` | Open a file |
| `Ctrl+S` / `Ctrl+Shift+S` | Save / save as |
| `Ctrl+W` | Close the tab |
| `Ctrl+Shift+V` | Paste a structure from the clipboard |
| `Ctrl+Z` / `Ctrl+Shift+Z` | Undo / redo |

Table: Compass

| Keys | Action |
|---|---|
| `Ctrl+A` | Select all |
| `Ctrl+]` | Widen the selection by one step |
| `Ctrl+Shift+]` | Select the whole molecule |
| `Ctrl+C` / `Ctrl+V` | Copy / paste atoms |
| `Ctrl+B` | Bond or break the selected atoms |
| `Delete` | Delete the selected atoms (in the coordinate table – the atoms of the selected rows) |
| Space, `←` `→` | Pause and choice of the vibration on the model |

Table: Sextant and the input file editor

| Keys | Action |
|---|---|
| `Ctrl+Enter` | Run the calculation or the queue |
| `Ctrl+.` | Stop the calculation or the queue |
| `Ctrl+F` / `F3` / `Shift+F3` | Find / find next / find previous |
| `Ctrl+H` (on a Mac `⌥⌘F`) | Replace |
| `Ctrl+G` | Go to line |
| `Ctrl+D` | Duplicate the line |
| `Ctrl+Shift+K` | Delete the line |
| `Alt+↑` / `Alt+↓` | Move the line |
| `Ctrl+/` | Comment or uncomment with the comment sign of the program |
| `Ctrl+Shift+U` / `Ctrl+Shift+L` | Upper / lower case |
| `F5` | Insert the date and time |
| `Ctrl+U` | Word wrap |
| `Ctrl+=` / `Ctrl+-` / `Ctrl+0` | Bigger / smaller / normal size |
| `F1` | All keys of the editor |

Table: The «Files on the server» window

| Keys | Action |
|---|---|
| `Enter` | Enter a folder or open a file in Azimuth |
| `F3` / `F4` | View / edit a text file |
| `Shift+F4` | New file |
| `F5` / `F6` | Copy / move to the other panel |
| `Shift+F6` | Rename |
| `F7` | New folder |
| `F8` or `Delete` | Delete (with a question) |
| `Alt+F7` | Find files by mask |
| `Ctrl+D` | Favourite folders |
| `Insert` or space | Mark a file |
| `+` / `−` / `*` | Mark by mask / unmark by mask / invert the marks |
| `Ctrl+F3` … `Ctrl+F6` | Sort by name, type, date, size |
| `F2` or `Ctrl+R` | Reread the panels |
| `Backspace` | One level up |
| `Tab` | The other panel |
| `F1` | All keys of the window |

## Appendix C. Tasks by calculation program

Table: Sextant tasks for molecules

| Task | ORCA | Psi4 | PySCF | VeloxChem | GPAW | SIESTA | DFTB+ | Sparrow | xtb | MOPAC | NWChem | GAMESS |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Energy | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Optimization | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Optimization + frequencies | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Frequencies and thermochemistry | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Transition state + frequencies | ✓ | ✓ | | | | | | | | ✓ | ✓ | ✓ |
| UV-Vis spectrum (TD-DFT) | ✓ | ✓ | ✓ | ✓ | | | | ✓ | | | ✓ | ✓ |
| NMR (shielding) | ✓ | | | | | | | | | | ✓ | |
| Excited state optimization | ✓ | | | | | | | | | | | |
| Relaxed PES scan | ✓ | | | | | | | | ✓ | | | |
| Reaction path (NEB-CI) | ✓ | | | | | | | | | | | |
| Path from the transition state (IRC) | ✓ | | | | | | | | | | | |
| Fukui functions | ✓ | | | | | | | | | | | |
| Donor–acceptor bond CDA | ✓ | | | | | | | | | | | |
| Interaction energy with BSSE | ✓ | | | | | | | | | | | |

CREST does one task – the conformer search (iMTD-GC, GFN2-xTB). xtb needs no method, basis set or memory (GFN2-xTB is its own method). MOPAC computes with the semiempirical methods PM7 (by default), PM6, PM6-D3H4, AM1, RM1, MNDO without a basis set, the solvent is COSMO. GAMESS has no def2 basis sets – take cc-pVDZ, pcseg-1 or Pople basis sets. GAMESS is started by its own `rungms` script, NWChem by the `nwchem` program (several processes – through mpirun).

Sextant runs PySCF (0.359.0) as a Python script: a `.py` file with the settings at its top, the output `.out` and the orbitals `.molden` next to it. The methods are HF, DFT functionals, MP2 (energy and optimization), CCSD(T), CASSCF and NEVPT2 (energy only); the solvent is C-PCM by the dielectric constant; geomeTRIC does the optimization, and fixed atoms, bonds, angles and dihedrals go into it. PySCF does not compute IR intensities itself – the script finds them numerically, by the derivative of the dipole moment along the normal modes (for water within 1 km/mol of ORCA). PySCF is installed into a folder of its own, `.tools/pyscf`, with its own Python; the D3/D4 dispersion is not built for Windows.

DFTB+ (0.360.0) is tight binding: DFTB3 with the parameter set 3ob (H, C, N, O, F, P, S, Cl, Br, I, Na, K, Mg, Ca, Zn) and DFTB2 with the set mio (H, C, N, O, P, S); there is no basis set – it is part of the set. Sextant writes a job – a shell script that runs DFTB+ once or twice (an optimization, then the frequencies). Only closed shells are computed, without a solvent; the dispersion is D3(BJ) with DFTB3 by the parameters of the authors of 3ob; only atoms can be fixed. Spectrum computes the frequencies and IR itself from the Hessian and the Born charges DFTB+ writes. The sets 3ob and mio are distributed under the CC-BY-SA 4.0 licence: works that use them must cite their papers (listed at the top of the job and in the README files next to the sets). There is no build of DFTB+ for Windows.

SCINE Sparrow (0.362.0) offers the semiempirical methods MNDO, AM1, RM1, PM3, PM6 and the tight binding DFTB0, DFTB2 (the mio set), DFTB3 (3ob); there is no basis set. Sextant runs it by a Python script, as PySCF. The optimization is the BFGS of Sparrow itself (atoms can be fixed), the frequencies with IR come from the Hessian and the dipole derivative, the UV-Vis spectrum from NDDO-CIS with the NDDO methods and TD-DFTB with DFTB, singlets and, if asked, triplets. There is no solvent and no dispersion. The gradient of DFTB3 in Sparrow 3.1 does not agree with its energy, so Sextant does not write DFTB3 optimizations and frequencies for Sparrow – compute them in DFTB+; the DFTB3 energy and spectrum of Sparrow are right (they agree with DFTB+). There is no build of Sparrow for Windows.

VeloxChem (0.363.0) offers Hartree–Fock and DFT (functionals from BLYP to CAM-B3LYP and M06-2X; it has no ωB97X and no double hybrids), the D4 dispersion and the C-PCM solvent. Sextant runs it by a Python script, as PySCF: the optimization is geomeTRIC with the same constraints, the frequencies with IR come from the analytic Hessian of VeloxChem itself, TD-DFT and TDA give the UV-Vis spectrum and with it ECD (rotatory strengths in the velocity gauge, shown by Spectrum). VeloxChem is installed on macOS, Linux and Windows.

GPAW (0.366.0) is DFT with projector augmented waves (PAW): instead of a basis set you choose the representation of the valence electrons – atomic orbitals (LCAO dzp, fast), a real-space grid (FD, spacing 0.20 Å) or plane waves (PW, 400 or 600 eV; the box is periodic). The functionals are those with PAW datasets: LDA, PBE, RPBE, revPBE; the hybrid PBE0 with plane waves only. The molecule is put in a box with 5 Å of vacuum on every side; the energy is the total one (GPAW gives it relative to the free atoms, Sextant adds the energy of the atoms back). The optimization is BFGS of ASE (atoms and bond lengths can be fixed), the frequencies with IR are finite differences of ASE with the dipole, the charges are Hirshfeld ones. No solvent and no dispersion. GPAW installs on macOS and Linux; there is no build for Windows.

AIMNet2 (0.371.0) is a neural-network potential (Isayev et al., 2025): a network trained on millions of DFT calculations gives the energy, the forces, the atomic charges and the dipole of a molecule in a fraction of a second with an accuracy close to the DFT itself. The method «AIMNet2» is trained on ωB97M-D3, «AIMNet2 (B97-3c)» on B97-3c; radicals (a multiplicity above 1) are computed by the model AIMNet2-NSE. There is no basis set; the D3 dispersion is built in. The elements are H, B, C, N, O, F, Si, P, S, Cl, As, Se, Br, I, molecules and ions. The tasks are the energy, the optimization (BFGS of ASE, atoms can be fixed) and the frequencies with IR (central differences of the forces and of the dipole). The potential has no electrons or orbitals – compute orbitals, UV-Vis spectra and analyses of the density with DFT. Outside its training data (unusual bonds, transition states, metals) the potential may be wrong without a warning – check what matters with DFT. No solvent. It installs from «Install calculation programs» on macOS, Linux and Windows (about 1 GB).

SIESTA (0.367.0) is DFT with pseudopotentials and numerical atomic orbitals: the basis SZP (one function per valence orbital and polarization) or DZP (two – the standard of SIESTA). The pseudopotentials are PseudoDojo PBE in psml (72 elements, H–Rn without the lanthanides); they are downloaded from GitHub with the program, so the functional is PBE. The molecule is put in a cubic cell with 6 Å of vacuum on every side. The energy of SIESTA is a pseudopotential energy: compare it only with other SIESTA runs. Sextant runs it with a Python script: the optimization is the Broyden of SIESTA (atoms can be fixed), the frequencies with IR are central differences of the forces and the dipole, the charges are Hirshfeld ones. No solvent and no dispersion. SIESTA installs on macOS and Linux; there is no build for Windows.

Table: Task settings by program

| Setting | Programs |
|---|---|
| Transition state search | ORCA, Psi4, MOPAC |
| Optimization convergence | ORCA, Psi4, PySCF, VeloxChem, GPAW, SIESTA, DFTB+, Sparrow, xtb, GAMESS |
| Optimization cycle limit | ORCA, Psi4, PySCF, VeloxChem, GPAW, SIESTA, DFTB+, Sparrow, xtb, GAMESS, NWChem |
| Exact Hessian | ORCA, Psi4, GAMESS |
| Thermochemistry temperature | ORCA, Psi4, MOPAC, GAMESS, NWChem |
| Pressure, numerical frequencies | ORCA, Psi4 |
| Raman | ORCA |
| Coupling constants (NMR) | ORCA |
| Number of excited states | ORCA, Psi4, PySCF, VeloxChem, Sparrow, GAMESS, NWChem |
| TDA or full TD-DFT | ORCA, Psi4, PySCF, VeloxChem |
| Triplets | ORCA, Psi4, PySCF, Sparrow, NWChem |
| Natural transition orbitals | ORCA |
| Wavefunction stability check | ORCA |
| Second scan coordinate | ORCA |
| Start from the orbitals of a previous calculation | ORCA |
| SCF start without orbitals (PModel, Hückel, PAtom, HCore) | ORCA |
| Polarizability (with an energy) | ORCA |
| Active space of CASSCF and NEVPT2 | ORCA |
| Broken symmetry | ORCA |

## Appendix D. External programs and literature

Azimuth entrusts some analyses to other programs. Their names are not always seen in the interface; here it is said what these programs are and what to cite in your work.

**Multiwfn** (Tian Lu, sobereva.com/multiwfn) – wavefunction analysis: ADCH, CM5, Hirshfeld, AIM and RESP charges, bond orders, orbital composition and grids, NCI, IRI and IGMH, ESP on the molecular surface, density critical points (QTAIM), ELF and LOL, excitation analysis, CDA. It reads Molden, fchk, wfn, wfx and mwfn orbital files (Azimuth first converts an ORCA `.gbw` into Molden). Checked with version 2026.7.15. Cite both papers:

- T. Lu, F. Chen, *J. Comput. Chem.* **33**, 580 (2012);
- T. Lu, *J. Chem. Phys.* **161**, 082503 (2024).

**Analysis methods:**

- ADCH – T. Lu, F. Chen, *J. Theor. Comput. Chem.* **11**, 163 (2012);
- CM5 – A. V. Marenich, S. V. Jerome, C. J. Cramer, D. G. Truhlar, *J. Chem. Theory Comput.* **8**, 527 (2012);
- Hirshfeld charges – F. L. Hirshfeld, *Theor. Chim. Acta* **44**, 129 (1977);
- QTAIM – R. F. W. Bader, *Atoms in Molecules: A Quantum Theory* (Oxford, 1990);
- NCI – E. R. Johnson et al., *J. Am. Chem. Soc.* **132**, 6498 (2010);
- IRI – T. Lu, Q. Chen, *Chemistry–Methods* **1**, 231 (2021);
- molecular surface analysis – T. Lu, F. Chen, *J. Mol. Graph. Model.* **38**, 314 (2012);
- ELF – A. D. Becke, K. E. Edgecombe, *J. Chem. Phys.* **92**, 5397 (1990);
- LOL – H. L. Schmider, A. D. Becke, *J. Mol. Struct. THEOCHEM* **527**, 51 (2000);
- bond orders: Mayer – I. Mayer, *Chem. Phys. Lett.* **97**, 270 (1983); Wiberg – K. B. Wiberg, *Tetrahedron* **24**, 1083 (1968); fuzzy (FBO) – I. Mayer, P. Salvador, *Chem. Phys. Lett.* **383**, 368 (2004); Laplacian (LBO) – T. Lu, F. Chen, *J. Phys. Chem. A* **117**, 3100 (2013);
- orbital composition – T. Lu, F. Chen, *Acta Chim. Sinica* **69**, 2393 (2011);
- hole–electron analysis – Z. Liu, T. Lu, Q. Chen, *Carbon* **165**, 461 (2020); the Δr index – C. A. Guido et al., *J. Chem. Theory Comput.* **9**, 3118 (2013);
- BSSE correction – S. F. Boys, F. Bernardi, *Mol. Phys.* **19**, 553 (1970).

**Bee conformer search (ABC)** – the SmartChemDesign/abc method (github.com/SmartChemDesign/abc, MIT license), rewritten in Azimuth; the artificial bee colony – D. Karaboga, B. Basturk, *J. Glob. Optim.* **39**, 459 (2007).

**xtb and GFN2-xTB** – C. Bannwarth, S. Ehlert, S. Grimme, *J. Chem. Theory Comput.* **15**, 1652 (2019).

**The UFF force field** – A. K. Rappé, C. J. Casewit, K. S. Colwell, W. A. Goddard III, W. M. Skiff, *J. Am. Chem. Soc.* **114**, 10024 (1992).

**Covalent radii** – B. Cordero et al., *Dalton Trans.* 2832 (2008).

When citing a calculation made in Azimuth, name both the calculation program itself (ORCA, xtb, MOPAC…) according to the rules of its authors and Azimuth (the form of the reference is on the second page of the manual and in the file `CITATION.cff`).
