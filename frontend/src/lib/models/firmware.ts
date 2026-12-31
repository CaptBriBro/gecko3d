// ESP32 firmware of a project and its simulation.
// The saved part mirrors backend/forma/domain/firmware.py; the wiring is the project's own netlist.
import type { Component, Project, Vec3 } from './project';

export type ParamValue = boolean | number | string;

export interface SourceFile { name: string; content: string }
export interface DevicePose { position: Vec3; normal: Vec3; spin: number; object_id: string | null }
/** The joint of a robot of the scene that a motor turns. */
export interface JointLink { group: string; joint: string; reverse: boolean }
export interface DeviceBinding {
  model: string | null;
  pins: Record<string, string>;
  params: Record<string, ParamValue>;
  pose: DevicePose | null;
  drives?: JointLink | null;
}
export interface FirmwareEnvironment {
  ambient_c: number;
  temperature_c: number;
  humidity: number;
  light_lux: number;
  volume_l: number;
  loss_w_per_k: number;
  react: boolean;
}
/** One command of a robot: the sketch runs its function `comando_<action>()`. */
export interface RobotCommand { action: string; label: string; word: string; button: string | null }
export interface RobotControls { group: string; commands: RobotCommand[]; serial: boolean; wifi: 'off' | 'ap' | 'station'; hold: boolean }
export interface FirmwareProject {
  board: string | null;
  files: SourceFile[];
  devices: Record<string, DeviceBinding>;
  environment: FirmwareEnvironment;
  controls?: RobotControls | null;
  fqbn: string | null;
}

export type VisualKind =
  | 'led' | 'rgb' | 'pixel_strip' | 'lamp' | 'strip' | 'sensor' | 'servo' | 'relay' | 'buzzer'
  | 'fan' | 'display' | 'button' | 'knob' | 'board' | 'heater' | 'pump' | 'part' | 'stepper' | 'propeller' | 'module' | 'battery';

export interface DeviceParam {
  id: string;
  label: string;
  unit: string;
  kind: 'number' | 'choice' | 'bool' | 'text' | 'color';
  default: ParamValue;
  min: number | null;
  max: number | null;
  step: number | null;
  options: { value: ParamValue; label: string }[] | null;
  /** moved by the person while the program runs (button, knob, measured value…) */
  live: boolean;
}
export interface DevicePinDef { number: string; name: string; role: string }
export interface DeviceDef {
  model: string;
  label: string;
  category: string;
  hint: string;
  component: Component;
  params: DeviceParam[];
  pins: DevicePinDef[];
  /** ``shape``: measures of the real part (servo ears, shaft offset…) that the 3D model follows */
  visual: { kind: VisualKind; color: string; size: Vec3; shape?: Record<string, number> | null };
  sources: { title: string; url: string }[];
  notes: string;
}
export interface FirmwareExample { id: string; label: string; hint: string; parts: string[] }
export interface FirmwareLibrary { devices: DeviceDef[]; examples: FirmwareExample[]; boards: string[] }
export interface FirmwareStatus { compiler: boolean; arduino_cli: boolean; esp32_core: string | null; messages: string[] }

export interface Diagnostic { file: string; line: number; column: number; severity: 'error' | 'warning' | 'note'; message: string }
export interface DeviceDisplay { width: number; height: number; bits: string }
export interface DeviceState {
  kind: VisualKind;
  on: boolean;
  brightness: number;
  color: string | null;
  pixels: string[] | null;
  angle: number | null;
  rpm: number | null;
  value: string;
  current_ma: number;
  volts: number;
  damaged: boolean;
  display: DeviceDisplay | null;
}
export type DeviceStates = Record<string, DeviceState>;
export interface SimFrame { t_ms: number; devices: DeviceStates }
export interface PinState { gpio: number; name: string; mode: string; volts: number; duty: number; freq: number; current_ma: number }
export interface SimWarning { id: string; severity: 'error' | 'warning' | 'info'; device: string | null; message: string }
export interface SimEnvironment { temperature_c: number; humidity: number; light_lux: number; ambient_c: number }
export interface StepResult {
  time_ms: number;
  running: boolean;
  error: string | null;
  frames: SimFrame[];
  devices: DeviceStates;
  pins: PinState[];
  serial: string;
  warnings: SimWarning[];
  environment: SimEnvironment;
  /** the sketch started a web server */
  web: boolean;
}
export interface StepRequest {
  dt_ms: number;
  inputs: Record<string, Record<string, ParamValue>>;
  environment: Record<string, number | boolean>;
  serial: string;
}
export interface SessionResult { session_id: string | null; ok: boolean; diagnostics: Diagnostic[]; warnings: string[]; snapshot: StepResult | null }
export interface FirmwareCheck {
  warnings: string[];
  board: string | null;
  devices: { instance_id: string; label: string; model: string; wired: boolean; problems: string[] }[];
}
export interface AddDeviceRequest {
  project: Project;
  model: string;
  params?: Record<string, ParamValue>;
  gpio?: Record<string, string>;
  auto_wire: boolean;
}
export interface HttpAnswer { status: number; content_type: string; body: string }
export interface BoardPort { port: string; label: string; board: string | null }
export interface FirmwareJob { state: 'running' | 'done' | 'failed'; phase: string; log: string; diagnostics: Diagnostic[]; summary: string | null }
