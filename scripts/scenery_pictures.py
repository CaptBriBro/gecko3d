"""Pictures of the scenery pieces for the palettes of the studio (frontend/src/lib/assets/scenery/<id>.webp).

    cd frontend && npx tsc -p tests/tsconfig.workflow-graph.json
    cd ../backend && .venv/bin/python ../scripts/scenery_pictures.py [id ...]

Run it again after adding or changing a piece; without names it makes all the pictures.
"""
import json
import math
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'frontend/src/lib/assets/scenery'
SIZE = (208, 160)
PALETTE = """const F=require('./.test-build-graph/editor/sceneryFields.js');
let s='';process.stdin.on('data',d=>s+=d).on('end',()=>console.log(JSON.stringify(F.sceneryPalette(JSON.parse(s)).flatMap(g=>g.items).map(i=>[i.id,i.command]))))"""


def palette():
    """The same list the user sees."""
    from forma.cad.scenery import catalog
    out = subprocess.run(['node', '-e', PALETTE], cwd=ROOT / 'frontend', input=json.dumps(catalog()), capture_output=True, text=True, check=True).stdout
    return list({i: (i, c) for i, c in json.loads(out)}.values())


def triangles(part):
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    s = part['_shape']
    for axis, a in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), part['rotation']):
        s = s.rotate((0, 0, 0), axis, math.degrees(a)) if a else s
    s = s.translate(tuple(part['position']))
    BRepMesh_IncrementalMesh(s.wrapped, .25, False, .5, False)
    points, faces = [], []
    for f in s.Faces():
        where = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(f.wrapped, where)
        if t is None:
            continue
        o, flip = len(points) - 1, f.wrapped.Orientation() == TopAbs_REVERSED
        points += [(p.X(), p.Y(), p.Z()) for p in (t.Node(i).Transformed(where.Transformation()) for i in range(1, t.NbNodes() + 1))]
        for i in range(1, t.NbTriangles() + 1):
            a, b, c = t.Triangle(i).Get()
            faces.append((o + a, o + (c if flip else b), o + (b if flip else c)))
    return points, faces


def draw(job):
    import vtk
    from PIL import Image
    from forma.cad.scenery import run_command
    id_, command = job
    view = vtk.vtkRenderer()
    view.SetBackground(0, 0, 0)
    view.SetBackgroundAlpha(0)
    for part in run_command(command)[0]:
        points, faces = triangles(part)
        P, F = vtk.vtkPoints(), vtk.vtkCellArray()
        for p in points:
            P.InsertNextPoint(p)
        for f in faces:
            F.InsertNextCell(3, f)
        data, mapper, actor = vtk.vtkPolyData(), vtk.vtkPolyDataMapper(), vtk.vtkActor()
        data.SetPoints(P)
        data.SetPolys(F)
        mapper.SetInputData(data)
        actor.SetMapper(mapper)
        look, c = actor.GetProperty(), part['color'].lstrip('#')
        look.SetInterpolationToFlat()
        look.SetColor(*(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)))
        look.SetAmbient(.35 if part.get('see_through') else .14)
        view.AddActor(actor)
    kit = vtk.vtkLightKit()
    kit.SetKeyLightIntensity(1.05)
    kit.AddLightsToRenderer(view)
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetAlphaBitPlanes(1)
    window.SetMultiSamples(0)
    window.SetSize(SIZE[0] * 3, SIZE[1] * 3)
    window.AddRenderer(view)
    cam = view.GetActiveCamera()
    cam.SetPosition(-.8, -1.25, .85)
    cam.SetFocalPoint(0, 0, 0)
    cam.SetViewUp(0, 0, 1)
    view.ResetCamera()
    window.Render()
    shot = vtk.vtkWindowToImageFilter()
    shot.SetInput(window)
    shot.SetInputBufferTypeToRGBA()
    shot.ReadFrontBufferOff()
    shot.Update()
    from vtk.util.numpy_support import vtk_to_numpy
    data = shot.GetOutput()
    w, h, _ = data.GetDimensions()
    image = Image.fromarray(vtk_to_numpy(data.GetPointData().GetScalars()).reshape(h, w, 4)[::-1].copy(), 'RGBA')
    image = image.crop(image.getbbox())
    image.thumbnail((SIZE[0] - 8, SIZE[1] - 8), Image.LANCZOS)
    paper = Image.new('RGBA', SIZE, (0, 0, 0, 0))
    paper.paste(image, ((SIZE[0] - image.width) // 2, (SIZE[1] - image.height) // 2))
    paper.save(OUT / f'{id_}.webp', quality=82, method=6)
    return id_


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT / 'backend'))
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [j for j in palette() if len(sys.argv) < 2 or j[0] in sys.argv[1:]]
    with Pool(5) as pool:
        for name in pool.imap_unordered(draw, jobs):
            print(name, flush=True)
