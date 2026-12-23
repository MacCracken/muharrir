//! Hardware capability detection for adaptive editor configuration.
//!
//! Uses [`ai_hwaccel`] to probe the system and maps results to
//! editor-relevant quality tiers and feature flags.

use ai_hwaccel::{AcceleratorFamily, AcceleratorRegistry};

/// Quality tier for rendering/viewport, derived from hardware capabilities.
#[derive(
    Debug, Clone, Copy, PartialEq, Eq, Hash, Default, serde::Serialize, serde::Deserialize,
)]
#[non_exhaustive]
pub enum QualityTier {
    /// Software fallback — CPU only, minimal effects.
    Low,
    /// Integrated or low-end discrete GPU.
    #[default]
    Medium,
    /// Discrete GPU with adequate VRAM (4+ GiB).
    High,
    /// High-end discrete GPU (8+ GiB VRAM).
    Ultra,
}

impl std::fmt::Display for QualityTier {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            QualityTier::Low => write!(f, "Low"),
            QualityTier::Medium => write!(f, "Medium"),
            QualityTier::High => write!(f, "High"),
            QualityTier::Ultra => write!(f, "Ultra"),
        }
    }
}

/// Editor-relevant hardware profile.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct HardwareProfile {
    /// Recommended quality tier.
    pub quality: QualityTier,
    /// Whether a GPU is available. NPUs, TPUs and other AI accelerators
    /// cannot render a viewport and do not count.
    pub has_gpu: bool,
    /// Total memory of all GPUs in bytes.
    pub gpu_memory_bytes: u64,
    /// Name of the GPU with the most memory, or of the best other device when
    /// there is no GPU.
    pub device_name: String,
    /// Number of detected accelerators (excluding CPU).
    pub accelerator_count: usize,
}

impl Default for HardwareProfile {
    fn default() -> Self {
        Self {
            quality: QualityTier::Medium,
            has_gpu: false,
            gpu_memory_bytes: 0,
            device_name: "Unknown".into(),
            accelerator_count: 0,
        }
    }
}

impl HardwareProfile {
    /// Detect hardware and build a profile.
    #[must_use]
    pub fn detect() -> Self {
        let registry = AcceleratorRegistry::detect();
        let profile = Self::from_registry(&registry);
        tracing::debug!(
            quality = %profile.quality,
            device = %profile.device_name,
            gpu = profile.has_gpu,
            "hardware detected"
        );
        profile
    }

    /// Build a profile from an existing registry.
    #[must_use]
    pub fn from_registry(registry: &AcceleratorRegistry) -> Self {
        let gpus = || registry.by_family(AcceleratorFamily::Gpu);
        let best_gpu = gpus().max_by_key(|p| p.memory_bytes);
        let has_gpu = best_gpu.is_some();
        let gpu_memory_bytes = gpus().fold(0_u64, |sum, p| sum.saturating_add(p.memory_bytes));
        let accelerator_count = registry
            .available()
            .filter(|p| !matches!(p.accelerator.family(), AcceleratorFamily::Cpu))
            .count();

        let device_name = best_gpu
            .or_else(|| registry.best_available())
            .map(|p| match &p.device_name {
                Some(name) => name.clone(),
                None => p.accelerator.to_string(),
            })
            .unwrap_or_else(|| "CPU".into());

        // One GPU drives the viewport, so memory is not pooled across GPUs.
        let quality = classify_quality(best_gpu.map(|p| p.memory_bytes));

        Self {
            quality,
            has_gpu,
            gpu_memory_bytes,
            device_name,
            accelerator_count,
        }
    }

    /// GPU memory in human-readable format.
    #[must_use]
    pub fn gpu_memory_display(&self) -> String {
        if self.gpu_memory_bytes == 0 {
            return "N/A".into();
        }
        let gib = self.gpu_memory_bytes as f64 / (1024.0 * 1024.0 * 1024.0);
        if gib >= 1.0 {
            format!("{gib:.1} GiB")
        } else {
            let mib = self.gpu_memory_bytes as f64 / (1024.0 * 1024.0);
            format!("{mib:.0} MiB")
        }
    }
}

const GIB: u64 = 1024 * 1024 * 1024;

