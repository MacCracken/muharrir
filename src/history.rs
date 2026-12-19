//! Undo/redo history backed by [`libro::AuditChain`].
//!
//! Combines shruti's apply/reverse command pattern with libro's tamper-evident
//! audit chain. Each editor action is recorded as a verifiable entry with
//! cursor-based undo/redo navigation.
//!
//! # Branching
//!
//! The audit chain is append-only: undoing an action and then recording a new
//! one never removes the undone entry from the chain. [`History`] therefore
//! tracks which entries are on the *active branch* separately. Undo, redo and
//! [`History::applied_entries`] only ever see the active branch, while
//! [`History::entries`], [`History::page`] and [`History::len`] expose the full
//! audit trail, abandoned actions included.

use libro::{AuditChain, AuditEntry, EventSeverity};
use serde_json::Value;
use std::borrow::Cow;

/// An editor action recorded in the history.
#[derive(Debug, Clone)]
pub struct Action {
    /// What kind of action (e.g. "set_position", "add_layer", "set_gain").
    pub kind: Cow<'static, str>,
    /// JSON payload with the action details (before/after state for reversal).
    pub details: Value,
}

impl Action {
    /// Create a new action with a static kind string (zero-allocation fast path).
    #[must_use]
    #[inline]
    pub fn new(kind: &'static str, details: Value) -> Self {
        Self {
            kind: Cow::Borrowed(kind),
            details,
        }
    }

    /// Create a new action with a dynamic kind string.
    #[must_use]
    #[inline]
    pub fn with_kind(kind: String, details: Value) -> Self {
        Self {
            kind: Cow::Owned(kind),
            details,
        }
    }
}

/// Undo/redo history for any editor.
pub struct History {
    chain: AuditChain,
    /// Chain indices of the actions on the active branch, oldest first.
    branch: Vec<usize>,
    /// Number of applied actions: `branch[..cursor]` is applied,
    /// `branch[cursor..]` can be redone.
    cursor: usize,
}

impl History {
    /// Create a new empty history.
    #[must_use]
    pub fn new() -> Self {
        Self {
            chain: AuditChain::new(),
            branch: Vec::new(),
            cursor: 0,
        }
    }

    /// Record a new action. Invalidates the redo stack.
    ///
    /// Undone actions leave the active branch but stay in the audit chain.
    pub fn record(&mut self, source: &str, action: Action) {
        let kind_ref: &str = &action.kind;
        let index = self.chain.len();
        self.chain
            .append(EventSeverity::Info, source, kind_ref, action.details);
        self.branch.truncate(self.cursor);
        self.branch.push(index);
        self.cursor = self.branch.len();
        tracing::debug!(
            source,
            kind = kind_ref,
            cursor = self.cursor,
            "action recorded"
        );
    }

    /// Whether there are actions that can be undone.
    #[must_use]
    #[inline]
    pub fn can_undo(&self) -> bool {
        self.cursor > 0
    }

    /// Whether there are actions that can be redone.
    #[must_use]
    #[inline]
    pub fn can_redo(&self) -> bool {
        self.cursor < self.branch.len()
    }

    /// Move the cursor back one step. Returns the action to undo.
    pub fn undo(&mut self) -> Option<&AuditEntry> {
        self.cursor = self.cursor.checked_sub(1)?;
        tracing::debug!(cursor = self.cursor, "undo");
        self.entry_on_branch(self.cursor)
    }

    /// Move the cursor forward one step. Returns the action to redo.
    pub fn redo(&mut self) -> Option<&AuditEntry> {
        if !self.can_redo() {
            return None;
        }
        self.cursor += 1;
        tracing::debug!(cursor = self.cursor, "redo");
        self.entry_on_branch(self.cursor - 1)
    }

    #[inline]
    fn entry_on_branch(&self, position: usize) -> Option<&AuditEntry> {
        self.chain.entries().get(*self.branch.get(position)?)
    }

    /// Number of total recorded actions, including undone ones that were
    /// abandoned by recording over them.
    #[must_use]
    #[inline]
    pub fn len(&self) -> usize {
        self.chain.len()
    }

    /// Whether the history is empty.
    #[must_use]
    #[inline]
    pub fn is_empty(&self) -> bool {
        self.chain.is_empty()
    }

    /// Current cursor position (number of applied actions).
    ///
    /// Counts positions on the active branch, so it is smaller than
    /// [`len`](Self::len) once actions have been undone or abandoned.
    #[must_use]
    #[inline]
    pub fn cursor(&self) -> usize {
        self.cursor
    }

    /// Verify the integrity of the entire history chain.
    #[must_use]
    pub fn verify(&self) -> bool {
        self.chain.verify().is_ok()
    }

    /// Get all entries in the chain, including undone and abandoned actions.
    #[must_use]
    pub fn entries(&self) -> &[AuditEntry] {
        self.chain.entries()
    }

    /// Get the currently applied actions, oldest first.
    ///
    /// These are not always contiguous in the chain: actions abandoned by
    /// undoing and then recording are skipped.
    #[must_use]
    pub fn applied_entries(&self) -> Vec<&AuditEntry> {
        (0..self.cursor)
            .filter_map(|position| self.entry_on_branch(position))
            .collect()
    }

    /// Get a page of the full audit trail for display.
    ///
    /// Out-of-range offsets and limits are clamped.
    #[must_use]
    pub fn page(&self, offset: usize, limit: usize) -> &[AuditEntry] {
        let entries = self.chain.entries();
        let start = offset.min(entries.len());
        let end = start.saturating_add(limit).min(entries.len());
        &entries[start..end]
    }
}

