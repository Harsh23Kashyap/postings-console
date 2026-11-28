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
    for repeat in 0..3 {
        for (position, query) in queries.iter().enumerate() {
            for offset in 0..policies.len() {
                let policy = policies[(offset + repeat) % policies.len()];
                let trace = repeat == 0 && position < 4;
                let start = Instant::now();
                let result = search(&query.query, &index, &forward, policy, false)?;
                let elapsed = start.elapsed().as_nanos();
                let mut record = json!({"query_id": query.id, "repeat": repeat, "policy": policy.name(),
                    "elapsed_ns": elapsed, "outcome": result});
                if trace {
                    let traced = search(&query.query, &index, &forward, policy, true)?;
                    ensure!(
                        traced.hits == result.hits && traced.counters == result.counters,
                        "trace changed computation"
                    );
                    record["outcome"]["trace"] = serde_json::to_value(traced.trace)?;
                }
                serde_json::to_writer(&mut output, &record)?;
                writeln!(output)?;
            }
            if position % 25 == 0 {
                eprintln!("repeat {repeat}, query {position}/{}", queries.len());
            }
        }
        output.flush()?;
    }
    Ok(())
}
