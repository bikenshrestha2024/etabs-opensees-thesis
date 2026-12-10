# Record 2026-12-10: OpenSees modal run vs ETABS periods; correction

Editor: Claude Code (Claude Sonnet 5.5 session label; observed model UNKNOWN).

User modal run (ULS, LEGACY_GROSS_SHELL, PHYSICAL_32, 40 PythonSparse modes, run 20261210T170653Z_617b2813): T1 = 2.4012 s (Y, mode 1), X mode 2 = 1.7049 s; UX 91.73 %, UY 91.30 %.
ETABS Ritz (second-lot export): T1 = 2.427 s (Y), X = 1.763 s. Differences: Y -1.1 %, X -3.3 %. Period agreement is good even without rigid zones.

Correction of an earlier chat statement: the ESM Y shear k = 1.711 implies T = 1.922 s, which is the amplified EMPIRICAL period (1.25 x 1.5376 s); the Rayleigh Y period is 2.401 s. NBC 105 adopts the lesser, so 1.922 s was adopted. The "21 % Rayleigh gap to ETABS" concern was wrong. Note the ESM Y base shear (26,451 kN) therefore uses the empirical period, which is 20 % below the ETABS/OpenSees fundamental Y period.

Status: modal result is not native-equivalent (44 wall-mesh points, edge/MPC transfer NOT_VERIFIED); no engineering acceptance. Not changed: code.
