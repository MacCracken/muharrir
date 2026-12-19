//! Preferences storage with JSON persistence and XDG path resolution.
//!
//! Extracted from shruti's preferences system. Provides [`PrefsStore`] for
//! loading/saving any `Serialize + Deserialize` type to a JSON file with
//! proper directory creation, atomic replacement and Unix permission hardening.

use std::ffi::OsString;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

/// Errors from preference operations.
#[derive(Debug, thiserror::Error)]
#[non_exhaustive]
pub enum PrefsError {
    /// I/O error reading or writing the preferences file.
    #[error("io error: {0}")]
    Io(#[from] std::io::Error),
    /// JSON parse or serialization error.
    #[error("json error: {0}")]
    Json(#[from] serde_json::Error),
}

/// Load/save any serializable preferences type from a JSON file.
///
/// Handles directory creation, pretty-printing, atomic replacement, and Unix
/// permission hardening (0600). Consumers define their own preferences struct
/// with `#[derive(Serialize, Deserialize, Default)]` and use this
/// to persist it.
///
/// # Example
///
/// ```
/// use muharrir::{PrefsError, PrefsStore};
/// use serde::{Deserialize, Serialize};
///
/// #[derive(Serialize, Deserialize, Default)]
/// struct MyPrefs { ui_scale: f32, theme: String }
///
/// # fn main() -> Result<(), PrefsError> {
/// let path = std::env::temp_dir().join("muharrir_doc_example.json");
/// let mut prefs: MyPrefs = PrefsStore::load_or_default(&path);
/// prefs.theme = "dark".into();
/// PrefsStore::save(&prefs, &path)?;
/// # assert_eq!(PrefsStore::load::<MyPrefs>(&path)?.theme, "dark");
/// # std::fs::remove_file(&path)?;
/// # Ok(())
/// # }
/// ```
pub struct PrefsStore;

impl PrefsStore {
    /// Maximum preferences file size (1 MiB) to guard against OOM on
    /// corrupted or malicious files.
    const MAX_FILE_SIZE: u64 = 1024 * 1024;

    /// Load preferences from a JSON file.
    ///
    /// Rejects files larger than 1 MiB to prevent excessive memory use.
    pub fn load<T: serde::de::DeserializeOwned>(path: &Path) -> Result<T, PrefsError> {
        // Bound the read itself: the size reported by the file system is 0 for
        // devices and pipes, and can change before the read.
        let mut data = Vec::new();
        File::open(path)?
            .take(Self::MAX_FILE_SIZE + 1)
            .read_to_end(&mut data)?;
        Self::check_size(data.len())?;
        let prefs = serde_json::from_slice(&data)?;
        tracing::debug!(path = %path.display(), "preferences loaded");
        Ok(prefs)
    }

    /// Save preferences to a JSON file.
    ///
    /// Creates parent directories if needed. The file is replaced atomically:
    /// if saving fails or is interrupted, the previous preferences stay intact.
    /// On Unix the file is only ever readable by its owner (0600). A symlink is
    /// followed, so the link itself is preserved.
    ///
    /// Preferences that serialize to more than 1 MiB are rejected, because
    /// [`load`](Self::load) would refuse them.
    pub fn save<T: serde::Serialize>(prefs: &T, path: &Path) -> Result<(), PrefsError> {
        let data = serde_json::to_vec_pretty(prefs)?;
        Self::check_size(data.len())?;

        let target = fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf());
        if let Some(parent) = target.parent() {
            fs::create_dir_all(parent)?;
        }
        write_atomic(&target, &data)?;

        tracing::debug!(path = %path.display(), "preferences saved");
        Ok(())
    }

    fn check_size(len: usize) -> io::Result<()> {
        if len as u64 > Self::MAX_FILE_SIZE {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                format!("preferences too large (max {} bytes)", Self::MAX_FILE_SIZE),
            ));
        }
        Ok(())
    }

    /// Load preferences, falling back to `Default` if the file doesn't exist
    /// or can't be parsed. Anything but a missing file is logged as a warning,
    /// since saving the defaults would replace the unreadable preferences.
    pub fn load_or_default<T: serde::de::DeserializeOwned + Default>(path: &Path) -> T {
        match Self::load(path) {
            Ok(prefs) => prefs,
            Err(PrefsError::Io(e)) if e.kind() == io::ErrorKind::NotFound => {
                tracing::debug!(path = %path.display(), "no preferences file, using defaults");
                T::default()
            }
            Err(e) => {
                tracing::warn!(path = %path.display(), error = %e, "preferences unreadable, using defaults");
                T::default()
            }
        }
    }
}

