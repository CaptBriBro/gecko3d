<script lang="ts">import type {Snippet} from 'svelte';let {title,subtitle='',children,actions}: {title:string;subtitle?:string;children:Snippet;actions?:Snippet}=$props();</script>
<section class="panel"><header><div><h2>{title}</h2>{#if subtitle}<small>{subtitle}</small>{/if}</div>{#if actions}{@render actions()}{/if}</header><div class="panel-body">{@render children()}</div></section>
