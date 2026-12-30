"""Used by robotMotion.test.cjs: runs the starting program of a robot and prints its parts and every moment of its motors."""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, 'tests')
from test_robot_program import scene
from forma.firmware import robots
from forma.firmware.simulator import Bench, Simulator, defines
from forma.firmware.toolchain import Toolchain

command, keys, seconds = json.loads(sys.argv[1]), sys.argv[2], int(sys.argv[3])
p, _ = robots.connect(scene(command), 'g')
with tempfile.TemporaryDirectory() as t:
    sim = Simulator(p, Toolchain(Path(t)).build(p.firmware.files, defines(type(Bench(p).board)))[0])
    first = sim.step(1, {}, {}, '')
    frames = [f for k in range(10 * seconds) for f in sim.step(100, {}, {}, keys if k == 9 else '')['frames']]
    sim.close()
print(json.dumps(dict(project=p.model_dump(mode='json'), first=first['devices'], frames=frames)))
