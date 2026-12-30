import { writable, get } from 'svelte/store';
import { api } from '$lib/services/api';
import type { Project } from '$lib/models/project';
import type { ChatTurn } from '$lib/models/assistant';

const LAST_PROJECT_KEY = 'forma:last-project-id';
const UNSAVED_DRAFT_KEY = 'forma:unsaved-draft:v1';
const AUTOSAVE_DELAY_MS = 1200;

interface UnsavedDraft {
  id: string;
  revision: number;
  project: Project;
}

function readStorage(key: string): string | null {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem(key) : null;
  } catch {
    return null;
  }
}

function writeStorage(key: string, value: string): void {
  try {
    if (typeof localStorage !== 'undefined') localStorage.setItem(key, value);
  } catch {
    // ignore storage quota or privacy restrictions
  }
}

function removeStorage(key: string): void {
  try {
    if (typeof localStorage !== 'undefined') localStorage.removeItem(key);
  } catch {
    // ignore
  }
}

export class ProjectStore {
  readonly data = writable<Project | null>(null);
  readonly status = writable('Connessione…');
  readonly conversations = writable<Record<string, ChatTurn[]>>({});

  private saving = false;
  private switching = false;
  private savedSnapshot = '';
  private autosaveTimer: ReturnType<typeof setTimeout> | null = null;

  appendConversation(id: string, turns: ChatTurn[]) {
    this.conversations.update((old) => ({
      ...old,
      [id]: [...(old[id] ?? []), ...turns].slice(-12)
    }));
  }

  clearConversation(id: string) {
    this.conversations.update((old) => ({ ...old, [id]: [] }));
  }

  /** Compare-and-swap local aggregate after asynchronous proposal review. */
  replaceIfCurrent(expected: Project, next: Project) {
    const current = get(this.data);
    if (this.busy || !current || JSON.stringify(current) !== JSON.stringify(expected)) {
      throw Error('Il progetto è cambiato: ripeti la revisione.');
    }
    this.update(() => next);
  }

  isDirty() {
    const p = get(this.data);
    return !!p && JSON.stringify(p) !== this.savedSnapshot;
  }

  get busy() {
    return this.saving || this.switching;
  }

  private clearAutosave() {
    if (this.autosaveTimer !== null) {
      clearTimeout(this.autosaveTimer);
      this.autosaveTimer = null;
    }
  }

  private persistDraft(p: Project) {
    const draft: UnsavedDraft = { id: p.id, revision: p.revision, project: p };
    writeStorage(UNSAVED_DRAFT_KEY, JSON.stringify(draft));
  }

  private scheduleAutosave() {
    this.clearAutosave();
    this.autosaveTimer = setTimeout(() => {
      this.autosaveTimer = null;
      if (this.isDirty() && !this.busy) {
        void this.save(true).catch(() => {
          // status already updated inside save()
        });
      }
    }, AUTOSAVE_DELAY_MS);
  }

  private setCurrent(p: Project, message: string) {
    this.clearAutosave();
    this.savedSnapshot = JSON.stringify(p);
    this.data.set(p);
    this.status.set(message);
    writeStorage(LAST_PROJECT_KEY, p.id);
    removeStorage(UNSAVED_DRAFT_KEY);
  }

  private async switchTo(load: () => Promise<Project>) {
    if (this.busy) throw Error('Completa prima l’operazione in corso.');
    this.switching = true;
    const before = get(this.data);
    const stamp = JSON.stringify(before);
    try {
      const p = await load();
      if (JSON.stringify(get(this.data)) !== stamp) {
        throw Error(
          'Il progetto corrente è cambiato. Riapri il nuovo progetto dall’elenco; le modifiche correnti sono intatte.'
        );
      }
      this.setCurrent(p, 'Progetto aperto · rev ' + p.revision);
      return p;
    } finally {
      this.switching = false;
    }
  }

  open(id: string) {
    return this.switchTo(() => api.project(id));
  }

  newBlank(name: string) {
    return this.switchTo(() => api.newProject(name));
  }

  restoreCopy(p: Project, name: string) {
    return this.switchTo(() => api.restoreProjectCopy(p, name, true));
  }

  restoreBundle(file: File, name: string, sha: string) {
    return this.switchTo(async () => (await api.restoreProjectBundle(file, name, sha)).project);
  }

  async init() {
    await api.connect();
    const list = await api.projects();
    const lastId = readStorage(LAST_PROJECT_KEY);
    const selected = (lastId ? list.find((p) => p.id === lastId) : undefined) ?? list[0] ?? (await api.demo());
    this.savedSnapshot = JSON.stringify(selected);
    writeStorage(LAST_PROJECT_KEY, selected.id);

    let restored = false;
    const rawDraft = readStorage(UNSAVED_DRAFT_KEY);
    if (rawDraft) {
      try {
        const draft = JSON.parse(rawDraft) as UnsavedDraft;
        if (
          draft &&
          draft.id === selected.id &&
          draft.revision === selected.revision &&
          draft.project &&
          JSON.stringify(draft.project) !== this.savedSnapshot
        ) {
          this.data.set(draft.project);
          this.status.set('Bozza ripristinata · salvataggio…');
          restored = true;
          this.scheduleAutosave();
        } else {
          removeStorage(UNSAVED_DRAFT_KEY);
        }
      } catch {
        removeStorage(UNSAVED_DRAFT_KEY);
      }
    }

    if (!restored) {
      this.data.set(selected);
      this.status.set('Pronto · rev ' + selected.revision);
    }
  }

  update(fn: (p: Project) => Project) {
    let nextProject: Project | null = null;
    this.data.update((p) => {
      if (!p) return p;
      nextProject = fn(p);
      return nextProject;
    });
    if (nextProject) {
      this.persistDraft(nextProject);
      this.status.set('Salvataggio automatico…');
      this.scheduleAutosave();
    }
  }

  async save(auto = false) {
    this.clearAutosave();
    const p = get(this.data);
    if (!p || this.busy) return;
    this.saving = true;
    this.status.set(auto ? 'Salvataggio automatico…' : 'Salvataggio…');
    try {
      const saved = await api.save(p);
      this.savedSnapshot = JSON.stringify(saved);
      let stillDirty = false;
      this.data.update((current) => {
        if (current?.id !== p.id) return current;
        if (current === p) return saved;
        stillDirty = true;
        return { ...current, revision: saved.revision };
      });
      if (get(this.data)?.id === p.id) {
        if (stillDirty) {
          const cur = get(this.data);
          if (cur) this.persistDraft(cur);
          this.status.set('Modifiche da salvare');
          this.scheduleAutosave();
        } else {
          removeStorage(UNSAVED_DRAFT_KEY);
          this.status.set((auto ? 'Salvato automaticamente · rev ' : 'Salvato · rev ') + saved.revision);
        }
      }
    } catch (e) {
      this.status.set(String(e));
      throw e;
    } finally {
      this.saving = false;
    }
  }

  async demo() {
    return this.switchTo(() => api.demo());
  }
}

export const projectStore = new ProjectStore();
