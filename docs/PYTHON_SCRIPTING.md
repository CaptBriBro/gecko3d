# Forma Maker Studio — Python Scripting API (fino a v2.18.0-dev.11)

Le sezioni storiche descrivono le capacità delle rispettive release. Per vincoli sketch, misure angolari e protezione export fare riferimento alle sezioni v2.18 più recenti. I test con SQLModel reale e browser non sono certificati.

## Start here
Open CAD → Python Console, type a script and press **Esegui**. Apply the result only after inspecting it. The console runs real Python locally with the user's permissions; it is **not a sandbox**, and must not be exposed as a public remote execution service. Do not execute code from an untrusted source. `cad`, `bpy`, and `math` are provided by the local bridge; `import bpy` and `from mathutils import Vector` are supported subsets, not the complete Blender runtime. Lengths are millimetres, axes Z-up. CAD rotation vectors are radians; electronic instance rotation is degrees. Geometry is B-rep computed by CadQuery/OpenCascade. The Python process has a 30-second execution limit. Export each printable object separately through the CAD UI or the CAD export API; the console does not arrange prints or slice them.

## CAD primitives and object handles

| Method | Parameters | Result |
|---|---|---|
| `cad.box` | `width, depth, height, location=(0,0,0), name='Box'` | Object handle, centered box |
| `cad.line` | `points, name='Line'` | Polyline object, 3D coordinates |
| `cad.extrude` | `points, height=1, name='Extrusion'` | Extruded closed XY polygon |
| `cad.parametric` | `profile, height=3, features=None, name=..., location=(0,0,0)` | Timeline object, local Z from 0 to height |
| `cad.subtract` | `target, cutter` | Target; cutter remains hidden |
| `cad.color` | `obj, hex` | Same object |
| `cad.clear` | none | Remove all CAD scene objects (not the electronics project) |

An object supports `.id` (read-only by convention), `.name`, `.location`, `.rotation_euler`, `.scale`, `.hide_set(bool)`, `.select_set(bool)`; `mechanical_group` and `mechanical_role` identify generated parts. `bpy.data.objects` supports iteration and name lookup; `bpy.context.object` is the active object. `bpy.ops.mesh.primitive_cube_add`, `primitive_uv_sphere_add`, `primitive_cylinder_add`, `primitive_cone_add`, `bpy.ops.object.select_all`, `delete` and boolean DIFFERENCE modifiers are implemented in a limited compatibility layer. Do not assume mesh editing, animation, render, or other Blender APIs are available.

```python
import bpy
cad.clear()
plate = cad.parametric({'kind':'rectangle','width':40,'length':24}, height=3,
    features=[{'kind':'hole','x':-14,'diameter':3.2},
              {'kind':'hole','x':14,'diameter':3.2}], name='Supporto')
cad.color(plate,'#83b2d8')
print(plate.id)
```

Profiles: `rectangle` (width,length,x,y), `circle` (radius,x,y), `polygon` (points). Features: `hole` (diameter,x,y,through,depth); `pocket` (width,length,x,y,through,depth); `boss` (diameter,height,x,y); `fillet` (radius,edges); `chamfer` (distance,edges); `box_add`/`box_cut` (x,y,z,width,length,height); `cylinder_add`/`cylinder_cut` (x,y,z,diameter,height); `polygon_cut` (points, pass-through polygon). `edges` supports `vertical`, `top`, `bottom`, `all`. Parameters omitted use the domain model defaults. Ordered features must leave a single valid solid.

## Mechanical commands
All commands use `MechanicalService`. They return a list of independent printable object handles. The manual wizard and LLM structured commands use the same domain schemas. Use `cad.mechanical(kind, **settings)` for a generic dispatch. Parameter values are validated before geometry is accepted.

### Gears and actuator flanges
```python
wheels = cad.gear(style='pair', teeth=24, driven_teeth=18, module=1,
                  pressure_angle=20, thickness=5, bore=5, backlash=.15)
rack, = cad.gear(style='rack', teeth=20, module=1, thickness=5)
rack.location = (0,50,0)
flange, = cad.motor_mount(motor_type='stepper', width=42, length=42,
    thickness=4, hole_spacing_x=31, hole_spacing_y=31,
    hole_diameter=3.4, center_opening=22)
flange.location = (70,50,0)
```
`gear.style`: `spur`, `pair`, `rack`; teeth 12–48; module 0.5–5 mm; pressure angle 14.5–25°; backlash 0–1 mm. Bore applies to rotary gears. Involute flanks are sampled, no exact industrial tooth/root profile, strength/load/torque or dynamic meshing validation. No bevel, worm or helical gears yet. `motor_type`: `servo`, `stepper`, `linear`; these are generic four-hole flanges, not exact motor models. Supply real dimensions from the motor datasheet.

### Multi-part iris
```python
parts = cad.iris(outer_diameter=80, aperture=40, blades=6,
    plate_thickness=3, blade_thickness=1, pivot_diameter=2.5,
    clearance=.25, driver_travel=18, blade_swing=50, layout='exploded')
for part in parts:
    print(part.name, part.mechanical_role, part.id)
# Regenerate every piece together without removing other CAD objects:
parts = cad.regenerate_iris(parts[0], blades=5, layout='print')
# Change pose and dimensions together, keeping other recipe settings:
parts = cad.regenerate_iris(parts[0], outer_diameter=90, layout='assembly')
```

| Setting | Default | Meaning |
|---|---:|---|
| `outer_diameter` | 80 | Overall ring diameter (30–240 mm) |
| `aperture` | 40 | Nominal annular hole diameter (10–160 mm), not measured optical range |
| `blades` | 6 | 4–10 blade stations |
| `plate_thickness` | 3 | Ring thickness, 1–8 mm |
| `blade_thickness` | 1 | Blade thickness, 0.5–3 mm |
| `pivot_diameter` | 2.5 | Shaft diameter, 1.5–5 mm |
| `clearance` | .25 | Radial clearance per side, 0.1–1 mm |
| `driver_travel` | 18 | Prescribed driver ring angle, 5–35° |
| `blade_swing` | 50 | Prescribed blade rotation, 15–75° |
| `layout` | print | `print` separate XY pieces, `assembly` nominal pose, `exploded` separated axial levels |
| `replace_group` | null | Existing iris group identifier; explicit replacement |

Four rings plus four independent pieces per blade: base, guide, driver with curved polygonal slots, keeper, blades, fixed pivots, follower pins and spacers. Six blades produce **28 parts**. Each part has its own STL and timeline; the recipe is also stored with the group. Incompatible parameters (e.g. slots too close to the ring boundary or one another) are rejected. Regeneration intentionally replaces generated part timelines and IDs; other objects remain. If outside objects reference the group as cutters or split sources, regeneration is blocked. `cad.regenerate_iris` keeps the old recipe settings unless overridden; do not use stale object handles after replacement.

Assembly concept: install fixed shafts in base, spacers and blades at their specified axial levels, follower pins in blade holes, driver ring over followers, guide collar and keeper. The prescribed slot path is only a geometry prototype. **No complete movement, clearance, fastener retention or assembly insertion validation.** Verify fit, pin retention, blade collisions over the full travel, and printability before building. Consider metal shafts instead of thin FDM pins. Ring aperture is not guaranteed to equal the clear opening through the blades. Print layout is a visual row arrangement, not a slicer/nesting guarantee. Choose print orientation and supports per part.

### Automatic mating joints
```python
base = cad.parametric({'kind':'rectangle','width':30,'length':20},height=8,name='Base')
cover = cad.parametric({'kind':'rectangle','width':30,'length':20},height=5,
                       location=(40,0,0),name='Coperchio')
parts = cad.joint(base,cover,kind='peg',automatic=True,count=2,
                  diameter=3,depth=2,clearance=.25)
# Screw pilot/clearance alternative: kind='screw'.
# Explicit location: automatic=False, x=8, y=0.
```
Both parts use aligned local XY in nominal assembly, Z-up. Supported `kind`: `peg`, `screw`; `count`: 1–4 automatic positions; `x,y` explicit coordinates; `diameter`, `depth`, `clearance` radial. Checks material thickness and geometric mating; no snap-fit, dovetail, thread or load analysis. Parts are not fused.

### Split oversize solids for printing
```python
body = cad.box(280,65,24,(0,0,12),'Corpo lungo')
parts = cad.split(body, bed_x=220,bed_y=220,bed_z=250,margin=2,
                  pin_diameter=4,pin_depth=5,clearance=.25,pins_per_seam=2)
for p in parts: print(p.name,p.id)
```
Cuts are axis-aligned. Each section must fit the supplied XYZ envelope after margin on both sides, be a single valid solid, and have enough material for paired blind holes; separate dowels are generated. Hidden original remains. Changes to source/cutters invalidate derived sections; delete old sections/dowels and re-run. Currently manual CAD solid only, not generated enclosure bodies. This does not plan supports, strength, orientations or print nesting.

## Electronics assembly / enclosure
These two calls require the complete project context (provided by the platform console). Define/import components, nets, carriers and confirmed cable terminals in the workbench first. No LLM required.

```python
metrics = cad.optimize_package(allow_stack=True, vertical_gap=8,
    objective='compact', gap=3, allow_rotate=True,
    max_width=60, max_length=45, max_height=55)
print(metrics)
parts = cad.generate_enclosure(retention=True,retention_width=1.2,
    retention_clearance=.25,lid_style='screws',wall=1.8,
    floor=1.6,clearance=.4)
```
`objective`: compact/wiring/ports. `allow_stack` enables alternative elevations (horizontal carriers at separate Z heights); locked positions remain fixed. `max_width/length/height` are optional hard envelopes. Reject candidates with errors, unresolved links, blocked ports or envelope violations. `retention` enables side stops and appropriate supports/ledges; `retention_width` and `retention_clearance` control them. `lid_style`: flat/lip/screws. Verify insertion and removal, wiring bend radius and real dimensions. `generate_enclosure` updates the generated enclosure group while retaining independent manual solids. Never assume automatic electrical safety or production readiness.

## Reuse and integration
Keep scripts in `.py` files and version control. `examples/mechanical-demo/python-workflows.py` contains runnable snippets (select one workflow at a time). GUI path: CAD → Meccanismi e sezionamento stampa / Giunzioni tra pezzi, Smart Assembly → multi-level optimization, CAD → case retention. The service API `POST /api/cad/mechanical` takes `{project,command}` and returns candidate objects, printable IDs and warnings. Structured LLM proposals use `{kind:'mechanical',command:{kind:'iris',...}}`, or the existing `optimize_placement` and enclosure operations; preview and approval required. No AI is needed to run Python or the GUI. Backend classes are documented in `ARCHITECTURE.md`.

## Reusable parametric classes (v1.4.1)

**A definition is a persistent recipe, not a Python source string.** The console creates an actual Python class bound to the current project's canonical definition. Each constructor materializes an independent CAD body with its own ID, position, dimensions, and timeline. The class defaults are frozen in the stored definition; changing an instance does not change the default or any other instance. Save the project to retain definitions and instances. The class variable itself exists only for the current Python execution; load it again by name in a later script. `cad.clear()` clears scene objects, not class definitions. No provider is needed.

```python
base = cad.parametric({'kind':'rectangle','width':40,'length':24}, height=3,
    features=[{'id':'left','kind':'hole','x':-12,'diameter':3.2},
              {'id':'right','kind':'hole','x':12,'diameter':3.2}], name='Originale')
SupportoPCB = cad.define_template(base, 'SupportoPCB')
a = SupportoPCB(width=50, location=(60,0,0), name='A')
b = a.copy(height=5, location=(120,0,0), name='B')
a.update(width=55)
print(a.parameters, b.parameters, SupportoPCB.defaults)
assert isinstance(a, SupportoPCB)
```

In another console execution of the same project:
```python
SupportoPCB = cad.template('SupportoPCB')
a = cad.instance('A')  # unique name or object ID
c = SupportoPCB(length=30, location=(0,40,0), name='C')
a.update(height=4)
```

### Methods and contract

| Python API | Semantics |
|---|---|
| `cad.define_template(obj, name, bindings=None)` | Save an immutable definition of a selected autonomous solid and return its bound Python class. If bindings omitted, expose numeric primitive parameters or numeric profile, extrusion and feature dimensions. Link the original unless it belongs to a generator-managed group. |
| `cad.template(name_or_id)` | Return the class bound to the saved definition. |
| `ClassName(name=None, location=(0,0,0), rotation=None, **values)` | Instantiate at given position in mm; rotations in radians, default orientation and scale from definition. Only supplied named values override defaults. |
| `ClassName.defaults` | Dictionary of the saved default values, for inspection; mutating this dictionary does not edit the stored definition. |
| `cad.instance(name_or_id)` | Recover a linked scene instance in a new execution; use ID if names are ambiguous. |
| `part.parameters` | Read current named values. |
| `part.update(**values)` | Validate and reconstruct the same body, preserving ID, transforms, and independent edits. |
| `part.copy(name=None, location=None, **values)` | Deep copy the current body, optionally overriding values; if no location supplied, copy overlaps the original. |
| `part.detach()` | Remove the definition link, keep independent geometry. |
| `cad.template_definition(name_or_id)` | Export a portable version-1 JSON-compatible definition. |
| `cad.import_template(definition_dict)` | Validate and import a definition into another project, return the Python class. Duplicate names/IDs are rejected. |

`part.location`, `part.rotation_euler`, `part.scale` and `part.name` remain the normal bpy-style properties. All geometric changes to numeric class parameters use `update` rather than arbitrary attributes. Explicit invalid values and unknown parameters are rejected. Automatic feature parameters use `feature_1_diameter`, `feature_2_x`, etc.; the actual binding uses the stable feature ID so reordering is safe.

### Custom parameters / shared dimensions

Expose only relevant parameters and optionally bind one value to multiple numeric dimensions. Paths are explicit, not expressions or executable code. Every target must start with the same default value. For example:
```python
SupportoPCB = cad.define_template(base, 'SupportoConFori', bindings={
    'width':['timeline.profile.width'],
    'height':['timeline.height'],
    'hole_diameter':['timeline.features.left.diameter','timeline.features.right.diameter']
})
part = SupportoPCB(width=60, hole_diameter=4, location=(200,0,0))
part.update(hole_diameter=5)  # both holes change
```

Allowed paths: `params.<numeric_key>`, `timeline.height`, `timeline.profile.<numeric_key>`, `timeline.features.<feature_id>.<numeric_key>`. Do not change the feature IDs of linked instances. If manual edits remove a bound feature or make a shared dimension inconsistent, repair the bindings' target values or detach the instance. In v1.4.1 there was no expression solver; see v1.5.0 below for arithmetic formulas.

### UI and LLM parity

CAD → **Classi parametriche e istanze**. Select a body, save a class, select its definition, fill optional overrides, instantiate, modify/copy the selected linked body or detach. Definitions can be exported/imported as `.forma-class.json` across projects. The same `TemplateService` is exposed through `POST /api/cad/templates/execute` with `{project,command}`. LLM proposal operations use e.g. `{"kind":"template","command":{"kind":"instantiate","template":"SupportoPCB","values":{"width":50},"location":[60,0,0]}}`. Approval/preview remains required; no arbitrary model-generated code runs. Use `define`, `instantiate`, `modify`, `copy`, `detach`, `import` commands.

### Current scope

Standalone boxes, spheres, cylinders, cones, extrusions, and timeline solids. A generator-managed iris/gear/enclosure part can be captured as a standalone snapshot without affecting the original group. In v1.4.1, whole multipart group classes and formulas were not yet supported; later sections document the new capabilities. External Boolean graphs, split-source dependencies, polygon vertex parameters and live definition inheritance are still unsupported. For a full iris use `cad.iris` / `cad.regenerate_iris`. For shape cuts that must follow a class, put the cuts into the object's own timeline rather than external cutters. Changing a class globally is not supported; create a separately named revised definition. Local scripts run with user permissions; do not execute untrusted Python.

Runnable examples: `examples/class-demo/create_instances.py`, `reuse_instances.py`.

## v1.4.2 — Classi parametriche multicomponente

Le classi assemblaggio sono definizioni serializzabili, indipendenti dalle istanze. Sono disponibili attraverso la console Python del progetto, il CAD → Classi di assemblaggio multicomponente e le operazioni strutturate LLM `template` con `assembly_*`. Tutti chiamano `TemplateService` → `AssemblyClassService`. Non serve un LLM.

### Definire un assemblaggio esistente

```python
piastra = cad.box(40, 24, 3, name='Piastra')
perno = cad.box(5, 5, 8, location=(10, 0, 4), name='Perno')
Supporto = cad.define_assembly([piastra, perno], 'Supporto')
a = Supporto(name='A', m1_width=60, location=(80, 0, 0))
b = a.copy(name='B', m1_width=50, location=(160, 0, 0))
a.update(m1_width=65)
print(a.parameters, Supporto.defaults)
```

Il primo membro è l'origine locale dello snapshot. I membri sono numerati `m1`, `m2` ecc. nell'ordine di selezione. Tutti gli utensili dei tagli booleani devono far parte della selezione; vengono rimappati ai nuovi ID. Non sono ammessi riferimenti elettronici, linee o pezzi del sezionamento che dipendono da un originale. La definizione conserva i solidi e i parametri, non il generatore di enclosure. Per un gruppo nativo completo di iride/ingranaggi/flangia, `use_generator=True` (default) conserva la ricetta, non eventuali modifiche manuali dei membri; impostare `False` per salvare lo snapshot effettivo.

### Parametri condivisi

```python
Twin = cad.define_assembly([piastra, perno], 'Twin', bindings={
    'width': ['members.m1.params.width'],
    'height': ['members.m1.params.height']
}, use_generator=False)
```

Per condividere una quota tra più membri, aggiungere più percorsi con lo stesso valore iniziale: per esempio `members.m1.timeline.height` e `members.m2.timeline.height`. Per le lavorazioni usare `members.m1.timeline.features.<id>.diameter`. I valori sono numerici finiti e validati dal kernel. I parametri non esposti rimangono invariati. Nessun `eval` o formula Python arbitraria nei binding.

### Definire direttamente da un generatore

```python
Iride = cad.define_assembly_generator('Iride', 'iris',
    outer_diameter=80, aperture=40, blades=4, layout='assembly')
a = Iride(name='A')
b = a.copy(name='B', blades=6, location=(110,0,0))
assert len(a.parts) == 20 and len(b.parts) == 28
b.update(blades=5)
```

I generatori supportati sono `iris`, `gear` (spur, rack, pair) e `motor_mount`. I parametri accettati sono quelli documentati delle corrispondenti ricette native. Un cambio di topologia può aggiungere/rimuovere parti. ID deterministici per ruolo/indice; nessuna garanzia di persistenza dei riferimenti a lavorazioni o facce dopo cambio topologia. La geometria dell'iride resta sperimentale, non una validazione del movimento.

### Composizione, recupero, esportazione

```python
GearPair = cad.define_assembly_generator('GearPair', 'gear', style='pair')
g = GearPair(name='Trasmissione')
a.attach(g, offset=(100,0,0))
a.update(location=(10,0,0))  # g segue la traslazione
print(g.location)
g.unparent()               # conserva la posizione assoluta
Iride = cad.assembly_class('Iride')
a = cad.assembly_instance('A')
for part in a.parts:
    print(part.id, part.name)
portable = cad.assembly_definition('Iride')
# In altro progetto: Iride = cad.import_assembly(portable)
```

`attach` stabilisce una relazione padre-figlio persistente, di sola traslazione XYZ. L'offset è relativo all'origine assoluta del padre. Non è un vincolo fisico, non genera incastri e non controlla collisioni. `copy` crea un gruppo autonomo, non copia i gruppi figli. Per esportare selezionare le parti individuali nel CAD (STL/STEP); gli utensili nascosti non sono selezionati automaticamente.

| Metodo | Effetto |
|---|---|
| `cad.define_assembly(parts, name, bindings=None, use_generator=True)` | Registra gruppo esistente |
| `cad.define_assembly_generator(name, kind, **settings)` | Registra ricetta nativa |
| `cad.assembly_class(key)` | Recupera classe Python |
| `cad.assembly_instance(key)` | Recupera handle persistente per ID/nome |
| `cad.assembly_definition(key)` | Esporta definizione JSON |
| `cad.import_assembly(definition)` | Importa definizione in progetto |
| `Class(name=None, location=(0,0,0), **values)` | Istanzia |
| `instance.update(location=None, **values)` | Rigenera o trasla gruppo |
| `instance.copy(name=None, location=None, **values)` | Copia indipendente |
| `instance.attach(child, offset=None)` | Collega figlio per traslazione |
| `instance.unparent()` | Rimuove relazione, conserva posizione |
| `instance.detach()` | Scollega classe, conserva parti come corpi normali |
| `instance.delete()` | Elimina gruppo senza figli o dipendenze esterne |
| `instance.parts`, `.parameters`, `.location`, `.id`, `.name` | Accesso alle proprietà |
| `cad.clear()` | Cancella scena e istanze, conserva definizioni |

**Protezione modifiche manuali:** se una parte viene modificata direttamente, l'impronta del gruppo cambia e la rigenerazione viene bloccata. Ripristinare la parte oppure scollegare il gruppo e salvare una nuova definizione. Per le modifiche ordinarie usare i parametri del gruppo dalla UI/Python/LLM. Le classi non aggiornano retroattivamente le istanze, non supportavano formule nella v1.4.2 (vedi v1.5.0); ereditarietà e definizioni annidate restano da sviluppare. Massimo 400 oggetti per scena. Gli script Python locali sono attendibili, non isolati per utenti pubblici.

## v1.5.0 — Formule, interferenze e giunti lineari

### Formule parametriche

I parametri derivati sono calcolati dal backend; non sono modificabili direttamente. Le formule possono riferirsi alle altre quote già esposte nella stessa definizione. Supportano numeri, parentesi, `+ - * /` e segni unari; non supportano chiamate, attributi, indicizzazione, potenze o codice Python. Dipendenze circolari, nomi inesistenti, divisioni per zero, valori non finiti e risultati geometricamente invalidi vengono rifiutati. Le quote sono in millimetri salvo specifica del generatore. Le formule non hanno analisi dimensionale automatica.

```python
master = cad.box(40, 24, 4, location=(-100, 0, 0), name='Master')
Supporto = cad.define_template(master, 'Supporto', formulas={'height': 'width / 10'})
a = Supporto(width=50, location=(0, 0, 0))
b = a.copy(width=70, location=(90, 0, 0))
assert a.parameters['height'] == 5
assert b.parameters['height'] == 7
b.update(width=80) # height = 8; a remains unchanged
```

