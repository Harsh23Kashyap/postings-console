use anyhow::{ensure, Result};
use postings_console::engine::{search, Policy};
use serde::Deserialize;
use serde_json::json;
use std::{
    collections::HashSet,
    fs::File,
    io::{BufRead, BufReader, BufWriter, Write},
    path::Path,
    time::Instant,
};

#[derive(Deserialize)]
struct Query {
    id: String,
    query: String,
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    ensure!(
        Path::new("results/freeze.json").is_file(),
        "a prospective freeze is required before real-query retrieval"
    );
    ensure!(
        args.len() == 4,
        "usage: bench INDEX.bmp QUERIES.jsonl RESULTS.jsonl"
    );
    ensure!(
        !Path::new(&args[3]).exists(),
        "refuse to overwrite outcomes"
    );
    let (index, forward) = bmp::index::from_file(&args[1])?;
    ensure!(
        index.num_documents() == 100_000 && forward.block_size == 64,
        "not the frozen native prefix index"
    );
    let queries: Vec<Query> = BufReader::new(File::open(&args[2])?)
        .lines()
        .map(|line| Ok(serde_json::from_str(&line?)?))
        .collect::<Result<_>>()?;
    let mut unique = HashSet::new();
    ensure!(
        queries.iter().all(|q| unique.insert(&q.id)),
        "duplicate query IDs"
    );
    let policies = [
        Policy::Exact,
        Policy::Alpha(25, 100),
        Policy::Alpha(50, 100),
        Policy::Alpha(75, 100),
        Policy::Alpha(90, 100),
        Policy::Alpha(95, 100),
        Policy::Alpha(100, 100),
        Policy::Certificate,
    ];
    eprintln!(
        "untimed warm-up: {} queries, {} policies",
        queries.len(),
        policies.len()
    );
    for query in &queries {
        for &policy in &policies {
            search(&query.query, &index, &forward, policy, false)?;
        }
    }
    let mut output = BufWriter::new(File::create(&args[3])?);
    let mut records = Vec::with_capacity(queries.len() * policies.len() * 3);
    for repeat in 0..3 {
        for (position, query) in queries.iter().enumerate() {
            for offset in 0..policies.len() {
                let policy = policies[(offset + repeat) % policies.len()];
                let start = Instant::now();
                let result = search(&query.query, &index, &forward, policy, false)?;
                let elapsed = start.elapsed().as_nanos();
                records.push(
                    json!({"query_id": query.id, "repeat": repeat, "policy": policy.name(),
                    "elapsed_ns": elapsed, "outcome": result}),
                );
            }
            if position % 25 == 0 {
                eprintln!("repeat {repeat}, query {position}/{}", queries.len());
            }
        }
    }
    // Trace extraction follows every timed repeat, so it cannot warm an upcoming request.
    for (position, query) in queries.iter().take(4).enumerate() {
        for (policy_index, &policy) in policies.iter().enumerate() {
            let traced = search(&query.query, &index, &forward, policy, true)?;
            let record = &mut records[position * policies.len() + policy_index];
            ensure!(
                serde_json::to_value(&traced.hits)? == record["outcome"]["hits"]
                    && serde_json::to_value(&traced.counters)? == record["outcome"]["counters"],
                "post-timing trace changed computation"
            );
            record["outcome"]["trace"] = serde_json::to_value(traced.trace)?;
        }
    }
    for record in records {
        serde_json::to_writer(&mut output, &record)?;
        writeln!(output)?;
    }
    output.flush()?;
    Ok(())
}
