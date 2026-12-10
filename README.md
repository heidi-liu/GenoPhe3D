# GenoPhe3D

**Genotype × Phenotype 3D analysis platform for abalone colour phenotyping**

**Website:** [**https://genophe3d.netlify.app**](https://genophe3d.netlify.app)

GenoPhe3D is a cross-platform desktop application that packages the
four-step analysis pipeline into a guided, project-based workflow. It turns raw abalone
ventral photographs into calibrated CIE L\*a\*b\* colour phenotypes, predicts
colour traits from genotypes with a Multi-ResNet ensemble, and explains those
predictions with SHAP and GWAS visualisations.

The application ships with a complete Python analysis environment, two YOLO
segmentation weights, colour-calibration references, a trained prediction model,
and demo data. End users do **not** need to install Python or conda: they run a
normal desktop installer and work through four steps.

## Key features

- **Four-step guided workflow** — segmentation, colour calibration, phenotype
  prediction, and model interpretation are presented as four connected pages.
- **Project-based organisation** — all outputs are written into a single project
  folder, so each run is easy to locate and reproduce.
- **Self-contained runtime** — the packaged application embeds PyTorch,
  TensorFlow, Ultralytics, SHAP, and the YOLO weights used by the pipeline.
- **Built-in demo and reference data** — sample photos, colour cards, reference
  genotype/phenotype tables, a trained model, SHAP tables, and sampled GWAS
  results are included.
- **Bilingual interface** — the UI can switch between Chinese and English.
- **Cross-platform** — macOS, Windows, and Linux installers are built from one
  CI workflow.
- **Crash isolation** — every analysis step runs in a separate subprocess, so a
  deep-learning failure never takes the user interface down.

## Interface tour

### Project management

![Project management](docs/Shots/en/projects.webp)

The home page is the entry point for every analysis. It shows the current
project (name, location, creation time, and the bundled sample-photo folder),
provides a form for creating a new project, and lists recently used projects.
The data and uninstall card at the bottom reports where built-in data is stored
and how much space it occupies. Creating a project automatically fills in the
input and output paths for all four steps.

### Settings and environment

![Settings and environment](docs/Shots/en/settings.webp)

This dialog groups project information, interface language, built-in data,
runtime environment, and paths into one place. The environment table shows the
dependencies required by each step, their status, and their versions. In the
packaged build the Python interpreter row is shown as built-in and disabled;
in source mode it points to the external interpreter used to run the pipeline.
The dialog is also where built-in data can be inspected or restored and where
all advanced parameters can be reset to their validated defaults.

### Step 1 — Image segmentation

![Step 1 - Image segmentation](docs/Shots/en/segmentation-results.webp)

Step 1 segments abalone ventral photos with two YOLO models: one detects the
sole (`pedalsole`), margins (`pedal_margins`), and epipodium (`epipodium`); the
other detects surface patterns and further splits them into dark and light
patterns. The results area shows the original image alongside the region masks
and representative colour patches, with area metrics and a share-of-epipodium
bar. The final table and the exported `region_data.csv` hold area, colour, and
pattern-share statistics for every sample.

### Step 2 — Colour calibration

![Step 2 - Colour calibration](docs/Shots/en/calibration-results.webp)

Step 2 converts the camera-dependent colours from Step 1 into final
CIE L\*a\*b\* phenotypes. It combines the measured sole Lab values with a
standard colour-card comparison to correct lighting, white-balance, and camera
drift. The results table shows, for each region, the segmentation preview, the
representative colour before calibration, and the calibrated L\*a\*b\* value.
`pred_calibrated.tsv` is the input for downstream colour-phenotype statistics.

### Step 3 — Phenotype prediction

![Step 3 - Phenotype prediction](docs/Shots/en/prediction-results.webp)

Step 3 trains a Multi-ResNet ensemble on the reference population and predicts
colour phenotypes for the candidate population. Inputs include reference and
candidate SNP matrices and the reference Lab phenotype; an optional observed
phenotype file enables automatic accuracy evaluation. The page reports the
predicted Lab values, predicted-versus-observed comparison, and overall
accuracy (Pearson r, p-value, MAE, RMSE). Existing `MTRN_model_*.h5` models can
be reused to skip training.

### Step 4 — Model interpretation

![Step 4 - Model interpretation](docs/Shots/en/interpretation-shap.webp)

Step 4 explains the predictions. It computes Kernel SHAP contributions for the
SNPs used by the ensemble, ranks them by importance for L\*, a\*, b\*, and an
overall score, and produces three figures: a SHAP contribution heatmap, a top
SNP bar chart, and a GWAS Manhattan plot with important SNPs highlighted. The
step can reuse an existing SHAP table for fast plotting or recompute SHAP from
the trained models.

## Analysis pipeline

<table width="100%">
  <thead>
    <tr>
      <th scope="col" width="64">Step</th>
      <th scope="col" width="188">Name</th>
      <th scope="col" width="340">What it does</th>
      <th scope="col" width="304">Main outputs</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>1</td>
      <td>Image segmentation</td>
      <td>Detects sole, margins, epipodium, and surface patterns; extracts initial areas and colours</td>
      <td><code>region_data.csv</code>, region masks, colour patches</td>
    </tr>
    <tr>
      <td>2</td>
      <td>Colour calibration</td>
      <td>Corrects camera colours to CIE L*a*b* using measured sole Lab and a colour card</td>
      <td><code>pred_calibrated.tsv</code></td>
    </tr>
    <tr>
      <td>3</td>
      <td>Phenotype prediction</td>
      <td>Trains a Multi-ResNet ensemble and predicts candidate colour phenotypes</td>
      <td><code>pred_lab.txt</code>, <code>MTRN_model_*.h5</code>, accuracy metrics</td>
    </tr>
    <tr>
      <td>4</td>
      <td>Model interpretation</td>
      <td>Computes SHAP SNP contributions and visualises them with GWAS results</td>
      <td>SHAP heatmap, top SNP bar chart, Manhattan plot</td>
    </tr>
  </tbody>
</table>

## Installation

### Prebuilt packages

Download the release artifact for your platform and run it. No Python or conda
installation is required.

<table width="100%">
  <thead>
    <tr>
      <th scope="col" width="134">Platform</th>
      <th scope="col" width="382">Artifact</th>
      <th scope="col" width="380">Notes</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>macOS</td>
      <td><code>GenoPhe3D-&lt;version&gt;-macOS.dmg</code></td>
      <td>Drag the app into Applications</td>
    </tr>
    <tr>
      <td>Windows</td>
      <td><code>GenoPhe3D-&lt;version&gt;-win64-setup.exe</code></td>
      <td>Guided installer with uninstaller</td>
    </tr>
    <tr>
      <td>Windows</td>
      <td><code>GenoPhe3D-&lt;version&gt;-win64-portable.zip</code></td>
      <td>Portable build (top-level <code>GenoPhe3D\</code> folder)</td>
    </tr>
    <tr>
      <td>Linux</td>
      <td><code>GenoPhe3D-&lt;version&gt;-linux-x86_64.tar.gz</code></td>
      <td>Extract and run <code>GenoPhe3D/GenoPhe3D</code></td>
    </tr>
  </tbody>
</table>

On macOS the temporary signature only guarantees that the app can be opened on
the machine that built it. On another machine, right-click the app in Finder
and choose **Open**, or run:

```bash
xattr -dr com.apple.quarantine /Applications/GenoPhe3D.app
```

### First run

1. Open the application and enter a project name and save location on the
   **Project management** page, then choose **Create project and start
   analysis**. The inputs and outputs for all four steps are filled in
   automatically.
2. In Step 1, the **Demo photos** button fills in the bundled sample-photo
   folder. The other steps already point to built-in reference data; replace
   them with your own files when needed.
3. Run the four steps in order: image segmentation → colour calibration →
   phenotype prediction → model interpretation.

## Data locations

Projects and results are created by default under the user home directory:

<table width="100%">
  <thead>
    <tr>
      <th scope="col" width="160">Platform</th>
      <th scope="col" width="736">Default project root</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>macOS</td>
      <td><code>~/GenoPhe3D/&lt;project&gt;</code></td>
    </tr>
    <tr>
      <td>Windows</td>
      <td><code>%USERPROFILE%\GenoPhe3D\&lt;project&gt;</code></td>
    </tr>
    <tr>
      <td>Linux</td>
      <td><code>~/GenoPhe3D/&lt;project&gt;</code></td>
    </tr>
  </tbody>
</table>

Built-in data (model weights, colour cards, reference tables, demo photos) is
copied from a read-only payload into an editable data folder next to the
installed application:

<table width="100%">
  <thead>
    <tr>
      <th scope="col" width="160">Platform</th>
      <th scope="col" width="736">Data folder</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>macOS</td>
      <td><code>&lt;GenoPhe3D.app location&gt;/GenoPhe3D-Data</code></td>
    </tr>
    <tr>
      <td>Windows</td>
      <td><code>&lt;install dir&gt;\GenoPhe3D-Data</code></td>
    </tr>
    <tr>
      <td>Linux</td>
      <td><code>&lt;install dir&gt;/GenoPhe3D-Data</code></td>
    </tr>
  </tbody>
</table>

The files in that folder can be freely modified, for example to swap in your
own colour card or model weights. If the install folder is not writable the
application falls back to the system user-data directory, and
`GENOPHE3D_DATA_HOME` can override the location. The settings file is stored at:

<table width="100%">
  <thead>
    <tr>
      <th scope="col" width="160">Platform</th>
      <th scope="col" width="736">Settings file</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>macOS</td>
      <td><code>~/Library/Preferences/GenoPhe3D/settings.json</code></td>
    </tr>
    <tr>
      <td>Windows</td>
      <td><code>%APPDATA%\GenoPhe3D\settings.json</code></td>
    </tr>
    <tr>
      <td>Linux</td>
      <td><code>~/.config/GenoPhe3D/settings.json</code></td>
    </tr>
  </tbody>
</table>

## Running from source

The full environment (GUI + analysis + packaging) uses Python 3.10 with pinned
versions in `environment.yml` and `requirements-build.txt`:

```bash
conda env create -f environment.yml
conda activate genophe3d
python -m genophe3d
```

Without conda, a clean virtual environment works the same way:

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-build.txt
python -m genophe3d
```

For UI-only development, install the minimal dependency set instead:

```bash
pip install -r requirements-gui.txt
```

With only `requirements-gui.txt` installed, the environment check will report
the analysis and packaging dependencies as missing, which is expected.

## Building desktop packages

PyInstaller cannot cross-compile: Windows packages must be built on Windows and
Linux packages on Linux. The repository provides one GitHub Actions workflow
plus three per-platform specs:

```text
packaging/spec/
├── _common.py     shared hidden imports, exclusions, and payload collection
├── macos.spec     → dist/GenoPhe3D.app (build_macos.sh creates the .dmg)
├── windows.spec   → dist/GenoPhe3D/GenoPhe3D.exe (build_windows.py creates the installer)
└── linux.spec     → dist/GenoPhe3D/GenoPhe3D (build_linux.sh creates the tar.gz)
```

### Local builds

```bash
packaging/build_macos.sh      # macOS: .app + .dmg
packaging\build_windows.bat   # Windows: portable folder + installer
packaging/build_linux.sh      # Linux: binary folder + tar.gz
```

Each script checks build dependencies, generates the application icon, gathers
the payload into `build/stage/payload`, runs PyInstaller, and then verifies that
the produced binary starts with `--version`. Full logs are written under
`build/logs/`.

### CI builds

The workflow `.github/workflows/build-desktop.yml` can be triggered manually or
by pushing a version tag. It runs the three platforms as separate jobs, installs
the pinned dependencies, dry-runs all three specs, calls the matching build
script, checks the artifacts by name, and verifies each bundle before uploading
it. Pushing a tag such as `v1.2.0` attaches the complete set of installers to a
GitHub Release once all three platforms succeed.

See [docs/BUILD.md](docs/BUILD.md) for the full packaging guide, including
size-reduction notes, macOS signing and notarisation, the verification
checklist, and common failure modes.

## Built-in data and repository layout

The bundled data is copied from `data/` into the installed `GenoPhe3D-Data`
folder on first run:

```text
data/
├── builtin/
│   ├── models/                 # two YOLO segmentation weights (Step 1)
│   ├── color_calibration/      # colour card, measured sole Lab, reference region table (Step 2)
│   ├── step3/                  # reference/candidate genotype & phenotype + trained model (Step 3)
│   │   └── models/MTRN_model_1.h5
│   └── step4/                  # SHAP importance table + sampled GWAS results (Step 4)
└── demo/step1_images/          # 20 sample abalone photos (photos only)
```

Repository structure:

```text
genophe3d/          application source (UI, core services, pipeline wrappers)
data/               built-in data source (payload master)
docs/               documentation and UI screenshots
packaging/          PyInstaller specs, build scripts, and bundle verification
tools/              build, CI, payload, and plotting helper scripts
launch/             source-mode launchers
step1_image_segmentation/   standalone Step 1 reference script and demo photos
step2_color_calibration/    standalone Step 2 reference script and sample output
step3_phenotype_prediction.zip   archived Step 3 reference scripts
step4_model_interpretation.zip   archived Step 4 reference scripts
.github/workflows/build-desktop.yml   cross-platform CI build workflow
```

## Documentation

- [docs/BUILD.md](docs/BUILD.md) — build and packaging guide.
- [docs/GenoPhe3D.md](docs/GenoPhe3D.md) — detailed GenoPhe3D pipeline notes,
  including the original command-line scripts, parameters, and interpretation
  plotting instructions.
- [docs/Shots/](docs/Shots/) — the UI screenshots used in this README.
- Desktop and website interface icons use [theSVG Glass](https://thesvg.org/ui).

## Support

When reporting a problem, open the in-app **Run log** panel (⌘/Ctrl+L) and
include the full log with the report.