`cad.define_assembly(parts, name, bindings=None, use_generator=True, formulas=None)` accepts formulas across member bindings, for example `{'m2_width': 'm1_width / 2'}`. `cad.define_assembly_generator(name, kind, formulas=None, **recipe)` accepts the same option for existing numeric generator parameters. Formula definitions persist in exported class JSON. Derived values are read-only at instantiation, copying and update; modify input parameters instead. The original source geometry is preserved when a new class with formulas is defined. Existing static definitions without formulas remain valid. There is not yet a general solver or nested-class inheritance.

### Interference detection

Template instantiation, copy, update, and assembly movement operations automatically emit `[INTERFERENZA]` warnings in the Python console. The GUI shows a list of the objects with intersection volume and highlights confirmed colliding bodies. The LLM review receives the same advisory results. Warnings are non-blocking to permit incremental modeling and intentional overlap; geometry-invalid operations still fail.

```python
report = cad.check_interferences()  # all visible CAD solids
report = cad.check_interferences([a])  # for a single-body handle
# For an assembly handle use cad.check_interferences(group.parts).
for issue in report['issues']:
    print(issue['first_name'], issue['second_name'], issue['status'], issue['volume_mm3'])
if not report['complete']:
    print('Check incomplete; inspect skipped objects and possible collisions')
```

`intersection` means exact OpenCascade B-rep intersection volume above 1e-6 mm³. `possible` means the bounding boxes overlap but exact calculation failed or exceeded its pair budget. `complete` applies only to the tested visible CAD solids, not to all physical objects or electronics overlay. Hidden objects, lines, and reference geometry are excluded; a visible tool is treated as a physical object. Contact without volumetric intersection is not a collision when the threshold is zero; see the v1.6 section for optional minimum-clearance checks. Overlaps intentionally designed into printable assemblies are reported as well. A check of a focus subset compares those members with one another and the rest of the visible CAD scene. Electronics STEP/envelope checking remains in the electronics assembly workbench; cross-checking all electronic components, wires and printed parts is not yet implemented.

### Prismatic (linear) joint

A slider constrains an assembly instance to a line relative to its parent, with a normalized axis and minimum/maximum displacement in mm. It propagates the parent's translation, including descendant groups. The constraint changes assembly pose, not individual part geometry or the generation recipe. If origin is omitted, the current relative pose corresponds to the specified initial travel. Use `origin=(x,y,z)` to define an explicit offset at travel zero. This is a relative translation constraint, not a fully general mechanical solver.

```python
master = cad.box(10, 10, 10, location=(-100,0,0), name='Master')
Block = cad.define_assembly([master], 'Block')
fixed = Block(name='Fixed', location=(0,0,0))
moving = Block(name='Moving', location=(20,0,0))
moving.constrain_slider(fixed, axis=(-1,0,0), minimum=0, maximum=20, travel=0)
# Preview the travel, without changing the saved scene:
sweep = moving.sweep(steps=5)
for sample in sweep['samples']:
    print(sample['travel'], sample['report']['issues'])
moving.slide_to(15) # warning: 500 mm³ of overlap in this example
moving.slide_to(5)  # no overlap in this pose
print(moving.slider)
moving.release_slider()  # preserve position and parent translation link
moving.unparent()       # remove parent link too
```

| Method | Contract |
|---|---|
| `constrain_slider(parent, axis=(0,0,1), minimum=0, maximum=20, travel=0, origin=None)` | Define/replace slider, normalize axis and reject cyclic parent links. |
| `slide_to(travel)` | Set travel in permitted interval; update descendants and run static interference check. |
| `sweep(steps=5)` | Evaluate 2–9 evenly spaced travel values; return reports, without mutating project. |
| `slider` | Return current joint metadata or `None`. |
| `release_slider()` | Release the axis constraint; keep parent/pose. |
| `unparent()` | Remove parent relationship and slider. |

A slider instance cannot be translated freely via `update(location=...)` until released. Copying an instance creates an independent unconnected group (no cloned parent or joint). Sampling is discrete, not continuous collision detection; intermediate interference may be missed. See v1.6 for bounded Z rotation and declared angular transmission; arbitrary face constraints, transmission dynamics and structural analysis remain future work.

All commands use `AssemblyClassService` and `TemplateService`; LLM operations are structured `assembly_slider_define`, `assembly_slider_set`, `assembly_slider_release` and the existing definition commands with a `formulas` map. GUI and Python share the same validation.

## v1.6 — Revolute Z joints, angular coupling and minimum clearance

All lengths use mm, joint angles use degrees; individual CAD object Euler angles remain in radians. A revolute joint is defined on a terminal assembly instance (no child assemblies), with a non-rotating parent frame that can translate in XYZ. The current unrotated recipe pose is the zero angle. `pivot` is relative to the parent location, not to the world origin; by default it is the moving instance's own origin. Rotation is about the global Z axis. Regeneration always rebuilds from the zero-pose recipe and reapplies the stored angle, including internal cutters; this avoids cumulative numerical drift. If the parent's location changes, the pivot and child move together.

```python
master = cad.box(8, 4, 4, location=(-100, 0, 0))
Block = cad.define_assembly([master], 'Block')
master.hide_set(True)
fixed = Block(name='Fixed', location=(0, 0, 0))
arm = Block(name='Arm', location=(20, 0, 0))
arm.constrain_revolute(fixed, pivot=(0, 0, 0), minimum=-90, maximum=90)
arm.rotate_to(90)
print(arm.location)  # approximately (0, 20, 0)
arm.update(m1_width=12)  # preserves the angle
print(arm.revolute)
arm.rotate_to(0)
arm.release_revolute()
```

### Declared angular transmission

A driver and a driven group must have their own revolute constraints and share the same parent. The transmission is a declared kinematic relation, not inferred tooth contact. Counts and direction are explicit. At coupling, the current angles define the reference phase; thereafter `follower = follower_zero + sign * (driver - driver_zero) * driver_teeth / driven_teeth`. `sign = -1` for external gears, `+1` for same-direction/internal coupling. An out-of-range follower causes the whole command to be rejected; no partial motion is applied. A follower cannot be directly rotated while coupled. One driver may drive several followers, but chains and closed loops are not supported. Changing tooth geometry does not automatically change the declared ratio. Uncouple and re-declare the counts when needed.

```python
# Existing revolute groups, same parent:
# a = cad.assembly_instance('Motore')
# b = cad.assembly_instance('Condotto')
b.couple_gear(a, driver_teeth=20, driven_teeth=40)
a.rotate_to(30)  # with zero phases, b is -15 degrees
print(b.revolute['angle'])
b.uncouple_gear()
```

| Method | Contract |
|---|---|
| `constrain_revolute(parent, pivot=None, minimum=-180, maximum=180)` | Z-axis only; angular limits must include zero; terminal groups only. |
| `rotate_to(angle)` | Absolute angle in degrees, within limits; moves declared followers atomically. |
| `revolute` | Metadata (pivot, origin, minimum, maximum, angle), or `None`. |
| `release_revolute()` | At zero angle and after unlinking transmission; preserves the parent translation link. |
| `couple_gear(driver, driver_teeth=..., driven_teeth=..., internal=False)` | Declared ratio and reference phase, not a physical gear mate. |
| `uncouple_gear()` | Removes the driven relationship; preserves current pose. |
| `copy(...)` | Copies the recipe and values into an unconstrained independent zero-orientation instance at the supplied location (not the rotated pose). |

### Static and sampled clearance

```python
report = cad.check_interferences(minimum_clearance=0.25)
# Focus on a single group, comparing it with the visible scene:
report = cad.check_interferences(arm.parts, minimum_clearance=0.25)
for issue in report['issues']:
    print(issue['status'], issue['distance_mm'], issue['volume_mm3'])
# For a linear or rotational joint (on the driver if coupled):
sweep = a.sweep(steps=5, minimum_clearance=0.1)
for sample in sweep['samples']:
    print(sample['travel'], sweep['unit'], sample['error'], sample['report']['issues'])
```

`minimum_clearance` is optional (0–100 mm); default 0 keeps the previous intersection-only behavior. Positive threshold adds exact OpenCascade minimum solid distance tests, including non-overlapping close solids; contact has distance zero. `clearance` issues report `distance_mm`; `intersection` reports `volume_mm3`; `possible` and `complete=False` indicate an unfinished exact check. A threshold applies to all visible solid pairs involving the chosen group, including intentional contacts. It is not a printing tolerance or material recommendation. `sweep` checks 2–9 positions across the declared joint interval, includes driven groups, and returns `unit` (`mm` or `deg`) and optional per-sample `error` for invalid positions. Sweeps do not mutate the project. Collision detection remains discrete; no continuous safety guarantee.

GUI: open the multicomponent class library and select an instance, then the linear or rotational joint section. Use the clearance field and the current-pose check, or scan the motion. LLM proposal operations use the same validated command models `assembly_revolute_define`, `assembly_revolute_set`, `assembly_revolute_release`, `assembly_gear_couple`, `assembly_gear_uncouple`. The ordinary automatic proposal interference report still uses zero clearance; explicit clearance scans are available from the GUI and Python. No arbitrary Python is executed from LLM proposals.

See `examples/motion-demo/gear_motion.py` for a runnable example using two generated spur gears. Arbitrary rotation axes, joint chains, gear tooth engagement validation, iris motion, continuous detection, nested definitions and inherited parameter sets are not implemented in v1.6.

## v1.7 — Reusable anchors, spatial axes and angular chains

The new operations extend the multipart assembly API. No LLM is required. Anchor coordinates are in the unrotated class reference frame, in mm, not face identifiers. They can be constants or bounded arithmetic expressions referring to the class's exposed parameters (including derived parameters). The snapshot origin is the first selected body's original position. A class can have up to 32 named anchors; names must be unique. Anchors are exported/imported with the definition. Formula expressions use only numbers, names, `+ - * /` and parentheses, never Python evaluation.

```python
master = cad.box(20, 12, 6, location=(-200, 0, 0))
Block = cad.define_assembly([master], 'Block')
master.hide_set(True)
Block.define_anchor('left', ('-m1_width / 2', 0, 0))
Block.define_anchor('right', ('m1_width / 2', 0, 0))
base = Block(name='Base')
child = Block(name='Child', m1_width=12, location=(40, 0, 0))
child.mate_to(base, own='left', target='right', offset=(2, 0, 0))
print(child.location)  # (18, 0, 0)
base.update(m1_width=32)
print(child.location)  # (24, 0, 0)
print(child.anchors['left'])  # (18, 0, 0), in world coordinates
child.release_mate()  # keeps world pose and removes the parent relation
```

A point mate maintains `child.location + child_anchor == parent.location + parent_anchor + offset`. Updating either class instance's exposed dimensions or translating the parent recalculates the placement; chained point mates are reconciled parent-first. The offset is a fixed world XYZ vector, not an unsigned distance or orientation constraint. One mate per child; no rotation of a mated group, no closed hierarchy loops, no combining a mate with slider/revolute on the same instance. An explicit location update on a mated group is rejected; release the mate first. A copy starts independent and unconstrained. Parts edited directly outside the service invalidate the fingerprint; restore or detach before regenerating. Invalid formulas or dependencies reject the entire operation.

### Spatial rotation and gear chains

The v1.6 Z-only constraint is now backward compatible with an optional normalized axis vector. The axis remains in world coordinates and the pivot is expressed relative to the translating parent. The moving group must remain terminal. The CAD convention is Rz Ry Rx (object Euler values in radians), and rotation is composed as a rigid transform of the original zero pose, not componentwise angle addition. The joint angle uses degrees.

```python
arm.constrain_revolute(base, axis=(0, 1, 0), pivot=(11, 0, 0),
                       minimum=-90, maximum=90)
arm.rotate_to(-60)
print(arm.revolute['axis'])
print(arm.sweep(steps=7))
```

For declared rotational transmissions, acyclic chains of groups sharing one non-rotating parent are now supported. A follower can drive another group, and an out-of-limit descendant rejects the entire command. A follower cannot be directly rotated while coupled. Reference phases are preserved; tooth counts remain explicitly declared, not inferred from geometry. No automatic contact, torque, tooth geometry or transmission efficiency calculation.

```python
# a, b and c have existing revolute constraints sharing one parent.
b.couple_gear(a, driver_teeth=20, driven_teeth=40)
c.couple_gear(b, driver_teeth=20, driven_teeth=20)
a.rotate_to(60)  # zero phases: b = -30°, c = +30°
report = a.sweep(steps=5, minimum_clearance=0.2)
```

| Method | Contract |
|---|---|
| `Class.define_anchor(name, point)` | Add a named reusable point; each coordinate is a number or arithmetic string. Returns the class. |
| `instance.anchors` | Named world-space points for a non-rotated assembly instance. |
| `instance.mate_to(parent, own=..., target=..., offset=(0,0,0))` | Persist translation-only point alignment. |
| `instance.release_mate()` | Remove mate and parent link, keeping position. |
| `instance.constrain_revolute(parent, pivot=None, axis=(0,0,1), minimum=-180, maximum=180)` | Normalize the axis, reject zero vector; define spatial terminal joint. |
| `instance.couple_gear(driver, driver_teeth=..., driven_teeth=..., internal=False)` | Acyclic declared angular relation, same parent. |

GUI: in the CAD multipart class library, use **Punti di aggancio parametrici**, select the class and enter three coordinate values or formulas, then select the parent and both named anchors. Use the existing rotational joint section for XYZ axes and transmissions. LLM proposal `template` commands are `assembly_anchor_define`, `assembly_anchor_mate`, `assembly_anchor_release` and `assembly_revolute_define` with `axis`. They invoke the same service as the GUI and Python.

See `examples/constraints-demo/anchors_and_axis.py` for a tested runnable example, project, STEP files and exact-geometry report. A deliberate collision at -60 degrees illustrates why a geometrically valid solid is not necessarily a collision-free assembly. The interference check stays advisory; sampled motion is not continuous validation. Axis/point mate support is not a general 6-DOF solver: face selection, orientation alignment, concentricity/parallelism, closed chains, rack/pinion coupling, nested classes, inheritance and iris motion remain outstanding.

## v1.8 — Smart Joint Studio: paired printable features

`cad.joint(lower, upper, **settings)` modifies two autonomous solids in place and returns the two existing object handles in scene order. It retains their IDs and world base geometry. Unrotated, unit-scale boxes, cylinders and extrusions without external boolean cuts are converted to local XY timelines automatically. Existing autonomous parametric bodies are supported. The lower interface is its nominal extrusion height; the upper interface is local Z=0. Both local XY frames must coincide in the intended assembly. No automatic movement of either part is performed. This is not arbitrary-face mating.

| Setting | Default | Meaning |
|---|---|---|
| `kind` | `"peg"` | `peg`, `screw`, `tongue` (rectangular), `trapezoid` (keyed polygon) |
| `automatic` | `False` | Search candidate positions in common local XY footprint |
| `count` | `2` | Number when automatic, 1–4 |
| `x`, `y` | `0`, `0` | Manual location, mm in shared local XY |
| `diameter` | `3` | Nominal peg/screw diameter, mm |
| `width`, `length` | `8`, `5` | Key dimensions, mm |
| `taper` | `0.65` | Narrow/wide width ratio for trapezoid, 0.3–0.95 |
| `angle` | `0` | In-plane key orientation in degrees |
| `depth` | `3` | Engagement depth in mm |
| `clearance` | `0.25` | Per-side planar/radial clearance, mm; axial clearance for blind cavities |
| `replace_joint_id` | `None` | Replace both paired feature sets by stable joint ID |

The kernel adds a male feature and subtracts a larger female feature, with exact polygon offsets for keyed profiles, or creates a pilot and a through hole for screw joints. Screw pilot diameter is illustrative (0.82 × nominal); choose actual fastener data before printing. The mating pair is checked for solid validity, remaining material and intersection volume in the nominal pose. A blind cavity retains at least 0.5 mm of floor and, for new keyed joints and pegs, at least 0.5 mm lateral material around the cavity. These are geometric lower bounds, not strength recommendations.

```python
base = cad.box(32, 24, 8, location=(0, 0, 4), name='Base')
cover = cad.box(32, 24, 8, location=(45, 0, 4), name='Cover')
Key = cad.joint_preset(kind='trapezoid', width=10, length=6,
                       taper=.6, angle=15, depth=3, clearance=.25)
Key(base, cover)  # modifies both solids
print(Key.defaults)

# Clone the target-independent preset, not the physical bodies
LooseKey = Key.copy(clearance=.35)
base2 = cad.box(32, 24, 8, location=(0, 45, 4))
cover2 = cad.box(32, 24, 8, location=(45, 45, 4))
LooseKey(base2, cover2)

# Update an existing paired recipe instead of adding duplicate features
joint_id = next(iter(cad.joint_recipes(base)))
cad.update_joint(base, cover, joint_id, clearance=.3, width=11)

# Nominal assembled placement for this specific unrotated pair:
cover.location = (base.location[0], base.location[1], base.location[2]+8)
print(cad.check_interferences([base, cover]))
```

`PrintableJointPreset` is a callable Python object with `defaults` and `copy(**overrides)`. To reuse it across scripts/projects, save its `defaults` dictionary as JSON or source code, then call `cad.joint_preset(**defaults)`. It is not yet a named entry in the project-wide class catalog. Applied recipes are saved on the lower body (`joint_recipes`) with references to both body IDs; reopening a project restores them. GUI: CAD → Giunzioni tra pezzi → select bodies → choose new/regenerate. AI: same `mechanical` operation containing `{ "kind":"joint", "settings": { ... } }`; explicit approval is required.

Direct edits of one generated timeline feature may break its pairing. Prefer `cad.update_joint` or the GUI regeneration selector. Existing pre-v1.8 joint features lack paired recipe metadata and must be manually removed/recreated if paired editing is needed. Linked class members must be detached first; generated enclosures use their dedicated closure options. Capturing a jointed pair as an assembly class preserves geometry but not its editable paired recipe or target IDs. No snap retention, thread modelling, force/elastic analysis, automatic oriented-face mating, or continuous assembly-path validation. A trapezoidal key is **not** a longitudinal dovetail slide; it inserts along Z and requires separate retention if axial loads matter.

See `examples/joint-demo/printable_joints.py` for four independent pairs, project JSON, eight STL and eight STEP files, a nominal-pose report and two geometry renders.

## v1.9 — Rectangular enclosure closures

`cad.box_closure(**settings)` generates a body and lid (and a separate pin for the hinge), each with an editable timeline and nominal `assembly_pose`. The same command is available in the mechanical wizard and in the approved LLM mechanical operation (`kind: box_closure`). All lengths are mm.

| Setting | Default | Meaning |
|---|---:|---|
| `style` | `snap` | `snap`, `hinge`, `recess`, `slide` |
| `width`, `length`, `height` | 60, 44, 24 | Rectangular body dimensions before protruding features |
| `wall`, `floor`, `lid` | 2.4, 2, 2.4 | Wall, floor and lid thickness |
| `clearance` | 0.25 | Nominal per-side geometric clearance |
| `beam_length`, `beam_thickness`, `beam_width` | 12, 1.5, 10 | Snap cantilever dimensions |
| `hook_depth` | 0.8 | Snap engagement depth |
| `pin_diameter` | 3 | Hinge pin diameter |
| `layout` | `print` | `print`, `assembly`, `exploded` |

```python
parts = cad.box_closure(style='snap', width=60, length=44,
                        height=24, wall=2.4, clearance=.25)
parts = cad.regenerate_box_closure(parts[0], clearance=.35)
Box = cad.define_assembly_generator('ReusableBox', 'box_closure',
                                    style='hinge', layout='assembly')
a = Box(width=60)
b = a.copy(width=80, location=(100, 0, 0))
b.update(clearance=.35)
```

For an electronic enclosure, choose the closure in the case settings (`lid_style`: `snap`, `hinge`, `recess`, `slide`) and regenerate. Existing PCB guides and connector cuts remain part of the enclosure recipe. The placement objective includes estimated closure protrusions. The rectangular closure generator is not yet a face-selected joint for arbitrary user solids. It does not combine hinge and snap on a single case. Recess has no positive retention; slide has no front retention; hinge pin has no axial retainer. The hinge opening is sampled 0–90 degrees; sliding travel is sampled, not continuously verified. Snap insertion requires elastic deflection that is not simulated. Use test prints and verify strength, material, layer orientation, tolerances and retention. The nominal assembly test does not certify durability or manufacturability.

See `examples/closure-demo` for four independent project JSONs, nine STL, nine STEP and actual CAD renderings.

## v2.0 — Access & Coupling Studio

All dimensions are millimetres. These functions use the same validated `MechanicalService` commands as the graphical wizard and AI proposals. No LLM is required. The generated parts have independent timelines and are individually exportable.

### `cad.sliding_hatch(**settings)`

```python
parts = cad.sliding_hatch(opening_width=36, opening_length=24,
    overlap=6, frame_thickness=4, panel_thickness=3,
    rail_wall=2.4, clearance=.25, stop='screw',
    magnet='round', magnet_diameter=4, magnet_thickness=1.5,
    glue_clearance=.15, layout='assembly')
```

Defaults as above. `layout`: `assembly` (closed), `open`, `print`. `stop`: `screw` (removable separate bar, two 2.4 mm clearance holes and 1.8 mm pilot holes) or `open` (removable panel). `magnet`: `round` or `none`. The opposed round pockets are recessed for glue; hardware not supplied. The opening is offset along local Y; `travel=opening_length+overlap+clearance`. Full access at the end of travel and nine sampled poses are checked; no continuous collision, elasticity or magnet-force simulation. Dimensions are constrained in `forma/domain/access.py`.

### `cad.mount_hatch(body, **settings)`

```python
plate = cad.box(80, 100, 4, name='Piastra')
parts = cad.mount_hatch(plate, x=0, y=0, frame_thickness=4)
```

Same settings, but `x,y` are the local centre of the frame (not the opening). Thickness must match a flat, autonomous solid plate; unrotated, unit scale, no external boolean cuts. Layout only `assembly`/`open`. The original body's ID and prior features are preserved. Added panel and stop are separate. The operation requires a solid rectangular patch large enough for the entire frame; cannot yet mount on arbitrary side faces, linked instances or generated electronic cases. Direct operations append editable timeline features, not a fully coupled regenerating recipe for the existing plate and panel.

