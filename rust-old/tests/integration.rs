//! Integration tests for muharrir.

#[cfg(all(feature = "inspector", feature = "expr"))]
#[test]
fn expr_driven_inspector_field() {
    use muharrir::expr::eval_f64;
    use muharrir::inspector::{Property, PropertySheet};

    let value = eval_f64("2 * pi").unwrap();
    let mut sheet = PropertySheet::new();
    sheet.push(Property::new("Transform", "x", format!("{value:.2}")));
    assert!(sheet.properties[0].value.contains("6.28"));
}

#[cfg(all(feature = "history", feature = "inspector"))]
#[test]
fn history_tracks_property_changes() {
    use muharrir::history::{Action, History};
    use muharrir::inspector::{Property, PropertySheet};

    let mut history = History::new();
    let mut sheet = PropertySheet::new();

    // Initial state
    sheet.push(Property::new("Transform", "x", "0.0"));

    // Record a change
    history.record(
        "inspector",
        Action::new(
            "set_property",
            serde_json::json!({"category": "Transform", "name": "x", "before": "0.0", "after": "5.0"}),
        ),
    );

    assert_eq!(history.len(), 1);
    assert!(history.verify());

    // Undo
    let entry = history.undo().unwrap();
    assert_eq!(entry.action(), "set_property");
}

#[cfg(feature = "hierarchy")]
#[test]
fn hierarchy_with_inspector() {
    use muharrir::hierarchy::{build_hierarchy, flatten};

    let parents = std::collections::HashMap::from([(2u64, 1u64), (3, 1)]);
    let tree = build_hierarchy(
        &[1, 2, 3],
        |id| parents.get(&id).copied(),
        |id| format!("Node {id}"),
    );
    let flat = flatten(&tree);
    assert_eq!(flat.len(), 3);
    assert_eq!(flat[0].depth, 0);
}

#[cfg(feature = "hw")]
#[test]
fn hardware_detection_works() {
    let profile = muharrir::HardwareProfile::detect();
    assert!(!profile.device_name.is_empty());
}

#[cfg(all(feature = "command", feature = "inspector"))]
#[test]
fn command_modifies_inspector() {
    use muharrir::command::{Command, CommandHistory};
    use muharrir::inspector::{Property, PropertySheet};
    use std::convert::Infallible;

    #[derive(Debug)]
    struct SetValue {
        name: &'static str,
        old_value: String,
        new_value: String,
    }

    impl Command for SetValue {
        type Target = PropertySheet;
        type Error = Infallible;

        fn apply(&mut self, target: &mut PropertySheet) -> Result<(), Infallible> {
            if let Some(p) = target.properties.iter_mut().find(|p| p.name == self.name) {
                self.old_value = std::mem::replace(&mut p.value, self.new_value.clone());
            }
            Ok(())
        }

        fn reverse(&mut self, target: &mut PropertySheet) -> Result<(), Infallible> {
            if let Some(p) = target.properties.iter_mut().find(|p| p.name == self.name) {
                p.value = self.old_value.clone();
            }
            Ok(())
        }

        fn description(&self) -> &str {
            "set value"
        }
    }

    let mut sheet = PropertySheet::new();
    sheet.push(Property::new("Transform", "x", "0.0"));

    let mut history = CommandHistory::new();
    history
        .execute(
            SetValue {
                name: "x",
                old_value: String::new(),
                new_value: "5.0".into(),
            },
            &mut sheet,
        )
        .unwrap();

    assert_eq!(sheet.properties[0].value, "5.0");

    history.undo(&mut sheet).unwrap();
    assert_eq!(sheet.properties[0].value, "0.0");

    history.redo(&mut sheet).unwrap();
    assert_eq!(sheet.properties[0].value, "5.0");
}

#[cfg(all(feature = "command", feature = "history"))]
#[test]
fn command_with_audit_trail() {
    use muharrir::command::{Command, CommandHistory};
    use muharrir::history::{Action, History};
    use std::convert::Infallible;

    #[derive(Debug)]
    struct Inc;

    impl Command for Inc {
        type Target = i32;
        type Error = Infallible;
        fn apply(&mut self, t: &mut i32) -> Result<(), Infallible> {
            *t += 1;
            Ok(())
        }
        fn reverse(&mut self, t: &mut i32) -> Result<(), Infallible> {
            *t -= 1;
            Ok(())
        }
        fn description(&self) -> &str {
            "increment"
        }
    }

    let mut value = 0i32;
    let mut commands = CommandHistory::new();
    let mut audit = History::new();

    // Execute command and record in audit trail
    commands.execute(Inc, &mut value).unwrap();
    audit.record(
        "command",
        Action::new("increment", serde_json::json!({"value": value})),
    );

    commands.execute(Inc, &mut value).unwrap();
    audit.record(
        "command",
        Action::new("increment", serde_json::json!({"value": value})),
    );

    assert_eq!(value, 2);
    assert_eq!(commands.undo_count(), 2);
    assert_eq!(audit.len(), 2);
    assert!(audit.verify());
}