/// Map the memory of the rendering GPU (`None` without a GPU) to a tier.
fn classify_quality(gpu_memory_bytes: Option<u64>) -> QualityTier {
    match gpu_memory_bytes {
        None => QualityTier::Low,
        Some(bytes) if bytes < 4 * GIB => QualityTier::Medium,
        Some(bytes) if bytes < 8 * GIB => QualityTier::High,
        Some(_) => QualityTier::Ultra,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use ai_hwaccel::{AcceleratorProfile, TpuVersion};

    #[test]
    fn default_profile() {
        let p = HardwareProfile::default();
        assert_eq!(p.quality, QualityTier::Medium);
        assert!(!p.has_gpu);
    }

    #[test]
    fn quality_tier_display() {
        assert_eq!(QualityTier::Low.to_string(), "Low");
        assert_eq!(QualityTier::Ultra.to_string(), "Ultra");
    }

    fn profile_of(devices: Vec<AcceleratorProfile>) -> HardwareProfile {
        HardwareProfile::from_registry(&AcceleratorRegistry::from_profiles(devices))
    }

    #[test]
    fn classify_boundaries() {
        assert_eq!(classify_quality(None), QualityTier::Low);
        assert_eq!(classify_quality(Some(0)), QualityTier::Medium);
        assert_eq!(classify_quality(Some(4 * GIB - 1)), QualityTier::Medium);
        assert_eq!(classify_quality(Some(4 * GIB)), QualityTier::High);
        assert_eq!(classify_quality(Some(8 * GIB - 1)), QualityTier::High);
        assert_eq!(classify_quality(Some(8 * GIB)), QualityTier::Ultra);
    }

    #[test]
    fn empty_registry_and_cpu_only_are_low() {
        for p in [
            profile_of(vec![]),
            profile_of(vec![AcceleratorProfile::cpu(64 * GIB)]),
        ] {
            assert_eq!(p.quality, QualityTier::Low);
            assert!(!p.has_gpu);
            assert_eq!(p.gpu_memory_bytes, 0);
            assert_eq!(p.accelerator_count, 0);
        }
    }

    #[test]
    fn ai_accelerator_is_not_a_gpu() {
        let tpu = AcceleratorProfile::tpu(0, 4, TpuVersion::V5p);
        let p = profile_of(vec![AcceleratorProfile::cpu(64 * GIB), tpu.clone()]);
        assert_eq!(p.quality, QualityTier::Low);
        assert!(!p.has_gpu);
        assert_eq!(p.gpu_memory_bytes, 0);
        assert_eq!(p.accelerator_count, 1);

        // With both present the GPU decides, even though the TPU ranks higher.
        let mut gpu = AcceleratorProfile::cuda(0, 6 * GIB);
        gpu.device_name = Some("Test GPU".into());
        let p = profile_of(vec![tpu, gpu]);
        assert_eq!(p.quality, QualityTier::High);
        assert_eq!(p.device_name, "Test GPU");
        assert_eq!(p.gpu_memory_bytes, 6 * GIB);
        assert_eq!(p.accelerator_count, 2);
    }

    #[test]
    fn gpu_memory_is_not_pooled_for_the_tier() {
        let p = profile_of(vec![
            AcceleratorProfile::cuda(0, 4 * GIB),
            AcceleratorProfile::cuda(1, 4 * GIB),
        ]);
        assert_eq!(p.quality, QualityTier::High);
        assert_eq!(p.gpu_memory_bytes, 8 * GIB);
        assert_eq!(p.accelerator_count, 2);
    }

    #[test]
    fn unavailable_gpu_is_ignored() {
        let mut gpu = AcceleratorProfile::cuda(0, 24 * GIB);
        gpu.available = false;
        let p = profile_of(vec![AcceleratorProfile::cpu(16 * GIB), gpu]);
        assert_eq!(p.quality, QualityTier::Low);
        assert!(!p.has_gpu);
    }

    #[test]
    fn detect_returns_valid() {
        let p = HardwareProfile::detect();
        assert!(!p.device_name.is_empty());
    }

    #[test]
    fn gpu_memory_display() {
        let mut p = HardwareProfile::default();
        assert_eq!(p.gpu_memory_display(), "N/A");
        p.gpu_memory_bytes = 8 * 1024 * 1024 * 1024;
        assert_eq!(p.gpu_memory_display(), "8.0 GiB");
        p.gpu_memory_bytes = 512 * 1024 * 1024;
        assert_eq!(p.gpu_memory_display(), "512 MiB");
    }
}
