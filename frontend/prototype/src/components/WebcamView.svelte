<script lang="ts">
	import { onMount, onDestroy } from 'svelte';
	import type { Clothing } from '$lib/types/clothing';

	let {
		selectedClothing,
		isFitting
	}: {
		selectedClothing: Clothing | null;
		isFitting: boolean;
	} = $props();

	let videoEl: HTMLVideoElement | null = $state(null);
	let stream: MediaStream | null = $state(null);
	let cameraError: string | null = $state(null);
	let isLoading = $state(true);

	async function startWebcam() {
		try {
			stream = await navigator.mediaDevices.getUserMedia({
				video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } }
			});
			if (videoEl) {
				videoEl.srcObject = stream;
			}
		} catch (e) {
			if (e instanceof DOMException) {
				if (e.name === 'NotAllowedError') {
					cameraError = '카메라 접근 권한이 거부되었습니다.';
				} else if (e.name === 'NotFoundError') {
					cameraError = '카메라 장치를 찾을 수 없습니다.';
				} else {
					cameraError = `카메라 오류: ${e.message}`;
				}
			} else {
				cameraError = '알 수 없는 오류가 발생했습니다.';
			}
		} finally {
			isLoading = false;
		}
	}

	onMount(() => {
		startWebcam();
	});

	onDestroy(() => {
		if (stream) {
			stream.getTracks().forEach((track) => track.stop());
		}
	});
</script>

<div class="relative flex h-full w-full items-center justify-center overflow-hidden bg-black">
	{#if isLoading}
		<!-- Loading -->
		<div class="flex flex-col items-center gap-3 text-white/50">
			<div
				class="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent"
			></div>
			<p class="text-xs">카메라 연결 중...</p>
		</div>
	{:else if cameraError}
		<!-- Error fallback -->
		<div class="flex flex-col items-center gap-3 p-6 text-center">
			<div class="text-4xl">📷</div>
			<p class="text-sm font-medium text-white/70">{cameraError}</p>
			<button
				class="mt-2 rounded-lg bg-indigo-500/20 px-4 py-2 text-xs text-indigo-300 transition hover:bg-indigo-500/30"
				onclick={startWebcam}
			>
				다시 시도
			</button>
		</div>
	{/if}

	<!-- Webcam video (always rendered, hidden when error) -->
	<!-- svelte-ignore a11y_media_has_caption -->
	<video
		bind:this={videoEl}
		autoplay
		playsinline
		muted
		class="h-full w-full object-cover transition-opacity duration-300
			{isLoading || cameraError ? 'opacity-0' : 'opacity-100'}"
		onloadeddata={() => (isLoading = false)}
	></video>

	<!-- Clothing overlay -->
	{#if isFitting && selectedClothing}
		<div
			class="pointer-events-none absolute inset-0 flex items-center justify-center animate-in fade-in duration-500"
		>
			<img
				src={selectedClothing.overlayImageUrl}
				alt={selectedClothing.name}
				class="h-4/5 w-auto max-w-full object-contain opacity-75 mix-blend-multiply drop-shadow-2xl"
			/>
		</div>
	{/if}

	<!-- Fitting active indicator -->
	{#if isFitting}
		<div class="absolute top-3 left-3 flex items-center gap-1.5 rounded-full bg-black/60 px-3 py-1.5 backdrop-blur-sm">
			<div class="h-2 w-2 animate-pulse rounded-full bg-emerald-400"></div>
			<span class="text-xs font-medium text-emerald-400">피팅 중</span>
		</div>
	{/if}

	<!-- Corner brackets UI decoration -->
	<div class="pointer-events-none absolute inset-4">
		<!-- Top-left -->
		<div class="absolute top-0 left-0 h-6 w-6 border-t-2 border-l-2 border-white/30 rounded-tl-sm"></div>
		<!-- Top-right -->
		<div class="absolute top-0 right-0 h-6 w-6 border-t-2 border-r-2 border-white/30 rounded-tr-sm"></div>
		<!-- Bottom-left -->
		<div class="absolute bottom-0 left-0 h-6 w-6 border-b-2 border-l-2 border-white/30 rounded-bl-sm"></div>
		<!-- Bottom-right -->
		<div class="absolute bottom-0 right-0 h-6 w-6 border-b-2 border-r-2 border-white/30 rounded-br-sm"></div>
	</div>
</div>
