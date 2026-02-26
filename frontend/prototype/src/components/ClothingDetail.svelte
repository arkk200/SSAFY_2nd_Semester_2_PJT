<script lang="ts">
	import type { Clothing, ClothingSize } from '$lib/types/clothing';

	let {
		clothing,
		selectedSize,
		onsizeselect
	}: {
		clothing: Clothing | null;
		selectedSize: ClothingSize | null;
		onsizeselect: (size: ClothingSize) => void;
	} = $props();
</script>

<div class="flex h-full flex-col p-4">
	{#if clothing}
		<!-- Color dot + name -->
		<div class="flex items-center gap-3">
			<div
				class="h-4 w-4 rounded-full border border-white/20 shadow-lg"
				style="background-color: {clothing.color}"
			></div>
			<div>
				<h3 class="text-base font-bold text-white">{clothing.name}</h3>
				<p class="text-xs text-white/40">{clothing.category}</p>
			</div>
		</div>

		<!-- Price -->
		<p class="mt-3 text-lg font-bold text-indigo-400">
			{clothing.price.toLocaleString()}원
		</p>

		<!-- Material -->
		<div class="mt-4">
			<p class="mb-2 text-xs font-semibold tracking-widest text-white/40 uppercase">재질</p>
			<div class="flex flex-wrap gap-1.5">
				{#each clothing.materials as mat}
					<span class="rounded-md bg-white/10 px-2 py-1 text-xs text-white/70">{mat}</span>
				{/each}
			</div>
		</div>

		<!-- Sizes -->
		<div class="mt-4">
			<p class="mb-2 text-xs font-semibold tracking-widest text-white/40 uppercase">사이즈</p>
			<div class="flex flex-wrap gap-1.5">
				{#each clothing.sizes as size}
					<button
						class="rounded-md border px-2.5 py-1 text-xs font-medium transition-all duration-150
							{selectedSize === size
							? 'border-indigo-500 bg-indigo-500 text-white shadow-md shadow-indigo-500/30'
							: 'border-white/20 text-white/60 hover:border-white/40 hover:text-white'}"
						onclick={() => onsizeselect(size)}
					>
						{size}
					</button>
				{/each}
			</div>
		</div>
	{:else}
		<div class="flex h-full flex-col items-center justify-center gap-2 text-center">
			<div class="text-3xl opacity-30">👗</div>
			<p class="text-xs text-white/30">왼쪽에서 옷을 선택하세요</p>
		</div>
	{/if}
</div>
