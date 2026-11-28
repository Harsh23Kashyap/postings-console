use anyhow::{ensure, Result};
use bmp::index::{forward_index::BlockForwardIndex, inverted_index::Index};
use bmp::query::cursor::{RangeMaxScore, RangeMaxScoreCursor};
use serde::{Deserialize, Serialize};
use std::{
    cmp::Reverse,
    collections::{BTreeMap, BinaryHeap},
};

pub const K: usize = 10;

#[derive(Clone, Copy, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub enum Policy {
    Exact,
    Alpha(u32, u32),
    Certificate,
}

impl Policy {
    pub fn name(self) -> String {
        match self {
            Self::Exact => "exact".into(),
            Self::Alpha(n, d) => format!("alpha-{:.2}", n as f64 / d as f64),
            Self::Certificate => "certificate-90".into(),
        }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct Hit {
    pub document: u32,
    pub score: u32,
}

#[derive(Default, Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct Counters {
    pub bound_products: u64,
    pub scoring_products: u64,
    pub blocks_scored: usize,
    pub documents_scored: usize,
    pub ordering_comparisons: u64,
    pub threshold_checks: usize,
}

impl Counters {
    pub fn products(&self) -> u64 {
        self.bound_products + self.scoring_products
    }
}

#[derive(Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct BlockTrace {
    pub block: usize,
    pub bound: u32,
    pub next_bound: Option<u32>,
    pub kth_score: Option<u32>,
    pub ninth_score: Option<u32>,
    pub scoring_products: u64,
}

#[derive(Debug, Serialize, Deserialize, PartialEq, Eq)]
pub struct Outcome {
    pub hits: Vec<Hit>,
    pub counters: Counters,
    pub next_bound: Option<u32>,
    pub certified_members: usize,
    pub trace: Vec<BlockTrace>,
}

#[derive(Default)]
struct TopK(BinaryHeap<Reverse<(u32, Reverse<u32>)>>);

impl TopK {
    fn insert(&mut self, score: u32, document: u32) {
        let candidate = Reverse((score, Reverse(document)));
        if self.0.len() < K {
            self.0.push(candidate);
        } else if candidate.0 > self.0.peek().unwrap().0 {
            self.0.pop();
            self.0.push(candidate);
        }
    }

    fn kth(&self) -> Option<u32> {
        if self.0.len() == K {
            Some(self.0.peek().unwrap().0 .0)
        } else {
            None
        }
    }

    fn ninth(&self) -> Option<u32> {
        if self.0.len() != K {
            return None;
        }
        let mut values: Vec<_> = self.0.iter().map(|entry| entry.0 .0).collect();
        Some(*values.select_nth_unstable(1).1)
    }

    fn hits(self) -> Vec<Hit> {
        let mut hits: Vec<_> = self
            .0
            .into_iter()
            .map(|Reverse((score, Reverse(document)))| Hit { document, score })
            .collect();
        hits.sort_unstable_by_key(|hit| (Reverse(hit.score), hit.document));
        hits
    }
}

pub fn query_weights(text: &str) -> BTreeMap<String, u32> {
    let mut counts = BTreeMap::new();
    for token in text.split_whitespace() {
        *counts.entry(token.to_string()).or_insert(0_u32) += 1;
    }
    let max = counts.values().copied().max().unwrap_or(0);
    if max > 32 {
        for count in counts.values_mut() {
            *count = ((*count as u64 * 32 + max as u64 - 1) / max as u64) as u32;
        }
    }
    counts
}

pub fn search(
    text: &str,
    index: &Index,
    forward: &BlockForwardIndex,
    policy: Policy,
    trace: bool,
) -> Result<Outcome> {
    let weights = query_weights(text);
    let cursors: Vec<_> = weights
        .iter()
        .filter_map(|(term, weight)| index.get_cursor(term, *weight))
        .collect();
    let mut query = Vec::new();
    let mut ranges = Vec::new();
    for cursor in &cursors {
        ensure!(cursor.term_id() <= u16::MAX as u32, "term ID overflow");
        query.push((cursor.term_id() as u16, cursor.term_weight()));
        match cursor.range_max_scores() {
            RangeMaxScore::Raw(raw) => ranges.push((raw, cursor.term_weight() as u32)),
            RangeMaxScore::Compressed(_) => {
                anyhow::bail!("frozen runner requires raw block-max arrays")
            }
        }
    }
    query.sort_unstable_by_key(|entry| entry.0);
    let mut counters = Counters::default();
    let mut bounds = vec![0_u32; forward.data.len()];
    for (range, weight) in ranges {
        ensure!(
            range.len() == bounds.len(),
            "block-max vector shape mismatch"
        );
        for (bound, impact) in bounds.iter_mut().zip(range) {
            *bound = bound
                .checked_add(weight * *impact as u32)
                .ok_or_else(|| anyhow::anyhow!("upper bound overflow"))?;
            counters.bound_products += 1;
        }
    }
    run(
        &query,
        forward,
        index.num_documents(),
        bounds,
        policy,
        trace,
        counters,
    )
}

