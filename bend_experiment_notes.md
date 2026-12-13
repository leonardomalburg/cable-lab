# Rounded bend circuit experiment

Research only. The app does not use this experiment. Run `python bend_circuit_research.py` with NumPy, SciPy and ngspice installed. It also needs `cable.py`, `bend_lam_research.py` and `bend_inductance_research.py`.

The example is one 90-degree circular bend with 20 mm bend radius, 1 mm conductor radius and 10 mm height above an ideal plane. Each straight flank is 0.30 m; the comparison line has the same total length including the arc. Copper has DC resistance. It omits skin effect, finite ground planes, radiation and interactions beyond the underlying approximation.

The model evaluates Lam's capacitance expression; inductance comes from a finite-wire numerical integral with 200-height straight lengths, as an approximation of long leads. Two-wire L and C corrections are converted by image symmetry (L/2 and 2C), and inserted at the center of a uniform ladder whose length already includes the arc. This correction is a provisional equivalent representation and its reference-plane convention needs further review.

The script compares the 160-cell ngspice ladder with an analytical uniform-line/correction/uniform-line cascade, simulates each port separately, checks reciprocity, and checks singular values at 91 sampled frequencies from 100 kHz to 100 MHz. A tolerance of 1e-7 on the singular value accounts for numerical output precision. This is a sampled-frequency check, not a proof of broadband passivity, nor a measurement or full-wave validation. Approximation validity for finite flanks, different configurations and multiple bends is not established.

## Stability finding and alternative under investigation

The sampled S-parameter passivity check in this note is insufficient to establish stability. `bend_stability_research.py` applies modified nodal analysis and a generalized eigenvalue calculation to the 80-section lumped-correction circuit. It finds a right-half-plane pole pair, approximately 4.40e10 +/- j7.45e10 rad/s. These unstable mathematical modes are outside the 100 MHz example sweep. The approximate correction network must not be used as a general stable circuit merely because the sampled S matrix looks passive.

`bend_positive_research.py` explores distributing the same total L and C corrections across a 0.2 m region around the bend, requiring every resultant R, L and C to be positive. The 0.2 m width is an explicit engineering assumption; it has not been justified against a measurement or field solution. For the one published-geometry research example, the maximum complex S11/S21 difference from the earlier lumped network is 2.10e-5 over the sampled 100 kHz to 100 MHz sweep, and the 160-vs-320-cell difference is 3.31e-6. Matching one circuit in one range does not validate the physics. Neither experimental representation is connected to the app.

## Correction-width sensitivity (12 December)

A separate sharp-corner model in Haase, Nitsch and Steinmetz, Radio Science Bulletin 307 (2003), section 2.3, equations 15-18, reports that the principal contributions to the local per-unit-length correction lie within about 10 heights on either side of the corner. Source: https://www.ursi.org/files/RSBissues/RSB_307_2003_12.pdf . That observation supports checking the order of magnitude of a 20h-wide region, but it does not derive a uniform correction profile, establish a specific percentage captured, or validate extending the sharp-corner result to Lam's smooth bend. It also does not determine the minimum lengths of the adjoining blocks.

For the provisional 10 mm height and 20 mm bend-radius example, `bend_width_sensitivity.py` compares 0.1, 0.2 and 0.4 m total spread widths with the original point-correction circuit using 320 cells. Maximum differences in complex S11 or S21 are respectively 7.96e-6, 1.99e-5 and 7.87e-5 through 100 MHz; 0.00200, 0.00668 and 0.0143 through 500 MHz; and 0.00924, 0.0219 and 0.0189 through 1 GHz. 320-to-640 cell comparison is separately reported by the script. Neither model is a reference measurement, and high-frequency sweeps are sensitivity diagnostics outside a demonstrated validity range, not validated predictions.
