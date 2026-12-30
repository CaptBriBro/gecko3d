"""Programs for the ESP32 of a project: simulated run and upload to the real board.

    arduino/      Arduino-ESP32 API for the simulator (C++), on virtual time
    toolchain.py  sketch -> local program (clang++), errors mapped to the lines of the sketch
    circuit.py    small DC solver: resistors, sources, diodes, voltage-controlled switches
    devices/      behaviour of the parts, with values and sources from datasheets.json
    simulator.py  program + circuit + parts + environment, one time slice after the other
    wiring.py     adds a part to the project and wires it; examples.py ready-made projects
    boardtools.py arduino-cli: build and upload for the real board
"""