### `cad.fastener(body, **settings)`

```python
part = cad.box(30, 25, 8)
cad.fastener(part, style='magnet_round', x=-7, diameter=6, depth=2)
cad.fastener(part, style='heat_insert', x=7, diameter=4.6,
             depth=4, boss_diameter=9, boss_height=5)
```

`style`: `magnet_round`, `magnet_rect`, `pilot`, `heat_insert`, `counterbore`, `nut_trap`. Defaults: `x=0,y=0,diameter=6,length=6,depth=2,clearance=.15,bore=3.2,backing=.8,boss_diameter=10,boss_height=0`. `diameter` is nominal diameter, rectangular width, or hex nut across-flats size depending on style. `length` is used for rectangular magnets. `clearance` increases lateral size by twice its value and pocket depth by its value. `bore` is the through hole for counterbore/nut. `backing` sets minimum material around the pocket and beneath the blind pocket. A positive `boss_height` adds a cylindrical boss supported by existing material. The machining is local +Z, on the top bounding plane of an autonomous body. Existing timeline features preserved. Actual insert manufacturer dimensions, glue, threads, polarity and fastener strength must be checked independently. No countersink or modeled threads.

### `cad.box_portal(**settings)`

```python
pair = cad.box_portal(width_a=45, width_b=40, length=48, height=32,
    wall=2.4, opening_width=24, opening_height=15, overlap_depth=7,
    collar=2.4, clearance=.25, locking='screw', layout='assembly')
```

Defaults as above. Open-top rectangular boxes, A's right (+X) side mates with B's left side. Nominal bore `opening_width × opening_height`, overlap `overlap_depth-clearance`. The receiver is inside B. `locking`: `screw` or `none`; screw uses a vertical 2.4 mm passage and 1.8 mm pilot. `layout`: `assembly`, `exploded`, `print`. Nine sampled insertion poses checked. No seal or strength guarantee. Verify internal clearance with electronics and cables.

### `cad.couple_boxes(first, second, **settings)`

Same dimensions, but applies to existing autonomous rectangular open shells with matching local bounds, origin at centre of base, no rotation/scaling, no external boolean cuts or previous joint/mechanism group. A stays fixed; B is aligned along +X. Use `layout='assembly'`. Existing matching openings permitted if the surrounding wall is present. The original IDs and timelines are preserved and the final pass-through is checked geometrically. Direct portal features remain editable but there is no automatic paired regeneration after resizing the existing boxes.

### Reusable classes

```python
Hatch = cad.define_assembly_generator('ServiceHatch','sliding_hatch',layout='assembly')
a = Hatch(name='A')
b = a.copy(opening_width=42,location=(100,0,0),name='B')
b.update(opening_width=46)
Portal = cad.define_assembly_generator('Portal','box_portal',layout='assembly')
c = Portal(location=(0,140,0))
```

Standalone generator classes are portable and independently regenerable through the existing assembly class library (manual, Python or approved structured AI operations). For direct machining on already existing linked bodies detach the class first; no arbitrary-face selection or live dependency solver is implemented. See `examples/access-demo` for real exports and project files.

## v2.1 — Lavorazioni su facce piane orientate

Le funzioni seguenti utilizzano lo stesso `MechanicalService` della GUI e delle proposte LLM. I punti di selezione e i vettori sono in **coordinate globali XYZ, millimetri**; la normale deve puntare verso l'esterno del materiale. `x_dir` (opzionale) indica l'asse U del piano, proiettato sul piano stesso; l'asse V completa la terna destrorsa. Il kernel verifica il punto contro il B-rep, non accetta un ID di triangolo come riferimento permanente.

### Sedi orientate per ferramenta

```python
block = cad.box(30, 25, 12, location=(0, 0, 6), name="Supporto")
cad.face_fastener(block, point=(15, 0, 6), normal=(1, 0, 0),
                  diameter=5, depth=2, clearance=0.15)
```

`face_fastener(body, point, normal, x_dir=None, **settings)` restituisce il corpo originale convertito in parametrico, conservando l'ID e la posa globale. Le opzioni sono le stesse di `cad.fastener`: `style` (`magnet_round`, `magnet_rect`, `pilot`, `heat_insert`, `counterbore`, `nut_trap`), `x`, `y` (offset U/V dalla selezione), `diameter`, `length`, `depth`, `clearance`, `bore`, `backing`, `boss_diameter`, `boss_height`. Il controllo del materiale è effettuato nel sistema di riferimento della faccia. Lamature e dadi passanti richiedono materiale lungo tutto il percorso del foro; per magneti e inserti viene preservato il fondo. `depth` è nominale, con maggiorazione di gioco come nella v2.0. Nessuna verifica meccanica dell'inserto, vite o magnete.

Le sedi orientate possono entrare in una classe di solido. La faccia viene cercata usando la normale locale e le coordinate relative al bounding box del solido **prima della lavorazione**. Non è un sistema di identificazione topologica universale: facce curve, riferimenti ambigui e facce non più presenti vengono rifiutati. Il piano valido più vicino alla posizione prevista deve distare al massimo 0,02 mm; questo impedisce di agganciare per errore la parete opposta di una scatola. Cambiamenti di topologia che producono un'altra faccia compatibile possono comunque cambiare il riferimento; riesaminare l'anteprima. Le quote pubbliche della classe possono includere i campi numerici della lavorazione.

```python
Supporto = cad.define_template(block, "SupportoMagnetico")
copy = Supporto(width=42, location=(70, 0, 0))
```

### Apertura rettangolare su un contenitore

```python
shell = cad.parametric(profile={"kind":"rectangle", "width":40, "length":48},
    height=32, features=[{"kind":"box_cut", "width":32, "length":40,
                         "height":30, "z":4}])
cad.face_opening(shell, point=(20, 0, 16), normal=(1, 0, 0),
    x_dir=(0, 1, 0), width=20, length=14, depth=4, border=1, through=True)
```

`face_opening` mantiene il bordo minimo per tutto lo spessore richiesto; `through=True` verifica che il volume di prova immediatamente dietro tale profondità sia libero. Non verifica percorsi fino all'altra parte di un dispositivo complesso. Con `through=False` produce una tasca di profondità esplicita, senza certificare uno spessore di fondo: per sedi cieche con fondo controllato usare `face_fastener`.

### Sportellino collegato a una faccia

```python
wall = cad.box(4, 100, 80, location=(2, 0, 40), name="Parete")
parts = cad.face_hatch(wall, point=(4, 0, 40), normal=(1, 0, 0),
    x_dir=(0, 0, 1), opening_width=36, opening_length=24,
    frame_thickness=4, panel_thickness=3, clearance=0.25,
    stop="screw", magnet="round", layout="assembly")
feature = cad.face_features(wall)[0]
cad.update_face_feature(wall, feature["id"], layout="open")
cad.update_face_feature(wall, feature["id"], opening_width=40)
# Trasformazione rigida: pannello e fermo seguono la parete
wall.rotation_euler = (0, 0.7853981634, 0)
# Rimuove lavorazione e parti collegate in un'unica operazione
# cad.remove_face_feature(wall, feature["id"])
```