/// Write `data` to a private temporary file next to `path`, then rename it
/// into place, so `path` always holds either the old or the new content.
fn write_atomic(path: &Path, data: &[u8]) -> io::Result<()> {
    // Renaming over a device or directory would replace or fail on it.
    if fs::metadata(path).is_ok_and(|m| !m.is_file()) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "preferences path is not a regular file",
        ));
    }
    let (mut file, tmp) = create_temp_beside(path)?;
    let result = file
        .write_all(data)
        // The content must reach the disk before the rename does, or a power
        // loss could leave an empty file behind.
        .and_then(|()| file.sync_all())
        .and_then(|()| fs::rename(&tmp, path));
    if result.is_err() {
        let _ = fs::remove_file(&tmp);
    }
    result
}

fn create_temp_beside(path: &Path) -> io::Result<(File, PathBuf)> {
    static NEXT: AtomicU64 = AtomicU64::new(0);

    let name = path.file_name().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "preferences path has no file name",
        )
    })?;
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut options, 0o600);

    loop {
        let unique = NEXT.fetch_add(1, Ordering::Relaxed);
        let mut tmp_name = OsString::from(".");
        tmp_name.push(name);
        tmp_name.push(format!(".{}-{unique}.tmp", std::process::id()));
        let tmp = path.with_file_name(tmp_name);
        match options.open(&tmp) {
            // Left behind by a crashed process that had the same id.
            Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
            result => return result.map(|file| (file, tmp)),
        }
    }
}

/// Resolve the XDG config directory for an application.
///
/// `$XDG_CONFIG_HOME/<app_name>`, or `~/.config/<app_name>` when the variable
/// is unset, empty or relative (the XDG specification requires ignoring those).
/// Falls back to `./<app_name>` if no home directory is found.
#[must_use]
pub fn config_dir(app_name: &str) -> PathBuf {
    config_base(
        std::env::var_os("XDG_CONFIG_HOME"),
        std::env::var_os("HOME"),
    )
    .join(app_name)
}

