# Electric desktop engine

A part-by-part printable turbofan display, with a removable cutaway, a slow
electric drive, blue inlet lights and yellow combustor lights. Starting size:
240mm fan,404.101mm engine body,560×340mm mounting board. These are chosen design
dimensions,not measured printer or desk limits. The four light towers stand
beside the stationary casing and shine into the open quadrant; they do not put
wires on the rotating shafts. The existing engine geometry is preserved.

The LP shaft connects fan,LPC and LPT. Its reference gearmotor drives a2:1belt.
The HP compressor/turbine spool remains independently hand driven. Nominal
57/2=28.5RPM is an estimate at the motor's stated12V no-load condition; friction,
load,supply drop and manufacturing variation affect it. No powered model has
been tested. This model uses electrical rotation and lighting; combustion and
thrust are not part of its design.

## Current state and files

- Live project: `AeroWorkbenchProject`,terminal
  `a484548b-c0d7-4a9e-9f14-538cd35f808a`. A native read-only probe confirmed the
  exact association and that it contains only its original project metadata.
- Live installation: **BLOCKED** by observed macOS memory pressure2;the project
  requires normal pressure1for native model work. A temporary Computer Use
  outage is resolved. No engine has been placed in that document.
- **PASS (live Terra observation):** a static design preview rendered with
  **Intake and lighting** and **Electrical connections** tabs. These are labelled
  illustrations,not a CAD render or a claim that the model has been built.
  On the requested retry,the preview was closed and the original empty project
  and its terminal were visible. Native construction still refused pressure2.
- [Original engine kit](../cfm56-5b/print-kit/README.md):101unique part/coupon
  designs,437print quantities including calibration pieces. The existing
  [print manifest](../cfm56-5b/print-kit/print-set.json) gives exact quantities,
  orientations and3MF hashes. Accepted original geometry/mesh checks are
  historical evidence,not a new powered-operation pass.
- [Wiring diagram](wiring.svg) and [complete electrical nets](electrical-design.json).
- [Intake/lighting arrangement](intake-layout.svg).
- `print-addons/`:electronics box×1,blank lid×1,twin-LED tower×4; separate
  millimetre3MF files and a measured export manifest when the native check passes.
- Installer:`tmp/desk-engine01/install.FCMacro`,in the repository root. It is
  restricted to the exact inspected empty project and terminal. It preserves
  a native copy before editing,uses a host transaction and keeps the same
  document/chat through Save As. It refuses changed documents and prior attempts.
  Its intended output is `desk-engine.FCStd` in this folder.

## What to print first

1. Use the original root male/socket coupons,then one blade,disk and retainer
   pair. The assumed printer is220×220×250mm,PETG,0.4mm nozzle and0.2mm layers.
   Actual printer/material and free-sliding fits remain unknown.
2. Print one LED tower upright with its30×22mm foot flat on the bed. Its182mm
   height fits the assumed build volume; use a brim if required by the real
   printer. Check a real5mm LED in both bores before making the remaining three.
   Hole diameter5.4mm,rear flange recess6.4mm are nominal printable fits.
3. Print the electronics box floor down and lid flat. The box is116×80×32mm,
   lid3mm thick. The blank lid deliberately has no vendor-specific switch/pot
   cutouts: measure supplied hardware,then drill or revise it. Board mounting
   slots accept cable ties; they are not a claimed manufacturer hole pattern.
4. Follow the original manifest for each engine part's quantity and orientation.
   Do not slice the assembled engine or buy437identical parts. The manifest
   distinguishes repeated blades,quarters,retainers,shafts and calibration pieces.

Three addon designs produce six printed pieces. Mount four towers using eight
M4 board fasteners of measured suitable length. Lid pilots are unthreaded2.5mm
holes; four nominalM3×12screws are fit-planning assumptions. Test thread retention
on the material before use. LED shoulder retention and a separate rear tie keep
leads from taking mechanical loads; do not force a tight LED fit.

## Purchased electrical and drive parts

| Item | Reference or starting specification | Quantity |
| --- | --- | ---: |
| Gearmotor | Pololu3255,99:1LP12V,25Dx54mm,4mm D shaft |1|
| Speed controller | CytronMD10-POT,including its supplied knob and run/direction switch harnesses |1|
| DC supply | External enclosed regulated12VDC,2A rated,maximum12.6V; locally appropriate certified adapter |1|
| Main and motor switches | S1/S2,SPST,at least3A at24VDC |2|
| Light switch | S3,SPST,at least1A at24VDC |1|
| Fuse and insulated holder | F1,T1.25A,DC-rated,provisional wiring protection |1|
| Reverse-polarity diode | D1,SS34,3A/40V,series at power input |1|
| Blue LEDs | KingbrightWP7113QBC/D,5mm |4|
| Yellow LEDs | KingbrightWP7113SYD,5mm |4|
| LED resistors |1.5kΩ,5% or better,0.25W,one per LED |8|
| Motor-bus capacitor | C1,470µF,35V,electrolytic |1|
| Bus transient suppressor | TVS1,SMBJ15A,unidirectional |1|
| Motor suppression capacitor | C2,100nF,50V,nonpolar ceramic |1|
| Wiring | Stranded22AWG input/motor leads;26AWG LED leads;insulation rated at least30V |as measured|
| Connectors and finishing | Keyed insulatedDC connector,screw terminals,individual heat-shrink,grommet,cable ties |as measured|
| Mechanics | Original belt,pulleys,hardware and continuous prepared8mm-D LP spindle option |original kit schedule|

