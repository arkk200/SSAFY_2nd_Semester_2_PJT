<script lang="ts">
	import { clothes } from '$lib/data/clothes';
	import type { Clothing, ClothingSize } from '$lib/types/clothing';

	import ClothingList from '../components/ClothingList.svelte';
	import ClothingDetail from '../components/ClothingDetail.svelte';
	import WebcamView from '../components/WebcamView.svelte';

	let selectedClothing: Clothing | null = $state(null);
	let selectedSize: ClothingSize | null = $state(null);
	let isFitting = $state(false);
	let isRunning = $state(false);

	function handleSelectClothing(clothing: Clothing) {
		selectedClothing = clothing;
		selectedSize = null;
		isFitting = false;
	}

	function handleSizeSelect(size: ClothingSize) {
		selectedSize = size;
	}

	async function handleRun() {
		if (!selectedClothing) return;
		isRunning = true;
		isFitting = false;
		// simulate processing delay
		await new Promise((r) => setTimeout(r, 800));
		isFitting = true;
		isRunning = false;
	}
</script>

<svelte:head>
	<title>Virtual Fitting Room</title>
	<meta name="description" content="AI 기반 가상 옷 피팅 서비스 프로토타입" />
	<link rel="preconnect" href="https://fonts.googleapis.com" />
	<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin="" />
	<link
		href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap"
		rel="stylesheet"
	/>
</svelte:head>

<!-- Root container -->
<div class="flex h-screen flex-col overflow-hidden bg-[#09090f] font-['Inter',sans-serif]">

	<!-- Top header bar -->
	<header class="flex items-center justify-between border-b border-white/10 px-6 py-3 backdrop-blur-sm">
		<div class="flex items-center gap-3">
			<div class="flex h-7 w-7 items-center justify-center rounded-lg bg-linear-to-br from-indigo-500 to-cyan-500 shadow-lg shadow-indigo-500/30">
				<span class="text-xs">👗</span>
			</div>
			<span class="bg-linear-to-r from-indigo-400 to-cyan-400 bg-clip-text text-sm font-bold text-transparent">
				VirtualFit
			</span>
		</div>
		<div class="flex items-center gap-2">
			<div class="h-2 w-2 rounded-full bg-emerald-400 shadow-sm shadow-emerald-400/50"></div>
			<span class="text-xs text-white/40">프로토타입 v0.1</span>
		</div>
	</header>

	<!-- Main area -->
	<main class="flex flex-1 overflow-hidden">

		<!-- Left: Clothing list -->
		<div class="w-64 shrink-0 overflow-hidden">
			<ClothingList
				{clothes}
				selectedId={selectedClothing?.id ?? null}
				onselect={handleSelectClothing}
			/>
		</div>

		<!-- Right: Webcam + Detail + Run -->
		<div class="flex flex-1 flex-col overflow-hidden">

			<!-- Webcam (top, takes most space) -->
			<div class="relative flex-1 overflow-hidden">
				<WebcamView {selectedClothing} {isFitting} />
			</div>

			<!-- Bottom panel: Detail + Run button -->
			<div class="flex shrink-0 items-stretch border-t border-white/10 bg-black/40 backdrop-blur-sm" style="height: 180px;">

				<!-- Clothing detail -->
				<div class="flex-1 overflow-hidden border-r border-white/10">
					<ClothingDetail
						clothing={selectedClothing}
						{selectedSize}
						onsizeselect={handleSizeSelect}
					/>
				</div>

				<!-- Run button area -->
				<div class="flex w-52 shrink-0 flex-col items-center justify-center gap-3 p-4">
					{#if selectedClothing}
						<div class="text-center">
							<p class="text-xs text-white/40">선택된 옷</p>
							<p class="mt-0.5 max-w-[168px] truncate text-sm font-semibold text-white">
								{selectedClothing.name}
							</p>
						</div>
					{:else}
						<p class="text-center text-xs text-white/30">옷을 선택해주세요</p>
					{/if}

					<button
						id="run-button"
						disabled={!selectedClothing || isRunning}
						onclick={handleRun}
						class="relative w-full overflow-hidden rounded-xl px-6 py-3 text-sm font-bold transition-all duration-300
							{selectedClothing && !isRunning
							? 'bg-linear-to-r from-indigo-500 to-cyan-500 text-white shadow-lg shadow-indigo-500/40 hover:shadow-indigo-500/60 hover:scale-105 active:scale-95'
							: 'cursor-not-allowed bg-white/10 text-white/30'}"
					>
						{#if isRunning}
							<span class="flex items-center justify-center gap-2">
								<svg class="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none">
									<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
									<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
								</svg>
								처리 중...
							</span>
						{:else if isFitting}
							✨ 피팅 완료
						{:else}
							▶ 실행
						{/if}
					</button>

					{#if isFitting}
						<button
							class="text-xs text-white/30 underline underline-offset-2 hover:text-white/60 transition"
							onclick={() => { isFitting = false; }}
						>
							초기화
						</button>
					{/if}
				</div>
			</div>
		</div>
	</main>
</div>