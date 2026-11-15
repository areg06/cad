# Native recipe fixtures

Open each FCStd through AeroWorkbench **Open project…**, keeping its matching
awb.json in the same folder. The workbench must be installed so its persisted
proxy classes can restore. These are digitally validated examples, with no
manufacturing or aircraft qualification claim.

| File | Parameters and observed geometry |
| --- | --- |
| plate.FCStd | 120 × 80 × 6 mm; four diameter-6 mm through holes, 15 mm edge inset; four radius-4 mm vertical corner fillets; net volume 56,839.0088815692 mm³ |
| fuselage.FCStd | Circular stations (X,radius) = (0,60), (200,80), (400,60) mm; 2 mm radial wall; outer extent 400 × 160 × 160 mm, inner extent 400 × 156 × 156 mm |
| sleeve.FCStd | Extra revolution check: outer/inner radii 20/15 mm, axial length 60 mm; net volume 32,986.7228626928 mm³ |

The fuselage uses two solid ruled lofts and a real cut. It is open at both ends.
At X=100 and 300 mm, measured cross-section radii are 70/68 mm. Normal wall on
these tapered segments is 1.99007438042 mm; radial wall is 2 mm. They are different
measurements. No unreliable shell/thickness operation or solid-block substitute
is used.

Select the final part and choose **Edit selected recipe…**. Apply uses the shared
validated transaction service. Native sketches, dimension expressions, extrusions,
lofts, cuts, fillet and revolution remain in the document; owned construction
objects are hidden. Host Sketcher/Part tools remain accessible in a normal layout.
The managed editor supports the catalog dimensions rather than arbitrary feature
graph changes. See [supported recipes and limitations](../../docs/mechanical-recipes.md).

Creation and fresh-process reopen/edit/Undo/Redo evidence are
[recorded separately](../../docs/evidence/prompt12-processes.json).
Both plate and fuselage were also reopened, edited, saved and rendered in the
actual GUI runtime through its native API. This is distinct from manual controls;
the initial manual run was interrupted by the locked macOS session. The unlocked
Terra follow-up also passed recipe editing and Save As for both fixtures; see
current progress. File hashes are in fixture-checks.json.
