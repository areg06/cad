# Independent mass-property fixtures

These are hand-derived mathematical expectations, encoded with rational arithmetic.
No project mass/assembly code was imported. No CAD, native solver, tests, plots,
tessellation or memory measurement was run. All demo dimensions/masses are
illustrative, not measured aircraft properties.

The controlling data proposal is `mass-fixtures-proposal.json`; root owns the
actual domain/schema implementation and numbered-task acceptance.

## Conventions

Use column vectors and the explicit active local-to-world map `p=R*p_local+t`.
Rotate an inertia tensor at its own CG by `I_world_CG=R*I_local_CG*R^T`.
For a displacement c from the selected world origin to the component CG,
`I_origin=I_CG+m*((c.c)*Identity-c*c^T)`.
Tensor off-diagonals are negative products of inertia: `Ixy=-integral(x*y dm)`.
Count physical instances, including multiple references to one shared definition.

## Two point masses

For 2 kg at (1,0,0) m and 3 kg at (0,2,0) m:

- Total M=5 kg; first moment=(2,6,0) kg m; CG=(.4,1.2,0) m.
- Offsets from CG are (.6,-1.2,0) and (-.4,.8,0) m.
- Ixx=2*1.2²+3*.8²=4.8; Iyy=2*.6²+3*.4²=1.2.
- Ixy=-2*.6*(-1.2)-3*(-.4)*.8=+2.4; Izz=6.

Thus, in kg m²:

```
I_CG = [[4.8,2.4,0], [2.4,1.2,0], [0,0,6]]
I_origin = [[12,0,0], [0,2,0], [0,0,14]]
```

The parallel-axis term is [[7.2,-2.4,0],[-2.4,.8,0],[0,0,8]].
The zero principal inertia is legitimate for this explicitly declared ideal
point-mass model. It is not a claim that finite solids have zero intrinsic inertia.

For a fixture using supported finite boxes instead, use two uniform .1 m cubes
with the same masses and world CGs. Their local CG is (.05,.05,.05) m, so
translations are (.95,-.05,-.05) and (-.05,1.95,-.05) m. Their summed intrinsic
inertia is `(2+3)*.1²/6 *Identity = (1/120)*Identity`. Add this to each diagonal
of both matrices above. CG and off-diagonal entries remain unchanged:

```
I_CG = [[577/120,12/5,0], [12/5,29/24,0], [0,0,721/120]]
I_origin = diag(1441/120,241/120,1681/120)
```

## Rotated and translated density box

Start with corner-origin bounds [0,20]×[0,40]×[0,60] mm. Volume=48,000 mm³
=4.8e-5 m³. Chosen uniform density250 kg/m³ gives mass.012 kg and local
CG=(10,20,30) mm. Uniform centered box moments follow directly by integrating
x² over each symmetric interval: mean(x²)=a²/12, mixed moments0. Thus:

```
I_local_CG = diag(5.2e-6,4e-6,2e-6) kg m²
R = [[3/5,-4/5,0], [4/5,3/5,0], [0,0,1]]
t = (40,-40,20) mm
CG_world = R*(10,20,30)+t = (30,-20,50) mm
I_world_CG = [[4.432e-6,5.76e-7,0],
             [5.76e-7,4.768e-6,0],
             [0,0,2e-6]] kg m²
```

For example Ixy=(3*4/25)*(5.2-4)*1e-6=+5.76e-7. With c=(.03,-.02,.05) m,
the parallel-axis increment is [[34.8,7.2,-18],[7.2,40.8,12],[-18,12,15.6]]
*1e-6 kg m². Therefore:

```
I_world_origin = [[3.9232e-5,7.776e-6,-1.8e-5],
                  [7.776e-6,4.5568e-5,1.2e-5],
                  [-1.8e-5,1.2e-5,1.76e-5]] kg m²
```

Trace at CG=1.12e-5 kg m², preserved by rotation. Trace at world origin=1.024e-4.
The JSON also gives the compatible RzRyRx yaw angle53.13010235415598 degrees.
Convert geometry mm³ to m³ by1e-9. For mass-weighted kg mm², inertia converts
by1e-6; for unit-density geometric mm⁵, convert by1e-15 before multiplying SI
density. These distinct scalings must not be mixed or applied twice.

## Source selection and small demo

A single MassInput chooses explicit mass, uniform density, or missing. Supplying
both numerical alternatives inside one input is ambiguous even if they agree.
A separately present per-instance override has the root's documented precedence
over the prototype input; record which source was selected and count its mass
once. For the density box, an explicit instance mass.015 kg overriding the
prototype density gives.015 kg and scales the uniform tensor by5/4. A finite
solid's scalar mass does not by itself determine its inertia without a stated
uniform-shape or other mass-distribution model.

The JSON's small demo has7 definitions and10 instances: shared wing pair,
shared tail pair, fuselage, two shared-prototype X-cylinder engines, original
payload, independent payload clone and a sensor with missing mass. Shapes use
root's box corner origins and cylinder X-axis convention; every translation is
computed explicitly as desired world CG minus R*local CG. Right wing/tail use
proper180° X rotation, not an improper reflection.

Nine sourced uniform primitives have a known subtotal1.55 kg, first moment
(.0345,0,.011) kg m and known-subset CG=(69/3100,0,11/1550) m. The sensor has no
mass/density source: full-assembly M/CG/I remain UNAVAILABLE, with a visible
missing-component list. Known-subset tensors and independent expected CG updates
(shared engine mass, one-instance override, clone-only edit, filling missing mass)
are in the JSON. They are partial illustrative reference values, not an aircraft
qualification or a substituted zero-mass sensor.

## Primary references

MIT8.09 Rigid Body Dynamics, Chapter2:
https://ocw.mit.edu/courses/8-09-classical-mechanics-iii-fall-2014/6fe39e8d5ce4ce746ca256dfea665eda_MIT8_09F14_Chapter_2.pdf

Eq2.2/2.3 gives discrete/continuous CG; Eq2.49 gives parallel-axis translation;
Eq2.54–2.55 gives tensor transformation for a stated vector map. The box and
cylinder moments above are independently integrated from that tensor definition.
The local cache and observed SHA are recorded in the proposal. The density vs
explicit-source precedence is a project rule from page39 and root's selection,
not something the mechanics reference dictates.

NIST SI prefixes (milli=1e-3):
https://www.nist.gov/pml/owm/metric-si-prefixes
