<script lang="ts">
 let {label,value,onChange,min=-10000,max=10000,step=.1}:{label:string;value:number;onChange:(n:number)=>void;min?:number;max?:number;step?:number}=$props();
 function change(e:Event){const input=e.currentTarget as HTMLInputElement;const n=input.valueAsNumber;if(Number.isFinite(n)&&n>=min&&n<=max){onChange(n);input.setCustomValidity('')}else{input.value=String(value);input.setCustomValidity('');}}
</script>
<label>{label}<input type="number" {min} {max} {step} {value} onchange={change}/></label>
