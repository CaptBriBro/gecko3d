import { api } from '$lib/services/api';
import type { CadObject } from '$lib/models/project';
import { isTerrariumCommand, type TerrariumCommand, type TerrariumWorkshop } from '$lib/models/terrarium';
import { formatMechanicalError } from '$lib/editor/irisHelpers';
import { findPart } from './cutDrawing';
import { getGroupKey } from './groupHelpers';

type Target = { row: number } | { name: string; module?: string };

/** Recipe of the terrarium a part of the scene comes from, or null. */
export function terrariumRecipe(o: CadObject | null | undefined): TerrariumCommand | null {
  const recipe = (o?.mechanical_recipe ?? o?.track_recipe?.command) as { kind?: string } | undefined;
  return isTerrariumCommand(recipe) ? recipe : null;
}

/**
 * The cut list with drawings, shown in one window over the studio. It is made
 * from the recipe, so it opens from the design and, later, from the scene.
 */
class Workshop {
  open = $state(false);
  busy = $state(false);
  error = $state('');
  title = $state('');
  data = $state.raw<TerrariumWorkshop | null>(null);
  row = $state(0);
  variant = $state(0);
  #ticket = 0;
  #key = '';

  async show(command: TerrariumCommand, title: string, target: Target = { row: 0 }) {
    const ticket = ++this.#ticket;
    const key = JSON.stringify(command);
    this.open = true;
    this.error = '';
    this.title = title;
    if (key !== this.#key || !this.data) {
      this.data = null;
      this.busy = true;
      try {
        const data = await api.terrariumWorkshop(command);
        if (ticket !== this.#ticket) return;
        this.data = data;
        this.#key = key;
      } catch (e) {
        if (ticket === this.#ticket) this.error = formatMechanicalError(e);
        return;
      } finally {
        if (ticket === this.#ticket) this.busy = false;
      }
    }
    const at = 'row' in target ? { row: target.row, variant: 0 } : findPart(this.data.cut_list, target.name, target.module);
    this.pick(at?.row ?? 0, at?.variant ?? 0);
  }

  /** The list of the terrarium in the scene that holds `object`, opened on that very part. */
  showObject(object: CadObject): boolean {
    const recipe = terrariumRecipe(object);
    if (recipe) void this.show($state.snapshot(recipe) as TerrariumCommand, 'Terrario in scena', { name: object.name, module: object.terrarium_module });
    return !!recipe;
  }

  /** From the menu: the selected terrarium, or the first in the scene. */
  showScene(objects: CadObject[], selected?: CadObject): boolean {
    if (selected && this.showObject(selected)) return true;
    const first = objects.find((o) => terrariumRecipe(o));
    return !!first && this.showObject(objects.find((o) => getGroupKey(o) === getGroupKey(first) && o.terrarium_role === 'post') ?? first);
  }

  pick(row: number, variant = 0) {
    this.row = row;
    this.variant = variant;
  }

  close() {
    this.#ticket++;
    this.open = this.busy = false;
  }
}

export const workshop = new Workshop();
