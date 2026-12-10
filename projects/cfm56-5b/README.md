# A320ceo CFM56-5B schematic cloning demonstration

Status: **native geometry/persistence PASS; live prompt creation, independent
clone editing and one-time approved exact Undo PASS; individual parts UI PASS**.
The saved interactive model is `model/A320-CFM56-5B-parts.FCStd` with its linked
manifest. Each engine expands into183native parts; source/clone ownership stays
independent. Version0.3.1 provides the actual modeling tools. Internal engine
geometry is an original illustrative schematic.

The Exploded view/Reassemble button is verified in the actual interface,
including repeated separation/return and saving while exploded. All506native
Placement records remain exactly unchanged. The button is top-right, immediately
left of Render, and reads Reassemble while exploded.

The [manufacturer](https://www.cfmaeroengines.com/cfm56/CFM56-5B-CFM56-7B)
identifies the CFM56-5B with the A320ceo family. The previous project's CFM56-7B
is a different variant and remains unchanged. This example chooses the single
annular combustor configuration and the published1fan/4LPC/9HPC/1HPT/4LPT
architecture from [EASA E.003issue06,p11](https://www.easa.europa.eu/sites/default/files/dfu/TCDS%20EASA%20E.003%20issue%2006.pdf).
The [public GKN supplier sheet](https://www.gknaerospace.com/media/iwxh5uum/cfm56-5b-1st-stage-fan-blade-m.pdf)
identifies36fan blades. Other modeled blade repeat counts are illustrative.

The CFM-authored brochure's nominal68.3inch fan converts to1734.82mm; the brochure
was read on its [Ceros mirror](https://view.ceros.com/ceros-inspire/cfm-mobile)
because the original manufacturer PDF URL now returns page-not-found. The EASA
2599.7mm axial length is **between specified flanges**, not nose-to-tail length.
The model places its estimated flange stations that distance apart. Its derived
2921.011mm master span is an estimated construction dimension. Width1908mm and
height2105mm describe transverse overall envelopes including unmodeled equipment.
Full source qualifications are in [sources.json](sources.json).

Open the project-root `AeroWorkbench.command`, choose Assistant, then Connect.
Enter this in its prompt box:

> Create a CFM56-5B cutaway schematic for an A320ceo, then make an independent
> clone. Measure and validate both.

The assistant uses `create_engine_schematic` and `clone_engine_schematic` through
the native GUI-thread bridge. Each managed engine owns independent constrained
profiles, revolutions, lofted blade prototypes, radial `App::Link` instances and
a compound result. A clone initially shares the source's location; hide the
source or isolate the selected clone to inspect it. Editing one clone's controls
does not change the other engine.

The bounded native acceptance run created183valid closed solids per engine,
checked27independent revolution volumes, changed the clone's fan1734.82→1700mm,
and verified exact transaction Undo/Redo. Rollback after injected metadata-write
failure, native+manifest save, fresh-process reopen and independent STEP import
also passed. See `docs/progress.md` for evidence qualifications. A macro/API
probe also visually verified rendering. These checks are separate from the live
prompt→visible model→clone→edit→permission form→Undo interface acceptance. The create/clone portion was subsequently observed live;
the later parts-ui-02 run also verified the exact edit and one-time approved Undo.

Use File → Save As to create a fresh `.FCStd` project and its `.awb.json` manifest
before a demonstration edit. Then a prompt can change only the returned clone
ID's fan diameter to1700mm. Ask to Undo that exact edit; review the one-time
permission request and explicitly accept it. Measure afterward.

Existing CFM56-7B models and accepted releases remain unchanged. No engine
geometry is downloaded or derived from proprietary blade profiles.

Run the independent mathematical checks with
`.venv/bin/python -B -m unittest discover -s projects/cfm56-5b -v`.
These checks do not call FreeCAD or prove native geometry. Native model work runs
on the host GUI thread, admitted only at
observed normal pressure1. Warning2/critical/unknown refuses model work. Keep one
heavy job and the existing1GiB sampled memory/120s model limits. The user's open
applications are preserved. Do not weaken the gate to demonstrate success.

Airfoils, clearances, material, mid-span shrouds, accessories, stators and detailed
attachments are not reproduced from production data. No physical/operating,
manufacturing or flight validity is established.


In the navigator, expand an engine, then a section group such as Fan & spinner.
Choose a blade to inspect its dimensions, toggle its checkbox or use Isolate
selection. The two clones occupy the same CAD origin; hide one engine to inspect
the other. Exploded view adds display separation; Reassemble removes the display
offsets. Native CAD placements and exports continue to use the assembled model.
