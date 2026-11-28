//! Authored source-regression fixtures; these are not empirical benchmark queries.
use anyhow::Result;
use bmp::index::{
    forward_index::{fwd2bfwd, ForwardIndexBuilder},
    inverted_index::IndexBuilder,
};
use postings_console::engine::{search, Policy};
use serde_json::json;

fn main() -> Result<()> {
    let mut reports = Vec::new();
    for (name, docs) in [
        (
            "one-candidate-block",
            (0..16).map(|id| vec![(0_u32, id + 1)]).collect::<Vec<_>>(),
        ),
        (
            "last-block-can-win",
            (0..32)
                .map(|id| {
                    if id < 8 {
                        vec![(0, 100)]
                    } else if id < 16 {
                        vec![(1, 100)]
                    } else {
                        vec![(0, 60), (1, 60)]
                    }
                })
                .collect(),
        ),
    ] {
        let mut index = IndexBuilder::new(docs.len(), 16);
        let mut forward = ForwardIndexBuilder::new(docs.len());
        for (term, text) in [(0, "a"), (1, "b")] {
            let list: Vec<_> = docs
                .iter()
                .enumerate()
                .flat_map(|(id, doc)| {
                    doc.iter()
                        .filter(move |(t, _)| *t == term)
                        .map(move |(_, impact)| (id as u32, *impact))
                })
                .collect();
            index.insert_term(text, list.clone());
            forward.insert_posting_list(term, &list);
        }
        for id in 0..docs.len() {
            index.insert_document(&format!("authored-{id}"));
        }
        let index = index.build(false);
        let forward = fwd2bfwd(&forward.build(), 16);
        let cursors = bmp::query::cursors_from_query_text("a b", &index);
        let mut original =
            bmp::search::b_search_verbose(vec![cursors], &forward, 10, 1.0, 1.0, false);
        let original_hits: Vec<_> = original[0]
            .to_sorted_vec()
            .into_iter()
            .map(|hit| json!({"document": hit.doc_id.0, "score": hit.score}))
            .collect();
        let corrected = search("a b", &index, &forward, Policy::Exact, false)?;
        reports.push(json!({"authored_fixture": name, "upstream_commit": "67ad8c683fbc0c30145d1ee42c1dffbed8b12332",
            "original_main_branch_hits": original_hits, "audited_exact_hits": corrected.hits,
            "scope": "source-regression diagnostic, not a paper benchmark reproduction"}));
    }
    println!("{}", serde_json::to_string_pretty(&reports)?);
    Ok(())
}
