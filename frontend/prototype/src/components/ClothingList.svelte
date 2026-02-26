<script lang="ts">
	import type { Clothing } from '$lib/types/clothing';
	import ClothingCard from './ClothingCard.svelte';

	let {
		clothes,
		selectedId,
		onselect
	}: {
		clothes: Clothing[];
		selectedId: string | null;
		onselect: (clothing: Clothing) => void;
	} = $props();
</script>

<aside class="flex h-full flex-col overflow-hidden border-r border-white/10 bg-black/30">
	<!-- Header -->
	<div class="border-b border-white/10 px-4 py-4">
		<h2 class="text-sm font-semibold tracking-widest text-white/50 uppercase">옷 목록</h2>
		<p class="mt-1 text-xs text-white/30">{clothes.length}개의 아이템</p>
	</div>

	<!-- Grid -->
	<div class="flex-1 overflow-y-auto p-3">
		<div class="grid grid-cols-2 gap-2">
			{#each clothes as clothing (clothing.id)}
				<ClothingCard
					{clothing}
					selected={selectedId === clothing.id}
					onclick={() => onselect(clothing)}
				/>
			{/each}
		</div>
	</div>
</aside>