fn config_base(xdg_config_home: Option<OsString>, home: Option<OsString>) -> PathBuf {
    xdg_config_home
        .map(PathBuf::from)
        .filter(|dir| dir.is_absolute())
        .or_else(|| {
            home.filter(|dir| !dir.is_empty())
                .map(|dir| PathBuf::from(dir).join(".config"))
        })
        .unwrap_or_else(|| PathBuf::from("."))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde::{Deserialize, Serialize};

    #[derive(Debug, Clone, PartialEq, Serialize, Deserialize, Default)]
    struct TestPrefs {
        ui_scale: f32,
        theme: String,
        max_undo: usize,
    }

    #[test]
    fn save_and_load() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_save_load");
        let path = dir.join("prefs.json");

        let prefs = TestPrefs {
            ui_scale: 1.5,
            theme: "dark".into(),
            max_undo: 100,
        };

        PrefsStore::save(&prefs, &path).unwrap();
        let loaded: TestPrefs = PrefsStore::load(&path).unwrap();
        assert_eq!(loaded, prefs);

        std::fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn load_or_default_missing() {
        let path = Path::new("/tmp/muharrir_nonexistent_prefs_xyz.json");
        let prefs: TestPrefs = PrefsStore::load_or_default(path);
        assert_eq!(prefs, TestPrefs::default());
    }

    #[test]
    fn load_or_default_bad_json() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_bad_json");
        std::fs::create_dir_all(&dir).ok();
        let path = dir.join("bad.json");
        std::fs::write(&path, "not valid json{{{").unwrap();

        let prefs: TestPrefs = PrefsStore::load_or_default(&path);
        assert_eq!(prefs, TestPrefs::default());

        std::fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn creates_parent_directories() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_nested");
        let path = dir.join("deep").join("nested").join("prefs.json");

        let prefs = TestPrefs::default();
        PrefsStore::save(&prefs, &path).unwrap();
        assert!(path.exists());

        std::fs::remove_dir_all(&dir).ok();
    }

    #[cfg(unix)]
    #[test]
    fn unix_permissions() {
        use std::os::unix::fs::PermissionsExt;

        let dir = std::env::temp_dir().join("muharrir_prefs_test_perms");
        let path = dir.join("secure.json");

        PrefsStore::save(&TestPrefs::default(), &path).unwrap();

        let mode = std::fs::metadata(&path).unwrap().permissions().mode() & 0o777;
        assert_eq!(mode, 0o600);

        std::fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn config_dir_has_app_name() {
        let dir = config_dir("muharrir");
        assert!(dir.ends_with("muharrir"));
    }

    #[test]
    fn load_nonexistent_returns_error() {
        let result: Result<TestPrefs, _> = PrefsStore::load(Path::new("/no/such/file.json"));
        assert!(result.is_err());
    }

    #[test]
    fn load_rejects_oversized_file() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_oversized");
        std::fs::create_dir_all(&dir).ok();
        let path = dir.join("huge.json");

        // Write a file just over 1 MiB
        let data = vec![b' '; 1024 * 1024 + 1];
        std::fs::write(&path, &data).unwrap();

        let result: Result<TestPrefs, _> = PrefsStore::load(&path);
        assert!(result.is_err());
        let err_msg = result.unwrap_err().to_string();
        assert!(err_msg.contains("too large"));

        std::fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn prefs_error_display() {
        let err = PrefsError::Io(std::io::Error::new(std::io::ErrorKind::NotFound, "gone"));
        assert!(err.to_string().contains("io error"));
    }

    /// Names of the files in `dir`, sorted.
    fn file_names(dir: &Path) -> Vec<String> {
        let mut names: Vec<String> = fs::read_dir(dir)
            .unwrap()
            .map(|e| e.unwrap().file_name().into_string().unwrap())
            .collect();
        names.sort();
        names
    }

    #[test]
    fn failed_save_keeps_previous_file() {
        struct Unserializable;
        impl Serialize for Unserializable {
            fn serialize<S: serde::Serializer>(&self, _: S) -> Result<S::Ok, S::Error> {
                Err(serde::ser::Error::custom("no"))
            }
        }

        let dir = std::env::temp_dir().join("muharrir_prefs_test_failed_save");
        let path = dir.join("prefs.json");
        PrefsStore::save(&"old", &path).unwrap();

        // Loading would reject this size, so saving must not replace the file.
        let huge = "x".repeat(2 * 1024 * 1024);
        assert!(PrefsStore::save(&huge, &path).is_err());
        assert!(PrefsStore::save(&Unserializable, &path).is_err());

        assert_eq!(PrefsStore::load::<String>(&path).unwrap(), "old");
        assert_eq!(file_names(&dir), ["prefs.json"]);
        fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn save_replaces_file_and_leaves_no_temporaries() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_replace");
        let path = dir.join("prefs.json");
        PrefsStore::save(&"a longer first value", &path).unwrap();
        PrefsStore::save(&"second", &path).unwrap();
        assert_eq!(PrefsStore::load::<String>(&path).unwrap(), "second");
        assert_eq!(file_names(&dir), ["prefs.json"]);
        fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn concurrent_saves_never_expose_a_partial_file() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_concurrent");
        let path = dir.join("prefs.json");
        let value = |n: usize| vec![n; 2000];
        PrefsStore::save(&value(0), &path).unwrap();

        std::thread::scope(|scope| {
            for n in 1..=4 {
                let path = &path;
                scope.spawn(move || {
                    for _ in 0..10 {
                        PrefsStore::save(&value(n), path).unwrap();
                    }
                });
            }
            for _ in 0..200 {
                let loaded: Vec<usize> = PrefsStore::load(&path).unwrap();
                assert_eq!(loaded, value(loaded[0]));
            }
        });
        assert_eq!(file_names(&dir), ["prefs.json"]);
        fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn save_rejects_paths_that_are_not_files() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_not_a_file");
        fs::create_dir_all(&dir).unwrap();
        assert!(PrefsStore::save(&1, &dir).is_err());
        assert!(PrefsStore::save(&1, Path::new("/")).is_err());
        assert!(dir.is_dir());
        fs::remove_dir_all(&dir).ok();
    }

    #[cfg(unix)]
    #[test]
    fn save_writes_through_symlink() {
        let dir = std::env::temp_dir().join("muharrir_prefs_test_symlink");
        fs::remove_dir_all(&dir).ok();
        let real = dir.join("dotfiles").join("prefs.json");
        let link = dir.join("prefs.json");
        PrefsStore::save(&"old", &real).unwrap();
        std::os::unix::fs::symlink(&real, &link).unwrap();

        PrefsStore::save(&"new", &link).unwrap();
        assert!(fs::symlink_metadata(&link).unwrap().is_symlink());
        assert_eq!(PrefsStore::load::<String>(&real).unwrap(), "new");
        fs::remove_dir_all(&dir).ok();
    }

    #[cfg(unix)]
    #[test]
    fn size_limit_applies_to_special_files() {
        // The file system reports a size of 0 for this endless device.
        let err = PrefsStore::load::<String>(Path::new("/dev/zero")).unwrap_err();
        assert!(err.to_string().contains("too large"));
    }

    #[cfg(unix)]
    #[test]
    fn config_base_follows_xdg_rules() {
        let base = |xdg: Option<&str>, home: Option<&str>| {
            config_base(xdg.map(OsString::from), home.map(OsString::from))
        };
        assert_eq!(base(Some("/x"), Some("/h")), Path::new("/x"));
        for ignored in [None, Some(""), Some("rel/path")] {
            assert_eq!(base(ignored, Some("/h")), Path::new("/h/.config"));
        }
        assert_eq!(base(None, None), Path::new("."));
        assert_eq!(base(None, Some("")), Path::new("."));
    }
}