impl Default for History {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn action(kind: &'static str) -> Action {
        Action::new(kind, json!({"test": true}))
    }

    #[test]
    fn new_history_is_empty() {
        let h = History::new();
        assert!(h.is_empty());
        assert_eq!(h.len(), 0);
        assert_eq!(h.cursor(), 0);
        assert!(!h.can_undo());
        assert!(!h.can_redo());
    }

    #[test]
    fn record_increments_cursor() {
        let mut h = History::new();
        h.record("test", action("do_something"));
        assert_eq!(h.len(), 1);
        assert_eq!(h.cursor(), 1);
        assert!(h.can_undo());
        assert!(!h.can_redo());
    }

    #[test]
    fn undo_moves_cursor_back() {
        let mut h = History::new();
        h.record("test", action("a"));
        h.record("test", action("b"));

        let entry = h.undo().unwrap();
        assert_eq!(entry.action(), "b");
        assert_eq!(h.cursor(), 1);
        assert!(h.can_undo());
        assert!(h.can_redo());
    }

    #[test]
    fn redo_moves_cursor_forward() {
        let mut h = History::new();
        h.record("test", action("a"));
        h.undo();

        let entry = h.redo().unwrap();
        assert_eq!(entry.action(), "a");
        assert_eq!(h.cursor(), 1);
        assert!(!h.can_redo());
    }

    #[test]
    fn undo_at_start_returns_none() {
        let mut h = History::new();
        assert!(h.undo().is_none());
    }

    #[test]
    fn redo_at_end_returns_none() {
        let mut h = History::new();
        h.record("test", action("a"));
        assert!(h.redo().is_none());
    }

    #[test]
    fn undo_redo_roundtrip() {
        let mut h = History::new();
        h.record("test", action("a"));
        h.record("test", action("b"));
        h.record("test", action("c"));

        h.undo();
        h.undo();
        assert_eq!(h.cursor(), 1);

        h.redo();
        h.redo();
        assert_eq!(h.cursor(), 3);
        assert!(!h.can_redo());
    }

    #[test]
    fn verify_intact_chain() {
        let mut h = History::new();
        h.record("editor", action("move"));
        h.record("editor", action("rotate"));
        assert!(h.verify());
    }

    #[test]
    fn applied_entries_tracks_cursor() {
        let mut h = History::new();
        h.record("test", action("a"));
        h.record("test", action("b"));
        h.record("test", action("c"));

        assert_eq!(h.applied_entries().len(), 3);
        h.undo();
        assert_eq!(h.applied_entries().len(), 2);
    }

    #[test]
    fn page_returns_slice() {
        let mut h = History::new();
        for i in 0..10 {
            h.record(
                "test",
                Action::with_kind(format!("action_{i}"), json!({"test": true})),
            );
        }
        let page = h.page(5, 3);
        assert_eq!(page.len(), 3);
    }

    #[test]
    fn entries_preserves_details() {
        let mut h = History::new();
        let details = json!({"entity": 42, "before": [0, 0, 0], "after": [1, 2, 3]});
        h.record("inspector", Action::new("set_position", details.clone()));
        assert_eq!(h.entries()[0].details(), &details);
    }

    #[test]
    fn record_after_undo_invalidates_redo() {
        let mut h = History::new();
        h.record("test", action("a"));
        h.record("test", action("b"));
        h.record("test", action("c"));

        // Undo twice, then record new action
        h.undo();
        h.undo();
        assert_eq!(h.cursor(), 1);

        h.record("test", action("d"));
        // Only "a" and "d" are applied; "b" and "c" stay in the audit trail.
        assert_eq!(h.cursor(), 2);
        assert_eq!(h.len(), 4);
        assert!(!h.can_redo());
        assert!(h.can_undo());
        assert!(h.verify());
    }

    #[test]
    fn undo_after_branching_skips_abandoned_actions() {
        let mut h = History::new();
        h.record("test", action("a"));
        h.record("test", action("b"));
        h.record("test", action("c"));
        h.undo();
        h.undo();
        h.record("test", action("d"));

        let applied: Vec<_> = h.applied_entries().iter().map(|e| e.action()).collect();
        assert_eq!(applied, ["a", "d"]);

        // "b" and "c" were already undone and must never be handed out again.
        assert_eq!(h.undo().unwrap().action(), "d");
        assert_eq!(h.undo().unwrap().action(), "a");
        assert!(h.undo().is_none());

        assert_eq!(h.redo().unwrap().action(), "a");
        assert_eq!(h.redo().unwrap().action(), "d");
        assert!(h.redo().is_none());
    }

    #[test]
    fn record_after_undoing_everything() {
        let mut h = History::new();
        h.record("test", action("a"));
        h.undo();
        h.record("test", action("b"));
        assert_eq!(h.cursor(), 1);
        assert_eq!(h.undo().unwrap().action(), "b");
        assert!(!h.can_undo());
        assert_eq!(h.len(), 2);
    }

    #[test]
    fn page_clamps_offset_and_limit() {
        let mut h = History::new();
        for _ in 0..10 {
            h.record("test", action("a"));
        }
        assert_eq!(h.page(5, usize::MAX).len(), 5);
        assert!(h.page(10, 1).is_empty());
        assert!(h.page(usize::MAX, usize::MAX).is_empty());
    }

    #[test]
    fn applied_entries_empty_history() {
        let h = History::new();
        assert!(h.applied_entries().is_empty());
    }

    #[test]
    fn default_trait() {
        let h = History::default();
        assert!(h.is_empty());
    }
}
