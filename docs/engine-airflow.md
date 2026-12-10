# Engine intake and aerodynamic screening

Open the modular240mm engine and click **Airflow** in the header. Inspector now
has **Motion** and **Aerodynamics** tabs. **Show engine air paths** adds a blue
inlet, cyan bypass and orange core diagram; **Animate air paths** moves markers
in the indicated direction. **See through casings** ghosts the outer walls.
Hiding the diagram restores the original drawing. This overlay adds no CAD parts
and does not change the printable model.

The paths illustrate the inlet/fan/core/bypass arrangement described in
[NASA's turbofan introduction](https://www.grc.nasa.gov/www/k-12/BGP/turbfan.html).
They are prescribed routes, not CFD streamlines. Marker speed and path count do
not encode airspeed, mass split, pressure or temperature. The slow display model
has no solved induced flow, combustion, pressure rise or thrust. The core colour
identifies a route; it does not depict heating.

Select a fan/compressor/turbine blade or a stationary-vane quarter in Components.
The plot comes from an actual native BRep planar intersection. Rotor sections
are available at22% and78% of the airfoil span, avoiding the root platform and
midspan pad. Stationary vanes use a middle section through the first vane in
its quarter. Spinner and duct selections show a native meridional cut and their
flowpath roles. Shafts, disks, retainers and supports have a mechanical-purpose
message instead of an invented airfoil analysis.

The plot is unrotated using the design stagger. Chord, chosen cut radius, stagger
and row count are design references. Trailing-edge thickness and sampled maximum
thickness are measured from the native section. Thus chord is not the maximum
bounding-box width of a cambered profile. Thickness is sampled at199chord
stations using81points per native intersection edge. Section units are mm;
velocity calculations explicitly convert chord and radius to metres. The native
part volume must still match the captured design. The report describes the design
pose; temporary single-part viewport rotations do not redefine an operating
blade row.

## Slow-display inputs and calculated quantities

Defaults are chosen assumptions: LP=-30RPM, HP=0RPM, local axial speed0m/s and
local swirl0m/s. Negative/positive RPM follows the CAD+X right-hand axis. The
negative LP default explores the inlet-facing direction for these positive-
stagger original blades; it is not a measured motor polarity. The mechanical
preview and diagram playback have separate controls.

Axial/swirl velocities mean local air velocity at the evaluated section, not
far-field static air or measured fan intake speed. In particular, setting local
axial velocity to0does not solve the induced velocity of a static fan. Change
them only as explicit assumptions or from an actual measurement.

Use specified dry-air reference15°C/101325Pa, R=287.05J/(kgK), gamma=1.4,
and Sutherland inputs mu_ref=1.716e-5Pa·s at273.15K, S=110.4K. These give
rho=1.225012266kg/m³, mu=1.789297626e-5Pa·s and a=340.292287m/s. Atmospheric
conditions are not detected. Calculations are:

- U=2*pi*RPM*r/60 (signed blade tangential speed).
- W_theta=V_swirl-U; W=sqrt(V_axial²+W_theta²).
- Re=rho*W*c/mu; Mach=W/a; solidity=N*c/(2*pi*r).
- Flow/chord misalignment=wrap(atan2(W_theta,V_axial)-design_stagger).
  It is undefined when W=0and is not a stall prediction.

[NASA's Reynolds-number explanation](https://www.grc.nasa.gov/www/k-12/airplane/reynolds.html)
and [Wind-US viscosity documentation](https://www.grc.nasa.gov/WWW/winddocs/user/keywords/viscosity.html)
provide the dimensional/formulation references. Air constants above are explicit
reference inputs, not measured environmental data.

At the default outer fan section, chord13.68mm and radius101.828mm give
W=0.319902097m/s, Re=299.613264 and Mach=0.00094008. The native trailing edge is
0.8mm, about5.85% of chord. This thickness is an FDM compromise. The tool does
not turn such measurements into a claim of good aerodynamic performance.

The existing pinned XFOIL adapter accepts chord Re>=1000 and implements isolated
2D airfoil analysis. It is not a validated rotating-row engine solver.
[The authors' primer](https://web.mit.edu/drela/Public/web/xfoil/xfoil_doc.txt)
describes that isolated-airfoil scope and its limitations. No XFOIL/SU2/engine
CFD calculation was launched for this feature; Cl, Cd, mass flow, losses and
efficiency remain unavailable. Even if an imposed local speed raises Re above
1000, that alone does not establish the validity of a 2D method for this row.

**Save screening report** exports native section curves, geometry references,
input assumptions, dimensional screening and explicit unavailable results to
JSON. It does not export a solver-generated pressure field.

## Lifecycle and resource behavior

Scene-graph lines, markers and casing ghost materials are transient and
unpickable as appropriate. Case transparency properties stay unchanged. Leaving
or changing the document/workbench, editing native geometry, or using Exploded
view removes the overlay. Starting single-part inspection hides the diagram;
showing the diagram restores a rotated single part to its design pose. Connected
shaft animation may coexist with the diagram. Native CAD placement, manifest,
part count and print exports remain unchanged. Air-path playback runs at20Hz
with a bounded phase step and pauses when measured memory pressure is elevated.

Actual native API acceptance and separate CUA observations are recorded in
`docs/progress.md` and `docs/evidence/airflow01/`. Rendering an air-path diagram,
measuring geometry, dimensional screening, a converged CFD solution and physical
validation are different evidence categories.

For a fresh launch, use `scripts/open_workspace.py --airflow` with the modular
engine filename. It opens on the fan section and intake overlay, with particle
playback paused. Native Qt workspace renders include the overlay; the standard
FreeCAD `saveImage` solid-viewport export does not include this transient overlay.
