//! Generic hierarchy tree — parent-child relationships with depth-first traversal.
//!
//! Used for layer trees (rasa), track trees (shruti/tazama), entity trees (salai),
//! and any editor that needs a collapsible tree panel.

use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::collections::hash_map::Entry;

/// A unique identifier for nodes in the hierarchy.
pub type NodeId = u64;

/// A node in the hierarchy tree.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HierarchyNode {
    /// Unique identifier for this node.
    pub id: NodeId,
    /// Display name.
    pub name: String,
    /// Child nodes.
    pub children: Vec<HierarchyNode>,
    /// Depth in the tree (0 = root).
    pub depth: usize,
}

/// A flattened hierarchy entry for display in a list/panel.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct FlatEntry {
    /// Nesting depth (0 = root).
    pub depth: usize,
    /// Node identifier.
    pub id: NodeId,
    /// Display name.
    pub name: String,
}

/// Maximum number of levels in a tree built by [`build_hierarchy`].
///
/// Keeps every recursive operation on the result (drop, clone, serialization,
/// a consumer's own tree renderer) safe from stack overflow when the input is
/// malformed, e.g. a project file holding one enormous parent chain.
pub const MAX_DEPTH: usize = 512;

/// Build a hierarchy tree from a flat list of items.
///
/// The `get_parent` closure returns `None` for root items or `Some(parent_id)`.
/// The `get_name` closure returns the display name for an item.
///
/// Every distinct id in `ids` appears exactly once in the result, whatever the
/// parent links look like:
///
/// - Items whose parent is not in `ids`, or is the item itself, are roots.
/// - Repeated ids are ignored after their first occurrence.
/// - A parent cycle is broken at its first member in `ids` order, which becomes
///   a root with the rest of the cycle below it.
/// - Items nested deeper than [`MAX_DEPTH`] are kept in depth-first order as
///   siblings on the deepest level.
#[must_use]
pub fn build_hierarchy<F, N>(ids: &[NodeId], get_parent: F, get_name: N) -> Vec<HierarchyNode>
where
    F: Fn(NodeId) -> Option<NodeId>,
    N: Fn(NodeId) -> String,
{
    // Nodes live in an arena in input order; links below are arena indices.
    let mut index_of: HashMap<NodeId, usize> = HashMap::with_capacity(ids.len());
    let mut arena: Vec<NodeId> = Vec::with_capacity(ids.len());
    for &id in ids {
        if let Entry::Vacant(slot) = index_of.entry(id) {
            slot.insert(arena.len());
            arena.push(id);
        }
    }

    let mut parents: Vec<Option<usize>> = arena
        .iter()
        .enumerate()
        .map(|(index, &id)| {
            get_parent(id)
                .and_then(|parent| index_of.get(&parent).copied())
                .filter(|&parent| parent != index)
        })
        .collect();
    let cycles = break_cycles(&mut parents);

    // Thread siblings into linked lists, back to front to keep input order.
    let mut first_root = None;
    let mut first_child = vec![None; arena.len()];
    let mut next_sibling = vec![None; arena.len()];
    for index in (0..arena.len()).rev() {
        let head = match parents[index] {
            Some(parent) => &mut first_child[parent],
            None => &mut first_root,
        };
        next_sibling[index] = head.replace(index);
    }

    // Iterative depth-first walk. `open` is the path from the current root to
    // the node being filled; `cursors` holds the next sibling on each level.
    let mut roots = Vec::new();
    let mut open: Vec<HierarchyNode> = Vec::new();
    let mut cursors = vec![first_root];
    let mut clamped = 0_usize;
    while let Some(cursor) = cursors.last_mut() {
        let Some(index) = *cursor else {
            cursors.pop();
            continue;
        };
        *cursor = next_sibling[index];
        let level = cursors.len() - 1;
        let depth = level.min(MAX_DEPTH - 1);
        clamped += usize::from(depth < level);
        close_nodes(&mut open, &mut roots, depth);
        let id = arena[index];
        open.push(HierarchyNode {
            id,
            name: get_name(id),
            children: Vec::new(),
            depth,
        });
        cursors.push(first_child[index]);
    }
    close_nodes(&mut open, &mut roots, 0);

    if cycles > 0 || clamped > 0 {
        tracing::warn!(cycles, clamped, "malformed hierarchy repaired");
    }
    tracing::debug!(roots = roots.len(), total = arena.len(), "hierarchy built");
    roots
}

