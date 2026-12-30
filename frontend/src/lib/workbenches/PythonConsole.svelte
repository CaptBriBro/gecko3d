<script lang="ts">
 import {api} from '$lib/services/api';import SmartCodeEditor from '$lib/components/SmartCodeEditor.svelte';import type {CadObject,Project} from '$lib/models/project';
 let {objects,selected,project,onResult}:{objects:CadObject[];selected:string;project?:Project;onResult:(o:CadObject[],id:string,p?:Project|null)=>void}=$props();let script=$state(`import bpy\n\n# Esempio: piastra forata in millimetri\ncad.clear()\nbase = cad.box(25, 30, 3, (0, 0, 1.5), "Piastra")\nfor x in (-8, 8):\n    for y in (-10, 10):\n        bpy.ops.mesh.primitive_cylinder_add(\n            radius=1.6, depth=5, location=(x,y,1.5))\n        cad.subtract(base, bpy.context.object)\nprint("Piastra creata")\n`),log=$state('Pronto'),running=$state(false);
 async function run(){if(running)return;running=true;log='Esecuzione…';try{const snapshot=project;const r=await api.script(objects,selected,script,snapshot);if(project!==snapshot)throw Error('Progetto modificato durante lo script.');onResult(r.objects,r.selected,r.project);log=(r.log||'')+'\nScena aggiornata.'}catch(e){log=String(e)}finally{running=false}}
</script>
<div class="row"><b>Python / bpy compatibile</b><button class="primary" disabled={running} onclick={run}>{running?'Esecuzione…':'▶ Esegui script'}</button></div><div class="console-editor-wrap"><SmartCodeEditor value={script} objects={objects} ariaLabel="Script Python" onChange={v=>script=v} onRun={run}/></div><pre class="log">{log}</pre><details><summary>API meccaniche e assemblaggio</summary><pre>Supporto = cad.template("Supporto")
part = Supporto(location=(20,0,0))
# part.update(width=40)
# copy = part.copy(location=(60,0,0))
cad.gear(style="pair", teeth=24, driven_teeth=18)
cad.motor_mount(motor_type="stepper")
cad.iris(blades=6)
cad.split(cad_object, bed_x=220, bed_y=220, bed_z=250)
cad.joint(lower, upper, kind="peg")
cad.optimize_package(allow_stack=True, max_height=50)
cad.generate_enclosure(retention=True, lid_style="screws")</pre></details><p class="warning">Python locale con i permessi dell'utente. Esegui solo script attendibili. Non è Blender completo.</p>
