<script lang="ts">
  import type { RobotPlan } from '$lib/models/robot';
  let { plan }: { plan: RobotPlan } = $props();
  /** Equal parts on one line. */
  let printed = $derived.by(() => {
    const rows = new Map<string, { name: string; count: number; size: string; grams: number }>();
    for (const p of plan.printed) {
      const name = p.name.replace(/^Zampa \d+ · /, 'Zampa · ').replace(/ \d+$/, '');
      const key = name + p.size.join();
      const row = rows.get(key) ?? { name, count: 0, size: p.size.map((x) => Math.round(x)).join(' × '), grams: 0 };
      row.count++;
      row.grams += p.grams;
      rows.set(key, row);
    }
    return [...rows.values()];
  });
</script>

<table>
  <thead><tr><th>Da stampare</th><th>Pezzi</th><th>Misure (mm)</th><th>Peso</th></tr></thead>
  <tbody>{#each printed as p (p.name + p.size)}<tr><td>{p.name}</td><td>{p.count}</td><td>{p.size}</td><td>{Math.round(p.grams)} g</td></tr>{/each}</tbody>
</table>
<table>
  <thead><tr><th>Da comprare</th><th>Quantità</th></tr></thead>
  <tbody>{#each plan.buy as b (b.name)}<tr><td>{b.name}</td><td>{b.count}</td></tr>{/each}</tbody>
</table>
<ul>{#each plan.notes.filter((n) => !n.startsWith('⚠')) as n (n)}<li>{n}</li>{/each}</ul>

<style>
  table { width: 100%; font-size: 11px; border-collapse: collapse; margin-bottom: 8px; }
  th, td { text-align: left; padding: 3px 4px; border-bottom: 1px solid #2c3644; }
  ul { margin: 0; padding-left: 16px; font-size: 11px; }
</style>
