export interface HistoryState<T> {
  past: T[];
  future: T[];
  maxSize: number;
}

function cloneSnapshot<T>(value: T): T {
  // JSON clone safely unwraps Svelte 5 reactive Proxies and guarantees plain immutable snapshots.
  return JSON.parse(JSON.stringify(value)) as T;
}

export function createHistory<T>(maxSize = 40): HistoryState<T> {
  return {
    past: [],
    future: [],
    maxSize: Math.max(1, maxSize)
  };
}

export function pushHistory<T>(history: HistoryState<T>, snapshot: T): HistoryState<T> {
  const nextPast = [...history.past, cloneSnapshot(snapshot)];
  if (nextPast.length > history.maxSize) {
    nextPast.splice(0, nextPast.length - history.maxSize);
  }
  return {
    past: nextPast,
    future: [],
    maxSize: history.maxSize
  };
}

export function undoHistory<T>(
  history: HistoryState<T>,
  current: T
): { history: HistoryState<T>; value: T | null } {
  if (!history.past.length) {
    return { history, value: null };
  }
  const previous = history.past[history.past.length - 1];
  const nextPast = history.past.slice(0, -1);
  const nextFuture = [cloneSnapshot(current), ...history.future].slice(0, history.maxSize);
  return {
    history: {
      past: nextPast,
      future: nextFuture,
      maxSize: history.maxSize
    },
    value: cloneSnapshot(previous)
  };
}

export function redoHistory<T>(
  history: HistoryState<T>,
  current: T
): { history: HistoryState<T>; value: T | null } {
  if (!history.future.length) {
    return { history, value: null };
  }
  const next = history.future[0];
  const nextFuture = history.future.slice(1);
  const nextPast = [...history.past, cloneSnapshot(current)];
  if (nextPast.length > history.maxSize) {
    nextPast.splice(0, nextPast.length - history.maxSize);
  }
  return {
    history: {
      past: nextPast,
      future: nextFuture,
      maxSize: history.maxSize
    },
    value: cloneSnapshot(next)
  };
}