/// Turn the parent links into a forest by detaching one node per cycle.
/// Returns the number of cycles broken.
fn break_cycles(parents: &mut [Option<usize>]) -> usize {
    // Which walk first reached each node. A walk that meets its own mark has
    // gone round a cycle; meeting an older mark joins an already-checked chain.
    let mut reached_by: Vec<Option<usize>> = vec![None; parents.len()];
    let mut cycles = 0;
    for start in 0..parents.len() {
        let mut current = Some(start);
        while let Some(node) = current {
            match reached_by[node] {
                None => {
                    reached_by[node] = Some(start);
                    current = parents[node];
                }
                Some(walk) if walk == start => {
                    let mut first = node;
                    let mut member = parents[node];
                    while let Some(next) = member.filter(|&next| next != node) {
                        first = first.min(next);
                        member = parents[next];
                    }
                    parents[first] = None;
                    cycles += 1;
                    break;
                }
                Some(_) => break,
            }
        }
    }
    cycles
}

/// Move finished nodes from the open path into their parents until `depth`
/// nodes remain open.
fn close_nodes(open: &mut Vec<HierarchyNode>, roots: &mut Vec<HierarchyNode>, depth: usize) {
    while open.len() > depth
        && let Some(node) = open.pop()
    {
        match open.last_mut() {
            Some(parent) => parent.children.push(node),
            None => roots.push(node),
        }
    }
}

