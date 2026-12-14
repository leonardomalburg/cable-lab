# Cable Lab

Cable Lab is a small interactive tool for exploring how the shape of a conductor affects a circuit simulation. Build a route from straight sections and rounded 90° bends, run an AC sweep, inspect S11 and S21, and download the circuit as a SPICE netlist or an editable LTspice schematic.

The project started from a practical question: **can a simple geometry editor make the link between a conductor's route and its electrical response easier to explore?** This first version looks at one solid copper wire in air above an ideal ground plane. It is a modelling and simulation demonstrator, not a validated cable-design tool.

## App preview

The route editor shows straight sections and rounded bends alongside the conductor and simulation settings.

![Cable Lab route editor with an isometric cable view and parameter controls](screenshots/App01.png)

The results view shows the simulated S21 response, circuit export controls, model notes and the engineering assistant.

![Cable Lab frequency response plot with SPICE export controls, model notes and engineering assistant](screenshots/App02.png)

## An example: does the route matter?

The script `portfolio_analysis.py` compares a straight wire, one 90° bend and a U-shaped return with two bends. Each route has the same nominal centreline length. All use the same experimental PEEC model, a 1 mm conductor radius, a 10 mm centre height, a 20 mm bend radius where applicable, and 50 Ω ports. The straight parts are meshed and bends are represented by chords, so the discretized lengths differ slightly from the nominal arc lengths.

At 100 MHz, the finer of two tested meshes gives:

| Route | Complex S11 | Complex S21 |
| --- | --- | --- |
| Straight | 0.8410 + j0.1095 | 0.0684 − j0.5254 |
| One bend | 0.8399 + j0.1115 | 0.0699 − j0.5265 |
| U-shaped return | 0.8343 + j0.1266 | 0.0804 − j0.5305 |

For this example, the simulated response changes with the route, with the largest change for the U-shaped wire. That geometry also places the two arms near each other, and the model includes their mutual interactions. The comparison alone does not isolate the effect of coupling from every other geometric effect.

Across the three sampled frequencies (1, 10 and 100 MHz), the maximum complex S11 or S21 difference between the two tested meshes was 0.000352 for the straight route, 0.000282 for the bend and 0.000602 for the U. These values check numerical sensitivity for this example. They are not errors against a measurement. Reproduce the full results with:

```bash
python portfolio_analysis.py
```

## Run the app

Install Python 3, NumPy, SciPy and [ngspice](https://ngspice.sourceforge.io/). Make sure `ngspice` is available on your PATH.

```bash
python -m pip install numpy scipy
python server.py
```

Open the address printed by the server, normally `http://127.0.0.1:8765`. On Windows you can also run `Start-Cable-Lab.cmd`. Keep the server running while using the app.

Add straight sections and bends with the toolbar. Select a block to change its length or radius. Use **Mirror bend** to change its turn direction. Enter the conductor diameter, centre height and frequency range, then select **Run simulation**. The download buttons provide the circuit used by the simulation.

For an LTspice AC plot, choose **Plot Settings → Add Trace**. For a bent route, use `V(p1)-1` for S11 and `V(p2)` for S21. For a straight route, the app displays the expressions for the selected number of sections. The straight-wire schematic has been opened and run in LTspice. The newer bent-route schematic has been checked through its reconstructed ngspice circuit but still needs a direct LTspice check.

## Model and checks

For a straight route, the app uses a distributed RLC ladder and compares it with an analytical uniform transmission line using the same parameters. Run `python verify.py` to reproduce the comparison. For a 1 m wire from 100 kHz to 100 MHz, increasing the ladder from 10 to 80 sections reduced the maximum complex S21 difference from 0.00150 to 0.0000234. This verifies the circuit against the chosen analytical model. It does not establish agreement with a physical wire.

For a route with bends, the app uses an experimental quasi-static partial element equivalent circuit (PEEC) model. It includes interactions between conductor segments and their images in the ideal plane. Bends are meshed as chords. The app currently limits this model to 100 MHz, 12 blocks and 80 segments, and it does not perform a mesh-refinement check for each route. The bent-route circuit uses a controlled-source realization to reproduce the full capacitance matrix.

Both circuit models use DC copper resistance and an ideal ground plane. Radiation, finite-plane effects and proximity losses are omitted. An optional analytical skin-effect comparison is available for straight wires, but it does not change the SPICE circuit. In particular, results for tight bends and closely spaced conductors require care: the model does not resolve current crowding. There is no comparison with measurement or a full-wave solver yet.

Run the local checks with:

```bash
python -m unittest test_schematic test_geometry test_bend_integration -v
python verify.py
```

The bend integration tests reconstruct the exported schematic as a netlist and compare its ngspice response with the app's simulated circuit. They check implementation consistency, not physical accuracy.

## Assistant

An optional assistant uses a user-provided Mistral API key to add or remove straight sections and change supported dimensions. It does not currently edit bends or run simulations. Requests, recent conversation and the current design are sent to the Mistral API. The key remains in the current page session. API use may incur charges.

## Background and scope

The idea is informed by experience with [SACAMOS](https://www.nottingham.ac.uk/research/groups/ggiemr/our-research/projects/esa-open-source-cables-models-for-emi-simulations.aspx) and the desire to connect an editable route directly to an inspectable circuit. The current view is a schematic projection of a horizontal route, not a general 3D CAD editor. The PEEC implementation uses a thin-wire formulation adapted for this app. A related wire-over-ground-plane bend model is discussed by [Haase, Nitsch and Steinmetz](https://www.ursi.org/files/RSBissues/RSB_307_2003_12.pdf).