#[cfg(all(feature = "history", feature = "expr"))]
#[test]
fn full_editor_workflow() {
    use muharrir::expr::{eval_f64, eval_or};
    use muharrir::history::{Action, History};

    let mut history = History::new();

    // User types expression into a property field
    let x = eval_f64("sin(pi/4)").unwrap();
    let y = eval_or("bad_input", 0.0);

    // Record the action
    history.record(
        "inspector",
        Action::new("set_transform", serde_json::json!({"x": x, "y": y})),
    );

    // Record another
    history.record(
        "hierarchy",
        Action::new("reparent", serde_json::json!({"child": 5, "parent": 1})),
    );

    assert_eq!(history.len(), 2);
    assert!(history.verify());

    // Undo both
    history.undo();
    history.undo();
    assert_eq!(history.cursor(), 0);

    // Redo one
    history.redo();
    assert_eq!(history.cursor(), 1);
}

#[cfg(all(feature = "notification", feature = "command"))]
#[test]
fn command_failure_logs_notification() {
    use muharrir::command::{Command, CommandHistory};
    use muharrir::notification::{NotificationLog, Severity};

    #[derive(Debug)]
    struct FailCmd;

    impl Command for FailCmd {
        type Target = i32;
        type Error = String;
        fn apply(&mut self, _t: &mut i32) -> Result<(), String> {
            Err("disk full".into())
        }
        fn reverse(&mut self, _t: &mut i32) -> Result<(), String> {
            Ok(())
        }
        fn description(&self) -> &str {
            "save"
        }
    }

    let mut value = 0i32;
    let mut history = CommandHistory::new();
    let mut log = NotificationLog::new();

    if let Err(e) = history.execute(FailCmd, &mut value) {
        log.push(format!("Command failed: {e}"), Severity::Error, "editor");
    }

    assert_eq!(log.len(), 1);
    assert_eq!(log.by_severity(Severity::Error).len(), 1);
    assert!(log.entries()[0].message.contains("disk full"));
}

#[cfg(all(feature = "selection", feature = "inspector"))]
#[test]
fn selection_drives_inspector() {
    use muharrir::inspector::{Property, PropertySheet};
    use muharrir::selection::Selection;

    // Simulate: select entity, show its properties in inspector
    let mut sel: Selection<u64> = Selection::new();
    sel.select(42);

    let mut sheet = PropertySheet::new();
    if let Some(&id) = sel.primary() {
        sheet.push(Property::new("Entity", "id", id.to_string()));
        sheet.push(Property::new("Transform", "position", "(0, 0, 0)"));
    }

    assert_eq!(sheet.len(), 2);
    assert_eq!(sheet.properties[0].value, "42");

    // Deselect clears inspector
    sel.clear();
    assert!(sel.primary().is_none());
}

#[cfg(all(feature = "dirty", feature = "command"))]
#[test]
fn dirty_tracks_command_execution() {
    use muharrir::command::{Command, CommandHistory};
    use muharrir::dirty::DirtyState;
    use std::convert::Infallible;

    #[derive(Debug)]
    struct Inc;
    impl Command for Inc {
        type Target = i32;
        type Error = Infallible;
        fn apply(&mut self, t: &mut i32) -> Result<(), Infallible> {
            *t += 1;
            Ok(())
        }
        fn reverse(&mut self, t: &mut i32) -> Result<(), Infallible> {
            *t -= 1;
            Ok(())
        }
        fn description(&self) -> &str {
            "inc"
        }
    }

    let mut value = 0i32;
    let mut history = CommandHistory::new();
    let mut dirty = DirtyState::new();

    // Execute command → dirty
    history.execute(Inc, &mut value).unwrap();
    dirty.mark_dirty();
    assert!(dirty.is_dirty());

    // Save → clean
    dirty.mark_clean();
    assert!(dirty.is_clean());

    // Undo → dirty again
    history.undo(&mut value).unwrap();
    dirty.mark_dirty();
    assert!(dirty.is_dirty());
    assert_eq!(dirty.changes_since_save(), 1);
}

#[cfg(all(feature = "recent", feature = "prefs"))]
#[test]
fn recent_files_in_preferences() {
    use muharrir::prefs::PrefsStore;
    use muharrir::recent::RecentFiles;
    use serde::{Deserialize, Serialize};

    #[derive(Debug, Serialize, Deserialize, Default, PartialEq)]
    struct AppPrefs {
        recent: RecentFiles,
        ui_scale: f32,
    }

    let mut prefs = AppPrefs {
        recent: RecentFiles::with_max(5),
        ui_scale: 1.25,
    };
    prefs.recent.add("/projects/game.salai");
    prefs.recent.add("/projects/demo.salai");

    let path = std::env::temp_dir().join("muharrir_integ_recent_prefs.json");
    PrefsStore::save(&prefs, &path).unwrap();

    let loaded: AppPrefs = PrefsStore::load(&path).unwrap();
    assert_eq!(loaded.recent.len(), 2);
    assert_eq!(
        loaded.recent.most_recent().unwrap().to_str().unwrap(),
        "/projects/demo.salai"
    );
    assert!((loaded.ui_scale - 1.25).abs() < f32::EPSILON);

    std::fs::remove_file(&path).ok();
}