/// Flatten a hierarchy tree into a depth-first list for display.
///
/// Iterative, so trees of any depth are flattened completely.
#[must_use]
pub fn flatten(nodes: &[HierarchyNode]) -> Vec<FlatEntry> {
    let mut result = Vec::new();
    let mut levels = vec![nodes.iter()];
    while let Some(level) = levels.last_mut() {
        let Some(node) = level.next() else {
            levels.pop();
            continue;
        };
        result.push(FlatEntry {
            depth: node.depth,
            id: node.id,
            name: node.name.clone(),
        });
        if !node.children.is_empty() {
            levels.push(node.children.iter());
        }
    }
    tracing::debug!(entries = result.len(), "hierarchy flattened");
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parents() -> std::collections::HashMap<NodeId, NodeId> {
        let mut m = std::collections::HashMap::new();
        m.insert(2, 1); // 2 is child of 1
        m.insert(3, 1); // 3 is child of 1
        m.insert(4, 2); // 4 is child of 2
        m
    }

    fn names(id: NodeId) -> String {
        match id {
            1 => "Root".into(),
            2 => "Child A".into(),
            3 => "Child B".into(),
            4 => "Grandchild".into(),
            _ => format!("Node {id}"),
        }
    }

    #[test]
    fn build_simple_tree() {
        let p = parents();
        let tree = build_hierarchy(&[1, 2, 3, 4], |id| p.get(&id).copied(), names);
        assert_eq!(tree.len(), 1);
        assert_eq!(tree[0].name, "Root");
        assert_eq!(tree[0].children.len(), 2);
    }

    #[test]
    fn flatten_depth_first() {
        let p = parents();
        let tree = build_hierarchy(&[1, 2, 3, 4], |id| p.get(&id).copied(), names);
        let flat = flatten(&tree);
        assert_eq!(flat.len(), 4);
        assert_eq!(flat[0].name, "Root");
        assert_eq!(flat[0].depth, 0);
        assert_eq!(flat[1].name, "Child A");
        assert_eq!(flat[1].depth, 1);
        assert_eq!(flat[2].name, "Grandchild");
        assert_eq!(flat[2].depth, 2);
        assert_eq!(flat[3].name, "Child B");
        assert_eq!(flat[3].depth, 1);
    }

    #[test]
    fn flatten_empty() {
        let flat = flatten(&[]);
        assert!(flat.is_empty());
    }

    #[test]
    fn flat_list_no_parents() {
        let tree = build_hierarchy(&[1, 2, 3], |_| None, names);
        assert_eq!(tree.len(), 3);
        for node in &tree {
            assert!(node.children.is_empty());
        }
    }

    #[test]
    fn orphan_treated_as_root() {
        // Node 10 has parent 99 which is not in the list
        let tree = build_hierarchy(&[1, 10], |id| if id == 10 { Some(99) } else { None }, names);
        assert_eq!(tree.len(), 2); // both are roots
    }

    #[test]
    fn self_parent_treated_as_root() {
        // Node whose parent is itself should be treated as root
        let tree = build_hierarchy(
            &[1, 2],
            |id| {
                if id == 1 { Some(1) } else { None }
            },
            names,
        );
        assert_eq!(tree.len(), 2);
    }

    /// `(id, depth)` pairs of the flattened tree.
    fn rows(tree: &[HierarchyNode]) -> Vec<(NodeId, usize)> {
        flatten(tree).iter().map(|e| (e.id, e.depth)).collect()
    }

    #[test]
    fn mutual_cycle_is_broken_at_first_member() {
        let tree = build_hierarchy(&[1, 2], |id| Some(if id == 1 { 2 } else { 1 }), names);
        assert_eq!(rows(&tree), [(1, 0), (2, 1)]);
    }

    #[test]
    fn cycle_with_branches_keeps_every_node() {
        // 5 → 4 → 2 → 3 → 4: the cycle is {2, 3, 4} and 5 hangs off it. 5 comes
        // first but is not on the cycle, so it must stay a child of 4.
        let links = HashMap::from([(5, 4), (4, 2), (2, 3), (3, 4)]);
        let tree = build_hierarchy(&[5, 2, 3, 4, 9], |id| links.get(&id).copied(), names);
        assert_eq!(rows(&tree), [(2, 0), (4, 1), (5, 2), (3, 2), (9, 0)]);
    }

    #[test]
    fn duplicate_ids_do_not_multiply_subtrees() {
        // Used to double the subtree on every level: 2^n nodes.
        let ids: Vec<NodeId> = (0..64).flat_map(|id| [id, id]).collect();
        let tree = build_hierarchy(&ids, |id| id.checked_sub(1), names);
        assert_eq!(flatten(&tree).len(), 64);
    }

    #[test]
    fn flat_entry_serde_roundtrip() {
        let entry = FlatEntry {
            depth: 2,
            id: 42,
            name: "Test Node".into(),
        };
        let json = serde_json::to_string(&entry).unwrap();
        let deserialized: FlatEntry = serde_json::from_str(&json).unwrap();
        assert_eq!(entry, deserialized);
    }

    #[test]
    fn over_deep_chain_keeps_every_node_in_order() {
        // Deep enough to overflow the stack if any step were recursive.
        let count = 200_000;
        let ids: Vec<NodeId> = (0..count).collect();
        let tree = build_hierarchy(&ids, |id| id.checked_sub(1), |id| format!("N{id}"));
        let flat = flatten(&tree);
        assert!(flat.iter().map(|e| e.id).eq(0..count));
        assert!(
            flat.iter()
                .all(|e| e.depth == (e.id as usize).min(MAX_DEPTH - 1))
        );
    }

    #[test]
    fn clamped_level_resumes_at_the_right_depth() {
        // A chain two levels too deep, then a sibling branch under the root.
        let last = MAX_DEPTH as NodeId + 1;
        let ids: Vec<NodeId> = (0..=last + 1).collect();
        let tree = build_hierarchy(
            &ids,
            |id| {
                if id == last + 1 {
                    Some(0)
                } else {
                    id.checked_sub(1)
                }
            },
            names,
        );
        let rows = rows(&tree);
        assert_eq!(rows.len(), ids.len());
        assert_eq!(rows[last as usize], (last, MAX_DEPTH - 1));
        assert_eq!(rows[last as usize + 1], (last + 1, 1));
        assert_eq!(tree.len(), 1);
        assert_eq!(tree[0].children.len(), 2);
    }

    #[test]
    fn flatten_handles_hand_built_trees_of_any_depth() {
        let mut node = HierarchyNode {
            id: 0,
            name: String::new(),
            children: vec![],
            depth: 0,
        };
        for id in 1..(MAX_DEPTH as NodeId * 2) {
            node = HierarchyNode {
                id,
                name: String::new(),
                children: vec![node],
                depth: 0,
            };
        }
        assert_eq!(flatten(&[node]).len(), MAX_DEPTH * 2);
    }

    #[test]
    fn deep_nesting() {
        let tree = build_hierarchy(
            &[1, 2, 3, 4, 5],
            |id| if id > 1 { Some(id - 1) } else { None },
            |id| format!("L{id}"),
        );
        assert_eq!(tree.len(), 1);
        let flat = flatten(&tree);
        assert_eq!(flat.len(), 5);
        assert_eq!(flat[4].depth, 4);
    }
}