pub fn run(
    query: &[(u16, u8)],
    forward: &BlockForwardIndex,
    documents: usize,
    bounds: Vec<u32>,
    policy: Policy,
    trace: bool,
    mut counters: Counters,
) -> Result<Outcome> {
    ensure!(
        forward.block_size > 0 && forward.block_size <= 256,
        "invalid block size"
    );
    ensure!(
        documents >= K && bounds.len() == forward.data.len(),
        "index shape or corpus too small"
    );
    ensure!(
        forward.data.len() == documents.div_ceil(forward.block_size),
        "document/block count mismatch"
    );
    ensure!(
        query.windows(2).all(|pair| pair[0].0 < pair[1].0),
        "query coordinates must be unique and sorted"
    );
    ensure!(
        query.iter().all(|(_, weight)| *weight <= 32),
        "query weight exceeds the frozen contract"
    );
    if let Policy::Alpha(n, d) = policy {
        ensure!(d > 0 && n <= d, "alpha outside [0,1]");
    }
    let mut ordering: Vec<_> = bounds.into_iter().enumerate().collect();
    ordering.sort_unstable_by(|(aid, a), (bid, b)| {
        counters.ordering_comparisons += 1;
        b.cmp(a).then(aid.cmp(bid))
    });
    let mut top = TopK::default();
    let mut traces = Vec::new();
    let mut next_bound = None;
    for (position, &(block, bound)) in ordering.iter().enumerate() {
        let mut scores = vec![0_u32; forward.block_size];
        let terms = &forward.data[block];
        let mut cursor = 0;
        let before = counters.scoring_products;
        for &(coordinate, value) in query {
            while cursor < terms.len() && terms[cursor].0 < coordinate {
                cursor += 1;
            }
            if cursor == terms.len() {
                break;
            }
            if terms[cursor].0 == coordinate {
                for &(offset, impact) in &terms[cursor].1 {
                    ensure!(
                        (offset as usize) < scores.len(),
                        "invalid within-block document offset"
                    );
                    scores[offset as usize] = scores[offset as usize]
                        .checked_add(value as u32 * impact as u32)
                        .ok_or_else(|| anyhow::anyhow!("score overflow"))?;
                    counters.scoring_products += 1;
                }
            }
        }
        let count = forward
            .block_size
            .min(documents - block * forward.block_size);
        for (offset, &score) in scores.iter().take(count).enumerate() {
            ensure!(score <= bound, "score exceeds its block bound");
            top.insert(score, (block * forward.block_size + offset) as u32);
        }
        counters.blocks_scored += 1;
        counters.documents_scored += count;
        next_bound = ordering.get(position + 1).map(|(_, upper)| *upper);
        let kth = top.kth();
        let ninth = top.ninth();
        if trace {
            traces.push(BlockTrace {
                block,
                bound,
                next_bound,
                kth_score: kth,
                ninth_score: ninth,
                scoring_products: counters.scoring_products - before,
            });
        }
        if let (Some(upper), Some(threshold)) = (next_bound, kth) {
            counters.threshold_checks += 1;
            let stop = match policy {
                Policy::Exact => threshold > upper,
                Policy::Alpha(n, d) => threshold as u64 * d as u64 > upper as u64 * n as u64,
                Policy::Certificate => ninth.unwrap() > upper,
            };
            if stop {
                break;
            }
        }
    }
    let hits = top.hits();
    let certified_members = next_bound.map_or(K, |upper| {
        hits.iter().filter(|hit| hit.score > upper).count()
    });
    Ok(Outcome {
        hits,
        counters,
        next_bound,
        certified_members,
        trace: traces,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fixture(documents: &[Vec<(u16, u8)>], block_size: usize) -> (BlockForwardIndex, Vec<u32>) {
        let mut data = Vec::new();
        let mut bounds = Vec::new();
        for chunk in documents.chunks(block_size) {
            let mut terms: BTreeMap<u16, Vec<(u8, u8)>> = BTreeMap::new();
            for (offset, doc) in chunk.iter().enumerate() {
                for &(term, impact) in doc {
                    terms.entry(term).or_default().push((offset as u8, impact));
                }
            }
            bounds.push(
                terms
                    .values()
                    .map(|postings| postings.iter().map(|(_, v)| *v as u32).max().unwrap_or(0))
                    .sum(),
            );
            data.push(terms.into_iter().collect());
        }
        (BlockForwardIndex { data, block_size }, bounds)
    }

    fn exhaustive(documents: &[Vec<(u16, u8)>], query: &[(u16, u8)]) -> Vec<Hit> {
        let mut out: Vec<_> = documents
            .iter()
            .enumerate()
            .map(|(id, doc)| Hit {
                document: id as u32,
                score: doc
                    .iter()
                    .map(|(term, impact)| {
                        query
                            .iter()
                            .find(|(q, _)| q == term)
                            .map_or(0, |(_, weight)| *weight as u32 * *impact as u32)
                    })
                    .sum(),
            })
            .collect();
        out.sort_by_key(|hit| (Reverse(hit.score), hit.document));
        out.truncate(K);
        out
    }

    #[test]
    fn one_block_and_partial_tail_are_evaluated() {
        let docs: Vec<_> = (0..13).map(|i| vec![(0, (i + 1) as u8)]).collect();
        for size in [8, 64] {
            let (forward, bounds) = fixture(&docs, size);
            let result = run(
                &[(0, 1)],
                &forward,
                docs.len(),
                bounds,
                Policy::Exact,
                true,
                Counters::default(),
            )
            .unwrap();
            assert_eq!(result.hits, exhaustive(&docs, &[(0, 1)]));
            assert_eq!(result.hits[0].document, 12);
            assert!(result.hits.iter().all(|h| h.document < 13));
        }
    }

    #[test]
    fn zero_queries_and_score_ties_have_canonical_ids() {
        for docs in [vec![vec![]; 41], vec![vec![(0, 5)]; 41]] {
            let (forward, bounds) = fixture(&docs, 16);
            for policy in [Policy::Exact, Policy::Alpha(1, 2), Policy::Certificate] {
                let result = run(
                    &[(0, 1)],
                    &forward,
                    docs.len(),
                    bounds.clone(),
                    policy,
                    true,
                    Counters::default(),
                )
                .unwrap();
                assert_eq!(result.hits, exhaustive(&docs, &[(0, 1)]));
                if policy != Policy::Alpha(1, 2) {
                    assert_eq!(result.certified_members, K);
                }
            }
        }
    }

    #[test]
    fn wide_scores_do_not_wrap_at_u16() {
        let docs = vec![(0..9).map(|term| (term, 255)).collect(); 11];
        let (forward, _) = fixture(&docs, 16);
        let result = run(
            &(0..9).map(|term| (term, 32)).collect::<Vec<_>>(),
            &forward,
            11,
            vec![73_440],
            Policy::Exact,
            true,
            Counters::default(),
        )
        .unwrap();
        assert_eq!(result.hits[0].score, 73_440);
    }

    #[test]
    fn unsafe_approximate_stop_is_not_a_certificate() {
        let docs: Vec<_> = (0..32)
            .map(|i| {
                vec![(
                    0,
                    if i < 9 {
                        100
                    } else if i < 16 {
                        1
                    } else {
                        90
                    },
                )]
            })
            .collect();
        let (forward, bounds) = fixture(&docs, 16);
        let cert = run(
            &[(0, 1)],
            &forward,
            32,
            bounds.clone(),
            Policy::Certificate,
            true,
            Counters::default(),
        )
        .unwrap();
        assert_eq!(cert.counters.blocks_scored, 1);
        assert_eq!(cert.certified_members, 9);
        let truth = exhaustive(&docs, &[(0, 1)]);
        assert_eq!(cert.hits.iter().filter(|h| truth.contains(h)).count(), 9);
        let unsafe_docs: Vec<_> = (0..32)
            .map(|i| {
                vec![(
                    0,
                    if i < 8 {
                        100
                    } else if i < 16 {
                        50
                    } else {
                        90
                    },
                )]
            })
            .collect();
        let (fwd, b) = fixture(&unsafe_docs, 16);
        let alpha = run(
            &[(0, 1)],
            &fwd,
            32,
            b.clone(),
            Policy::Alpha(1, 2),
            true,
            Counters::default(),
        )
        .unwrap();
        let cert = run(
            &[(0, 1)],
            &fwd,
            32,
            b,
            Policy::Certificate,
            true,
            Counters::default(),
        )
        .unwrap();
        assert_eq!(alpha.counters.blocks_scored, 1);
        assert_eq!(cert.counters.blocks_scored, 2);
    }

    #[test]
    fn deterministic_generated_cases_verify_exactness_and_certificate() {
        let mut state = 67_u64;
        for case in 0..80 {
            let docs: Vec<Vec<(u16, u8)>> = (0..(40 + case))
                .map(|_| {
                    (0..5)
                        .filter_map(|term| {
                            state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
                            (state % 3 != 0).then_some((term, ((state >> 32) % 256) as u8))
                        })
                        .collect()
                })
                .collect();
            let (forward, _) = fixture(&docs, 16);
            let query = [(0, 3), (2, 7), (4, 1)];
            let bounds: Vec<_> = forward
                .data
                .iter()
                .map(|block| {
                    query
                        .iter()
                        .map(|(q, w)| {
                            block
                                .iter()
                                .find(|(term, _)| term == q)
                                .map_or(0, |(_, list)| {
                                    list.iter().map(|(_, v)| *v as u32).max().unwrap_or(0)
                                        * *w as u32
                                })
                        })
                        .sum()
                })
                .collect();
            let truth = exhaustive(&docs, &query);
            let exact = run(
                &query,
                &forward,
                docs.len(),
                bounds.clone(),
                Policy::Exact,
                false,
                Counters::default(),
            )
            .unwrap();
            let cert = run(
                &query,
                &forward,
                docs.len(),
                bounds,
                Policy::Certificate,
                false,
                Counters::default(),
            )
            .unwrap();
            assert_eq!(exact.hits, truth);
            assert!(cert.hits.iter().filter(|h| truth.contains(h)).count() >= 9);
        }
    }

    #[test]
    fn repeated_terms_rescale_with_exact_ceiling_and_empty_is_valid() {
        assert!(query_weights("").is_empty());
        let text = format!("{} {} x", "q ".repeat(35), "a ".repeat(2));
        assert_eq!(
            query_weights(&text),
            BTreeMap::from([("a".into(), 2), ("q".into(), 32), ("x".into(), 1)])
        );
    }

    #[test]
    fn native_index_lookup_bounds_and_forward_data_match_an_independent_fixture() {
        use bmp::index::{
            forward_index::{fwd2bfwd, ForwardIndexBuilder},
            inverted_index::IndexBuilder,
        };
        let docs: Vec<Vec<(u16, u8)>> = (0..97)
            .map(|id| vec![(0, (id % 17) as u8), (1, (96 - id) as u8)])
            .collect();
        let mut inverted = IndexBuilder::new(docs.len(), 64);
        let mut forward = ForwardIndexBuilder::new(docs.len());
        for (term, name) in [(0, "a"), (1, "b")] {
            let list: Vec<_> = docs
                .iter()
                .enumerate()
                .map(|(id, doc)| (id as u32, doc[term].1 as u32))
                .collect();
            inverted.insert_term(name, list.clone());
            forward.insert_posting_list(term as u32, &list);
        }
        for id in 0..docs.len() {
            inverted.insert_document(&format!("authored-{id}"));
        }
        let native = inverted.build(false);
        let blocked = fwd2bfwd(&forward.build(), 64);
        let result = search("b a a unknown", &native, &blocked, Policy::Exact, true).unwrap();
        assert_eq!(result.hits, exhaustive(&docs, &[(0, 2), (1, 1)]));
        assert_eq!(result.counters.bound_products, 4);
        for block in &blocked.data {
            let native_scores =
                bmp::index::forward_index::block_score(&vec![(0, 2), (1, 1)], block, 64);
            assert!(native_scores.iter().all(|value| *value < u16::MAX));
        }
        let zero = search("unknown", &native, &blocked, Policy::Certificate, true).unwrap();
        assert_eq!(zero.counters.bound_products, 0);
        assert_eq!(zero.counters.scoring_products, 0);
        assert_eq!(
            zero.hits.iter().map(|hit| hit.document).collect::<Vec<_>>(),
            (0..10).collect::<Vec<_>>()
        );
    }
}
