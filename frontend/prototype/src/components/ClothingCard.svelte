<script lang="ts">
	import type { Clothing } from '$lib/types/clothing';

	let {
		clothing,
		selected = false,
		onclick
	}: {
		clothing: Clothing;
		selected?: boolean;
		onclick?: () => void;
	} = $props();
</script>

<button
	class="group relative flex cursor-pointer flex-col overflow-hidden rounded-xl border transition-all duration-200 {selected
		? 'border-indigo-500 bg-indigo-500/10 shadow-lg shadow-indigo-500/20'
		: 'border-white/10 bg-white/5 hover:border-white/20 hover:bg-white/10'}"
	onclick={onclick}
>
	<!-- Thumbnail -->
	<div class="relative aspect-square w-full overflow-hidden bg-white/5">
		<img
			src={clothing.imageUrl}
			alt={clothing.name}
			class="h-full w-full object-contain p-2 transition-transform duration-300 group-hover:scale-105"
		/>
		{#if selected}
			<div
				class="absolute right-2 top-2 flex h-5 w-5 items-center justify-center rounded-full bg-indigo-500 shadow-lg"
			>
				<svg class="h-3 w-3 text-white" fill="currentColor" viewBox="0 0 20 20">
					<path
						fill-rule="evenodd"
						d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
						clip-rule="evenodd"
					/>
				</svg>
			</div>
		{/if}
	</div>

	<!-- Info -->
	<div class="p-2">
		<p class="truncate text-xs font-medium text-white">{clothing.name}</p>
		<p class="mt-0.5 text-xs text-white/40">{clothing.category}</p>
	</div>
</button>
