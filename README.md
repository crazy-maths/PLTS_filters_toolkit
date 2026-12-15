# PLTS Toolkit

[![Tests](https://github.com/crazy-maths/PLTS_filters_toolkit/actions/workflows/tests.yml/badge.svg)](https://github.com/crazy-maths/PLTS_filters_toolkit/actions/workflows/tests.yml)
![Python 3.11–3.14](https://img.shields.io/badge/python-3.11%20%E2%80%93%203.14-blue)
![Windows · macOS · Linux](https://img.shields.io/badge/platform-Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-lightgrey)

A desktop application for building, drawing and analysing **paraconsistent labelled transition systems (PLTS)** over twist structures.

You define the algebra (complete distributive residuated lattices, twist structures, prime filters), signatures, frames and models whose transitions and valuations are weighted by pairs $(t, f)$. You then evaluate modal formulas, compare twist filters side by side, translate sentences along signature morphisms, and export everything to LaTeX.

**Contents:** [Quick start](#quick-start) · [Requirements](#requirements) · [Installation](#installation) · [Troubleshooting](#troubleshooting) · [Updating and uninstalling](#updating-and-uninstalling) · [Features](#features) · [Project structure](#project-structure) · [Development](#development) · [License](#license) · [Contact](#contact)

## Quick start

1. Install **Python 3.11 or newer** (3.11, 3.12, 3.13 and 3.14 are supported; see [Requirements](#requirements)).
2. Get the code: `git clone https://github.com/crazy-maths/PLTS_filters_toolkit.git`, or *Code → Download ZIP* on GitHub and unzip it.
3. Start it from the project folder:

   | System | Command |
   |---|---|
   | Windows | double-click **`run.bat`** |
   | macOS | `sh run.sh` in Terminal |
   | Linux | `sh run.sh` in a terminal (first install the [system libraries](#linux-system-libraries) if the app does not start) |

The first start creates a private Python environment in the folder `.venv/` inside the project and installs the required packages into it. This needs an internet connection, takes a few minutes and about 750 MB of disk space. Later starts open the app at once. Nothing is installed system-wide: deleting the project folder removes everything except your own objects (see [Where your files are kept](#6-user-interface-and-storage)).

## Requirements

### Operating system

| System | Supported |
|---|---|
| Windows | Windows 10 or 11, 64-bit (x64 or ARM64) |
| macOS | macOS 12 Monterey or newer, Apple silicon or Intel |
| Linux | 64-bit (x86-64 or ARM64) with glibc 2.31 or newer and a graphical desktop (X11 or Wayland): Ubuntu 20.04+, Debian 11+, Fedora 34+, Linux Mint 20+, Arch and similar |

### Python

**Python 3.11, 3.12, 3.13 or 3.14 (64-bit).** The toolkit was developed with Python 3.11.2, and the automatic tests run on Python 3.11 to 3.14 on Windows and Linux, and on Python 3.11 and 3.14 on macOS. Python 3.10 and older do not work.

- **Windows:** the installer from [python.org](https://www.python.org/downloads/windows/). Tick **"Add python.exe to PATH"** on the first page of the installer. Alternatively: `winget install Python.Python.3.12`.
- **macOS:** the installer from [python.org](https://www.python.org/downloads/macos/), or [Homebrew](https://brew.sh): `brew install python@3.12`. The `python3` that comes with Apple's Command Line Tools is 3.9, which is too old.
- **Linux:** the distribution's Python if it is 3.11 or newer (Ubuntu 24.04, Debian 12, Fedora 38 and later), with its `venv` module. **Ubuntu 22.04 and Debian 11 ship older Pythons**; see [Linux](#linux) for how to add a newer one.

### Python packages

They are listed in [`requirements.txt`](requirements.txt) (and in `pyproject.toml`) and are installed automatically by `run.bat` / `run.sh`. Qt itself comes inside the PyQt6 packages, so no separate Qt installation is needed.

| Package | Required | Developed with | Also tested with |
|---|---|---|---|
| [PyQt6](https://pypi.org/project/PyQt6/) (Qt 6 user interface) | ≥ 6.6, < 7 | 6.10.2 | 6.12.1 |
| [PyQt6-WebEngine](https://pypi.org/project/PyQt6-WebEngine/) (displays the typeset pages) | ≥ 6.6, < 7 | 6.10.0 | 6.140.1 |
| [matplotlib](https://pypi.org/project/matplotlib/) (drawings) | ≥ 3.7 | 3.11.1 | 3.11.2 |
| [networkx](https://pypi.org/project/networkx/) (graph layout) | ≥ 3.0 | 3.2.1 | 3.6.1 |
| numpy, pillow and others | installed with matplotlib | numpy 2.4.6 | numpy 2.4.6 |

[KaTeX](https://katex.org) 0.19.1 (MIT licence), which typesets the formulas in the app, is bundled in `plts_toolkit/assets/katex/`. It needs no installation and works offline.

### Optional

- **Git**, to clone the repository and to update it with `git pull`. Downloading the ZIP works without it.
- **A LaTeX distribution with `pdflatex`**, only for the *Save and compile PDF* button of the LaTeX export. The `.tex` files are written without it and can be compiled elsewhere, for example on [Overleaf](https://www.overleaf.com).
  - **Windows:** [MiKTeX](https://miktex.org/download) (developed with MiKTeX 26.2, pdfTeX 4.26; MiKTeX installs missing packages on first use).
  - **macOS:** [MacTeX](https://www.tug.org/mactex/), or the smaller BasicTeX: `brew install --cask basictex`, then `sudo tlmgr install stmaryrd units lm microtype booktabs pgf`.
  - **Linux:** TeX Live. On Debian/Ubuntu: `sudo apt install texlive-latex-base texlive-latex-recommended texlive-latex-extra texlive-pictures texlive-fonts-recommended lmodern`. On Fedora: `sudo dnf install texlive-scheme-medium`.
  - The reports use the LaTeX packages `amsmath`, `amssymb`, `array`, `booktabs`, `longtable`, `geometry`, `hyperref`, `lmodern`, `microtype`, `xcolor`, `tikz` (libraries `arrows.meta`, `automata`, `positioning`) and, when present, `stmaryrd` and `nicefrac` (from the `units` bundle); without them a built-in fallback is used.
  - The app finds `pdflatex` on the `PATH` and in the usual installation folders.

## Installation

The recommended way on every system is the launcher (`run.bat` / `run.sh`), which needs only Python. The sections below go step by step from a fresh computer. [Manual installation](#manual-installation-any-system) lists the equivalent commands.

### Windows

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/windows/), ticking **"Add python.exe to PATH"**.
2. Download the project: on the GitHub page, *Code → Download ZIP*, then right-click the ZIP → *Extract All*. Or, with Git: `git clone https://github.com/crazy-maths/PLTS_filters_toolkit.git`.
3. Open the extracted folder and **double-click `run.bat`**.
   - The first time, a console window shows the installation (a few minutes). Then the app opens.
   - If Windows SmartScreen warns about the file, choose *More info → Run anyway*. `run.bat` is a plain text script: you can open it in Notepad to read what it does.

### macOS

1. Install Python 3.11 or newer from [python.org](https://www.python.org/downloads/macos/) (or `brew install python@3.12`).
2. Download the project. Either *Code → Download ZIP* and double-click the ZIP to unpack it, or in Terminal: `git clone https://github.com/crazy-maths/PLTS_filters_toolkit.git`. Git is offered for installation the first time you type `git`, via `xcode-select --install`.
3. In Terminal, go to the folder and start the app:

   ```bash
   cd ~/Downloads/PLTS_filters_toolkit-main      # wherever the project folder is
   sh run.sh
   ```

   The menu bar is the macOS menu bar, and shortcuts use ⌘ instead of Ctrl.

### Linux

1. Install Python 3.11 or newer with its `venv` module, Git (optional) and the [system libraries](#linux-system-libraries) that Qt needs:

   - **Ubuntu 24.04+, Debian 12+, Linux Mint 22+:**
     ```bash
     sudo apt install python3 python3-venv git
     ```
   - **Ubuntu 22.04 / 20.04, Linux Mint 21 / 20** (their Python is 3.10 / 3.8), using the [deadsnakes](https://launchpad.net/~deadsnakes/+archive/ubuntu/ppa) PPA:
     ```bash
     sudo add-apt-repository ppa:deadsnakes/ppa
     sudo apt install python3.12 python3.12-venv git
     ```
     Then start with `PYTHON=python3.12 sh run.sh` (step 3). The launcher also finds `python3.12` by itself.
   - **Debian 11:** install a newer Python with [pyenv](https://github.com/pyenv/pyenv) or [uv](https://docs.astral.sh/uv/) (`uv python install 3.12`), or use a newer Debian.
   - **Fedora 38+:** `sudo dnf install python3 git`.
   - **Arch / Manjaro:** `sudo pacman -S python git`.

2. Get the project: `git clone https://github.com/crazy-maths/PLTS_filters_toolkit.git`, or download and unpack the ZIP.
3. Start it:

   ```bash
   cd PLTS_filters_toolkit
   sh run.sh
   ```

#### Linux system libraries

The Qt packages from pip bring Qt itself, but they use a few libraries of the system. Desktop installations usually have all of them. On minimal installations, or if the app reports *"could not load the Qt platform plugin "xcb""* or a missing `lib….so`, install:

- **Debian / Ubuntu / Mint:**
  ```bash
  sudo apt install libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
    libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0 libegl1 libgl1 \
    libnss3 libxcomposite1 libxdamage1 libxrandr2 libxtst6 libxkbfile1 libfontconfig1 libdbus-1-3
  sudo apt install libasound2t64 || sudo apt install libasound2     # the name changed in Ubuntu 24.04
  ```
- **Fedora:**
  ```bash
  sudo dnf install xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms xcb-util-renderutil \
    libxkbcommon-x11 mesa-libEGL mesa-libGL nss libXcomposite libXdamage libXrandr libXtst libxkbfile \
    alsa-lib fontconfig dbus-libs
  ```
- **Arch / Manjaro:**
  ```bash
  sudo pacman -S xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms xcb-util-renderutil \
    libxkbcommon-x11 mesa nss libxcomposite libxdamage libxrandr libxtst libxkbfile alsa-lib fontconfig
  ```

### Manual installation (any system)

The same steps as the launchers, typed by hand, from the project folder:

```bash
# 1. a private environment (use py -3.12, python3.12, … to pick a version)
python -m venv .venv            # macOS / Linux: python3 -m venv .venv

# 2. the requirements
.venv\Scripts\python -m pip install -r requirements.txt          # Windows
.venv/bin/python -m pip install -r requirements.txt              # macOS / Linux

# 3. start
.venv\Scripts\python app.py                                      # Windows
.venv/bin/python app.py                                          # macOS / Linux
```

### Installing as a package (pip / pipx)

The toolkit is also a regular Python package with a `plts-toolkit` command:

```bash
pipx install git+https://github.com/crazy-maths/PLTS_filters_toolkit.git     # needs pipx and git
plts-toolkit
```

or inside an existing virtual environment: `python -m pip install "plts-toolkit @ git+https://github.com/crazy-maths/PLTS_filters_toolkit.git"`. Without Git, use the ZIP: `python -m pip install https://github.com/crazy-maths/PLTS_filters_toolkit/archive/refs/heads/main.zip`. Then start it with `plts-toolkit` or `python -m plts_toolkit`.

On recent Debian/Ubuntu/Fedora, `pip install` outside a virtual environment is refused (*externally-managed-environment*). Use `pipx`, a virtual environment, or the launcher.

### Ready-made programs (no Python needed)

When a version is released, its [Releases](https://github.com/crazy-maths/PLTS_filters_toolkit/releases) page has a program for each system. Unpack it and start it:

| System | File | Start |
|---|---|---|
| Windows (x64) | `PLTS-Toolkit-windows-x64.zip` | `PLTS-Toolkit\PLTS-Toolkit.exe` |
| macOS (Apple silicon) | `PLTS-Toolkit-macos-arm64.zip` | `PLTS Toolkit.app` |
| Linux (x64) | `PLTS-Toolkit-linux-x64.tar.gz` | `PLTS-Toolkit/PLTS-Toolkit` |

The programs are not signed. Windows SmartScreen may say the app is unrecognised (*More info → Run anyway*), and macOS asks for confirmation the first time (right-click the app → *Open* → *Open*). On Intel Macs and other systems, use the installation from source above.

## Troubleshooting

| Problem | Solution |
|---|---|
| `run.bat`: *Python 3.11 or newer was not found* | Install Python from python.org with *Add python.exe to PATH* ticked, then close and reopen the folder window. If typing `python` opens the Microsoft Store, turn off the *App execution aliases* for python in Windows Settings. |
| `run.sh`: *Could not create the environment* (Debian/Ubuntu) | `sudo apt install python3-venv` (or `python3.12-venv` for that version), then `sh run.sh` again. |
| *Installing the requirements failed* | Check the internet connection (and proxy settings), then run the launcher again; it resumes. |
| Linux: *could not load the Qt platform plugin "xcb"* | Install the [system libraries](#linux-system-libraries), in particular `libxcb-cursor0`. On Wayland you can also try `QT_QPA_PLATFORM=wayland sh run.sh`. |
| The details or results panel stays empty or white (virtual machines, remote desktops, old graphics drivers) | Start with software rendering. On macOS / Linux: `QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu sh run.sh`. On Windows, in a terminal: `set QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu` and then `run.bat`. |
| The app does not start and shows no message (Windows) | Run `.venv\Scripts\python app.py` in a terminal in the project folder to see the error. The log is in `%APPDATA%\PLTS Toolkit\logs\app.log` (Help → View logs). |
| Something else is broken in the environment | Delete the `.venv` folder and start the launcher again: it reinstalls everything. Your objects are not in `.venv`. |

## Updating and uninstalling

- **Updating:** `git pull` in the project folder, or download the ZIP again and replace the folder. The next start of `run.bat` / `run.sh` installs any changed requirements by itself. Your objects, settings and LaTeX exports are kept elsewhere and are not affected.
- **Uninstalling:** delete the project folder (it contains `.venv`). To also remove your objects and settings, delete the user folder (`%APPDATA%\PLTS Toolkit` on Windows, `~/Library/Application Support/PLTS Toolkit` on macOS, `~/.local/share/plts-toolkit` on Linux). LaTeX exports are in `Documents/PLTS Toolkit`.
- **Coming from a version before 1.0** (objects kept in `data/json_files/` inside the project folder): before updating, copy that folder somewhere safe. After updating, put it back at `data/json_files/` and start the app once: your objects are copied to the user folder and converted to the current format (the originals are kept in `data/backup_v1/`).

## Features

The toolkit follows an institution-theoretic view of PLTSs, parameterised by a twist structure.

### 1. Algebra

- **Complete distributive residuated lattices** (A, ≤), bounded by 0 and 1, with meet ⊓, join ⊔ and the implication → given by the adjunction a ⊓ b ≤ c iff b ≤ a → c (computed by the toolkit, never typed in).
- **Finite lattices:** finite distributive lattices. Only the covering pairs need to be given; the implication is computed as the Heyting residuum, and every condition is checked on all elements.
- **Infinite lattices:** closed real intervals [a, b], such as the unit interval [0, 1], whose twist structure is the square [a, b] × [a, b]. They are stored by their endpoints, not by their elements, and are valid by construction: a closed real interval is a complete chain, so it is a complete distributive residuated lattice; the test suite additionally checks the laws on random samples. Values are exact rationals (`0.25`, `1/3`). On the interval, x ⊓ y = min(x, y), x ⊔ y = max(x, y), and x → y is the upper end of the interval when x ≤ y, and y otherwise.
- **Twist structures:** pairs $(t, f) \in A \times A$ (evidence for, evidence against), with truth and knowledge orders; product (x1,y1) ⊙ (x2,y2) = (x1 ⊓ x2, (x1 → y2) ⊓ (x2 → y1)) and its right adjoint (x1,y1) ⇒ (x2,y2) = ((x1 → x2) ⊓ (y2 → y1), x1 ⊓ y2).
- **Prime filters** on lattices ((a ∈ F and b ∈ F) ⇔ a ⊓ b ∈ F, (a ∈ F or b ∈ F) ⇔ a ⊔ b ∈ F): a set of elements on a finite lattice (the bottom is not offered: a prime filter is proper), or a threshold {x ≥ t} or {x > t} on a real interval, and the **twist filters** $F \times A$ they induce (created automatically for every matching twist structure).
- **Hasse diagrams** of lattices and of the truth order of twist structures. The *Filter* drop-down of the drawing paints the elements of a chosen prime or twist filter in a second colour (on infinite structures: the part above the threshold); drawing a filter opens its structure with that filter painted.

### 2. Institution

- **Signatures** $\Sigma = (Act, Prop)$ and **signature morphisms** $\sigma = (f, g)$.
- **Frames:** a non-empty set of states $W$, an optional initial state (*Initial state* checkbox) and weighted transitions $R_a : W \times W \to A^2$, one for each action $a \in Act$; transitions that are not given have value $(0, 1)$.
- **PLTS models:** a frame plus a valuation $V : W \times Prop \to A^2$ (several models can share one frame), as in Definition 2 of the theory.
- **Filtered models:** the crisp model (an LTS) $M_F$ keeping the transitions and propositions whose value lies in a twist filter. Filtered models open in the Project Explorer are listed in the Satisfaction panel (*Filtered · name*) and are evaluated with the **classical satisfaction** $\models$: $w \models p$ iff $V(w, p) \in F \times A$, $\neg$ and $\wedge$ as usual, $w \models \langle a\rangle\varphi$ iff some $a$-successor in $M_F$ satisfies $\varphi$, and $M_F \models \varphi$ iff every state does. Their filter is fixed, so the *Filters* button is disabled. The results show ✓/✗ per state; library checks, the history and the LaTeX report work as for PLTS models.
- **Reducts** of PLTS models along a signature morphism (File → New → Reduct…: choose σ : Σ → Σ′ and a model over Σ′).
- **Frame and model morphisms**, with every violated condition reported.

### 3. Satisfaction, Filters Side by Side and the Formula Library

- **Formulas:** `[a]φ` (box), `<a>φ` (diamond), `~` (negation), `&` (weak meet), `|` (weak join), `->` (material implication, right associative), `<->` (material equivalence), `1`/`TOP`, `0`/`BOT`.
- **Local satisfaction:** the value $(w \models^{P} \varphi)$ at a state. **Global satisfaction:** $(M \models^{P} \varphi)$, the meet of the values over all states.
- **Twist filters side by side.** In a paraconsistent setting, whether a value counts as true depends on the filter. The *Filters* button of the Satisfaction panel takes none, one or several twist filters (*All (compare)* picks every filter on the model's lattice). With several, the results put them side by side: for each filter whether it designates the global value ($M \models^{P}_F \varphi$) and at how many states it designates $\varphi$, how many states the filters agree on, and a ✓/✗ column per filter for every state. Changing the filters re-reads the results at once, without evaluating again. *Show only the states where the filters disagree* lists just those states (and the LaTeX report has a section for them).
- **How a value is computed.** Local satisfaction shows, under the value, the steps of the definition at that state as a tree: each subformula with its value and the rule used; for $\langle a\rangle\psi$ and $[a]\psi$ a table of the successors $v$ with $R_a(w, v)$, the value of $\psi$ at $v$ (negated for $[a]$), their product $\odot$, and which successors give the join. Click a state in the global results, or a successor in such a table, to see how its value is computed there; *← Back* returns to the previous results.
- **Formula library.** *Save to library…* (Ctrl+S in the formula box) keeps the typed formula with a name and an optional description, as a sentence of the model's signature Σ: it may use only the propositions and actions of Σ, and it can be checked in every model of Σ. The library next to the results lists the formulas of the current model's signature; double-click one to use it, or tick several and press *Check ticked* to evaluate them together: one row per formula with its global value, its value at the chosen state, and, per filter, ✓/✗ and the number of designating states. Saved formulas also appear under *Signatures → Formulas* (File → Load), with a details page and a LaTeX export, and a signature cannot be deleted while formulas use it.
- **Sentences along signature morphisms.** *Translate…* in the library turns a saved formula $\varphi$ of $\Sigma$ into $\sigma(\varphi)$ along a signature morphism $\sigma : \Sigma \to \Sigma'$ and saves it for $\Sigma'$. By construction of the reduct, $(M'|_\sigma, w \models^{P} \varphi) = (M', w \models^{P} \sigma(\varphi))$ for every $\Sigma'$-model $M'$ (the test suite checks this).

### 4. Large Models

- **Generate states** in one go (prefix + numbers, e.g. `s0 … s9999`), or import them from text/CSV. *Remove all* clears every state (or every transition) at once; Undo brings them back.
- **Transitions** are entered in the *Transitions* tab (one drop-down per cell, for each action) or imported from text/CSV (*Import…* on the *Import CSV* tab: `action, source, target[, t, f]`).
- **Valuations** are entered in the model editor's grid (a drop-down per state and proposition) or imported from text/CSV (`state, proposition, t, f`).
- Every frame and valuation can be **exported** as CSV. Editors, satisfaction and drawings stay responsive with thousands of states (drawings show the 150 states nearest the initial state, or the first state).
- **Fast evaluation:** global satisfaction and library checks compute each subformula once for all states, with the twist operations looked up after their first use (about 1.6 s for 50,000 states and a formula with eight modalities). From 2,000 states they run in the background with a progress bar and a *Cancel* button; the window stays responsive.

Text formats (one item per line, `,` `;` or tab separated, `#` for comments):

```
states        name[, short label]
transitions   action, source, target[, t, f]      (no weight = top)
valuation     state, proposition, t, f
```

### 5. Algebra Calculator

Evaluate expressions in a lattice or a twist structure, e.g. `1/2 -> 0` or `(1, 1/2) * ~(1/2, 0)`, with `&` `|` `->` `=>` `<->` `*` `~`, `kmeet`/`kjoin`, `<=` (truth order) and `<=k` (knowledge order); check membership in a filter; and view the operation table of any operation (Tools → Algebra calculator, Ctrl+K). There is one calculator window: it stays above the main window and is minimized and restored with it, and Ctrl+K brings it back as you left it.

### 6. User Interface and Storage

- **One menu bar** holds every command: *File* (New ▸, Load…, Delete… (saved objects, without loading them first), Open recent ▸, Close all, Re-read, Quit), *Object* (Draw, Edit, Export to LaTeX, Close, Delete, for the object selected in the Project Explorer; right-click an object for the same commands), *Tools* (Algebra calculator, Open the LaTeX folder, Open the data folder), *View* (theme, text size) and *Help*. The start page shows the order in which objects are built, as cards that open each editor.
- The window opens maximised and adapts to the screen; dialogs never exceed the screen they open on.
- **It remembers where you were:** closing the window keeps the objects open in the Project Explorer, the chosen PLTS, state and filters, the formula and its history, and they are back at the next start. *File → Open recent* lists the last ten objects loaded or created.
- **Few pop-ups:** remarks and errors appear in a bar at the top of the window (information disappears by itself, warnings and errors stay until closed with ✕ or Esc, with *Details* when there is a list); in dialogs they appear above the buttons. Message boxes are kept for questions (deleting from disk) and failures.
- Pages are compact: a row of key numbers, titled sections, and long descriptions folded. Twist values are shown as pairs $(t, f)$ with no colour or label: in a paraconsistent setting whether a value counts as true depends on the twist filter chosen, so the only mark the app uses is *designated* (✓) or not (✗) by that filter.
- **Satisfaction results** show the value of $\varphi$, whether each chosen twist filter designates it, how many states designate it, and a table of every state's value. Drawings of a PLTS look like its frame: states, actions and weights $R_a(w, v)$; the valuation is listed in the details panel, not drawn. The paraconsistent satisfaction is written $\models^{P}$; $\models$ is kept for the classical satisfaction of an LTS.
- **History:** the *History* tab next to the formula library lists the last ten evaluations of the session, newest first, as one line each, e.g. *State start of Game* $(\mathrm{start} \models^{P} \varphi) = (1, 0)$ (the formula is in the tooltip). Click a line to show that result again. The history is not saved between sessions.
- **Clear results:** the *Clear results* button empties the results panel; the formula, the library and the history are kept.
- **Back:** the ← Back button above the details panel (View → Back, Alt+Left; ⌘[ on macOS) returns to the previous page: welcome, help pages, About or an object.
- **Load on demand:** the Project Explorer only lists the objects you load (File → Load, Ctrl+O), optionally with the objects they are built on. *Close* removes an object from the explorer; *Delete* removes it from disk and is refused while other objects use it.
- Frames and models can be edited, with **undo and redo** (Ctrl+Z, Ctrl+Y / Ctrl+Shift+Z; ⌘Z, ⇧⌘Z on macOS) of every change: cell edits, added, renamed or removed states (with their transitions), imported transitions and values. Dialogs check every condition before saving and list what is wrong.
- Formulas are checked as you type; Up/Down recalls earlier formulas; Enter / Ctrl+Enter evaluate locally / globally.
- Light and dark themes with accessible contrast and visible keyboard focus, adjustable text size (Ctrl+= / Ctrl+-), and keyboard shortcuts for every main action (Help → Keyboard shortcuts).
- **Your files are kept in your user folder**, never in the program's folder, so the program can be installed anywhere and replaced by a newer version without losing anything (Help → About shows the folders; Tools → Open the data folder):

  | System | Folder |
  |---|---|
  | Windows | `%APPDATA%\PLTS Toolkit` |
  | macOS | `~/Library/Application Support/PLTS Toolkit` |
  | Linux | `~/.local/share/plts-toolkit` (or `$XDG_DATA_HOME/plts-toolkit`) |

  It holds `data/` (the objects and formulas, as JSON, one file per kind, referring to each other by name), `config.json` (theme, text size, recent objects, the last session) and `logs/app.log`. On the first start it is filled with the example objects, or with your objects from an older version that kept them in `data/json_files/` of the source folder (they are copied, the old folder is left as it was and can be deleted). Data in the version 1 format is migrated automatically; the originals are kept in `data/backup_v1/`.
- **Portable use:** set the environment variable `PLTS_TOOLKIT_HOME` to a folder (for example on a USB stick) and everything, LaTeX exports included, is kept there instead.

### 7. LaTeX

- Every page (object details, definitions, legend, results) is typeset with [KaTeX](https://katex.org), bundled in `plts_toolkit/assets/katex/` so it works offline, in the paper's notation: ⊓ ⊔ → for the lattice and ⩎ ⩏ ⫽ ⊙ ⇒ for the twist structure. Drawings use matplotlib's mathtext.
- **Descriptions** accept LaTeX between `$…$` (inline) or `$$…$$` (display); a typeset preview appears when the text contains LaTeX. Extra macros: `\tmeet` ⩎, `\tjoin` ⩏, `\tneg` ⫽, `\tbigmeet`, `\tbigjoin`, `\tleq`, `\kleq`, `\limp` ▷, `\liff` ▷◁.
- **Export to LaTeX** (Object → Export to LaTeX…, Ctrl+Shift+E; *Export report…* in the Satisfaction panel) writes a report: a header, a box with the key facts, the definitions that apply, a TikZ diagram (Hasse diagrams, PLTS graphs, the interval or the square of an infinite structure) and tables. Diagrams are never separated from their heading by a page break. *Save and compile PDF* runs `pdflatex` when it is installed. The Satisfaction panel exports what it shows:
  - one filter: the value of $\varphi$, the states where the filter designates it (shaded in the PLTS diagram, with each state's value) and those where it does not;
  - several filters: the filters side by side ($M \models^{P}_F \varphi$, designating states, agreement) and a column per filter for every state;
  - a library check: the formulas, a table of their values with ✓/✗ and counts per filter, and (for small models) every formula's value at every state;
  - a filtered model: the classical results $M_F \models \varphi$ and ✓/✗ at every state (one or several formulas).
- Exports are kept in `Documents/PLTS Toolkit/LaTeX` (Tools → Open the LaTeX folder), sorted into `Algebra/`, `Signatures/`, `Structures/`, `Morphisms/` and `Results/`. **Every export gets a new folder** named after the object and the time, e.g. `LaTeX/Algebra/Lattice_Three-Valued_Algebra_2026-12-02_14-03-22/` with the `.tex`, and after compiling the `.pdf` and `.log`. Nothing is overwritten.
- Transitions are written $R_a(w, v)$ everywhere (pages, editors, exports), with the action as an index as in the paper: the weight of the $a$-transition from $w$ to $v$.

## Project structure

```
app.py               starts the app from the project folder (run.bat / run.sh call it)
run.bat, run.sh      launchers: create .venv, install the requirements, start the app
requirements.txt     the Python packages (the same as in pyproject.toml)
pyproject.toml       package metadata: pip install . gives the plts-toolkit command
plts_toolkit/
  core/              pure mathematics (no Qt, plotting or files)
    algebra/         lattices, twist structures, filters
    institution/     signatures, frames, models, morphisms, reducts
    logic/           formulas, parser, satisfaction, fast evaluation, explanations, translation,
                     formula library, classical satisfaction of filtered models
  persistence/       JSON schema, repository, migration from version 1
  services/          workspace (session, cascades), theme, settings (recent, last session), logging
  visualization/     matplotlib figures (Hasse diagrams, PLTS graphs, morphisms)
  export/            LaTeX reports (TikZ diagrams, tables), the LaTeX folder layout, finding pdflatex
  ui/                main window, panels, dialogs (with undo/redo), calculator
  config/            where files are kept (user folder, Documents, PLTS_TOOLKIT_HOME)
  assets/            KaTeX (typesetting offline) and interface icons
  examples/          the objects a new user starts with
packaging/           PyInstaller spec for the ready-made programs
.github/workflows/   tests on every push; ready-made programs for every release
tests/               unit tests
```

## Development

From the project folder, in a virtual environment (Python 3.11+):

```bash
python -m pip install -e ".[build]"                            # the app in editable mode, plus PyInstaller
python -m unittest discover -s tests -t .                      # the tests (the PDF test needs pdflatex)
python -m PyInstaller --noconfirm packaging/plts_toolkit.spec  # this system's ready-made program, in dist/
```

- The tests need no display when `QT_QPA_PLATFORM=offscreen` is set, and `PLTS_TOOLKIT_HOME=<some folder>` keeps them away from your own user folder.
- The ready-made programs were built with PyInstaller 6.22.3 (`pyinstaller>=6.10` is required).
- **Tests on GitHub** (`.github/workflows/tests.yml`): every push and pull request runs the tests on Windows and Linux with Python 3.11, 3.12, 3.13 and 3.14, and on macOS with Python 3.11 and 3.14 in a separate workflow (`tests-macos.yml`): GitHub has few macOS machines and cancels jobs that wait too long for one, so a missing machine never turns the main *Tests* run red. The same workflow checks that the package contains KaTeX and the examples, and compiles every kind of LaTeX report with TeX Live.
- **Releases** (`.github/workflows/release.yml`): pushing a tag such as `v1.0.0` (`git tag v1.0.0 && git push origin v1.0.0`) builds the programs for Windows, macOS and Linux and attaches them to a GitHub release. *Actions → Release → Run workflow* builds them without releasing. The version number is in `plts_toolkit/__init__.py`.

## License

The PLTS Toolkit source code is released under the [MIT License](LICENSE).

It uses [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) and Qt 6 (GPL v3 or commercial licence), [matplotlib](https://matplotlib.org), [networkx](https://networkx.org) and [NumPy](https://numpy.org) (BSD-style licences), which are installed separately from PyPI under their own licences. It bundles [KaTeX](https://katex.org) (MIT licence, see `plts_toolkit/assets/katex/LICENSE`). The ready-made programs on the Releases page include PyQt6 and Qt, so their distribution is also subject to the GPL v3 terms of PyQt6.

## Contact

Created by Rodrigo Alves ([rodrigoalves@ua.pt](mailto:rodrigoalves@ua.pt)), Juliana Cunha ([juliana.cunha@ua.pt](mailto:juliana.cunha@ua.pt)) and Alexandre Madeira ([madeira@ua.pt](mailto:madeira@ua.pt)).
Questions and suggestions are welcome, also as [GitHub issues](https://github.com/crazy-maths/PLTS_filters_toolkit/issues).