`face_hatch` richiede materiale continuo sotto la zona del telaio (più larga dell'apertura), e lo spessore della parete dichiarato deve permettere un accesso passante. Il punto selezionato è il centro del **telaio e della zona di scorrimento**, non dell'apertura. La corsa è lungo +V; `opening_length + overlap + clearance`. `layout` supporta `assembly` e `open`, non `print` per questo comando. Le parti restituite includono il corpo sorgente, il pannello e, se presente, il fermo. Ogni parte è esportabile separatamente. I corpi `face_part` non sono copie indipendenti: geometria e posa sono ricostruite dalla lavorazione sul supporto. Non applicare loro direttamente traslazioni, rotazioni o tagli. Usare `update_face_feature` per cambiare parametri, posa e fermo, con mantenimento degli ID dei ruoli ancora presenti. `remove_face_feature` rimuove anche i figli e rifiuta dipendenze esterne. Per un gruppo autonomo riutilizzabile come classe usare `define_assembly_generator(..., "sliding_hatch", ...)`; la conversione di uno sportello montato in classe multicomponente portabile non è ancora supportata. È bloccato il sezionamento delle parti dipendenti o del loro supporto finché è presente lo sportello.

La verifica geometrica del movimento avviene in nove pose al momento della lavorazione; eventuali lavorazioni successive sono controllate rispetto alla posa corrente, non a tutta la corsa. Modifica delle dimensioni della parete e traslazioni/rotazioni rigide sono supportate; scala non unitaria, CAD importato STEP come corpo modificabile, facce curve, accoppiamento automatico tra due facce, snap-fit/cerniere orientati e guarnizioni non sono supportati da questo incremento. Gli STL sono nelle coordinate assemblate: esportare separatamente e orientare nel proprio slicer.

### Comandi strutturati

I comandi `face_fastener`, `face_opening`, `face_hatch` accettano `object_id`, `face: {point, normal, x_dir?}` e i parametri sopra. `face_update` accetta `object_id`, `feature_id`, `changes` (campi della lavorazione, senza modificare ID, tipo o riferimento). `face_remove` accetta `object_id`, `feature_id`. La GUI calcola un'anteprima server-side prima di applicare. L'LLM usa la stessa API e deve ricevere punti e normali verificati; non esegue script arbitrari.

## v2.2 — Smart Face Coupling

`cad.face_couple(first, second, first_face, second_face, **settings)` genera le lavorazioni accoppiate e restituisce i due oggetti aggiornati. Mantiene gli ID e le lavorazioni precedenti; A è il riferimento fisso, B viene ruotato e traslato. Le facce si indicano con `point` e `normal` globali, in mm, e `x_dir` opzionale (vettore U nel piano). Il kernel controlla che il punto appartenga alla faccia piana. U viene allineato, V e normale invertiti. La scelta di U è importante su profili non circolari. Non è un solver continuo: dopo una variazione di quote o posizione, invocare `cad.update_face_coupling(id)` per riallineare.

```python
base = cad.box(30, 30, 12, location=(0, 0, 6))
cover = cad.box(30, 30, 12, location=(60, 0, 6))
Joint = cad.face_coupling_preset(style="trapezoid", width=6, length=5,
                                 depth=2, clearance=0.25)
Joint(base, cover,
      dict(point=(15, 0, 6), normal=(1, 0, 0), x_dir=(0, 0, 1)),
      dict(point=(60, 0, 12), normal=(0, 0, 1), x_dir=(1, 0, 0)))
feature = cad.face_couplings(base)[0]
jid = feature["coupling_id"]
cad.update_face_coupling(jid, separation=14)  # esploso
cad.update_face_coupling(jid, separation=0, clearance=0.35)
AnotherJoint = Joint.copy(clearance=0.4)  # preset indipendente
print(Joint.defaults)  # dizionario JSON esportabile
# cad.remove_face_coupling(jid)  # rimuove i due feature; mantiene la posa corrente
```

### Parametri (mm)

| Campo | Default | Uso |
|---|---:|---|
| `style` | `peg` | `peg`, `tongue`, `trapezoid`, `magnet`, `screw`, `portal` |
| `diameter` | 6 | perno, magnete, vite |
| `width`, `length` | 12, 8 | profilo U/V o passaggio utile del portale |
| `depth` | 3 | protrusione del maschio / profondità sede o foro pilota |
| `clearance` | 0.25 | gioco per lato, anche fondo sede cieca |
| `backing` | 1 | materiale minimo attorno/sotto sede |
| `taper` | 0.65 | rapporto lato stretto/largo del trapezio |
| `collar` | 2 | spessore cornice del portale |
| `wall_a`, `wall_b` | 5, 5 | spessori effettivi delle pareti del portale; B per foro passante vite |
| `separation` | 0 | distanza lungo normale A, 0 assemblato |

Il portale richiede `depth + clearance + backing <= wall_b`, e verifica un passaggio libero appena oltre entrambe le pareti. Il tipo `screw` esegue un foro pilota di diametro nominale × 0,82 e un passante nel corpo B; non è un calcolo di specifica della vite e non genera filetti o testa. Il magnete genera due sedi cieche, non i magneti fisici, non valuta polarità/forza. I profili trapezoidali si innestano lungo la normale, non sono una coda di rondine a scorrimento laterale.

`cad.update_face_coupling(coupling_id, **changes)` aggiorna atomicamente i due feature, conserva gli ID, ricostruisce i riferimenti e riallinea B. Se non passa la verifica, non modifica il progetto. `cad.remove_face_coupling(coupling_id)` elimina entrambi i feature. `cad.face_couplings(body)` espone le ricette. Un preset può essere riutilizzato su più coppie e ricreato con `cad.face_coupling_preset(**defaults)`.

### Limiti

Una coppia per corpo autonomo; no classi collegate, case generati, superfici curve, dipendenze esterne o tagli booleani esterni. Le ricette sono locali e coordinate, non un identificatore topologico universale. Dopo ridimensionamenti che cambiano la faccia in modo ambiguo occorre rimuovere e ricreare la coppia. Controllo tra A e B in posa nominale e quattro ulteriori campioni lungo la normale; non include gli altri oggetti o la ferramenta durante la corsa. Non simula elasticità, resistenza, tenuta o stampa. Cerniere e snap-fit su facce arbitrarie non implementati; rimangono i generatori dedicati di scatole.

## v2.3 — Advanced Joint Library

Le funzioni `cad.face_couple`, `cad.face_coupling_preset`, `cad.update_face_coupling`, `cad.face_couplings` e `cad.remove_face_coupling` della v2.2 supportano quattro nuovi tipi. Come prima, sono richiesti corpi autonomi e facce piane compatibili, scala unitaria, punti e normali confermati in XYZ globale (mm). U è la direzione tangente `x_dir`, V = normale × U. Il corpo B viene spostato e ruotato; A resta fisso. Non selezionare facce appartenenti a una classe collegata. I preset sono configurazioni Python riutilizzabili, non classi di assemblaggio contenenti coppie persistenti. Una sola coppia per corpo; aggiornamento esplicito, non un vincolo automatico globale.

| `style` | `width` | `length` | `depth` | `collar` | `separation` / `angle` |
|---|---|---|---|---|---|
| `hinge` | span totale delle 3 nocche, mm | distanza V dal punto al bordo comune, mm | non usato | spessore radiale nocca, mm | `angle` 0..90°; separation=0 |
| `dovetail` | lunghezza della guida maschio lungo U | larghezza massima profilo lungo V | altezza guida | non usato | separation lungo U, mm |
| `snap` | larghezza linguetta lungo U | spessore linguetta lungo V | lunghezza elastica | sporgenza del gancio | posa chiusa, separation=0 |
| `gasket` | dimensione interna U | dimensione interna V | profondità scanalatura | larghezza scanalatura | separation lungo normale, mm |

Parametri comuni: `clearance` (0.05..1 mm; per la cerniera è gioco radiale), `backing` (0.5..8 mm, requisito minimo materiale). `diameter` è il diametro del perno della cerniera; il perno ha lunghezza `width+2` e non ha un fermo assiale. `taper` è il rapporto tra lato stretto e largo del profilo dovetail, intervallo 0.3..0.95 escluso 0.95. Nel caso `gasket` le quote della gola sono direttamente `depth` e `collar`: `clearance` non dimensiona una guarnizione. Per `hinge`, selezionare i punti alla stessa distanza dal bordo comune e scegliere U parallelo al bordo; il kernel rifiuta l'ancoraggio se il bordo o il materiale non corrispondono. Il modello è una cerniera a perno separato, non print-in-place.

```python
base = cad.box(30,30,12, location=(0,0,6))
cover = cad.box(30,30,12, location=(60,0,6))
fa = dict(point=(0,0,12), normal=(0,0,1), x_dir=(1,0,0))
fb = dict(point=(60,0,12), normal=(0,0,1), x_dir=(1,0,0))
Hinge = cad.face_coupling_preset(style='hinge', width=16, length=15,
                                  diameter=3, collar=1, clearance=.25)
parts = Hinge(base, cover, fa, fb)  # 2 solidi + perno indipendente
jid = cad.face_couplings(base)[0]['coupling_id']
parts = cad.update_face_coupling(jid, angle=60)
parts = cad.update_face_coupling(jid, angle=0, diameter=3.2)
# cad.remove_face_coupling(jid)  # elimina entrambe le lavorazioni e il perno
```

Su altre coppie nuove compatibili si possono riusare i preset:

```python
Dovetail = cad.face_coupling_preset(style='dovetail', width=10, length=6,
                                      depth=2, taper=.65, clearance=.25)
Snap = cad.face_coupling_preset(style='snap', width=10, length=2,
                                  depth=8, collar=1, clearance=.25)
Gasket = cad.face_coupling_preset(style='gasket', width=10, length=6,
                                    depth=2, collar=1)
```

Il canale dovetail deve attraversare una zona piana e piena lungo U; è aperto su entrambe le estremità. Per esempio, dopo l'applicazione su una coppia nuova: `cad.update_face_coupling(jid, separation=13)` esegue una traslazione laterale. Non è previsto un fermo. Lo snap-fit verifica la geometria a riposo e richiede flessione: non si può usare `separation` per forzarne l'estrazione rigida. Non c'è simulazione strutturale, né garanzia di apertura/chiusura o durata. La sede sottosquadro può richiedere supporti di stampa e una procedura di montaggio dedicata. La gola gasket non include una guarnizione né verifica tenuta o compressione. Controlli geometrici campionati della coppia, non continui e non contro tutti gli oggetti della scena. Per verificare la scena alla posa attuale: `cad.check_interferences()`. Le giunzioni restano aggiornabili con i rispettivi ID; le modifiche a quote/posizioni richiedono `update_face_coupling` per riallineare. L'esempio e i modelli STEP/STL reali sono in `examples/advanced-joint-demo/`.

## v2.4 — Composite Joint Engine

Più giunzioni possono collegare gli stessi corpi o una catena di corpi autonomi. Seleziona le facce nelle loro coordinate correnti: dopo la prima giunzione il corpo B è già orientato. Le coppie devono essere compatibili nella posa chiusa, senza collisioni interne. Le lavorazioni accoppiate devono restare in coda alla timeline. Usa `cad.update_face_coupling(jid, ...)` per aggiornare una coppia autonoma e riallineare il gruppo; `cad.remove_face_coupling(jid)` rimuove la coppia e il suo eventuale perno. Il gruppo non è un vincolo cinematico permanente. Non è consentito aprire/separare gruppi con più giunzioni; rimuovi i vincoli aggiuntivi prima di muoverli.

Le classi snapshot multicomponente possono contenere coppie complete e relativi perni. Includi tutte le parti del gruppo, imposta `use_generator=False`; i parametri `joint_c1_diameter`, `joint_c2_clearance` ecc. sono condivisi tra i due lati, e i perni vengono rigenerati. Consulta `Classe.defaults` per i nomi effettivi. Le copie hanno ID di coppia distinti. Modifica i parametri mediante `instance.update(...)`, non con il comando di modifica della coppia autonoma. Solo posa chiusa; non sono supportate coppie fra istanze distinte, né classi a corpo singolo con coppie.

```python
# Incollare nella console Python di Forma Maker Studio v2.4.
# Scatola cava, coperchio, cerniera posteriore e chiusura a scatto anteriore.
base = cad.parametric(profile=dict(kind='rectangle',width=60,length=44), height=24,
                      features=[dict(kind='box_cut',width=40,length=24,z=4,height=21)],name='Scatola')
cover = cad.box(60,44,8,location=(80,0,4),name='Coperchio')
parts = cad.face_couple(base,cover,
    first_face=dict(point=(0,17,24),normal=(0,0,1),x_dir=(1,0,0)),
    second_face=dict(point=(80,-17,8),normal=(0,0,1),x_dir=(1,0,0)),
    style='hinge',width=20,length=5,diameter=3,collar=1,clearance=.25)
hinge_id = cad.face_couplings(base)[0]['coupling_id']
parts = cad.face_couple(base,cover,
    first_face=dict(point=(0,-17,24),normal=(0,0,1),x_dir=(1,0,0)),
    second_face=dict(point=(0,-17,24),normal=(0,0,-1),x_dir=(1,0,0)),
    style='snap',width=6,length=2,depth=5,collar=1,clearance=.25)
snap_id = cad.face_couplings(base)[1]['coupling_id']
# Aggiungi due sedi magnete contrapposte, distanti dal gancio.
for x in (-19,19):
    parts = cad.face_couple(base,cover,
        first_face=dict(point=(x,-17,24),normal=(0,0,1),x_dir=(1,0,0)),
        second_face=dict(point=(x,-17,24),normal=(0,0,-1),x_dir=(1,0,0)),
        style='magnet',diameter=5,depth=2,clearance=.25)
# Salva il gruppo completo, incluso il perno derivato, come classe.
Scatola = cad.define_assembly(parts,'ScatolaComposta',use_generator=False)
prima = Scatola(name='Variante A',location=(100,0,0))
seconda = prima.copy(name='Variante B',location=(190,0,0),joint_c1_diameter=3.2,joint_c2_clearance=.35)
seconda.update(m1_width=70,m2_width=70)
print(seconda.parameters)

```

## v2.5 — Advanced Motion Studio

All lengths are mm, angles degrees. `cad.drive(style=..., **settings)` calls the same bounded mechanical command as the GUI and structured AI. It returns all generated objects (including explicitly marked reference geometry); references participate in collision checks but are excluded from manufacturing export. No LLM is required. Each part has its own timeline and `mechanical_role`; use `cad.define_assembly_generator(name, 'drive', **settings)` to preserve the recipe for independent instances and updates.

```python
parts = cad.drive(style='planetary', teeth=20, planet_teeth=16,
                  module=1, thickness=5, bore=5, backlash=.25,
                  clearance=.25, layout='assembly')
Planetario = cad.define_assembly(parts, 'Planetario')
a = Planetario(name='A', location=(80,0,0))
b = a.copy(name='B', thickness=6, location=(160,0,0))
# A stays unchanged; B is regenerated from the recipe.
b.update(clearance=.3)
print(cad.check_interferences(b.parts))
```

Alternatively create a generator definition directly:

```python
Actuator = cad.define_assembly_generator('Attuatore', 'drive',
    style='linear_actuator', stroke=30, travel=5, bore=5, clearance=.25)
a = Actuator(name='A')
b = a.copy(name='B', travel=20, location=(20,0,0))
b.update(travel=25)
```

### Parameters

| Style | Relevant settings (defaults) | Result |
|---|---|---|
| `helical` | `teeth=20`, `module=1`, `pressure_angle=20`, `thickness=5`, `bore=5`, `backlash=.25`, `helix_angle=20` | One faceted helical gear; transverse module; signed angle, not a conjugate pair |
| `bevel` | same gear parameters; `top_scale=.65` instead of helix angle | One tapered tooth profile; not a true conjugate bevel gear |
| `rack_pinion` | same gear parameters, `driven_teeth=24` (rack teeth) | Two pieces, nominal mesh pose; theoretical travel per revolution = pi × module × teeth |
| `planetary` | same gear parameters, `planet_teeth=16`, `clearance=.25` | Sun, internal ring, three planets, carrier with integral pins; ring teeth = sun + 2 × planet; ring ≤ 56 and (sun + ring) divisible by 3; ideal ratio with fixed ring = 1 + ring/sun |
| `pulley_pair` | `teeth=20`, `driven_teeth=24` (relative pitch diameters, **not teeth**), `module=1`, `thickness=5`, `bore=5`, `center_distance=45`, `belt_thickness=1.5`, `clearance=.25` | Two smooth flanged pulleys plus non-exportable belt reference. Ideal speed ratio = driver diameter / driven diameter |
| `linear_actuator` | `bore=5` (rod diameter), `clearance=.25`, `stroke=30`, `travel=10` | Housing and sliding rod; 0 ≤ travel ≤ stroke; no actuator internals or axial retention |
| `motor_kit` | `motor_type='stepper'` (`servo`, `linear` also accepted), `width=42`, `length=42`, `thickness=5`, `hole_spacing_x=31`, `hole_spacing_y=31`, `hole_diameter=3.4`, `center_opening=22`, `motor_depth=35`, `bore=5` (shaft diameter) | Generic flange plus motor envelope and shaft references; measured dimensions required, no vendor-specific mount certification |

`layout='assembly'` preserves the nominal pose; `layout='print'` separates bodies along X and puts each at Z=0 (not a slicer optimizer). The recipe checks pairwise B-rep intersections in the nominal assembly even if the requested layout is separated. A failure raises an exception without applying partial objects. A successful nominal check is not a continuous-motion, contact, backlash or strength certification.

New timeline properties: `twist_degrees` (default 0, ±90°) and `top_scale` (default 1, .2–2) are available for polygon profiles. Sections are ruled at ≤5° angular increments; scale is linear about local origin. Example:

```python
part = cad.drive(style='helical', teeth=16, module=1.25, helix_angle=-25)[0]
```

To regenerate a complete transmission with different tooth counts, use the assembly generator rather than changing the polygon vertices manually. The existing linear and revolute joint API remains available for explicitly defined assembly instances. The new drive generator does not automatically create those constraints; rack/pinion and planetary motion are not solved. Worm gears, toothed timing belts, motor internals, bearing support and dynamic validation are pending.

See `examples/advanced-motion-demo/example.py`, seven projects and individual STL/STEP exports. The belt and motor envelope/shaft are not in the print exports. No physical printing or testing is implied.

## v2.6 — Profili albero e posa pignone-cremagliera

Il parametro `bore` rimane retrocompatibile. Nelle ruote e pulegge si possono scegliere `bore_shape` (`round`, `d`, `double_d`, `square`, `hex`), `bore_flat_depth` (mm rimossi dal bordo nominale del cerchio), `bore_angle` (gradi intorno a Z locale) e `bore_clearance` (gioco nominale per lato in mm, predefinito 0). Il valore `bore` è il diametro del cerchio originale per round/D/doppia D, oppure la misura tra facce per quadrato/esagono. Nel profilo D la corda nominale è a Y = -bore/2 + bore_flat_depth. Un semicerchio si ottiene con `bore_flat_depth=bore/2`. Nella doppia D le due corde sono simmetriche e la profondità deve essere inferiore al raggio. Il gioco aumenta il raggio e allontana le facce piane; non è un offset uniforme esatto negli spigoli. Misurare l'albero reale e provare la tolleranza della stampante.

```python
Gear = cad.define_assembly_generator('GearD', 'gear', style='spur', teeth=24,
    module=1, thickness=5, bore=6, bore_shape='d', bore_flat_depth=1.5,
    bore_clearance=0.15, bore_angle=0)
a = Gear(name='Ruota D')
b = a.copy(name='Semicerchio', bore_flat_depth=3, location=(40,0,0))
b.update(bore_angle=90)
c = a.copy(name='Quadro', bore_shape='square', bore=5, location=(80,0,0))
```

Il generatore rigenera le geometrie tramite lo stesso servizio manuale, Python e LLM. Per le coppie entrambe le ruote usano lo stesso profilo; nel planetario il profilo personalizzato è applicato al solo solare, i satelliti e il portasatelliti conservano i fori circolari. I profili non circolari non sono disponibili per la cremagliera isolata, lo stelo o l'ingombro motore generico. Il limite di materiale residuo verso la radice della ruota è verificato in modo conservativo. È anche disponibile la lavorazione passante `shaft_bore` nella timeline di solidi autonomi:

```python
cad.parametric(profile={'kind':'circle','radius':12}, height=5, features=[
    {'kind':'shaft_bore','shape':'d','diameter':6,'flat_depth':1.5,
     'angle':30,'clearance':0.15,'x':0,'y':0}])
```

`drive_angle` (gradi) è un parametro del generatore `drive` con `style='rack_pinion'`. Il pignone ruota di quell'angolo rispetto alla posa nominale e la cremagliera trasla di `radians(drive_angle)*module*teeth/2` lungo X locale. Si può aggiornare un'istanza del generatore e conservare i pezzi distinti. Vengono rifiutate la corsa fuori dalla zona dentata utile e le compenetrazioni nella posa richiesta. Non è un solver continuo né un giunto permanente indipendente: la verifica non garantisce il contatto fra denti durante tutta la corsa.

```python
Slitta = cad.define_assembly_generator('Slitta', 'drive', style='rack_pinion',
    teeth=20, driven_teeth=24, module=1, bore_shape='d', bore=5)
s = Slitta(name='Slitta')
s.update(drive_angle=30)  # corsa teorica 5,236 mm
```

La cinematica dell'iride, la vite senza fine e la vite di avanzamento restano da implementare/validare.

## v2.7 — Chiavette, scanalature, adattatori e vite di avanzamento

`cad.gear()` e `cad.drive()` per ruote/pulegge accettano `bore_shape="keyed"` oppure `"spline"`. `bore` è il diametro del nucleo circolare; `bore_key_width` (default 2 mm), `bore_key_depth` (default 1 mm), `bore_spline_count` (default 6, 3–16), `bore_clearance` (gioco nominale per lato) e `bore_angle` (gradi) controllano le cave rettangolari radiali. Il backend rifiuta cave sovrapposte o troppo vicine al bordo. Le scanalature sono generiche rettilinee, non evolventi o normalizzate. Il profilo planetario personalizzato resta limitato al solare.

```python
Gear = cad.define_assembly_generator('GearKey','gear',teeth=24,bore=6,
    bore_shape='keyed',bore_key_width=2,bore_key_depth=1)
a = Gear()
b = a.copy(bore_shape='spline',bore_key_width=1.2,bore_spline_count=6,
    location=(40,0,0))
```

La lavorazione `shaft_bore` nella timeline accetta anche `key_width`, `key_depth`, `spline_count`, `blind_depth` (null = passante) e `side` (`top` / `bottom` locali). Un foro cieco non può attraversare tutto il corpo; il materiale richiesto è verificato tramite il volume del cutter. Le quote non specificate conservano i precedenti default.

### Adattatore rigido tra due alberi

```python
Adapter = cad.define_assembly_generator('Adapter','drive',style='shaft_adapter',
    width=16,bore=6,bore_shape='keyed',secondary_bore=5,secondary_shape='d',
    secondary_flat_depth=1,socket_depth=6,thickness=5,set_screw_diameter=2)
a = Adapter()
b = a.copy(secondary_bore=7,location=(30,0,0))
```

- `width`: diametro esterno; `thickness`: spessore setto centrale; `socket_depth`: profondità di ciascuna sede. Altezza totale = `2*socket_depth+thickness`.
- `secondary_bore`, `secondary_shape`, `secondary_flat_depth` controllano la seconda sede. Angolo, gioco e parametri cave sono comuni alle due sedi, non indipendenti. `set_screw_diameter` (default 0, massimo 6 mm) crea due fori radiali NON filettati, orientati lungo +X. Ferramenta e alberi non inclusi; controllare dimensioni, carichi, coppia e fissaggio.

### Vite e madrevite a passo singolo

```python
Screw = cad.define_assembly_generator('Screw','drive',style='lead_screw',
    bore=6,width=16,stroke=9,travel=0,thread_pitch=3,thread_depth=.8,
    thickness=5,clearance=.25)
s = Screw()
s.update(travel=7)
```

`bore`: diametro nucleo vite, `width`: diametro esterno madrevite, `thickness`: altezza madrevite, `thread_pitch`: passo (1.5–8 mm), `thread_depth`: altezza cresta radiale (0.3–3 mm), `stroke`: corsa utile, `travel`: posizione (0..stroke), `clearance`: gioco nominale, `layout`: assembly/print. Vite con rotazione -360*travel/pitch gradi e dado a quota 2*pitch+travel. Il passo è destro, singolo principio, profilo triangolare sperimentale da sweep elicoidale; non ISO/TR/ACME. Nessun supporto assiale, motore o guida antirotazione. Massimo 14 spire di corsa utile+dado (limite di costo); massimo 18 spire per lavorazione. La posa è parametrica, non vincolo cinematico permanente. Gioco nominale, non offset di precisione. Gli utensili `thread_add` / `thread_cut` sono disponibili nella timeline; `thread_add` richiede un cilindro pieno centrato sullo Z locale con diametro coincidente. Per `thread_cut` usare un corpo con sufficiente materiale, verificare la parete; non tutti i corpi arbitrari sono supportati.

**Avvertenza importante:** un'intersezione booleana OCC a volume zero può essere un falso negativo tra filetti elicoidali. Nel controesempio del test, traslando la madrevite di mezzo passo senza ruotare la vite, il punto (3.55,0,9) appartiene a entrambi i corpi, mentre la booleana può restituire zero. `DriveKernel` aggiunge tre sonde interne nella posa nominale, che possono rilevare sovrapposizioni locali ma non certificano la geometria. Non utilizzare il risultato come garanzia di montabilità, resistenza, cinematica o produzione. Validare con prove fisiche e strumenti indipendenti.

Tutti i parametri sono esposti nello schema strutturato del comando meccanico, quindi accessibili dall'editor guidato e dalle proposte LLM. Vedere `examples/shaft-adapter-demo/example.py` e `generate.py`.

## v2.8 — Pulegge dentate, filetti trapezoidali e posa dell'iride

Le tre funzioni sono disponibili nello stesso dispatcher `MechanicalService` per GUI, Python e operazioni LLM strutturate. Tutte le quote sono in millimetri, gli angoli dei parametri pubblici in gradi.

### Pulegge dentate generiche

```python
Timing = cad.define_assembly_generator(
    "Timing", "drive", style="timing_pulley",
    teeth=20, driven_teeth=24, timing_pitch=3,
    timing_depth=.8, thickness=7, bore=5,
    bore_shape="d", bore_flat_depth=1,
    center_distance=45, clearance=.25
)
a = Timing(name="Pulegge A")
b = a.copy(name="Pulegge B", timing_pitch=3.5, location=(0, 60, 0))
```

`timing_pitch` è il passo nominale (2–8 mm), `timing_depth` la profondità dei vani (0,4–2 mm, inferiore al 48% del passo). Diametro nominale `Z * timing_pitch / pi`. Le pulegge hanno flange e i profili dei fori albero già disponibili. `center_distance` imposta l'interasse; il servizio verifica le distanze e il materiale residuo. `belt_thickness` e `clearance` definiscono l'inviluppo flessibile della cinghia, che è un riferimento NON esportabile come pezzo stampabile. Il rapporto ideale di velocità è Z1/Z2; la lunghezza riportata è la lunghezza geometrica teorica sulla linea primitiva nominale. Il numero di passi può non essere intero. Non è un dimensionatore di cinghie GT2, HTD o altro standard e non genera i denti della cinghia, né la tensione o la fase di ingranamento.

### Vite trapezoidale sperimentale

```python
Screw = cad.define_assembly_generator(
    "Screw", "drive", style="lead_screw",
    bore=6, width=16, stroke=6, travel=0,
    thread_pitch=3, thread_depth=.8,
    thread_profile="trapezoid", clearance=.25
)
s = Screw()
s.update(travel=1.5)
```

Il profilo `thread_profile` può essere `triangle` (default compatibile) o `trapezoid`. È disponibile anche nelle lavorazioni `thread_add`/`thread_cut` della timeline. La cresta trapezoidale ha semi-larghezza nominale 0,105 volte il passo; non è una geometria ISO/ACME. La rotazione della vite è `-360 * travel / thread_pitch` gradi. Il nucleo, i fianchi e il dado sono solidi separati. Vale la limitazione v2.7 sulle booleane OCC dei filetti: i controlli locali sono campionati e non garantiscono la montabilità. Non sono presenti guida antirotazione, supporto assiale o calcolo della coppia.

### Iride a posa prescritta

```python
Iride = cad.define_assembly_generator(
    "IrideMobile", "iris", outer_diameter=80, aperture=40,
    blades=6, driver_travel=18, blade_swing=50,
    actuation=0, layout="assembly"
)
a = Iride()
b = a.copy(name="Iride in corsa", actuation=1, location=(100, 0, 0))
b.update(actuation=.5)
report = cad.check_interferences(b.parts)
```

`actuation` è la frazione di corsa da 0 a 1. Il disco ruota di `actuation * driver_travel`, ogni lamella di `actuation * blade_swing` attorno al perno fisso; il perno attuatore segue la lamella. Le asole sono generate nella ricetta a partire da questa traiettoria, non risolte da un solver fisico. La posa nominale è separata dall'impaginazione `print`/`exploded`. Ogni pezzo resta indipendente. L'area libera proiettata (approssimazione conservativa del passaggio assiale, non diametro utile) è riportata dal servizio di generazione. La configurazione standard non chiude completamente; non è una simulazione ottica, di resistenza o di attrito. Il controllo delle interferenze è statico; ripeterlo in più pose. Per un gruppo autonomo già creato usare `cad.regenerate_iris(part, actuation=.5)`; per un'istanza usare `update`. Le definizioni di classe salvate con versioni precedenti possono dover essere ricreate per esporre i nuovi parametri.

## v2.9 — Iride a lamelle curve ottimizzate

Il parametro `blade_profile` accetta `classic` (default, compatibile con le ricette precedenti) e `curved` (sagoma poligonale curva ottimizzata mediante ricerca geometrica deterministica). Il profilo viene ricalcolato quando variano le dimensioni, il numero delle lamelle o la corsa. Il generatore conserva materiale attorno ai due fori, esclude gli inviluppi degli altri perni/distanziali e ricerca una sagoma con minima area residua e curva di apertura campionata non crescente. Non richiede LLM.

```python
Iride = cad.define_assembly_generator(
    "IrideCurva", "iris", blade_profile="curved",
    outer_diameter=80, aperture=40, blades=6,
    driver_travel=18, blade_swing=50,
    layout="assembly", actuation=0
)
a = Iride(name="Aperta")
b = a.copy(name="Chiusa", location=(110,0,0), actuation=1)
b.update(actuation=.75)
report = cad.check_interferences(b.parts)
```

La curva si può calcolare senza inserire oggetti nella scena:

```python
curve = cad.iris_curve(steps=21, blade_profile="curved",
                      outer_diameter=80, aperture=40, blades=6)
for sample in curve:
    print(sample["actuation"], sample["area_mm2"])
```

`steps` intero da 2 a 101; `cad.iris_curve` calcola una geometria in memoria, non modifica il progetto, non accetta `replace_group`. Restituisce una lista di punti con corsa normalizzata e area proiettata stimata in mm². L'anteprima REST `POST /api/cad/mechanical` restituisce `iris_curve` (21 punti per iride, `null` per gli altri comandi). Il wizard mostra questa curva. Il comando strutturato dell'assistente è `mechanical` con `command.kind="iris"` e `blade_profile="curved"`. Le vecchie definizioni di classe potrebbero richiedere ricreazione per esporre il nuovo parametro.

L'esempio 80/40 mm con sei lamelle produce area proiettata residua stimata zero a fine corsa; non è una garanzia per altri parametri (quattro lamelle con le stesse quote lasciano circa 151 mm²). La proiezione ignora i fori delle lamelle, non descrive luce obliqua o perdite ottiche. I profili sono discretizzati, non spline. Le verifiche dei solidi sono campionate separatamente e non sono una simulazione del contatto, della forza, dell'attrito o del montaggio. Perni, distanziali, anelli e lamelle sono ancora pezzi indipendenti; la pila assiale è spessa. L'esempio esporta i 28 pezzi nelle coordinate locali con quota minima Z=0, da orientare nello slicer. Se non esiste un profilo compatibile con gli inviluppi richiesti, il generatore rifiuta la ricetta senza cambiare la scena.

## v2.10 — Mozzi, supporti cuscinetti e presa disco iride

Le ricette seguenti sono utilizzabili nella GUI (Trasmissioni e attuatori / Iride), con `cad.drive`, `cad.iris`, `cad.define_assembly_generator` e come comando strutturato `mechanical` dell'assistente. Quote in mm, angoli in gradi; nessun LLM necessario.

### Mozzo a morsetto

```python
Hub = cad.define_assembly_generator("Hub", "drive", style="clamp_hub",
    width=28, thickness=10, bore=6, bore_shape="d", bore_flat_depth=1.5,
    bore_clearance=0.15, clamp_gap=1.2, clamp_screw=3.2)
a = Hub(name="Mozzo A")
b = a.copy(name="Mozzo B", location=(45,0,0), bore=5)
b.update(bore_angle=90)
```

`width` = diametro esterno prima delle due spianature; `thickness` = lunghezza assiale. `clamp_gap` (0.5–5) = larghezza fessura; `clamp_screw` (1.5–8) = diametro del foro passante, non filetto. La ricetta genera un solo solido con due superfici piane di appoggio, fessura radiale e foro trasversale. Usa i profili foro già documentati. Il taglio deve raggiungere il foro effettivo e rimanere materiale sufficiente ai lati della vite. Ferramenta da aggiungere; nessuna verifica di deformazione, coppia di serraggio o fatica. Il generatore può rifiutare i fori a D molto profondi in certe orientazioni.

### Sede cuscinetto

```python
BearingMount = cad.define_assembly_generator("BearingMount", "drive",
    style="bearing_mount", width=42, length=42,
    bearing_inner=8, bearing_outer=22, bearing_height=7,
    bearing_backing=3, bearing_clearance=.15,
    hole_spacing_x=31, hole_spacing_y=31, hole_diameter=3.4)
a = BearingMount(name="Supporto 1")
b = a.copy(name="Supporto 2", location=(60,0,0), bearing_clearance=.25)
```

`bearing_inner`, `bearing_outer`, `bearing_height` sono quote misurate del cuscinetto; `bearing_backing` è lo spessore della battuta; `bearing_clearance` è radiale. Diametro sede = esterno + due volte il gioco; apertura posteriore = interno + 2 mm. Controllare il diametro effettivo dell'anello interno e la zona di appoggio del cuscinetto reale: il riferimento è un anello pieno semplificato, non contiene piste o sfere. Quattro fori passanti per il supporto. `manufacturing_reference` contrassegna il cuscinetto, escluso dall'export di produzione. Non sono presenti ritenzione assiale anteriore o accoppiamento a pressione validato. Il gioco ammesso è non negativo.

### Presa di comando dell'iride

```python
Iride = cad.define_assembly_generator("IrideConPresa", "iris",
    blade_profile="curved", outer_diameter=80, aperture=40, blades=6,
    drive_post_diameter=3, drive_post_height=7, layout="assembly")
a = Iride()
a.update(actuation=.5)
```

`drive_post_diameter` (0–12, default 0 = disattivata) e `drive_post_height` (2–30, default 7) aggiungono un perno cilindrico integrato nel disco. Il sito viene ricercato sulla corona libera, fuori dalle asole con margine e all'interno dell'apertura dell'anello di ritegno; se non c'è spazio viene rifiutato. La presa ruota con il disco. Non è un sistema di attuazione a motore: biella, servo, supporto e carico sono da progettare. Per classi salvate prima di questa versione, ricreare la definizione per esporre i parametri nuovi. `cad.check_interferences` verifica la posa richiesta, non tutta la traiettoria.

## v2.11 — Servo linkage, toothed belt and bearing retainer

All recipes remain available in the Mechanical Wizard, through `cad.iris` / `cad.drive`, `cad.define_assembly_generator`, and the structured `mechanical` AI operation. Lengths are millimetres. No LLM is required.

### Servo iris: 33 objects (31 printable, 2 references)

```python
IrideServo = cad.define_assembly_generator(
    "IrideServo", "iris", blade_profile="curved", layout="assembly",
    outer_diameter=80, aperture=40, blades=6, drive_post_diameter=3,
    drive_post_height=12, servo_linkage=True, servo_offset=30,
    servo_crank=12, servo_shaft_shape="d", servo_flat_depth=1,
    servo_shaft_diameter=4,
)
a = IrideServo()
a.update(actuation=0.5)
```

`servo_linkage` defaults to false. `servo_offset` is radial distance beyond the iris outer radius to the servo axis; `servo_crank` is axis-to-pin distance; `servo_link_length=0` chooses the length automatically so the crank is perpendicular to the motor-to-post line at midstroke. `servo_width=20`, `servo_length=12`, `servo_depth=20` define a generic rectangular motor centered on its shaft, not a catalog model. `servo_shaft_shape` is `round` or `d`; `servo_flat_depth` is removed from the circular diameter, `servo_shaft_diameter=4`. `servo_angle_limit=120` bounds the sampled relative angle span in degrees (not the servo's absolute electrical endpoints). Select a real motor from its datasheet and align/calibrate it before use. `drive_post_height=12` is a recommended starting point for the example, not universal.

The analytic inverse linkage uses a fixed crank and rod length and one circle-intersection branch. It rejects unreachable or near-dead-center sampled configurations and checks the new pieces for B-rep overlaps in the requested pose. The generic mounting plate with side guides is independent from the iris; it needs a common fixed frame and actual servo retention hardware. The rod holes and printed pins have nominal clearance, but axial retainers, torque, loads, flexure and print tolerances are not validated. The D shaft and socket are geometrically matched reference profiles; no commercial spline standard is implied.

`cad.iris_motion(steps=5, **settings)` is a read-only sweep of a newly generated isolated iris, not of unrelated objects or manually modified instances. Returns a list of dictionaries containing `actuation`, `report` (standard interference report), and, for servo linkage, `motor`, `post`, `crank`, `angle` (radians), `angle_deg` (relative degrees), `length` (rod center distance), and `radial` (radians). `steps` accepts integers 2–21, may take substantial CPU time, and can exceed the local script time limit at large values. A failed geometry raises an exception; a collision report is not a continuous clearance guarantee.

The Svelte wizard can calculate five preview frames and play/pause them without saving. It checks all project CAD solids through the usual mesh report, which may be incomplete due to the configured pair budget. Return to the original preview before applying.

### Bearing retainer, generic toothed belt, worm geometry

```python
bearing = cad.drive(style="bearing_mount", bearing_retainer=3)
belt = cad.drive(style="toothed_belt", teeth=20, belt_teeth=52,
                 timing_pitch=3, timing_depth=0.8, belt_thickness=1.5)
worm = cad.drive(style="worm_pair", bore=6, driven_teeth=24,
                 module=1, thread_depth=0.8)
```

- `bearing_retainer=0` keeps the legacy support. Values 1.5–10 add a separate front plate with four aligned fixing holes; the nominal bearing is still excluded from print exports. The front opening nominally overlaps the outer diameter by 1 mm radially. Check the actual outer-ring face and fastener length; this is not a bearing preload or retention certificate.
- `toothed_belt` generates one closed solid with actual internal trapezoidal teeth and a polygonal two-equal-pulley path. `teeth` means nominal pulley teeth, `belt_teeth` total teeth, `timing_pitch` nominal datum pitch, `timing_depth` inward tooth height, `belt_thickness` outer wall, `thickness` axial width. The center distance is `(belt_teeth - teeth) * timing_pitch / 2`. The belt is separate from the existing pulley generator. No GT2/HTD compatibility, tooth contact, flexibility or tensile performance is asserted.
- `worm_pair` generates a single-start trapezoidal helix and a cylindrical wheel with perpendicular axes, deliberately separated. `bore` is the worm core diameter and the wheel bore, `module` determines the lead `pi * module`, `driven_teeth` the wheel tooth count, `thread_depth` the ridge depth. This is a geometric layout study only; the wheel is not a conjugate worm crown, and the pair does not transmit motion. Theoretical ratio is `driven_teeth:1` only for a suitable conjugate pair.

The trusted local Python worker timeout is now 120 seconds (previously 30) for geometric sweeps. It is not a security sandbox and must not run untrusted code.

## v2.12 — Studio spaziale CAD/ECAD

`Project.package_poses` conserva una trasformazione rigida per unità fisica del package (non una trasformazione di ogni singola pista o di ogni componente). Attivare `package_mode` e preparare il layout locale prima di utilizzare lo studio. Le chiavi sono `carrier:<nome>` per un'intera scheda PCB/millefori con componenti associati, oppure `module:<instance_id>` per un modulo autonomo. La rotazione interna planare delle singole istanze rimane invariata. Il punto di riferimento è espresso nel sistema mondo del layout originale, compresa la quota di elevazione del gruppo. La trasformazione è `p_world = pivot + translation + Rz Ry Rx (p_original - pivot)`, angoli in gradi, lunghezze in mm. Le pose sono assolute rispetto al layout originale, non incrementali; ogni chiamata sostituisce la posa di quella unità. Angoli ±360°, pivot e traslazione ±1000 mm. Il servizio non sposta unità con un membro bloccato.

```python
cad.package_pose('module:sensor', pivot=(25,-12,2.8),
                 rotation=(90,0,0), translation=(0,0,20))
report = cad.package_study()
print(report['spatial']['units'])
print(report['spatial']['ports'])
print(report['spatial']['electronics_bounds'])
print(report['collisions'])
cad.package_pose('module:sensor', reset=True)
```

La firma completa è `cad.package_pose(unit, rotation=(0,0,0), translation=(0,0,0), pivot=(0,0,0), reset=False)`. È richiesto il progetto completo; non è una funzione per una scena CAD scollegata dall'elettronica. `cad.package_study()` è in sola lettura rispetto al progetto e restituisce anche `meshes`, `warnings`, `errors`, `wires` (solo tratte locali), `layout` (esplicitamente non fabbricabile), `collisions`, `spatial.bounds`, `spatial.electronics_bounds`, `spatial.ports`, `spatial.units`, `spatial.unrouted_nets`, `spatial.complete`, `spatial.tested_pairs`. I modelli STEP già caricati sono visualizzati dall'anteprima server; la console Python senza repository STEP usa gli ingombri di fallback, dichiarati nelle avvertenze. Il controllo statico usa B-rep degli ingombri conservativi dei componenti e dei carrier contro i solidi CAD effettivi. Una sovrapposizione di volume non equivale a collisione del modello reale. `complete` descrive solo il budget del controllo, non la montabilità. Nessun controllo continuo, nessuna verifica di cavi, keepout, corridoi di inserimento, accoppiamento di connettori, resistenza, fissaggi o dissipazione termica. Le geometrie elettroniche sono solo anteprima, non vengono aggiunte agli oggetti CAD stampabili.

**GUI:** Smart Assembly → Posa spaziale 3D oppure Assemblaggio → Electronic & Mechanical Package 3D. La stessa trasformazione è applicata alle mesh e alle tratte locali già pianificate. Porte: centro XYZ e normale trasformata; nessun terminale o connettore inventato. Il caso dimostrativo usa quote sintetiche, non una libreria di componenti verificati.

**API:** `POST /api/placement/pose` con `{project,unit,pose:{pivot:[...],rotation:[...],translation:[...]}}`; `pose:null` rimuove la posa. `POST /api/assembly/preview` restituisce lo studio quando esistono pose attive. Il comando strutturato LLM `{"kind":"set_package_pose","unit":"module:sensor","pose":{"pivot":[25,-12,2.8],"rotation":[90,0,0],"translation":[0,0,20]}}` usa lo stesso servizio, previo normale processo di revisione/approvazione. Nessuna esecuzione di codice LLM.

**Limitazioni importanti:** con una posa attiva la generazione case automatica, il layout/ottimizzatore planare e gli export PCB (anche per singolo carrier) vengono bloccati per non usare coordinate obsolete. Le reti inter-unità sono elencate come da instradare, senza falsi percorsi 3D. I solidi CAD già presenti rimangono invariati e devono essere rivalutati; il telaio e gli appoggi dell'esempio sono manuali, non un sistema di supporto generato automaticamente. Rimuovere tutte le pose per riattivare il flusso planare. Il solo reset non rimuove i solidi CAD manuali. Nessun optimum volumetrico garantito. Limite 32 istanze, 400 pin, 180 connessioni e 160 operazioni booleane di coppie di solidi (budget). La generazione di un case con unità inclinate e il routing fra connettori orientati sono lavori successivi.

## v2.13 — Smart Package Optimizer

Nuovo servizio deterministico per studi spaziali, distinto dall'ottimizzatore planare. Richiede `package_mode=True`, 1–10 unità fisiche (carrier interi o moduli autonomi); restano validi i limiti dell'anteprima spaziale. Non modifica coordinate del layout locale, netlist o CAD fisso. Un membro bloccato blocca tutto il suo carrier. Prova fino a sei orientamenti ortogonali, posizioni di contatto sulle scatole d'ingombro, e tre ordinamenti; il criterio è il volume dell'AABB globale, poi superficie in pianta, poi altezza. Non è un ottimo globale. Può conservare la posa iniziale se già compatibile con limiti e riserva fra unità mobili. Le opzioni di orientamento e impilamento limitano le nuove pose, non le pose già esistenti. Gli ostacoli CAD sono trattati come scatole conservative; il controllo finale usa il servizio spaziale B-rep. Le quote massime si riferiscono all'ingombro dell'assemblaggio, **non** alle dimensioni esterne del case. Rifiuta case preesistenti (rimuovere esplicitamente corpo e coperchio prima di ottimizzare).

```python
proposal = cad.optimize_spatial_package(
    gap=2, max_width=35, max_length=28, max_height=50,
    allow_vertical=True, allow_stack=True
)
print(proposal['before'], proposal['after'], proposal['poses'])
cad.optimize_spatial_package(apply=True, gap=2,
    max_width=35, max_length=28, max_height=50)
parts = cad.generate_spatial_case(clearance=2, wall=2, floor=2, lid=2)
```

`optimize_spatial_package(apply=False, **settings)` restituisce `before`, `after` (width, length, height, volume, footprint), `poses`, `evaluated`, `locked`, `warnings`; non muta il progetto per default. `apply=True` applica la proposta ricalcolata. `generate_spatial_case(**settings)` restituisce due handle CAD e applica la creazione del corpo e del coperchio piano in posa montata. Il case è un involucro statico basato sull'AABB del CAD visibile e degli ingombri ECAD; non ha supporti, aperture, fissaggi o ritenzione. Usa `EnclosureRecipe` con ID stabili e timeline modificabile. Rifiuta sovrapposizioni o controllo incompleto e non sostituisce un case esistente. Ricalcolo non automatico dopo modifiche di pose o dimensioni. Il margine vale rispetto all'ingombro modellato, non ai keepout, cavi o componenti reali non rappresentati. L'elettronica non viene esportata. Il coperchio deve essere orientato nello slicer. Non garantisce l'accesso, la resistenza o la montabilità; non è un contenitore pronto per produzione. L'export PCB e il case planare rimangono bloccati quando le pose 3D sono attive.

GUI: pannello Electronic & Mechanical Package 3D → Calcola proposta compatta / Proponi involucro → riepilogo → Applica proposta. La proposta non cambia lo stato fino all'applicazione; è rifiutata se cambia lo snapshot corrente. API: `POST /api/placement/spatial-optimize` e `/api/placement/spatial-case` con `{project,settings}`. LLM: operazioni strutturate `optimize_spatial_package` e `generate_spatial_case`, entrambe con `settings`, tramite il normale percorso di approvazione. Nessuna esecuzione di Python generato da LLM. Consultare `examples/package-optimizer-demo` per dati sintetici e rendering riproducibili.

## v2.14 — Smart Mounting & Wiring

`cad.preview_spatial_case(**settings)` calcola la proposta senza modificare il progetto; `cad.generate_spatial_case(**settings)` applica la stessa ricetta e restituisce corpo e coperchio. Aprire prima `examples/smart-mounting-demo/before-project.json`.

```python
options = dict(clearance=4, wall=2, floor=2, lid=2,
    floor_supports=True, support_width=2,
    vertical_guides=True, guide_clearance=0.3, guide_height=4,
    port_openings=True, port_clearance=0.4, check_extraction=True,
    cable_paths=[dict(name='Libero', points=[(-19,4,10),(-13,4,10)],
                      diameter=1, clearance=0.2)])
report = cad.preview_spatial_case(**options)
print(report['mounting'])
parts = cad.generate_spatial_case(**options)
```

Tutte le nuove opzioni sono disattivate per default, per compatibilità con v2.13. Gli appoggi sono due risalti integrati dal fondo al limite inferiore dell'ingombro ortogonale; le guide sono risalti ai lati dell'ingombro di unità con asse locale Z orizzontale. Non sono fissaggi certificati e non verificano il contatto con una PCB reale. Gli ingombri inclinati non sono supportati dalle guide. Aperture: porte confermate e non interne, normali orizzontali cardinali e asse verticale locale cardinale; controllo della sezione e del corridoio, margine minimo 0,2 mm dal bordo interno. Nessun accoppiamento fisico dei connettori. Le aperture non supportate/ostruite sono omesse con avviso. `check_extraction` valuta lo sweep conservativo dell'AABB di ciascuna unità lungo +Z, ignorando solo l'unità stessa e il coperchio; non determina sequenza di montaggio o estrazione inclinata.

`cable_paths`: massimo 6 percorsi, 2–16 punti per percorso, XYZ in mm nel riferimento mondo, diametro e margine radiale. Cilindri sui segmenti e sfere sui nodi con raggio diametro/2 + clearance. Collisioni contro ingombri elettronici e CAD, non tra cavi; nessun terminale elettrico, raggio minimo di curvatura, connettore, netlist, instradamento automatico o verifica di permanenza dentro il case. I percorsi e i report non vengono salvati come oggetti CAD o esportati in STL/STEP. `mounting` contiene `supports`, `guides`, `openings`, `extraction`, `cables` e `warnings`. Un percorso ostruito o estrazione ostruita produce avviso, non blocca automaticamente la proposta. Per rigenerare, rimuovere esplicitamente l'involucro precedente; nessuna modifica automatica dopo lo spostamento dei componenti. Limite 500 intersezioni nella verifica di montaggio, 64 porte per lo studio aperture; superare il budget causa rifiuto. Rimangono attivi i blocchi di fabbricazione planare e routing inter-unità.

GUI: pannello SpatialPackagePanel, proposta involucro e conferma esplicita. LLM: comando strutturato `generate_spatial_case` con gli stessi parametri; mai generazione o esecuzione di codice LLM.

## v2.15 — Smart Connector & Cable Routing

Aprire `examples/spatial-connector-demo/before-project.json` prima di eseguire l'esempio locale.

```python
settings = dict(fixed=dict(instance_id='a', name='P'),
                moving=dict(instance_id='b', name='Q'),
                compatibility_confirmed=True, gap=2)
preview = cad.mate_spatial_ports(**settings)
print(preview['moving_after'], preview['poses'])
cad.mate_spatial_ports(apply=True, **settings)
route = dict(name='Cavo 1', start=(-16,0,5), end=(30,0,5),
             diameter=1, clearance=.5)
preview = cad.route_spatial_cable(**route)
print(preview['report'])
cad.route_spatial_cable(apply=True, **route)
parts = cad.generate_spatial_case(clearance=3)
print(cad.package_study()['spatial']['cables'])
```

`mate_spatial_ports`: due riferimenti univoci `{instance_id,name}`, quote porta confermate, compatibilità fisica esplicitamente confermata dall'utente, gap 0–30 mm. Mantiene fissa la prima unità; compone la rotazione rigida della seconda (normali opposte, asse superiore allineato e centri separati del gap lungo la normale fissa). Rifiuta unità coincidenti, bloccate, case già presenti, cavi salvati o sovrapposizioni conservative risultanti. Non genera connettori, non verifica forma, sesso, pin, profondità di innesto o traiettoria, non crea un vincolo permanente e non cambia netlist o porte interne. Impostare esplicitamente le porte interne prima di generare eventuali aperture del case.

`route_spatial_cable`: ricerca A* ortogonale in una griglia di piani derivata dagli AABB dei corpi visibili dilatati di diametro/2 + clearance + 0,001 mm. `start` e `end` sono punti liberi dichiarati in XYZ mondo, non pin o porte; `margin` 1–50 mm (default 5), `diameter` >0–20 mm, `clearance` 0–10 mm. Massimo 60 ostacoli, 150.000 nodi di griglia e 40.000 stati espansi; percorso finale 2–16 punti. Riduce i punti collineari, poi controlla cilindri/sfere B-rep. Non è garantito il percorso ottimo o la scoperta di ogni percorso fisicamente possibile; un AABB di una scatola cava può bloccare la ricerca nella cavità. Eseguire il routing prima del case. Nessun raggio minimo di curvatura, connettori, collisioni cavo-cavo o keepout; nessuna deduzione elettrica.

Entrambi i comandi usano `apply=False` per default; `apply=True` ricalcola e aggiorna il progetto. I percorsi salvati (`Project.spatial_cables`, massimo 6 nomi univoci, `replace=True` per sostituire esplicitamente) sono riferimenti non stampabili in coordinate mondo. `cad.remove_spatial_cable(name)` li rimuove; la posa identità usata per mantenere lo studio spaziale non viene rimossa automaticamente. `cad.package_study()['spatial']['cables']` rivaluta contro elettronica e CAD visibile; report incompleti non sono dichiarati liberi. I punti non seguono automaticamente i terminali quando si spostano i componenti. L'ottimizzazione e il mating rifiutano cavi salvati; rimuoverli prima di riposizionare. Il case include gli ingombri dei cavi salvati e rifiuta sovrapposizioni o controlli incompleti prima/dopo la generazione. I `cable_paths` temporanei di v2.14 restano distinti e non persistenti.

GUI: SpatialPackagePanel, selezione di porte confermate, conferma compatibilità, campi XYZ e diametro, proposta e applicazione esplicita, rimozione percorsi. API `POST /api/placement/spatial-mate` e `/api/placement/spatial-route`, `{project,settings}`; restituiscono progetto proposto e report, senza scrivere il database. LLM: operazioni strutturate `mate_spatial_ports` e `route_spatial_cable` con `settings`, soggette alla consueta approvazione e fingerprint. Mai esecuzione di codice LLM.

## v2.16 — Advanced Wiring & Retention

Aprire `examples/advanced-wiring-demo/before-project.json` e utilizzare lo script `example.py` nella console Python locale. I nuovi parametri sono compatibili con i progetti precedenti: `min_bend_radius=0` conserva il percorso a spigoli vivi; `cable_saddles=False` non aggiunge guide.

```python
route = dict(name='Cavo 1', start=(-16,0,5), end=(30,0,5),
             diameter=1, clearance=.5, min_bend_radius=2)
preview = cad.route_spatial_cable(**route)
print(preview['report'])
cad.route_spatial_cable(apply=True, **route)
options = dict(clearance=3, cable_saddles=True,
               saddle_width=3, saddle_wall=1.5)
print(cad.preview_spatial_case(**options)['mounting'])
parts = cad.generate_spatial_case(**options)
print(cad.package_study()['spatial']['cables'])
```

`min_bend_radius` (0–50 mm) è il raggio dell'asse del cavo dichiarato dall'utente; se positivo deve essere maggiore del raggio fisico del cavo. Non è dedotto dal materiale o dalla guaina. Il motore raccorda ciascun cambio di direzione con un arco circolare tangente di raggio richiesto; rifiuta inversioni a 180° e tratti troppo corti per raccordi non sovrapposti. La lunghezza è analitica (segmenti rettilinei residui e archi). Il report include `centerline` campionata, `min_bend_radius`, `bends`, `sagitta_mm` e `length_mm`; `points` conserva i vertici originali. Visualizzazione tramite corde a intervalli angolari massimi di 15°, controllo mediante capsule maggiorate della sagitta massima, che contiene l'inviluppo ideale del cavo più il margine dichiarato. Anche i `cable_paths` temporanei accettano il nuovo parametro.

A* usa margini conservativi maggiorati del raggio richiesto e ostacoli AABB di ciascun segmento dei percorsi già salvati; prova un itinerario ortogonale, poi verifica i raccordi. Non è un planner completo vincolato alla curvatura: un itinerario candidato può essere rifiutato anche se esistono alternative, in particolare con terminali vicini agli ostacoli. Rimangono i limiti di ricerca della v2.15. I cavi salvati sono verificati reciprocamente tramite distanza minima fra segmenti 3D e somma dei raggi degli inviluppi conservativi. Un risultato negativo indica che non sono state trovate sovrapposizioni di questi inviluppi, non un certificato di montabilità, isolamento, fatica o sicurezza elettrica. La sostituzione esplicita ignora solo il percorso omonimo. Il case viene dimensionato sugli inviluppi raccordati e rifiuta cavi salvati ostruiti o verifiche incomplete. I percorsi temporanei sono verificati anche contro i cavi salvati e fra loro, senza persistenza.

`cable_saddles=True` genera, per ciascun cavo salvato, al massimo una guida aperta a U sul fondo del case, scegliendo un tratto rettilineo orizzontale cardinale con spazio disponibile. `saddle_width` 1–12 mm è la lunghezza lungo il cavo, `saddle_wall` 0,8–5 mm è lo spessore delle due pareti. Il canale lascia l'inviluppo conservativo libero con margine supplementare 0,1 mm; altezza del basamento limitata a 30 mm. Il basamento e le due sponde sono tre lavorazioni additive integrate nella timeline del corpo. Se non esiste spazio, il generatore omette la guida e produce un avviso. `mounting.cable_saddles` elenca i nomi dei percorsi con guida. Nessuna ritenzione verticale o elastica, nessun morsetto chiuso, fascetta o passacavo certificato. Non usare le guide come prova di serraggio.

GUI: SpatialPackagePanel → Raggio minimo / Guide aperte per cavi salvati. LLM: estensione dei comandi strutturati esistenti `route_spatial_cable` e `generate_spatial_case`, stessi parametri e approvazione; mai codice LLM eseguito. Nessun nuovo endpoint. Non sono ancora supportati fasci multipolari, terminali solidali, auto-intersezioni del singolo cavo, proprietà meccaniche della guaina, percorsi dinamici, guide inclinate, ritenzione batterie o rigenerazione permanente del case. I cavi restano riferimenti non stampabili.

## v2.17 — dipendenze spaziali e rigenerazione coordinata

`cad.regenerate_spatial_dependencies(apply=False, plan=..., poses=...)` propone una transazione su una copia del progetto. Con `apply=True` aggiorna progetto e oggetti CAD insieme dopo le verifiche. Se si omette `plan`, viene riutilizzato quello salvato; se si passa un piano, questo sostituisce integralmente il precedente. `poses` è una mappa da chiave dell'unità fisica (`module:ID`, `carrier:NAME`) a `PackagePose` assoluta (pivot, rotation XYZ in gradi, translation XYZ in mm). Non si può modificare esplicitamente la posa di un'unità mobile con genitore nel piano; modificare la radice. I membri bloccati non vengono spostati.

Il piano comprende `mates` (lista di SpatialMateSettings con compatibilità esplicita, riferimenti fixed/moving e gap), `cables` (lista di LinkedCable), `case` (SpatialCaseSettings o null). Un cavo collegato ha `name`, `start`/`end` con `port={instance_id,name}` e `offset` positivo in mm lungo la normale uscente, `diameter`, `clearance`, `min_bend_radius`, `margin`. I terminali sono punti liberi, non spine e non pin elettrici; la connessione dal centro della porta al punto libero non è modellata. Le porte devono essere confermate. La netlist non viene modificata. Il router può rifiutare terminali che ricadono nell'ingombro dilatato.

```python
plan = dict(cables=[dict(name='link',
    start=dict(port=dict(instance_id='a',name='P'),offset=5),
    end=dict(port=dict(instance_id='b',name='Q'),offset=5),
    diameter=1,clearance=.5)],
    case=dict(clearance=3,cable_saddles=True))
preview = cad.regenerate_spatial_dependencies(plan=plan)
cad.regenerate_spatial_dependencies(apply=True,plan=plan)
cad.regenerate_spatial_dependencies(apply=True,
    poses={'module:b':dict(translation=(0,18,0))})
print(cad.package_study()['spatial']['dependencies'])
```

Il servizio ordina topologicamente gli accoppiamenti (un solo genitore per unità mobile), rifiuta cicli, poi calcola cavi e case. I cavi vengono ricercati in sequenza; non esiste un risolutore globale né continuo. Le pose intermedie di un accoppiamento possono essere rifiutate per sovrapposizioni anche se la configurazione finale sarebbe possibile. Il case è rigenerato con ID stabili e le sue quote possono variare. I case non gestiti o i case gestiti modificati manualmente vengono rifiutati, non sovrascritti. Le uscite gestite omesse dal piano sostitutivo sono rimosse; i cavi indipendenti sono conservati. Il piano vuoto rimuove le uscite gestite ma non ripristina le pose precedenti. `case.cable_paths` temporanei non sono ammessi nel piano: usare cavi salvati. L'impronta di stato rende obsoleto il piano dopo modifiche esterne, anche conservative; `package_study` segnala lo stato, non blocca ogni possibile export CAD generico. Il campo `spatial_dependencies` è serializzato nel progetto. La GUI usa l'endpoint `/placement/spatial-dependencies`; l'LLM usa l'operazione strutturata `regenerate_spatial_dependencies`, non esegue Python. La verifica riguarda geometrie statiche, non montaggio fisico, dinamica, sequenze di smontaggio o un grafo generale delle classi CAD.

Esempio riproducibile: `examples/dependency-demo/before-project.json` e `example.py`; `render.py` crea due configurazioni e gli STL/STEP.

## v2.18.0-dev.2 — Advanced CAD

`cad.advanced_cad(body, feature)` applica una lavorazione alla timeline di un corpo parametrico autonomo, tramite il servizio condiviso `MechanicalService`. I riferimenti sono locali al corpo (mm, angoli in gradi). Il comando conserva l'ID del corpo, ricostruisce la scena prima di pubblicare il risultato e non modifica il progetto in caso di errore.

```python
body = cad.parametric(dict(kind='rectangle', width=30, length=20), height=4)
section = dict(plane=dict(origin=(-8,0,0), normal=(0,0,1), x_dir=(1,0,0)),
               profile=dict(kind='circle', radius=1))
cad.advanced_cad(body, dict(kind='pattern_cut', section=section, height=4,
                            mode='linear', vector=(8,0,0), count=3))
print(cad.measure(body))
```

| Feature kind | Parametri specifici |
|---|---|
| `oriented_extrude_add/cut` | `section`, `height` positiva lungo normale |
| `revolve_add/cut` | `section`, `axis_start`, `axis_end`, `angle` (0–360 escluso zero) |
| `loft_add/cut` | `sections` (2–8), `ruled` |
| `sweep_add/cut` | `section`, `path` (2–32 punti XYZ, primo coincidente con origine del piano e primo segmento perpendicolare al profilo); spigoli con transizione right |
| `pattern_add/cut` | `section`, `height`, `mode`, `vector`, `origin`, `count`, `angle_step` |
| `shell` | `thickness` interna positiva, `opening` fra +X/-X/+Y/-Y/+Z/-Z |

Ogni `section` contiene un `profile` rettangolare, circolare o poligonale e un `plane` con `origin`, `normal`, `x_dir` non nullo e ortogonale alla normale. I pattern replicano un utensile estruso esplicito, non una feature precedente arbitraria: `vector` è il passo XYZ per lineare, la direzione dell'asse per circolare, la normale per specchio. `origin` definisce asse/piano; `count` comprende l'originale (2–32; esattamente 2 per specchio). `angle_step` è il passo in gradi; nessun giro duplicato. Ogni copia deve produrre una modifica e conservare un unico solido valido. Lo svuotamento rimuove una sola faccia piana estrema con normale selezionata; geometrie non supportate, ambiguità o offset impossibili vengono rifiutati.

`cad.measure(body, other=None)` restituisce volume mm³, area mm², ingombri assiali e centro in coordinate mondiali, tenendo conto delle trasformazioni e delle booleane. Se si specifica un secondo solido restituisce anche distanza minima non firmata e volume di intersezione; non è un rapporto di tolleranza, contatto o collisione continua. Non sono ancora implementate la misura interattiva GUI e le misure angolari fra entità selezionate. Non è presente un solver generale di sketch, né un riferimento topologico associativo automatico alla faccia. Gli sweep curvilinei (archi/spline) e i pattern di feature arbitrarie sono estensioni future.

Esempi reali: `examples/advanced-cad-demo`, con progetti JSON, STL/STEP e risultati numerici. Il generatore Python usa direttamente i servizi backend; per la console locale usare `example.py`.

## v2.18.0-dev.4 — Sketch vincolati e riferimenti planari

`cad.solve_sketch(points, constraints)` risolve un poligono chiuso (3–32 vertici, fino a 96 vincoli) senza modificare il progetto. Indici da zero: il lato i va dal vertice i al successivo, incluso quello di chiusura. `fix` usa `a,point`; `horizontal/vertical` usano `a`; `length` usa `a,value`; `parallel/perpendicular/equal` usano `a,b` riferiti ai lati; `angle` usa `a,b,value` in gradi orientati da −180 a +180; `distance` usa `a,b,value` riferiti ai vertici. Le quote lineari sono positive in mm. Il rango numerico del Jacobiano stima i gradi di libertà locali; non certifica unicità globale né convergenza di tutti i problemi geometrici. Il solver rifiuta profili degeneri, auto-intersecanti e residui oltre tolleranza. Vincoli ridondanti compatibili sono ammessi.

`cad.update_sketch(body, constraints)` sostituisce l'intero insieme di vincoli del profilo poligonale base di un corpo autonomo, mantenendone l'ID e ricostruendo la scena. Se una lavorazione successiva fallisce, il progetto precedente rimane invariato. Non modifica direttamente ricette, giunzioni o classi gestite. Il comando strutturato equivalente è `sketch_update` con `object_id` e `constraints`.

`cad.advanced_cad(body, feature, face={point,normal,x_dir})` supporta la selezione di una faccia piana per `oriented_extrude_add/cut`; il punto e i vettori sono in coordinate mondiali, `x_dir` facoltativo; omettere il piano della sezione. La normale indica l'esterno: aggiunta verso l'esterno, taglio verso l'interno. Il riferimento usa frazioni dell'ingombro locale e normale, risolte sulla timeline precedente alla lavorazione. Non è un ID topologico permanente; se la faccia manca, si sposta oltre tolleranza o è ambigua, l'operazione fallisce. Non sono supportati archi vincolati e tangenze fra entità indipendenti.

`cad.measure_faces(body, other=None)` restituisce facce piane con centro, normale e area, e angoli tra le normali (0–180°) e tra i piani (0–90°). Gli indici sono temporanei. Non misura angoli di facce curve; il limite è di 10.000 coppie candidate. Endpoint `POST /api/cad/measure/faces`; preview solver `POST /api/cad/sketch/solve`. La verifica browser e SQLModel reale non è ancora eseguita.

Esempio completo: `examples/sketch-constraint-demo/generate.py`, due progetti JSON con lo stesso ID del corpo, esportazioni STEP/STL e rapporto numerico.

## v2.18.0-dev.4 — Sketch vincolati e riferimenti a faccia
`cad.solve_sketch(points, constraints)` risolve un poligono chiuso (3–32 vertici, 96 vincoli al massimo). Indici a/b a partire da zero: lato i va dal vertice i al successivo, incluso quello di chiusura. Tipi: `fix` (point), `horizontal`, `vertical`, `length` (value), `equal`, `parallel`, `perpendicular`, `angle` (gradi orientati, value), `distance` (vertici, value). I vincoli a due entità richiedono b. Restituisce points, degrees_of_freedom, rank, max_residual, fully_constrained. Il rango è locale, non una prova globale. I vincoli possono essere conservati nel profilo `polygon` di `cad.parametric` e nei profili delle sezioni avanzate.

`cad.update_sketch(body, constraints)` sostituisce l'intera lista di vincoli del profilo base poligonale di un corpo autonomo. Risolve dalle coordinate correnti, ricostruisce i solidi prima di applicare; non cambia ID. Non modifica classi, gruppi gestiti, giunzioni o riferimenti preesistenti di lavorazioni speciali su faccia. La rimozione di tutti i vincoli conserva la geometria risolta. Un conflitto o una lavorazione successiva impossibile lascia lo stato precedente in memoria.

`cad.advanced_cad(body, feature, face=None)` accetta opzionalmente una selezione `face` con `point`, `normal` (uscente), `x_dir` opzionale, in coordinate mondiali. Solo `oriented_extrude_add` o `oriented_extrude_cut`, piano della section canonico (omettere `plane`). Il riferimento è risolto sulla geometria immediatamente prima della lavorazione. La sezione è sul piano della faccia; l'estrusione additiva va verso l'esterno, il taglio verso l'interno. La posizione segue le frazioni del bounding box locale; non sono supportate tutte le modifiche topologiche. Il backend rifiuta riferimenti ambigui o mancanti e scale non unitarie al momento della selezione.

`cad.measure_faces(body, other=None)` restituisce facce planari B-rep (centri, normali uscenti, aree), coppie e angoli tra normali 0–180° e tra piani 0–90°. Le facce curve sono escluse. Indici validi solo per la geometria attuale. Nessuna modifica al progetto. Vedi `examples/associative-sketch-demo/example.py` per un esempio completo e gli STEP/STL prodotti.

### Export integrity (v2.18 dev.5)
Trusted backend callers can use `CadService().export(project.cad_objects, ids, "stl", project=project)` or `export_step(project.cad_objects, path, project=project)`. Stale spatial dependencies block export; regenerate explicitly. New managed cases require project context. Legacy object-only exports cannot check provenance.


## v2.18.0-dev.6 — Profili misti

`cad.solve_mixed_sketch(profile)` restituisce entità risolte, `rank`, `degrees_of_freedom`, `max_residual` e `fully_constrained`, senza modificare la scena. `cad.parametric(profile, height=...)` crea un corpo; `cad.update_mixed_sketch(body, profile)` sostituisce il profilo completo di un corpo autonomo, conserva l’ID, ricostruisce i solidi e rifiuta la modifica in caso di errore. È necessario fornire tutti i vincoli da conservare. La conversione di poligoni vincolati richiede prima la rimozione esplicita dei vincoli. Le ricette gestite sono protette.

```python
p = dict(kind='mixed', entities=[
    dict(kind='circle', id='C1', center=(0, 0), radius=3)
], constraints=[
    dict(kind='fix', a=dict(entity='C1', point='center'), point=(0, 0)),
    dict(kind='radius', a='C1', value=5)
])
print(cad.solve_mixed_sketch(p))
body = cad.parametric(p, height=2)
p['constraints'][1]['value'] = 4
body = cad.update_mixed_sketch(body, p)
print(cad.measure(body))
```

Entità: `segment` (`start`, `end`), `arc` (`center`, `radius`, `start_angle`, `sweep` in gradi orientati, non nulli), `circle` (`center`, `radius`). Ogni entità ha un `id` unico. Elenco in ordine lungo il contorno, massimo 24 entità e 72 vincoli. La chiusura fra fine e inizio consecutivi è implicita; un cerchio completo è un profilo autonomo. Riferimenti a punti: `{entity: id, point: 'start'|'end'|'center'}` secondo il tipo.

Vincoli: `fix` (riferimento `a` e `point`), `coincident` (`a`, `b` riferimenti a punti), `tangent` (`a`, `b` ID consecutivi orientati), `radius` (`a` ID arco/cerchio, `value`), `length` (`a` ID segmento, `value`), `horizontal` e `vertical` (`a` ID segmento). Il solver locale non garantisce convergenza o unicità globale; rifiuta residui e geometrie non valide. Niente contorni multipli, fori interni nello stesso sketch, spline, tangenze arbitrarie fra cerchi o torsione/scala superiore del profilo base misto.

API preview: `POST /api/cad/sketch/mixed/solve` con il profilo. Comando strutturato: `{kind: 'mixed_sketch_update', object_id: ..., profile: ...}` attraverso il servizio meccanico; revisione umana prima di applicare proposte AI. Le quote sono in millimetri. Esempio a segmenti e archi: `examples/mixed-sketch-demo/example.py`, con due progetti e STL/STEP reali.

## v2.18.0-dev.7 — Ripetizioni associative della timeline

`cad.pattern_feature(body, source_id, mode='linear', vector=(5,0,0), origin=(0,0,0), count=2, angle_step=90)` restituisce il corpo aggiornato (stesso ID) attraverso `advanced_cad`. `body` è un handle o ID; `source_id` è l'ID stabile di una feature autonoma precedente. Il corpo deve rispettare i guardrail del servizio meccanico. `count` comprende la sorgente (2–32, 96 copie attive al massimo per corpo). `vector` è il passo XYZ in mm per il lineare, la direzione dell'asse per il circolare, la normale per la specchiatura. `origin` è un punto dell'asse/piano in coordinate locali, ignorato in modalità lineare. `angle_step` in gradi per la modalità circolare; le copie non devono completare un giro. Specchio: count=2.

```python
body = cad.parametric(dict(kind='rectangle', width=30, length=20),
                      height=4, features=[dict(kind='hole', id='seed', x=-8, diameter=2)])
body = cad.pattern_feature(body, 'seed', vector=(8,0,0), count=3)
# In una console con il progetto completo, collega la quota della sorgente.
PatternPlate = cad.define_template(body, 'PatternPlate',
    bindings={'diameter':['timeline.features.seed.diameter']})
body = cad.instance(body.id)
body = body.update(diameter=3)
print(cad.measure(body))
```

Il DTO equivalente da passare a `cad.advanced_cad` o al comando strutturato `advanced_cad` è `dict(kind='feature_pattern', source_id='seed', mode='linear', vector=(8,0,0), count=3)`. Si può anche salvare direttamente nella lista ordinata delle feature. I pattern non contengono copie di quote o cache: si ricalcolano alla build. L'originale non viene applicato una seconda volta. Se il delta originale è tagliato dal bordo, la copia ha quella stessa geometria parziale originale; il motore non ricostruisce un utensile completo. Ogni copia deve produrre una variazione di materiale pari all'intero delta, senza intersezioni parziali o disconnessioni.

Sorgenti ammesse: hole, pocket, boss, box/cylinder/prism add/cut, polygon_cut, shaft_bore, fillet, chamfer, oriented_extrude/revolve/loft/sweep add/cut. L'ammissibilità non garantisce la fattibilità della replica; alcune geometrie/posizioni sono respinte. Non sono ammessi pattern annidati, shell, thread, face_* o ID automatici. Prima di disattivare una sorgente, disattivare le ripetizioni; prima di eliminarla rimuovere tutti i pattern che la referenziano. La validità dei riferimenti è verificata dal backend, inclusi quelli di pattern disattivati. Esempi riproducibili in `examples/feature-pattern-demo`.

## v2.18.0-dev.8 — Sketch con contorni interni

`MixedProfile` conserva `entities` come contorno esterno; il campo facoltativo `holes` contiene liste ordinate di entità per i contorni interni. Ogni contorno è una circonferenza autonoma oppure un loop chiuso di segmenti/archi. ID univoci in tutto il profilo, massimo 24 entità complessive, 8 fori, 72 vincoli. Le quote sono mm e gradi. I vincoli usano gli stessi ID, la chiusura implicita e la tangenza consecutiva sono locali al singolo loop. Il solver risolve anche i contorni interni e restituisce `holes` accanto a `entities`; DOF/rank sono locali all'intero sistema. I dati originali non vengono mutati.

```python
p = dict(kind='mixed',
    entities=[dict(kind='circle', id='outer', center=(0,0), radius=10)],
    holes=[[dict(kind='circle', id='left', center=(-4,0), radius=2)],
           [dict(kind='circle', id='right', center=(4,0), radius=2)]],
    constraints=[dict(kind='radius', a='left', value=2),
                 dict(kind='fix', a=dict(entity='left', point='center'), point=(-4,0))])
result = cad.solve_mixed_sketch(p)
body = cad.parametric(p, height=2)
p['constraints'][0]['value'] = 3
body = cad.update_mixed_sketch(body, p)
print(cad.measure(body))
```

`mixed_sketch_update` conserva tutti i loop risolti e ricalcola i solidi prima di restituire la modifica; i guardrail di proprietà esistenti restano attivi. API preview invariata, il campo aggiunto alla risposta è `holes`. Compatibili i vecchi profili senza `holes`. Sono supportate estrusione di base, estrusioni orientate additive/sottrattive, anche face-based, e pattern di utensili estrusi; testata anche replica associativa di un taglio anulare. Non sono supportati loop interni per loft, sweep e rivoluzioni. Non si accettano isole, fori annidati, a contatto o fuori dal contorno; la distanza minima tra bordi è maggiore di 1e-5 mm per questo controllo numerico, non una tolleranza di fabbricazione. L'editor JSON invia e riceve anche `holes`; nessuna nuova interazione grafica certificata. Demo riproducibile: `examples/mixed-holes-demo`.

## v2.18.0-dev.9 — Ancoraggi locali a facce planari

La firma pubblica dei comandi non cambia. Per esempio:

```python
body = cad.parametric(dict(kind="rectangle", width=20, length=10), height=2,
    features=[dict(kind="box_add", x=-5, y=0, z=2, width=4, length=4, height=2)])
cad.advanced_cad(body, dict(kind="oriented_extrude_cut",
    section=dict(profile=dict(kind="circle", radius=.5)), height=2),
    face=dict(point=(-5, 0, 4), normal=(0, 0, 1), x_dir=(1, 0, 0)))
```

Il `face` è un pick in coordinate mondiali; il backend salva il riferimento locale al corpo, con `anchor.version=1`, UV normalizzati sulla faccia, quota piano e impronta nel frame del corpo, tipi di spigoli dei loop. Il resolver usa questi dati sul B-rep della timeline precedente alla lavorazione. Non impostare manualmente gli anchor, non riutilizzarli fra corpi diversi. Se non trova un unico candidato compatibile o il punto non appartiene alla faccia, la build fallisce e richiede riselezione. I riferimenti vecchi senza anchor non vengono aggiornati automaticamente. Anche fastener, aperture, sportelli e accoppiamenti usano il resolver condiviso. Non è un ID topologico universale e non identifica spigoli/vertici. Demo completo in `examples/topological-reference-demo`; la modifica a monte è mostrata su una copia di progetto verificata prima dell'export, non come nuovo comando di modifica atomica. Vedere `VERIFICATION_v2.18-dev.9.md` per criteri e limiti.

## v2.18.0-dev.10 — Compatibilità editor grafico
Nessun nuovo metodo Python. Il profilo prodotto dall’editor usa lo stesso `MixedProfile` con `entities`, `holes`, `constraints` di dev.8. Esempio: caricare `examples/graphical-sketch-demo/profile.json` con `json.load`, poi `cad.solve_mixed_sketch(profile)` e `cad.parametric(profile, height=2)`. Per modificare un corpo autonomo esistente usare `cad.update_mixed_sketch(body, profile)`, che conserva i guardrail del servizio. L’editor generico, a differenza di tale servizio, non certifica la timeline completa.

## v2.18.0-dev.11 — Riparazione esplicita di una faccia

```python
# body è un corpo autonomo; feature_id è l’ID di un’estrusione associativa attiva.
preview = cad.preview_face_rebind(body, feature_id)
# Punto e normale reali sulla geometria precedente alla feature, in XYZ mondo.
body = cad.rebind_face(body, feature_id, dict(point=(3,0,2), normal=(0,0,1)))
```

`preview_face_rebind` restituisce `{meshes, errors}` senza modificare la scena. `rebind_face` conserva ID, profilo, quota e ordine; il nuovo piano dipende dalla faccia scelta e dall’eventuale `x_dir` mondo. Il servizio verifica tutti i solidi prima di applicare la copia alla scena Python. Un errore lascia la scena precedente invariata; se era già una bozza non valida, rimane tale. Non utilizzabile per giunti, sportelli, ricette gestite o corpi scalati. Vedi `FACE_REBIND.md`.


## v2.19.0-dev.1 — Collegamenti fra parametri di istanze

Disponibili sulle istanze delle classi multicomponente (non sulle primitive autonome). Esempio: con la classe `Plate` già definita con quota `m1_width`, creare tre istanze in posizioni separate:

```python
Plate = cad.assembly_class("Plate")
a = Plate(name="A", location=(40, 0, 0))
b = Plate(name="B", location=(80, 0, 0))
c = Plate(name="C", location=(120, 0, 0))
b.link_parameter("m1_width", a, "m1_width", scale=2, offset=1)
c.link_parameter("m1_width", b, "m1_width", scale=0.5)
a.update(m1_width=15)
assert b.parameters["m1_width"] == 31
assert c.parameters["m1_width"] == 15.5
print(b.parameter_links)
c.unlink_parameter("m1_width")  # conserva 15.5; ora la quota è indipendente
```

`link_parameter(parameter, source, source_parameter, *, scale=1, offset=0)` crea e applica il collegamento; `source` è un handle di istanza. `parameter_links` restituisce una copia dei descrittori; `unlink_parameter(parameter)` elimina il link, senza cambiare la quota corrente. La destinazione non può essere scritta direttamente o essere una formula interna; la sorgente può essere derivata. La copia è indipendente e non eredita i link. Prima di scollegare/eliminare un'istanza rimuovere tutti i link entranti e uscenti. Una modifica non valida in una dipendenza annulla l'intero comando in memoria. Fattore/offset sono espliciti, nessuna conversione di unità. Vedere `PARAMETER_LINKS.md` e `../examples/parameter-links-demo/generate.py`.

## v2.19.0-dev.2 — Classi composite
`cad.define_composite(name, children, parameters=None, formulas=None)` restituisce una classe utilizzabile come `cad.assembly_class`. Ogni figlio ha `id`, `template_id`, `values` (costanti), `expressions` (formule sulle quote del genitore), `location={"point":[x,y,z]}`.

```python
Pair = cad.define_composite("Pair", [
    dict(id="left", template_id="Plate", expressions={"m1_width":"width"}),
    dict(id="right", template_id="Plate", expressions={"m1_width":"width"},
         location={"point":["width+4",0,0]})
], parameters={"width":10})
a = Pair(name="A")
a.update(width=15)
```
Richiede una classe Plate già definita. Tutte le parti sono gestite dalla radice; per modificare figli esporre le quote pubbliche. Supportate definizioni composite annidate e generatori esistenti. Per il contratto completo, import, limiti e esempio riproducibile vedere [COMPOSITE_CLASSES.md](COMPOSITE_CLASSES.md).

## v2.19-dev.3 — Versionamento delle classi assembly
`New = Old.revise("New", formulas={...})` crea una definizione separata; i campi sono sostituzioni complete. `Old.compare_revision(New)` restituisce i campi differenti. `obj = obj.migrate(New, **values)` migra esplicitamente e restituisce il nuovo handle; `obj.definition_id` legge l'ID corrente. Conserva valori scrivibili salvo override e ricalcola formule. Non cambiare direttamente quote collegate; struttura e schema devono essere compatibili. Il ritorno `obj = obj.migrate(Old)` conserva le quote correnti, non è un undo storico. Vedere [Class Versioning](CLASS_VERSIONING.md) ed esempio `examples/class-versioning-demo/generate.py`.

## v2.19-dev.4 — Formule fra più istanze
`target.link_formula(parameter, expression, sources)` accetta un dizionario alias → `(istanza, nome_quota)`. Esempio: `c.link_formula('m1_width', 'a + 2*b + 1', {'a': (a, 'm1_width'), 'b': (b, 'm1_width')})`. Si usano `parameter_links` e `unlink_parameter` già esistenti. Quote numeriche, relazioni dirette acicliche e aritmetica limitata; nessun eval o codice arbitrario nella formula. Vedere [Multi-Source Formula Engine](MULTISOURCE_FORMULAS.md) ed esempio `examples/multisource-formula-demo/generate.py`.

## v2.19-dev.5 — Quote CAD/ECAD
Con `link_formula` una sorgente può essere una tupla `(istanza_assembly, nome_quota)` oppure un dizionario `dict(electronic_instance="board", dimension="width")` con ID esistente dell'istanza elettronica. Il componente deve essere marcato `verified`; sono ammesse `width`, `length`, `height`, `pcb_thickness`, quote nominali locali in mm. Esempio: `support.link_formula("m1_width", "pcb + gap", {"pcb": dict(electronic_instance="board", dimension="width"), "gap": (allowance, "m1_width")})`. `cad.electronic_parameter_status()` restituisce lo stato per alias (valore acquisito, corrente, stale, eventuale errore). Dopo una modifica ECAD salvata, `cad.refresh_electronic_parameters()` riacquisisce tutte le sorgenti, rigenera le istanze e restituisce lo stato. Se fallisce, il progetto precedente rimane invariato in memoria. Sorgente mancante, sostituita o non confermata: correggere o scollegare e ridefinire esplicitamente. Non modifica l'elettronica; nessuna conversione automatica di unità, nessuna rigenerazione spaziale implicita. Vedere `ELECTRONIC_PARAMETERS.md` e `examples/electronic-parameter-demo/generate.py`.

## v2.19-dev.6 — transazioni e scatole con flangia
Vedere [PARAMETRIC_TRANSACTIONS.md](PARAMETRIC_TRANSACTIONS.md) per `cad.parametric_transaction(updates, refresh_electronics=False, spatial=None, apply=False, expected_base=None)` e [FLANGED_BOX.md](FLANGED_BOX.md) per `cad.box_closure(style='flange', ...)` e `cad.define_assembly_generator`. Posizioni XY esplicite tramite `flange_holes`, mantenute nella ricetta della classe; parametri scalari aggiornabili nelle istanze.

## v2.19-dev.7 — Formicaio modulare
See [MODULAR_NEST.md](MODULAR_NEST.md) for all parameters, examples, compatibility rules and limits.

```python
cad.modular_nest(width=100, length=64, height=26, chambers=3,
                 opening_width=12, opening_height=8,
                 right_offset=3, right_open=True, layout='assembly')
```

Per riutilizzare una definizione parametrica e accoppiare due moduli:

```python
A = dict(width=100, right_offset=3, right_open=True)
B = dict(width=120, left_offset=-2, left_open=True, chambers=2)
Nest = cad.define_assembly_generator('Formicaio', 'modular_nest', layout='assembly')
offset = cad.nest_mating_offset(A, B)
a = Nest(name='A', **A)
b = Nest(name='B', location=offset, **B)
# Per una modifica che cambia l'innesto, ricalcolare l'offset e riallineare esplicitamente.
```

`nest_mating_offset` verifica due ricette su un piano comune e restituisce una traslazione, non un vincolo di assemblaggio permanente. Verifica le parti in cinque pose di inserimento; non è una prova continua o fisica. Per creare una serie, ripetere il calcolo fra coppie e sommare gli offset; verificare anche gli ingombri dell'intera serie. L'innesto maschio è sul lato +X e femmina sul lato -X; le luci, il collare, il gioco e la profondità di innesto devono coincidere. Le quote inferiori dei due passaggi devono coincidere. Gli offset Y possono differire: il servizio li compensa. I moduli possono avere dimensioni e camere diverse.


## v2.19-dev.8 — Labirinto modulare

Nel wizard **Formicaio modulare** scegli il numero di camere (1–8, subordinato agli ingombri reali), lo spessore delle paratie, e lo schema «Labirinto a passaggi alternati». Imposta la larghezza e altezza dei passaggi e lo sfalsamento Y: il segno determina il lato iniziale. Il segno si alterna a ogni paratia. Il pannello permette anche di impostare direttamente le larghezze nominali delle singole camere in millimetri, oppure di conservare la distribuzione automatica o le frazioni preesistenti. Calcola anteprima, controlla il B-rep e applica. GUI sperimentale, build/browser non verificati.

| Chiave | Significato |
|---|---|
| `chambers` | Numero camere da 1 a 8 |
| `chamber_mode` | `straight` (default legacy) oppure `maze` |
| `maze_offset` | Centro Y del primo passaggio, in mm con segno; gli altri alternano il segno |
| `chamber_widths` | Lista facoltativa di larghezze nominali nette X (mm), esattamente una per camera |
| `chamber_splits` | Alternativa: posizioni frazionarie delle paratie, come nella dev.7 |
| `chamber_wall` | Spessore paratie |
| `passage_width`, `passage_height` | Luce dei passaggi automatici |
| `chamber_passages` | Lista facoltativa di terne [Y, larghezza, altezza] per ciascuna paratia, prevale sugli offset automatici |

Le larghezze nette nominali devono sommare a `width - 2*wall - (chambers-1)*chamber_wall`; almeno 3 mm per camera. Non rappresentano la superficie utile effettiva: guide, collari e bordi del coperchio possono occuparne una parte. Non combinare `chamber_widths` e `chamber_splits`. Le liste rimangono nella ricetta della definizione, non sono quote scalari modificabili con `update()`. In modalità manuale, modificare numero camere o larghezza corpo richiede ridefinire la lista/ricetta. Nel wizard il pulsante di ridistribuzione ricalcola le quote; per modifiche scalari libere in OOP usare la distribuzione automatica. `chamber_mode='maze'` con passaggi individuali richiede comunque che i passaggi consecutivi siano disgiunti in Y con almeno 1 mm tra bordi. Non è un generatore generale di labirinti a grafo: le camere sono disposte in serie e i passaggi si trovano presso il fondo. Larghezze e altezze delle aperture sono indipendenti; le camere condividono la profondità e l'altezza del corpo. L'apertura laterale esterna è una quota distinta.

```python
cad.modular_nest(width=102, length=64, height=26, wall=4, chambers=5,
    chamber_mode='maze', maze_offset=14, chamber_wall=2,
    chamber_widths=[17,15,20,16,18], passage_width=8, passage_height=6,
    opening_width=11, left_offset=3, right_offset=3, screw_count=4,
    right_open=True)
# Per una classe ridimensionabile, omettere la lista di larghezze esatte:
Maze = cad.define_assembly_generator('Maze','modular_nest', width=102,
    length=64, wall=4, chambers=5, chamber_mode='maze',maze_offset=14)
a = Maze(name='A')
a.update(chambers=4, maze_offset=-12)
```

Il backend verifica le aperture su solidi B-rep, rifiuta sovrapposizioni delle aperture consecutive, paratie in conflitto con le guide, quote incompatibili e fori non validi. L'innesto resta quello maschio/femmina opposto in X; l'accoppiamento di due ricette rimane esplicito, campionato su cinque pose, con gli stessi requisiti di compatibilità della dev.7. Nessun riallineamento persistente, rete a T/L, profili organici, idratazione, ventilazione o certificazione anti-fuga. Non usare per animali vivi prima di verifiche fisiche, ventilazione, umidità, materiali e dimensionamento specifici.

## Esempio verificato
`examples/nest-maze-demo/generate.py` genera due moduli, un progetto JSON, risultati e 8 STL + 8 STEP; l'offset di accoppiamento è (111.25, 5, 0) mm. Modulo A: cinque camere da 17, 15, 20, 16, 18 mm, passaggi 8 × 6 mm con centri Y +14, −14, +14, −14; otto fori. Modulo B: 120 × 70 × 26 mm, quattro camere automatiche, passaggi 10 × 6 mm, sfalsamento −15 mm. `render.py` (dipendenze opzionali matplotlib/trimesh/numba) genera immagini dagli STL, inclusa una sezione a Z=5 mm con percorso indicativo sovrapposto. Non rappresenta una simulazione del movimento degli animali.


## v2.19-dev.9 — Modular Nest XY
`cad.modular_nest(chamber_mode="grid", grid_columns=3, grid_rows=2, ...)` accepts `grid_x_splits`, `grid_y_splits`, `grid_edges` and independent side presence/offset/bottom/open values. `cad.nest_mating_offset(a,b,axis="y")` checks Y mating; default remains X. Complete API, examples and limits: [NEST_GRID.md](NEST_GRID.md); example `examples/nest-grid-demo/generate.py`.

## v2.19-dev.10 — Raggi per box, fissaggi e pareti indipendenti
`corner_radius` (0 = squadrato), `inner_corner_radius` (-1 = automatico, altrimenti mm) in `cad.modular_nest`, `cad.box_closure`, `cad.generate_enclosure` e `cad.generate_spatial_case`. `cad.box_portal` espone raggi A/B distinti. Le quote scalari sono aggiornabili per istanza con `update()`; le liste `free_walls`, `lid_holes` e `grid_edges` rimangono parte della definizione. `screw_style='boss'` aggiunge colonnine con `screw_boss_diameter` e `screw_pilot_depth`. `chamber_mode='free'` consente segmenti `[x1,y1,x2,y2,spessore,centro_ingresso_da_inizio,larghezza,altezza]`. Per i dettagli, esempi eseguibili e limiti vedere [ROUNDED_BOXES_AND_NEST_WALLS.md](ROUNDED_BOXES_AND_NEST_WALLS.md) e `examples/rounded-nest-demo/generate.py`.

## v2.19-dev.11 — Pareti curve e ingressi multipli
`cad.modular_nest(chamber_mode="paths", path_walls=[dict(kind="arc", center=(0,0), radius=22,start_angle=-90,sweep=180,thickness=3,entrances=[dict(position=15,width=7,height=5),dict(position=45,width=8,height=6)])], ...)` consente aperture indipendenti misurate lungo la parete. Riuso con `cad.define_assembly_generator`: le liste rimangono nella definizione, le quote scalari (es. `corner_radius`) aggiornabili per istanza. Manuale [CURVED_NEST_WALLS.md](CURVED_NEST_WALLS.md), demo `examples/curved-nest-demo/generate.py`.

## v2.19-dev.12 — Pareti organiche
`cad.modular_nest(chamber_mode="paths", path_walls=[dict(kind="spline", points=[(-25,-20),(-10,20),(10,-20),(25,20)], thickness=3, entrances=[dict(position=16,width=7,height=5)])])`. Quattro punti Bézier, lunghezza campionata; gli ingressi sono quotati dall’inizio. Vedere `ORGANIC_NEST_WALLS.md`; liste nella ricetta, non in update scalare.

## v2.19-dev.13: coperchi incassati e rete di moduli
`cad.modular_nest(lid_mode='recess'|'frame', ...)` e `cad.box_closure(style='recess_adjustable'|'panel_frame', ...)` espongono le quote della doppia battuta, lastra e cornice tramite il medesimo kernel. Le classi generator permettono override scalari per istanza; `frame_holes` e `lid_holes` sono liste della ricetta. `b.mate_nest(a, axis='x'|'y')` collega due istanze di classe modular_nest in posa assembly; `b.release_mate()` scollega mantenendo posizione; aggiornamenti parametrici riallineano la rete. Non è un solver cinematico generale. Per esempi, parametri completi e limitazioni consultare [Chiusure incassate e rete moduli](RECESSED_LIDS_AND_NEST_NETWORK.md).


## v2.19-dev.14 — Pavimenti a livelli differenti
`cad.modular_nest(floor_levels=[dict(center=(0,0),width=20,length=12,rise=4,ramp_side="left",ramp_length=12)], chambers=1, left_enabled=False, right_enabled=False, screw_style="boss", screw_count=0)` genera un rialzo integrale. La lista è nella ricetta di `define_assembly_generator`, non nelle quote scalari di `update()`. Vedere [manuale](NEST_FLOOR_LEVELS.md).

## v2.19-dev.15 — connettori, idratazione e torre
Guide meccaniche laterali rettangolari/a coda di rondine e quattro supporti per impilamento Z con calcolo esplicito della posa e cinque campioni; tunnel sullo stesso lato non combinabile per ora. Cartuccia idratazione removibile. Nuova ricetta `tower_nest` (timeline, API meccanica, classi OOP, Python e wizard sperimentale): ripiani circolari alternati, tubo nominale, coperchio con bocchettone superiore e tappo cieco opzionale. Vedere `docs/MODULAR_CONNECTORS_AND_TOWER.md`. Non confondere impilamento strutturale con comunicazione biologica; nessuna prova anti-fuga. Rete persistente Z, cartucce-porta universali, adattatori torre-box, ventilazione e prove fisiche ancora aperte.

## v2.19-dev.16 — Chiavi doppie removibili
`cad.nest_connector(style="dovetail", width=10, depth=4, flare=2, height=12, clearance=.25)` crea un pezzo; anche `cad.define_assembly_generator("Key", "nest_connector", ...)`. `cad.nest_connector_plan(first, second, axis="x")` restituisce un piano non distruttivo con `offset` e `keys` (quote, posizione, rotazione in radianti) per guide femmina compatibili. Inserimento dal basso, nessun fermo assiale, non persistente. Vedere [manuale](REMOVABLE_NEST_CONNECTORS.md) e `examples/removable-key-demo/generate.py`.

## v2.19-dev.17 — Quick Connect & General Joint Library
Profili di guida condivisi (rettangolare/coda di rondine), comando generico `joint_key` e alias legacy, chiavi estraibili dall’alto con presa e cava cieca per coperchi pieni, maschio/femmina integrati anche nell’ordine inverso. Nuove opzioni wizard e Python. Piano esplicito X/Y, non rete persistente. 47 test aggregati conclusi (10 nuovi), 11 finali dedicati incluso progetto storico; non sommare sessioni. 8 STEP/8 STL dimostrativi, intersezione massima 0 mm³. Limiti: nessun fermo anti-estrazione, cartuccia-porta universale, applicazione automatica delle sedi su facce generiche o accesso superiore con cornice. SQLModel reale e build SvelteKit non verificati. Vedere `GENERAL_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.md` e `NEXT_PHASES_v2.19-dev.17.md`.


## v2.19-dev.17.1 — Retained Universal Joints
Chiavi estraibili dall’alto anche con coperchi incassati a filo e cornici, senza tagliare il pannello intermedio. Fermo opzionale a vite: quattro fori passanti nella presa, due fori coperchio e due piloti per host; ferramenta non modellata. `box_closure` supporta `side_rails` per `panel_frame` e `recess_adjustable` tramite lo stesso generatore usato dai formicai. Profili integrati conservati; piano esplicito solo per formicai, non nuova rete persistente. Wizard sperimentale; liste nella ricetta. Vedere `RETAINED_RAIL_JOINTS.md`, `VERIFICATION_v2.19-dev.17.1.md` e `NEXT_PHASES_v2.19-dev.17.1.md`. Cartucce-porta e tappi universali, blocco senza attrezzi, sedi su facce arbitrarie e case ECAD ancora aperti.

### Cartuccia-porta universale (dev.17.2)
`cad.door_cartridge(variant="open", opening_width=12, opening_length=10)` genera telaio, inserto e perno. `cad.define_assembly_generator("Porta", "door_cartridge", variant="blind")` definisce una classe riutilizzabile. Vedere [parametri e montaggio](UNIVERSAL_DOOR_CARTRIDGE.md). L’asse normale locale è Z, lo scorrimento è Y; la ricetta non modifica il corpo ospite. Il perno blocca lo scorrimento ma non è trattenuto verticalmente.

## Cartuccia montata su faccia (dev.17.3)
`cad.face_cartridge(body, point=(50,0,26), normal=(1,0,0), x_dir=(0,1,0), wall_depth=4, recess_depth=1, variant="open")` genera apertura, sede e piloti su una faccia piana autonoma, e tre parti dipendenti. Quote e varianti si aggiornano con `cad.update_face_feature(body, feature_id, variant="blind")`; rimozione con `cad.remove_face_feature`. Consultare [manuale](MOUNTED_DOOR_CARTRIDGE.md) per prerequisiti e limiti.


## Perno a baionetta (dev.17.4)

`cad.door_cartridge(pin_lock="bayonet", pin_lug=1)` o `cad.face_cartridge(body, point=..., normal=..., pin_lock="bayonet")`. Vedere [manuale](QUICK_LOCK_BAYONET.md).

## Quick Lock — completamento dev.17.4
Vedere [manuale completo](QUICK_LOCK_COMPLETION.md). `door_cartridge` e `face_cartridge` supportano `pin_lock="bayonet_guarded"`, `pin_unlock_stroke`, `pin_captive`; `box_closure` e `modular_nest` supportano `side_cartridges`; `joint_key` e `nest_connector_plan` supportano `retainer_mode="bayonet"`, `retainer_lug`, `retainer_cover`. Le precedenti ricette mantengono i default. Un perno protetto non ritorna automaticamente alla quota bloccata; il ponte necessita ferramenta.

## dev.18 — Universal XYZ Connections
Per aperture circolari nelle ricette `box_closure` / `modular_nest`, passare `vertical_ports=[dict(face='upper',x=12,y=0,diameter=14)]` oppure `face='lower'`; usare `layout='assembly'`. `cad.tube_adapter(lower_diameter=14,upper_diameter=16,bore=9,lower_insert=2,upper_insert=2,bridge_height=5,clearance=.25)` crea il raccordo a doppio innesto. Disponibile anche con `cad.define_assembly_generator('Raccordo','tube_adapter',...)`. Il metodo `cad.vertical_connection_plan(lower,upper,adapter,lower_index=0,upper_index=0)` accetta ricette complete e restituisce offset relativi e posizione del raccordo; è una verifica esplicita, non un mate persistente. La torre supporta `bottom_port`, `bottom_port_diameter`, `bottom_port_x`, `bottom_port_y`, `top_port_y`, `top_plug`. Esempi eseguibili e tutti i parametri in [UNIVERSAL_XYZ_CONNECTIONS.md](UNIVERSAL_XYZ_CONNECTIONS.md). Nessuna garanzia di tenuta/resistenza o uso con animali.


## dev.19 — Organic 3D Nest
La ricetta `tower_nest` supporta `core_style="organic"`, `organic_chambers`, `chamber_rounding`, `passage_twist`, `side_ports`. Liste nella definizione classe; vedere [manuale](ORGANIC_3D_NEST.md).


## dev.20 — Modular Outworld
`cad.modular_outworld(...)` e `cad.define_assembly_generator('Arena','modular_outworld',...)` generano 7 componenti con guide, cornice e sportello. `cad.side_rail_connection_plan(first,second,axis='x')` calcola la posa meccanica esplicita di guide complementari dal basso; `cad.vertical_connection_plan` accetta anche l'arena. Vedere [manuale](MODULAR_OUTWORLD.md). Liste nella ricetta della classe.

## dev.21 — Ventilation, Hydration & Sensors
# dev.21 — Ventilation, Hydration & Sensors

Millimetri. Tre generatori indipendenti, basati sulla timeline CAD comune, disponibili dal comando meccanico, da Python e dalla definizione di classi OOP. Il wizard contiene i campi numerici (GUI non verificata nel browser). Non richiedono un formicaio specifico. Il montaggio sull'ospite rimane esplicito, salvo le feritoie dell'arena.

## Griglia `vent_grille`
- `width`, `length`, `thickness`, `rim`: ingombro, spessore e bordo.
- `slot_count`, `slot_width`: numero e larghezza delle feritoie rettangolari; lunghezza utile = length − 2 rim; passo uniforme, con nervatura minima 0,8 mm.
- `mesh_depth` (0 disattiva lo scasso), `mesh_overlap`: battuta superiore rettangolare per la rete. Dimensione nominale rete: (width − 2 rim + 2 mesh_overlap) × (length − 2 rim + 2 mesh_overlap). La rete non viene generata, né il suo fermo.
- `mount_diameter`: quattro fori angolari passanti, 0 disattiva. Materiale residuo minimo 0,8 mm nei controlli dimensionali; non è garanzia di resistenza.
- Default: 50 × 30 × 4, 8 feritoie 2 × 12, area geometrica 192 mm², scasso 1 mm, rete nominale 35 × 15 mm. Area effettiva dopo la rete e portata non calcolate.

## Portaprovetta `test_tube_holder`
- `tube_diameter` (diametro esterno misurato), `clearance` (radiale), `wall`, `height`, `base_thickness`, `flange_margin`, `outlet_diameter` (0 chiude l'uscita), `mount_diameter` (0 disattiva i quattro fori).
- Sede = tube_diameter + 2 clearance. Il collare è solidale alla flangia e la provetta si appoggia sulla battuta inferiore.
- Default: provetta Ø16, sede Ø16,5, uscita Ø8, altezza 24, flangia 39,5 × 39,5, fondo 4.
- Non è un serbatoio stagno o dosatore: provetta, materiale assorbente, ritenzione, eventuali guarnizioni e controllo delle perdite sono a carico del montaggio. Il serbatoio removibile della dev.15 resta disponibile; non è stato modificato.

## Cornice `sensor_bezel`
- `device_width`, `device_length`: ingombro rettangolare nominale del dispositivo, non della sola area visibile.
- `window_width`, `window_length`: luce visibile; `thickness`, `seat_depth`, `clearance`, `rim`, `mount_diameter`.
- Scasso dal retro (Z=0); finestra passante; appoggio frontale residuo. Default: dispositivo 45 × 26, sede 45,5 × 26,5, finestra 36 × 18, spessore cornice 6, scasso 3.
- Non include il dispositivo, la ritenzione posteriore, i connettori o il routing cavo. Il foro ospite e i piloti devono essere realizzati separatamente. Non implica misura o regolazione di temperatura/umidità.

## Ventilazione integrata `modular_outworld`
`vent_count` (0 default compatibile), `vent_width`, `vent_length`, `vent_pitch`, `vent_x`, `vent_y` definiscono una serie di feritoie nel solo sportello. Interasse minimo = larghezza + 0,8 mm per più fori. Controlli su luce utile, presa e attacchi superiori. Non include rete o ritenzione della rete sullo sportello.

```python
G = cad.define_assembly_generator('Griglia', 'vent_grille', slot_count=8)
g = G(name='Ventilazione')
g.update(slot_count=6)
cad.test_tube_holder(tube_diameter=16, outlet_diameter=8)
cad.sensor_bezel(device_width=45, device_length=26, window_width=36, window_length=18)
cad.modular_outworld(vent_count=8, vent_width=1, vent_length=15, vent_pitch=3)
```

Le tre parti autonome sono orientate sul piano XY, la sede provetta in +Z. Evitare di montarle tutte all'origine nello stesso progetto: posizionare separatamente. Esempi con pose distinte in `examples/accessories-demo`.

Non utilizzare con animali vivi prima di verifiche fisiche di tenuta, ritenzione, anti-fuga, materiali e condizioni ambientali specifiche. Nessuna certificazione di stampa o prestazioni fluidiche/termiche.


# Persistent XYZ Assembly Engine — v2.19.0-dev.22

Unità: mm. Le connessioni sono geometriche, non un modello di resistenza, tenuta o dinamica. Il motore conserva un albero di traslazioni; non è un solver generale di orientamenti o vincoli multipli.

## API Python e classi

| Metodo sul figlio | Genitore | Risultato |
|---|---|---|
| `child.mate_nest(parent, axis='x')` | formicaio | innesto legacy, compatibile con i progetti precedenti |
| `child.mate_rail(parent, axis='x')` | box/formicaio/arena con guide complementari | posa relativa lungo X o Y, inserimento campionato |
| `child.mate_key(parent, axis='x')` | formicaio con guide femmina corrispondenti | chiavi separate e relative parti di ritenzione generate dal planner esistente |
| `child.mate_vertical(parent, adapter, lower_index=0, upper_index=0)` | box/formicaio/arena/torre | raccordo passante superiore → inferiore, lungo +Z; indici da 0 tra i porti della singola faccia |
| `child.release_mate()` | — | rimuove il vincolo e i raccordi/chiavi gestiti, mantiene la posa corrente del figlio |

Le guide integrate devono essere complementari, dal basso, senza fermi superiori nel planner `rail`. Il planner `key` è per ora limitato ai formicai; riusa il planner delle chiavi delle precedenti release. I raccordi verticali sono rigidi e non portanti. La torre inferiore deve avere `top_plug=False` e bocchettone attivo. Il figlio torre deve avere `bottom_port=True`. Gli indici selezionano gli attacchi in ordine di lista: non riordinare gli attacchi già collegati senza verificare la destinazione. Diametri, giochi e quote del raccordo sono dichiarati esplicitamente; non sono automaticamente dedotti o modificati in caso di cambio di diametro. Per cambiare la specifica del raccordo, scollega e ricrea la relazione. Una copia della classe/istanza non copia le relazioni o i raccordi gestiti.

```python
rail = dict(style='dovetail', width=10, depth=4, flare=2, height=12, z=3)
Box = cad.define_assembly_generator(
    'ModuloBox', 'box_closure', width=100, length=80, height=30,
    wall=8, floor=3, lid=3, style='recess_adjustable', layout='assembly',
    vertical_ports=[dict(face='upper', x=12, y=0, diameter=14)],
    side_rails=[dict(rail, side='right', role='male')])
Arena = cad.define_assembly_generator(
    'ModuloArena', 'modular_outworld', width=120, length=100,
    side_rails=[dict(rail, side='left', role='female')], vent_count=8)
Tower = cad.define_assembly_generator(
    'ModuloTorre', 'tower_nest', bottom_port=True, top_plug=False, levels=7)
a = Box(name='A')
b = Arena(name='B', location=(300, 0, 0))
c = Tower(name='C', location=(600, 0, 0))
b.mate_rail(a)
c.mate_vertical(a, dict(lower_diameter=14, upper_diameter=10, bore=7,
                       lower_insert=2, upper_insert=2, bridge_height=5))
a.update(width=110, height=38,
         vertical_ports=[dict(face='upper', x=16, y=0, diameter=14)])
print(b.location, c.location) # (115.25, 0, 0), (-8, 0, 43)
```

Il progetto prima/dopo e lo script completo con export STEP/STL si trovano in `examples/persistent-xyz-demo`. I file STL sono in posa assemblata, non già organizzati per stampa.

## Liste indipendenti

I valori delle classi generator ora includono le liste JSON della ricetta, incluse liste vuote e valori null previsti dal modello. Per un'istanza legacy con soli scalari, i valori mancanti derivano dalla definizione; `parameters` mostra i default effettivi. Una lista passata in `.update(...)`, nel costruttore o in `.copy(...)` sostituisce la lista completa, senza modificare la classe o altre istanze. Le liste possono essere sostituite anche nelle transazioni parametriche. Ogni generatore applica i propri limiti e validatori (camere, guide, scassi, viti, ecc.). Le formule, gli ancoraggi aritmetici e i link tra quote rimangono numerici; non indicizzano liste. Gli ID delle parti sono derivati da ruolo e ordine: conservazione in caso di quote modificate a struttura invariata; riordinare parti omonime o cambiare cardinalità non fornisce identità semantica stabile.

```python
b2 = Box(name='Altro', location=(500,0,0),
         vertical_ports=[dict(face='upper',x=-20,y=5,diameter=14)])
b2.update(vertical_ports=[dict(face='upper',x=-15,y=10,diameter=14)])
```

## Comandi strutturati e GUI

`assembly_module_mate` accetta `instance`, `parent`, `mode` (`rail`, `key`, `vertical`), `axis` (`x`/`y` per le guide, `z` per verticale), `adapter` (solo Z), `lower_index`, `upper_index` (solo Z). L'API usa il servizio AssemblyClassService tramite TemplateService, come Python e le operazioni LLM. `assembly_anchor_release` libera anche le nuove relazioni. Il pannello Punti di aggancio contiene il comando XYZ, indici e JSON del raccordo; l'editor delle classi offre campi JSON per liste. GUI non verificata nel browser, build SvelteKit non disponibile.

## Architettura e integrità

- `domain/assembly_classes.py`: ModuleMate separato da NestMate e PointMate legacy. Firma della ricetta per riconoscere incoerenze, offset nominali, proprietà dei componenti gestiti, indici di porta. La firma è un controllo di coerenza, non una firma crittografica di autenticità.
- `services/assembly_classes.py`: verifica impronte dei membri, ricalcolo parent-first dopo propagazione dei parametri, riuso dei planner `rail_joints`, `nest_connector` e `xyz_ports`. Le parti gestite appartengono al figlio e hanno UUID deterministici, derivati dall'istanza e dal ruolo/indice. Vengono ricreate se cambia la ricetta, eliminate al rilascio, traslate assieme al figlio quando si sposta l'intera rete. Copia indipendente e migrazioni: non propagano implicitamente il vincolo; scollegare il figlio prima di migrare classe.
- `domain/models.py`: controllo in ricarica di ricette, posa nominale, presenza e posizione delle parti gestite, porte occupate e cicli. La ricarica non ripete gli sweep B-rep; la verifica completa avviene quando si crea/modifica la relazione.
- Limite 12 istanze collegate complessivamente e 400 oggetti CAD nel progetto. Una connessione in entrata per istanza, una per lato laterale o indice porta Z. Non sono supportati cicli, vincoli multipli, pose ruotate arbitrarie, orientamento automatico, aggiornamento live continuo, né collisioni con tutti gli oggetti indipendenti durante il montaggio. Il controllo finale include tutte le parti delle istanze partecipanti; il percorso d'inserimento è campionato per le singole coppie, non per l'intera sequenza di montaggio.
- Rollback in memoria in caso di incompatibilità geometrica o schema non valido. Non equivale a transazione database certificata. SQLModel reale, build completa, HTTP/browser, sicurezza e prove fisiche ancora da verificare.

## Dev.23 — fissaggi universali
Vedere [manuale](UNIVERSAL_FASTENERS_CLOSURES.md) per `cad.gasket_flange`, `cad.port_plug`, `cad.retaining_frame`, `cad.fastener(style="countersink")` e `cad.face_fastener` sulle facce piane autonome. I tre generatori sono disponibili in `define_assembly_generator`.

## dev.23.1 — Chiusure integrate
Vedere [Integrated Closures](INTEGRATED_CLOSURES.md) per parametri `seal_*`, `lid_countersink_*`, `vertical_ports[].plugged`, `retainer_thickness`, esempi OOP e case ECAD.


## v2.20-dev.1 — ERC e ricette multi-basetta
Per ora API Python a livello di servizio (`ERCService.check(project)` e `PrototypeService.check(project, recipe)`), non nuovi metodi della console `cad`. Vedere [manuale](PROTOTYPING_ERC.md) ed esempio `examples/prototyping-demo/example.py`.

## v2.20-dev.2 — Posizionamento elettronico su basette
Usare PrototypeRecipe e PrototypeService.check con `mounts` e `anchor_pin`; coordinate reali opzionali x_positions/y_positions, rotazioni, lato inferiore e ingombri nominali. Esempio riproducibile e parametri in [PHYSICAL_ELECTRONICS_DESIGNER.md](PHYSICAL_ELECTRONICS_DESIGNER.md). PCB: Project.layout.min_annular_ring e min_drill_clearance.

## v2.20-dev.3 — proposta di cablaggio multi-basetta

```python
from forma.services.prototype_routing import route_prototype
from forma.domain.prototyping import PrototypeRoutingOptions, PrototypeRecipe
plan = route_prototype(project, recipe, PrototypeRoutingOptions(max_wire_length=250, suggest_strip_cuts=False))
print(plan['status'], plan['added'], plan['cuts_added'])
# Accettazione esplicita, dopo revisione:
if plan['status'] == 'complete':
    proposed = PrototypeRecipe.model_validate(plan['recipe'])
```
Nessuna modifica della netlist o ricetta sorgente. Vedi `HYBRID_ELECTRONICS_ROUTING.md`; geometria e continuità sono nominali, non simulazione o istruzioni fisiche.

## Routing e approvazione dev.3.1
Usare route_prototype e approve_prototype del servizio forma.services.prototype_routing. Vedere ROUTING_APPROVAL.md.

## dev.3.2 — Assemblaggi elettronici ibridi
API Python di servizio: `HybridRecipe`, `check_hybrid`, `route_hybrid`, `approve_hybrid`. Vedi [manuale](HYBRID_ELECTRONICS.md) e `examples/hybrid-electronics-demo`. Non ancora metodi cad della console.

## dev.3.3 — Cablaggio spaziale ibrido
`from forma.services.hybrid_spatial import plan_spatial, apply_spatial_case`; impostazioni `HybridSpatialSettings`, ricalcolo e approvazione esplicita. Esempio e parametri in [HYBRID_SPATIAL_WIRING.md](HYBRID_SPATIAL_WIRING.md). API di servizio, nessun nuovo metodo cad.

## dev.4.1 — Manufacturing & SPICE
API Python dei servizi `production_report`, `export_production`, `simulate_dc`; ricette esplicite, non nuovi metodi della console cad. Vedi [manuale](MANUFACTURING_DC.md).

## dev.4.2
Servizi `simulate_spice`, `export_spice` (SpiceRecipe), `run_ngspice` opzionale solo locale, `TripoMCP` con sessione autorizzata. Manuali SPICE_RLC.md e TRIPO_STUDIO_MCP.md.

## v2.21-dev.1
OrganicArchive(root).add(project_id,data,name=...,mm_per_unit=...,source=...,stage=...,parent_id=...) e read(project_id,id); GLB strutturale, non solido CAD. Per provider MCP autorizzato usare `python -m forma.services.tripo_local`. Dettagli nel manuale TRIPO_ORGANIC_INTEGRATION.md.

## v2.21-dev.2 — segmentazione organica locale
`segment_glb(data, SegmentOptions(method="geodesic",regions=5))` ritorna bytes GLB e report. `isolate_part(data,node_id)` ritorna GLB singola parte e nome; `describe_parts` lista parti. Vedi [manuale](MESH_SEGMENTATION_TEXTURES.md).

### Taglio planare e chiusura mesh organiche (dev.2.1)

Usare `forma.services.mesh_editing` (`analyze_glb`, `CutPlane`, `cut_glb`, `repair_glb`). Piano normalizzato in coordinate locali, cap neutro, UV interpolati, originali immutati. Vedi [manuale](MESH_PLANAR_EDITING.md).


### v2.21-dev.3 — rigid rigging
`forma.services.mesh_rigging`: `suggest_rig`, `pose_rig`, `inspect_rig`; ricetta hash-bound, pivot in coordinate scena GLB, gerarchia rigida, materiali/UV invariati. Vedi `docs/MESH_RIGGING.md`. Non confondere skinning remoto, cinematica locale e giunto CAD fisico.

## v2.21-dev.5
Guscio organico locale `mesh_shell.shell_glb` conserva GLB esterno e genera cavità voxel conservativa; non certifica spessori. Griglia CAD `face_grid` su faccia piana B-rep con parametri pattern, pitch, web, border, depth, angle; passa per MechanicalService e timeline, preview e approvazione, `cad.face_grid` e update/remove. Vedi docs/ORGANIC_SHELL_DESIGNER.md; griglia conformale e reticoli volumetrici residui.

### Griglie avanzate (v2.21-dev.5.1)
`cad.face_grid(body, point=(0,0,3), normal=(0,0,1), pattern="voronoi", pitch=10, pitch_right=7, web=1.6, border=3, depth=3, protect_radius=4, protect_x=12, seed=17)`. Modificare con `cad.update_face_feature`. Per GLB statico cavo usare `forma.services.mesh_grid.grid_glb(data, mm_per_unit, MeshGridOptions(...))`. Vedere [manuale](ADVANCED_SURFACE_GRID.md) per frame, limiti e texture.

## v2.21-dev.7.1 — fluidica avanzata
Servizio Python `forma.services.fluidic_advanced`: `BendRecipe`, `build_bent_tube`, `ReducerRecipe`, `build_reducer`, `OpenChannelRecipe`, `open_channel_glb`, export ZIP. Ricette in mm locali, non sono nuove primitive della console. Esempi e limiti in [ADVANCED_FLUIDIC_DESIGNER.md](ADVANCED_FLUIDIC_DESIGNER.md).

## Organic Enclosure (dev.8)
Per creare un vano per la ricetta HybridRecipe e solidi CAD selezionati: `forma.services.organic_enclosure` (`OrganicEnclosureRequest`, `EnclosurePlacement`, `study_enclosure`, `preview_enclosure`, `apply_enclosure`, `export_enclosure`). Il flusso richiede scala mm/unità, revisione dell’esito e `snapshot`, `confirmed=True`. Vedi [manuale](ORGANIC_ENCLOSURE_DESIGNER.md).

## Mechanical Mounting Designer (dev.8.1)
`forma.cad.organic_mounting`: `CartridgeRecipe`, `MountPost`, `build_cartridge`, `export_cartridge`, `check_enclosure_fit`. `forma.services.organic_mounting`: `MountingRequest`, `MountingAnchor`, `study_mounting`, `preview_mounting`, `apply_mounting`, `export_mounting`; scala mm/unità e snapshot espliciti. Vedere [manuale](MECHANICAL_MOUNTING_DESIGNER.md).

## Chiusure organiche e fermapannelli
`forma.services.organic_closure` (ClosureRequest, ClosureSeat, study_closure, preview_closure, apply_closure, export_closure); `forma.cad.panel_retention` (PanelRetentionRecipe, build_retained_panel, export_retained_panel). Vedi [manuale](ORGANIC_CLOSURE_DESIGNER.md).

## v2.21-dev.8.3 — cerniera ancorata
`forma.services.organic_hinge`: `AnchoredHingeRequest`, `ClosureBridgeSpec`, `study_hinge_attachment`, `preview_hinge_attachment`, `export_hinge_attachment`. Vedi [manuale](ORGANIC_HINGE_ATTACHMENT.md) per fianco +X, millimetri locali, split, approvazione e limiti.

## Organic Seal & Insert (dev.8.4)
`SealRequest`, `study_seal`, `preview_seal`, `export_seal` in `forma.services.organic_seal`; `InsertRecipe`, `study_insert`, `preview_insert`, `export_insert` in `forma.services.organic_insert`. Vedi [manuale](ORGANIC_SEAL_INSERT_DESIGNER.md).

## Organic Ports (dev.8.5)
`forma.services.organic_ports`: PortRequest, PortSpec, study_ports, preview_ports, export_ports. Coordinate locali mesh in mm; partire da sorgente piena e SealRequest senza canale sigillato. Raccordi non trattenuti; consultare [manuale](ORGANIC_PORTS_DESIGNER.md).

## Organic Fastening (dev.8.6)
`PortRequest.fastening` opzionale (`PortFastening`); `SealRequest.closure_seats` opzionale (`ClosureSeat`). `study_ports`, `preview_ports`, `export_ports` e funzioni Seal mantengono le firme. Vedi [manuale](ORGANIC_FASTENING_DESIGNER.md).

## Organic Insert & Access (dev.8.7)
`InsertRecipe.anchors` opzionale (`InsertAnchors`); `organic_access.AccessRecipe`, `study_access`, `preview_access`, `export_access`. Ricette in mm locali, sportello su apertura esistente. Vedi [manuale](ORGANIC_INSERT_ACCESS_DESIGNER.md).

## v2.21-dev.8.8 — Organic Combined Assembly
`AnchoredHingeRequest` accetta `gasket`, `ports`, `port_fastening` opzionali. Stesso flusso `study_hinge_attachment`, `preview_hinge_attachment`, `export_hinge_attachment` e conferma snapshot. [Manuale](ORGANIC_COMBINED_ASSEMBLY.md).

## Reticoli TPMS (dev.9)
`forma.services.mesh_lattice`: `LatticeOptions`, `SolidZone`, `lattice_glb`, `export_lattice`. Coordinate locali mm, volume rimosso e sorgente invariata; vedi [manuale](TPMS_LATTICE_DESIGNER.md).

## Lattice Manufacturing (dev.9.1)
`LatticeOptions.target_removed_fraction`, `target_tolerance`, `drains`, `require_all_drained`; `lattice_glb` e `export_lattice` precedenti restituiscono rapporto esteso e kit con 3MF. Vedi [manuale](LATTICE_MANUFACTURING.md).

## Manufacturing Analysis (dev.9.2)
`forma.services.mesh_lattice.AutoDrain` estende LatticeOptions; `forma.services.manufacturing_analysis.AnalysisOptions` e `analyze_manufacturing` analizzano GLB in millimetri locali senza modificarli. [Manuale](MANUFACTURING_ANALYSIS.md).

## Manufacturing Optimization dev.9.3
`LatticeOptions.reinforcements`, `final_target_removed_fraction`, `drain_probe_diameter_mm`; `forma.services.manufacturing_optimization.PrintJobOptions`, `prepare_print_job`, `export_print_job`. Vedi [manuale](MANUFACTURING_OPTIMIZATION.md) per esempi e limiti.

## v2.22-dev.1 — Unified AI Designer
`forma.services.unified_designer.UnifiedDesigner` espone prepare/bind/generate/review/preview_mesh/execute con modelli Pydantic e invoca motori esistenti. Il coordinatore NON esegue Python da output AI; i comandi della Python Console rimangono separati. Esempi in [UNIFIED_AI_DESIGNER.md](UNIFIED_AI_DESIGNER.md).

## Unified AI Workflow (dev.2)
`forma.services.unified_workflow`: `WorkflowPlan`, `WorkflowStep`, `WorkflowRequest`, `WorkflowPreview`, `WorkflowExport`, `UnifiedWorkflow`. Ricalcolo e review del prefisso, approvazioni nodo per nodo, export esplicito senza pubblicazione. Esempio in `examples/unified-workflow-demo/generate.py`, [manuale](UNIFIED_AI_WORKFLOW.md).

## Unified Multimodal Evidence (dev.3)
`EvidenceSelection`, `EvidenceRequest`, `collect`, `MultimodalWorkflow.prepare/generate`, `tripo_handoff`, `read_handoff`. Vedi [manuale](UNIFIED_MULTIMODAL_EVIDENCE.md); nessun upload automatico.

## v2.22-dev.4 — workflow persistente
`forma.services.workflow_store.WorkflowStore(path)`, `CheckpointSave`, `CheckpointAction`; `save`, `get`, `list`, `resume`, `select`, `publish`. Il coordinatore usa `UnifiedWorkflow.checkpoint` e `export_selected`. Nessun provider durante la ripresa. [Manuale](UNIFIED_PERSISTENT_WORKFLOW.md).

## v2.23-dev.8 — aperture guidate
`forma.services.mesh_grid.SurfaceOpeningOptions`, `opening_glb(data, mm_per_unit, options)`, azione Unified `surface_opening`, source-preview e binding hash/scala come per le griglie. Vedi [manuale](GUIDED_OPENINGS.md).
