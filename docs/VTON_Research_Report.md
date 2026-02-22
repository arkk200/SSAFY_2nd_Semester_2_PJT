# Virtual Try-On (VTON) Technology Research Report
## State-of-the-Art Survey for Retail Fitting Room Product (2023-2026)

---

## Table of Contents
1. [Real-Time & Video-Based Virtual Try-On Models](#1-real-time--video-based-virtual-try-on-models)
2. [Diffusion-Based Try-On Models](#2-diffusion-based-try-on-models)
3. [Real-Time Inference Optimization](#3-real-time-inference-optimization)
4. [Body Measurement & Size Estimation from Camera](#4-body-measurement--size-estimation-from-camera)
5. [Comparative Benchmark Summary](#5-comparative-benchmark-summary)
6. [Recommendations for Retail Fitting Room Product](#6-recommendations-for-retail-fitting-room-product)

---

## 1. Real-Time & Video-Based Virtual Try-On Models

### 1.1 Video Virtual Try-On (Temporal Coherence)

#### Fashion-VDM (SIGGRAPH Asia 2024)
- **Paper**: "Fashion-VDM: Video Diffusion Model for Virtual Try-On"
- **Authors**: Johanna Karras et al. (Google Research)
- **Key Contribution**: First video diffusion model specifically for virtual try-on. Uses 3D-Conv and temporal attention blocks for temporal consistency. Progressive temporal training strategy enables single-pass 64-frame, 512px video generation.
- **Architecture**: Split classifier-free guidance for increased control over conditioning inputs.
- **Temporal Approach**: Temporally progressive training -- trains on increasing frame counts to build temporal coherence.
- **Limitations**: Not real-time; designed for offline video generation.
- **Link**: https://johannakarras.github.io/Fashion-VDM/
- **arXiv**: https://arxiv.org/abs/2411.00225

#### ViViD (2024)
- **Paper**: "ViViD: Video Virtual Try-on using Diffusion Models"
- **Authors**: Zixun Fang, Wei Zhai et al.
- **Key Contribution**: Employs a Garment Encoder to extract fine-grained clothing semantic features for video try-on with diffusion models.
- **arXiv**: https://arxiv.org/abs/2405.11794

#### DPIDM -- Dynamic Pose Interaction Diffusion Models (CVPR 2025)
- **Paper**: "Pursuing Temporal-Consistent Video Virtual Try-On via Dynamic Pose Interaction"
- **Authors**: Li et al.
- **Key Contribution**: Skeleton-based pose adapter integrating synchronized human and garment poses into the denoising network. Hierarchical attention module for intra-frame human-garment pose interactions AND long-term pose dynamics across frames. Temporal regularized attention loss between consecutive frames.
- **Performance**: VFID=0.506 on VVT dataset (60.5% improvement over GPD-VVTO state-of-the-art).
- **Datasets**: Evaluated on VITON-HD, VVT, and ViViD datasets.
- **Link**: https://arxiv.org/abs/2505.16980

#### WildVidFit (ECCV 2024)
- **Paper**: "WildVidFit: Video Virtual Try-On in the Wild via Image-Based Controlled Diffusion Models"
- **Key Contribution**: One-stage approach using image-based controlled diffusion. Trained on still images (not videos). Leverages video masked autoencoder for segment smoothness and self-supervised model for feature alignment of adjacent frames in latent space.
- **Advantage**: Does not require paired video training data.
- **Link**: https://arxiv.org/abs/2407.10625

#### DreamVVT (2025)
- **Paper**: "DreamVVT: Mastering Realistic Video Virtual Try-On in the Wild"
- **Key Contribution**: Two-stage framework built on Diffusion Transformers (DiTs). Leverages diverse unpaired human-centric data for real-world adaptability.
- **arXiv**: https://arxiv.org/abs/2508.02807

#### VTON 360 (CVPR 2025)
- **Paper**: "VTON 360: High-Fidelity Virtual Try-On from Any Viewing Direction"
- **Key Contribution**: Multi-view virtual try-on supporting arbitrary viewing angles.

### 1.2 Real-Time Capable Models (Non-Diffusion)

#### DM-VTON (WACV 2024) -- MOST RELEVANT FOR REAL-TIME
- **Paper**: "DM-VTON: Distilled Mobile Real-time Virtual Try-On"
- **Authors**: Nguyen et al.
- **Key Contribution**: Knowledge distillation from heavy Teacher network to lightweight Student network. No human parsing required. Uses Mobile Feature Pyramid Network (MFPN) and Mobile Generative Module (MGM) based on MobileNet.
- **Inference Speed**: **40 FPS on Nvidia Tesla T4 GPU**
- **Model Size**: **37 MB memory footprint**
- **Architecture**: GAN-based with knowledge distillation
- **GitHub**: https://github.com/KiseKloset/DM-VTON
- **Verdict**: Currently the fastest VTON model with acceptable quality.

---

## 2. Diffusion-Based Try-On Models

### 2.1 Foundational / Landmark Models

#### TryOnDiffusion (CVPR 2023 -- Google)
- **Paper**: "TryOnDiffusion: A Tale of Two UNets"
- **Architecture**: Parallel-UNet (two UNets). Person-UNet handles clothing-agnostic person, Garment-UNet handles segmented garment. Garment features fused via cross-attention. Implicit warping mechanism (no separate warping stage).
- **Resolution**: Cascaded 128x128 -> 256x256 -> super-resolution.
- **Limitation**: Proprietary Google model; no public weights.
- **Link**: https://tryondiffusion.github.io/

#### VITON-HD (CVPR 2021)
- **Paper**: "VITON-HD: High-Resolution Virtual Try-On via Misalignment-Aware Normalization"
- **Resolution**: 1024x768
- **Architecture**: GAN-based with misalignment-aware normalization
- **GitHub**: https://github.com/shadow2496/VITON-HD
- **Significance**: Established the VITON-HD benchmark dataset (still most widely used).

#### HR-VITON (ECCV 2022)
- **Paper**: "High-Resolution Virtual Try-On with Misalignment and Occlusion-Handled Conditions"
- **Architecture**: Hybrid framework -- geometric warping for alignment + GAN-based refinement
- **GitHub**: https://github.com/sangyun884/HR-VITON

#### GP-VTON (CVPR 2023)
- **Paper**: "GP-VTON: Towards General Purpose Virtual Try-on via Collaborative Local-Flow Global-Parsing Learning"
- **Key Contribution**: Local-flow for fine-grained warping + global parsing for semantic consistency.
- **GitHub**: https://github.com/xiezhy6/GP-VTON

### 2.2 State-of-the-Art Diffusion Models (2024-2025)

#### IDM-VTON (ECCV 2024)
- **Paper**: "IDM-VTON: Improving Diffusion Models for Authentic Virtual Try-on in the Wild"
- **Authors**: Choi et al.
- **Architecture**: Dual UNets with multiple auxiliary modules. ~7B total parameters, 2679 GFLOPs/image.
- **Quality**: Very high fidelity, excellent detail preservation.
- **Inference**: Slowest among diffusion VTON models (~10s per image).
- **GitHub**: https://github.com/yisol/IDM-VTON
- **HuggingFace**: https://huggingface.co/yisol/IDM-VTON

#### StableVITON (CVPR 2024)
- **Paper**: "StableVITON: Learning Semantic Correspondence with Latent Diffusion Model for Virtual Try-On"
- **Architecture**: Zero cross-attention blocks that integrate encoder intermediate features into U-Net. No independent warping network needed. Novel attention total variation loss for sharp attention maps.
- **Inference**: ~7 seconds per image (1024x768).
- **GitHub**: https://github.com/rlawjdghek/StableVITON

#### OOTDiffusion (AAAI 2025)
- **Paper**: "OOTDiffusion: Outfitting Fusion based Latent Diffusion for Controllable Virtual Try-on"
- **Authors**: Hsu et al.
- **Architecture**: Outfitting UNet learns garment features, fused into denoising UNet via outfitting fusion in self-attention layers. Outfitting dropout for classifier-free guidance control of garment feature strength.
- **Advantage**: No redundant warping process; precise alignment via fusion.
- **Limitation**: Lower body garments not supported.
- **GitHub**: https://github.com/levihsu/OOTDiffusion
- **Trained on**: VITON-HD (half-body) and Dress Code (full-body).

#### CatVTON (ICLR 2025) -- BEST EFFICIENCY/QUALITY TRADEOFF
- **Paper**: "CatVTON: Concatenation Is All You Need for Virtual Try-On with Diffusion Models"
- **Authors**: Zheng-Chong et al.
- **Architecture**: Single compact UNet (no dual-UNet). Simply concatenates garment and person images in spatial dimension. Text encoder and cross-attentions removed. Only self-attention parameters are learnable.
- **Parameters**: 899.06M total, only 49.57M trainable
- **VRAM**: < 8GB for 1024x768 resolution
- **Inference**: ~35 seconds per image (standard diffusion steps)
- **Benchmark (VITON-HD)**: FID=5.43, LPIPS=0.0565
- **Eliminates**: Pose estimation, human parsing, captioning preprocessing
- **CatVTON + Flux.1**: Achieved SOTA on VITON-HD (Nov 2024)
- **GitHub**: https://github.com/Zheng-Chong/CatVTON
- **OpenVINO Support**: Available for optimized inference.

#### FitDiT (2024)
- **Paper**: "FitDiT: Advancing the Authentic Garment Details for High-fidelity Virtual Try-on"
- **Authors**: Boyuan Jiang et al.
- **Architecture**: First DiT (Diffusion Transformer) architecture for VTON. GarmentDiT for feature extraction + DenoisingDiT for generation. Garment priors evolution + frequency-domain learning with frequency distance loss.
- **Inference**: **4.57 seconds** (27% faster than StableVITON, 54% faster than IDM-VTON) at 1024x768, 25 denoising steps.
- **Quality**: Excellent high-frequency garment detail preservation.
- **GitHub**: https://github.com/BoyuanJiang/FitDiT
- **ComfyUI**: https://github.com/BoyuanJiang/FitDiT-ComfyUI

#### D4-VTON (ECCV 2024)
- **Paper**: "D4-VTON: Dynamic Semantics Disentangling for Differential Diffusion based Virtual Try-On"
- **GitHub**: https://github.com/Jerome-Young/D4-VTON

#### FLDM-VTON (IJCAI 2024)
- **Paper**: "FLDM-VTON: Faithful Latent Diffusion Model for Virtual Try-on"
- **Authors**: Chenhui Wang et al.
- **Key Contribution**: Uses warped clothes as starting point AND local condition. Novel clothes flattening network. Clothes-posterior sampling (replaces Gaussian sampling for faithful inference).
- **Performance**: Best/second-best LPIPS and SSIM on VITON-HD and DressCode.
- **arXiv**: https://arxiv.org/abs/2404.14162

#### M&M VTO (2024)
- **Paper**: "M&M VTO: Multi-Garment Virtual Try-On and Editing"
- **Key Contribution**: Multi-garment try-on. Takes multiple garment images + text description for layout + person image. Single-stage diffusion model at 1024x512.
- **Unique**: Mix-and-match capability for outfit composition.
- **Link**: https://mmvto.github.io/
- **arXiv**: https://arxiv.org/abs/2406.04542

#### MV-VTON (AAAI 2025)
- **Paper**: "MV-VTON: Multi-View Virtual Try-On with Diffusion Models"
- **Key Contribution**: Reconstructs try-on results from multiple views. SOTA on both MVG dataset and frontal-view benchmarks (VITON-HD, DressCode).
- **GitHub**: https://github.com/hywang2002/mv-vton

#### HAR-VTON (2025)
- **Paper**: "HAR-VTON: Diffusion-based VTON with Hybrid Attention and Receptive Field Modules"
- **Key Contribution**: Hybrid attention mechanism + receptive field block for multiscale feature extraction. Includes Cultural-VTON dataset (56 ethnic groups).

### 2.3 Size-Aware Virtual Try-On

#### Size-Aware Draping (SA Posters 2025)
- **Paper**: "Capturing Size-Aware Draping via Per-Garment 2D Try-On"
- **Authors**: Jingyuan Liu et al.
- **Key Contribution**: Conditional generative network trained per-garment-size (S, M, L). Switches between models to preview different sizes.
- **Significance**: Addresses the critical gap where most VTON models ignore garment size.

#### COTTON (ICCV 2023)
- **Paper**: "Size Does Matter: Size-aware Virtual Try-on via Clothing-oriented Transformation Try-on Network"
- **Key Contribution**: Landmark-guided transformation for precise clothing deformation. First model to allow size adjustment during try-on.

---

## 3. Real-Time Inference Optimization

### 3.1 Diffusion Acceleration Techniques

#### StreamDiffusion (ICCV 2025)
- **Paper**: "StreamDiffusion: A Pipeline-Level Solution for Real-Time Interactive Generation"
- **Performance**: Up to **91.07 FPS** on RTX 4090. Up to 59.6x speedup over Diffusers AutoPipeline.
- **Key Components**:
  - Stream Batch strategy (batched denoising of multiple frames)
  - Residual Classifier-Free Guidance (R-CFG)
  - Stochastic Similarity Filter (skips processing for minimal-change frames)
  - TensorRT integration with static batch sizes
- **TensorRT Boost**: 13-59.6x speedup depending on denoising steps
- **GitHub**: https://github.com/cumulo-autumn/StreamDiffusion
- **Applicability to VTON**: Could be adapted for streaming try-on with proper conditioning.

#### SDXL Turbo (Stability AI, 2024)
- **Method**: Adversarial Diffusion Distillation (ADD)
- **Steps**: 1-step generation
- **Speed**: Up to 4 images/second on NVIDIA hardware
- **Resolution**: 512x512 only
- **Limitation**: Resolution constraint; designed for text-to-image, not try-on.

#### SDXL Lightning (ByteDance, 2024)
- **Method**: Progressive Adversarial Diffusion Distillation
- **Steps**: 2, 4, or 8 steps
- **Resolution**: 1024px images
- **HuggingFace**: https://huggingface.co/ByteDance/SDXL-Lightning
- **Applicability**: Distillation technique transferable to VTON models.

#### Latent Consistency Models (LCM)
- **Paper**: "Latent Consistency Models: Synthesizing High-Resolution Images with Few-step Inference"
- **Steps**: 2-4 steps (vs. 20-30 for standard diffusion)
- **Speed**: Sub-second inference
- **TLCM variant**: Only 70 A100 GPU hours for training
- **LCM-LoRA**: Can be applied to existing models without retraining.
- **Link**: https://latent-consistency-models.github.io/

#### Hyper-SD / Hyper-SDXL
- **Steps**: 1-8 steps
- **Method**: Combines multiple acceleration techniques

### 3.2 VTON-Specific Acceleration

#### CAT-DM (CVPR 2024)
- **Paper**: "CAT-DM: Controllable Accelerated Virtual Try-on with Diffusion Model"
- **Key Contribution**: Combines GC-DM (try-on model) with pre-trained GAN + truncation-based acceleration.
- **Speedup**: **25x faster** than DCI-VTON's default 50-step sampling.
- **GitHub**: https://github.com/zengjianhao/CAT-DM

#### EfficientVITON (2025)
- **Paper**: "EfficientVITON: An Efficient Virtual Try-On Model using Optimized Diffusion Process"
- **Key Contribution**: Non-uniform timestep sampling in pre-trained diffusion model.
- **Speedup**: 72.4% inference time reduction, 45.3% training time reduction.

#### HSP-VTON (ETRI Journal, 2025)
- **Paper**: "High-speed and precise virtual try-on with two-stage semantic segmentation and a latent consistency model"
- **Method**: Applies LCM-LoRA to IDM-VTON -- only 5 inference steps, no retraining.
- **Performance**: 2.8% mIoU improvement on ATR dataset.

#### LiteMP-VTON (2025)
- **Paper**: "LiteMP-VTON: A Knowledge-Distilled Diffusion Model for Realistic and Efficient Virtual Try-On"
- **Method**: Cross-attention alignment distillation (CADM). Teacher-student distillation.
- **Efficiency**: Retains only **30% of parameters**. Memory reduced to 1/3. Inference time halved. FID drops only 10%.

#### MG-VTON (2025)
- **Paper**: "MG-VTON: A Lightweight Virtual Try-on Model with Knowledge Distillation for Real-time Performance"
- **Method**: Mobile device framework, no human parsing required.
- **Target**: Real-time on resource-constrained devices.

#### DM-VTON (WACV 2024) -- see Section 1.2
- **40 FPS, 37 MB** -- fastest available VTON model.

### 3.3 General Optimization Stack

#### TensorRT
- NVIDIA's inference optimizer for deep learning
- INT8 and FP16 post-training quantization
- **SD with TensorRT**: Nearly 2x faster with INT8 quantization
- CUDA Graphs: ~30% additional performance gain
- Static graph compilation for VTON pipelines

#### ONNX Runtime
- Cross-platform inference engine
- Execution Providers: CUDA, TensorRT, DirectML, OpenVINO, CoreML
- Standard path: PyTorch -> ONNX -> TensorRT (GPU) or OpenVINO (CPU/Intel)

#### OpenVINO
- CatVTON has official OpenVINO support (Intel optimization)
- Suitable for Intel-based edge devices
- https://docs.openvino.ai/2024/notebooks/catvton-with-output.html

---

## 4. Body Measurement & Size Estimation from Camera

### 4.1 SMPL-Based Body Shape Estimation

#### SMPL (Foundational -- MPI)
- **Model**: Skinned Multi-Person Linear model
- **Parameters**: 72 pose parameters (24 joints x 3), 10 shape parameters (beta)
- **Output**: 6890-vertex body mesh
- **Link**: https://smpl.is.tue.mpg.de/

#### SMPL-X (2019 -- MPI)
- **Extension**: Adds hands (MANO) and face (FLAME) to SMPL
- **Parameters**: 55 joints, 10 shape params, additional expression params

### 4.2 Human Mesh Recovery from Images

#### HMR / HMR 2.0 (2023-2024)
- **HMR**: End-to-end recovery of SMPL mesh from single RGB image
- **HMR 2.0**: Fully transformer-based (ViT backbone). Part of 4DHumans framework.
- **GitHub (4DHumans)**: https://github.com/shubham-goel/4D-Humans
- **Speed**: Near real-time on GPU

#### SMPLer-X (NeurIPS 2023)
- **Paper**: "SMPLer-X: Scaling Up Expressive Human Pose and Shape Estimation"
- **Key Contribution**: Foundation model for SMPL-X estimation, trained on multiple datasets.
- **GitHub**: https://github.com/SMPLCap/SMPLer-X
- **Updated (2025)**: SMPLest-X (TPAMI 2025) with stronger foundation models.
- **GitHub**: https://github.com/SMPLCap/SMPLest-X

#### TokenHMR (CVPR 2024)
- **Paper**: "TokenHMR: Advancing Human Mesh Recovery with a Tokenized Pose Representation"
- **Key Contribution**: Tokenized pose representation + Threshold-Adaptive Loss Scaling (TALS). Improved robustness to occlusion.
- **GitHub**: https://github.com/saidwivedi/TokenHMR

#### WHAM (2024)
- **Key Contribution**: 3D human motion + trajectory estimation from video. Projects camera to global coordinates. Uses foot-ground contact probability.
- **Significance for VTON**: Provides temporally consistent body shape in video.

#### BLADE (CVPR 2025)
- **Paper**: "BLADE: Single-view Body Mesh Estimation through Accurate Depth Estimation"
- **Key Contribution**: Leverages depth estimation for improved single-view body mesh recovery.

#### CameraHMR (2024)
- **Paper**: "CameraHMR: Aligning People with Perspective"
- **Key Contribution**: Camera-aware human mesh recovery for better metric-scale estimation.

### 4.3 Anthropometric Measurement Extraction

#### Focused Human Body Model (CVPR 2025)
- **Paper**: "A Focused Human Body Model for Accurate Anthropometric Measurements Extraction"
- **Authors**: Chen et al.
- **Architecture**: Frozen SMPLer-X backbone + trainable Bypass Network (CNN + ResNet). Anthropometric module outputs measurements per ISO 8559 standard.
- **Performance**: MAE of 3.32 cm for chest (vs. 5.1 cm with commercial software).
- **Significance**: First paper to directly extract ISO-standard body measurements from images.

#### A2B: Leveraging Anthropometric Measurements (CVSports@CVPR 2025)
- **Paper**: "Leveraging Anthropometric Measurements to Improve Human Mesh Estimation and Ensure Consistent Body Shapes"
- **Key Contribution**: Uses anthropometric measurements as constraints to improve mesh estimation accuracy and body shape consistency.
- **GitHub**: https://github.com/kaulquappe23/a2b_human_mesh

### 4.4 Measurement Tools & Libraries

#### SMPL-Anthropometry
- **Purpose**: Measure SMPL/SMPL-X body models, visualize measurements and landmarks.
- **Output**: Dictionary of measurements in cm.
- **GitHub**: https://github.com/DavidBoja/SMPL-Anthropometry

#### FlexiSMPL (2025)
- **Purpose**: Interactive 3D visualization with real-time measurement-based control.
- **Features**: 23 anthropometric measurements via sliders. ~60 FPS interaction rate. Sub-50ms measurement update latency.
- **Link**: https://taneemishere.github.io/flexismpl/

#### SMPL-Fitting
- **Purpose**: Fit SMPL body model to 3D scans.
- **GitHub**: https://github.com/DavidBoja/SMPL-Fitting

### 4.5 Integration with Virtual Try-On

#### ClothFit (2023)
- **Paper**: "ClothFit: Cloth-Human-Attribute Guided Virtual Try-On Network Using 3D Simulated Dataset"
- **Key Contribution**: Uses 3D physics simulator (Blender) to generate synthetic training data with varied cloth types, sizes, and body shapes. Bridges body measurements and clothing fit.

#### D-Garment (2025)
- **Paper**: "D-Garment: Physics-Conditioned Latent Diffusion for Dynamic Garment Deformations"
- **Key Contribution**: Physics-conditioned diffusion for realistic garment deformation based on body shape and motion.

---

## 5. Comparative Benchmark Summary

### 5.1 VITON-HD Benchmark (Paired Setting, 1024x768)

| Model | FID (lower=better) | LPIPS (lower=better) | Params | Inference Time | Year |
|-------|----|----|----|----|------|
| CatVTON+Flux | 5.59 | -- | 899M (49M trainable) | ~35s | 2024 |
| CatVTON | 5.43 | 0.0565 | 899M | ~35s | 2024 |
| FitDiT | ~5.5 | -- | -- | 4.57s | 2024 |
| IDM-VTON | 5.76 | 0.0603 | ~7B | ~10s | 2024 |
| StableVITON | -- | -- | -- | ~7s | 2024 |
| OOTDiffusion | -- | -- | -- | -- | 2024 |
| DM-VTON | Higher FID | -- | 37MB | **25ms (40 FPS)** | 2023 |

### 5.2 Speed vs. Quality Tiers

**Tier 1: Real-Time (>10 FPS)**
- DM-VTON: 40 FPS, acceptable quality, GAN-based
- StreamDiffusion-adapted: Potential 10+ FPS with optimization

**Tier 2: Near Real-Time (1-5 seconds)**
- FitDiT: 4.57s, high quality
- StableVITON: ~7s, high quality
- EfficientVITON: ~2-3s (estimated from 72.4% reduction)
- CAT-DM: ~2s (25x faster than 50-step baseline)

**Tier 3: Offline Quality (5-35 seconds)**
- CatVTON: ~35s, SOTA quality, minimal VRAM
- IDM-VTON: ~10s, highest quality
- FLDM-VTON: ~10-15s

**Tier 4: Video (offline processing)**
- Fashion-VDM: 64 frames at 512px in minutes
- DPIDM: Offline, high temporal consistency

### 5.3 Acceleration Potential

| Technique | Speedup | Applicability to VTON |
|-----------|---------|----------------------|
| LCM/LCM-LoRA | 5-10x (reduce to 4-5 steps) | Direct (HSP-VTON proved this) |
| TensorRT | 2-3x | Direct via ONNX export |
| StreamDiffusion | 13-59.6x | Needs adaptation for conditioning |
| Knowledge Distillation | 2-3x | LiteMP-VTON, MG-VTON |
| Adversarial Distillation | 10-25x (1-4 steps) | Needs VTON-specific training |
| INT8 Quantization | 1.5-2x | Standard optimization |

---

## 6. Recommendations for Retail Fitting Room Product

### 6.1 Proposed Architecture Pipeline

```
Camera Feed -> Body Estimation -> Garment Conditioning -> Try-On Generation -> Display
     |              |                    |                       |
  30 FPS      HMR 2.0/WHAM        Garment Encoder         Optimized Diffusion
              + SMPL-Anthro        (pre-computed)           or GAN Generator
```

### 6.2 Recommended Approach by Priority

#### Option A: Maximum Speed (Real-Time Mirror Experience)
- **Model**: DM-VTON (40 FPS) or custom GAN-based model
- **Body**: HMR 2.0 for body shape
- **Optimization**: TensorRT + INT8
- **Tradeoff**: Lower visual quality, no diffusion-level detail

#### Option B: Balanced (Near Real-Time, High Quality)
- **Model**: FitDiT or CatVTON + LCM-LoRA (reduce to 4-5 steps)
- **Body**: TokenHMR for robust estimation
- **Optimization**: TensorRT + StreamDiffusion pipeline concepts
- **Target**: 1-3 seconds per frame
- **Size Awareness**: Integrate SMPL body measurements into conditioning

#### Option C: Maximum Quality (Interactive Kiosk, 3-5s acceptable)
- **Model**: IDM-VTON or FitDiT with full denoising
- **Body**: SMPLer-X + Focused Body Model for ISO measurements
- **Size Fit**: Per-garment size models or COTTON-style size adjustment
- **Multi-view**: MV-VTON for 360-degree preview

### 6.3 Key Technical Decisions

1. **For video temporal consistency**: Use DPIDM's temporal attention approach or Fashion-VDM's progressive temporal training, but note these are not real-time.

2. **For size/fit accuracy**: Combine SMPL body measurements (using SMPL-Anthropometry) with size-aware VTON models (COTTON or per-garment approach). This is a gap in current research -- most VTON models ignore garment size entirely.

3. **For deployment optimization**:
   - PyTorch -> ONNX -> TensorRT is the standard path
   - Apply LCM-LoRA to reduce diffusion steps (proven by HSP-VTON)
   - StreamDiffusion's batch denoising and similarity filtering for video
   - CatVTON already has OpenVINO support for Intel hardware

4. **For body measurement**:
   - Pipeline: RGB Image -> HMR 2.0/TokenHMR -> SMPL mesh -> SMPL-Anthropometry -> measurements
   - CVPR 2025 Focused Body Model achieves 3.32 cm MAE -- approaching usability for garment sizing
   - FlexiSMPL provides real-time measurement visualization at 60 FPS

### 6.4 Open Challenges

1. **Real-time diffusion VTON does not exist yet** -- the closest is DM-VTON (GAN-based) at 40 FPS. Diffusion models need 4-35 seconds.
2. **Size/fit representation** is largely absent from current VTON models -- most warp garments without considering body-garment size relationship.
3. **Video temporal consistency** and real-time speed are currently mutually exclusive goals.
4. **Body measurement accuracy** from single RGB is ~3-5 cm MAE, which may be insufficient for precise garment sizing but usable for approximate fit visualization.

---

## References (Key GitHub Repositories)

| Repository | Model | Stars |
|-----------|-------|-------|
| https://github.com/KiseKloset/DM-VTON | DM-VTON (Real-time) | -- |
| https://github.com/Zheng-Chong/CatVTON | CatVTON (ICLR 2025) | -- |
| https://github.com/BoyuanJiang/FitDiT | FitDiT (DiT-based) | -- |
| https://github.com/yisol/IDM-VTON | IDM-VTON (ECCV 2024) | -- |
| https://github.com/rlawjdghek/StableVITON | StableVITON (CVPR 2024) | -- |
| https://github.com/levihsu/OOTDiffusion | OOTDiffusion (AAAI 2025) | -- |
| https://github.com/zengjianhao/CAT-DM | CAT-DM (CVPR 2024) | -- |
| https://github.com/cumulo-autumn/StreamDiffusion | StreamDiffusion | -- |
| https://github.com/shubham-goel/4D-Humans | HMR 2.0 / 4DHumans | -- |
| https://github.com/SMPLCap/SMPLer-X | SMPLer-X | -- |
| https://github.com/saidwivedi/TokenHMR | TokenHMR (CVPR 2024) | -- |
| https://github.com/DavidBoja/SMPL-Anthropometry | SMPL-Anthropometry | -- |
| https://github.com/minar09/awesome-virtual-try-on | Awesome VTON (curated list) | -- |
| https://github.com/Zheng-Chong/Awesome-Try-On-Models | Awesome Try-On Models | -- |