The motor reference specifies57RPM typical±20%,50mA typical no-load and0.9A
extrapolated stall current. The driver accepts7–30V and manual speed/direction
control; it does not provide reverse-polarity protection. Its10A rating is a
driver capability,not a suitable current limit for this small motor. The fuse
protects wiring and is not motor-stall or rotor-speed protection. Actual fuse
curve,startup current,motor heating and regenerative stop transients need bench
evaluation. The added capacitor/TVS are design provisions,not tested protection.

## Connections

![Desk engine electrical connections](wiring.svg)

Use the exact terminal markings on the actual controller; the diagram's
`POWER+`,`POWER−`,`MOTOR_A`,`MOTOR_B` describe terminal functions rather than
an invented board pin number. Use the supplied control harnesses unchanged.
The box's green board is an envelope illustration,not a routed or manufactured
PCB. Model cable lines are proposed routes,not cut-to-length harnesses.

1. J1positive→F1→S1→D1anode;D1cathode(the band)→VBUS. J1negative→GND.
2. VBUS→S2→driver positive input. Driver negative input→GND. C1positive and
   TVS1cathode→the driver side ofS2;C1negative andTVS1anode→GND. Keep these
   connections short. The TVS is parallel across the supply,not in series.
3. Driver motor outputs→the two motor leads. C2goes directly across those
   leads. Both leads are switched by the bridge: neither is a permanentGND.
   Do not add a single flyback diode across a bidirectional motor output.
4. VBUS→S3→eight parallel branches. Each branch is its own1.5kΩresistor→LED
   anode;that LED's cathode→GND. Connect four blue and four yellow branches.
   Do not use one resistor shared by several parallel LEDs.
5. Route the four pairs down the backs of the light towers,along the board and
   into the box. Keep all conductors clear of blades,shafts,belt and pulley;
   tie them at fixed supports. Insulate each soldered lead separately and leave
   at least3mm before the first bend at an LED lens base.

With12.6Vmaximum and a5%low resistor(1425Ω),even assuming zeroLEDforward
voltage,I≤8.842mA per branch,total≤70.737mA,and resistor power≤0.1115W.
These are conservative Ohm's-law bounds; brightness,enclosure temperature,
transient energy and actual component values were not measured.

## Mechanical assembly and first checks

Follow the original kit's rotor/shaft/casing sequence. Install the engine saddles
on the board with their existing feet resting atZ=-145mm. Coordinates are in the
engine frame,with board top atZ=-145mm:

| Added item | Position/reference,mm |
| --- | --- |
| Blue tower centres | X25/Y142 and X90/Y142 |
| Yellow tower centres | X260/Y85 and X300/Y85 |
| All tower LEDs | Z30;two LEDs spaced12mm alongX |
| Electronics box lower corner | X410/Y40/Z-145 |
| Board lower corner and size |(-10,-160,-155),560×340×10 |

Measure physical hole locations from the actual parts before drilling the board.
The printed split LP spindle is a display/fit prototype. Powered use needs an
appropriate continuous spindle,verified shaft fit,retainers,alignment,end float,
balance and guarding of accessible fan/belt/pulley. Those checks are pending.

Test LEDs separately first. For drive commissioning,use a current-limited bench
source,controller atStop/speed zero,and belt removed;begin with a low current
limit(0.25A starting assumption),increasing only after diagnosing measured load.
Verify polarity and direction at low speed. Turn every assembled rotor by hand
before coupling the belt. Measure actual fanRPM and current under load;the
project's60RPM ceiling is a constraint,not a measured shutdown function. A
stalling motor can be damaged below the wiring fuse's opening current. Stop and
investigate rubbing,unexpected current or heat. Do not leave this unqualified
prototype powered unattended. Use the driver'sStop before cuttingS2or reversing.

## Intake and lights in AeroWorkbench

After installation,**Airflow**shows inlet/core/bypass routes in Aerodynamics;
**Animate air paths**moves explanatory markers. **Animate**in the header turns
the linked spool in the viewport. Inspector→**Electrical**offers LED colour
preview,cable visibility and **Show wiring connections**. Electrical preview
does not energize hardware or calculate light spill. The lid starts hidden.

The physical fan may move some air,but no intake velocity,flow rate,pressure or
cooling performance has been established. In particular,the existing30RPM
screening is not evidence of useful ventilation. The blue/yellow lighting and
prescribed routes explain engine regions; they are not temperature or CFD results.

## References and evidence

Accessed2026-11-19. Only primary manufacturer/agency references were used:

- [Pololu3255specifications](https://www.pololu.com/product/3255/specs).
- [CytronMD10-POTmanual controls,supply range and board size](https://www.cytron.io/p-10-amp-7v-30v-potentiometer-and-switch-control-dc-motor-driver).
- [KingbrightblueLED,revision18B](https://www.kingbrightusa.com/images/catalog/spec/wp7113qbc-d.pdf)
  and [yellowLED,revision11B](https://www.kingbrightusa.com/images/catalog/SPEC/wp7113syd.pdf).
- [DiodesSMBJ15A](https://www.diodes.com/part/view/SMBJ15A):15Vstandoff,
  24.4Vspecified clamp at its rated pulse test,not a measured system waveform.
- [VishaySS34](https://www.vishay.com/docs/88751/ss32.pdf):3A/40V series diode
  reference;current and thermal derating still depend on assembly.
- [NASAinlet,core and bypass explanation](https://www.grc.nasa.gov/www/k-12/airplane/turbfan.html).
- Installed FreeCAD27.1.0dev/e140bd89,OCCT8.0.1 APIs. The native probe recorded
  actual`Document.mergeProject`and`saveCopy`docstrings before implementation.

Digital geometry/mesh checks,live UI observations and physical validation have
separate statuses in `evidence/` and the main progress record. No parts were
purchased,no printer was started,and no design was uploaded or published.
