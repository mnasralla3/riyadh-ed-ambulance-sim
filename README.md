# Riyadh ED–ambulance coupled simulation

This repository holds the code, networks, parameters and results for the paper *From Call to Care: A Coupled Traffic and Emergency Department Simulation of Ambulance Signal Priority and Crowding-Aware Destination Choice in Riyadh* (M. Nasralla).

The model links a microscopic SUMO traffic model of central and east Riyadh with a SimPy discrete-event model of seven public emergency departments (EDs). It compares ambulance destination policies by the time from scene departure to an ED treatment space.

## Contents

- `pipeline/`: the steps that built the inputs, in order.
  - `01*`: road networks from OpenStreetMap.
  - `02`: population assigned to road edges.
  - `03`: emergency calls.
  - `04*`: background traffic.
  - `05*`: ambulance probe runs.

  These steps were run as notebook cells in sequence, and some of them use variables set by an earlier step. The paths assume the environment variable `PROJECT_DIR` points to the project root, with raw extracts in `.cache/`.
- `model/`:
  - `ed_model.py`: the ED discrete-event model.
  - `des_policies.py`: the destination policies, departure-time travel-time estimates, delayed ED information and capped diversion.
  - `run_experiments.py`: the experiment driver. Run it as `python run_experiments.py 20 7 main|sens|info|pubcap`.
  - `run_probe.py`: SUMO/TraCI ambulance probe runs with and without signal pre-emption.
- `analysis/summarise.py`: computes the policy summaries and percentage changes (geometric mean of paired ratios with 95% t intervals).
- `network/`: the SUMO networks.
  - `riyadh.net.xml.gz`: base network.
  - `riyadh_dense30.net.xml.gz`: signal-dense variant.
  - `riyadh_osmsignals.net.xml.gz`: upper-bound signal network.
- `data/`: derived inputs and all results tables (`rev_*.csv` are the results of the revised manuscript).
- `paper/build_docx.py`: builds the manuscript in the MDPI template.

## Data sources and licences

- **Road network, signals and hospitals:** OpenStreetMap contributors, ODbL. Derived networks in `network/` are also under ODbL.
- **Population:** WorldPop 2025 constrained 100 m grid for Saudi Arabia, R2025A, CC BY 4.0, doi:10.5258/SOTON/WP00839.
- **National Guard ED visits:** Ministry of National Guard Health Affairs, Saudi Open Data Portal, KSA Open Data License.
- **Published statistics:**
  - MoH Statistical Yearbook 2023;
  - GASTAT Census 2022;
  - Alharbi et al. 2023 (Ada'a ED length of stay);
  - Moafa et al. 2020 (EMS utilisation);
  - TomTom Traffic Index 2025.

## Software

SUMO 1.29.0 (`eclipse-sumo`), Python 3.13, SimPy 4.1, numpy, pandas, scipy, sumolib, networkx.

## Licence

The code is under the MIT licence; see `LICENSE`. Data files keep the licences of their sources, listed above.
