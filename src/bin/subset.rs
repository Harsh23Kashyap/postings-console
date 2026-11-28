use anyhow::{ensure, Result};
use bmp::ciff::{DocRecord, PostingsList};
use postings_console::wire;
use protobuf::Message;
use serde_json::json;
use std::{
    collections::HashSet,
    fs::File,
    io::{BufReader, BufWriter, Read, Write},
    path::Path,
};

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    ensure!(args.len() == 3, "usage: subset INPUT.ciff OUTPUT.ciff");
    let output = Path::new(&args[2]);
    ensure!(!output.exists(), "refuse to overwrite an existing prefix");
    let mut source = BufReader::new(File::open(&args[1])?);
    let header = wire::header(&wire::frame(&mut source)?)?;
    const DOCS: u32 = 100_000;
    ensure!(
        header.docs >= DOCS && header.lists <= 65_536,
        "source outside frozen index contract"
    );
    let mut writer = BufWriter::new(File::create(output)?);
    wire::write_frame(&mut writer, &wire::prefix_header(header.lists, DOCS)?)?;
    let mut terms = HashSet::new();
    let mut postings_in = 0_u64;
    let mut postings_out = 0_u64;
    let mut output_bytes = 256_u64;
    let max_output = 1_000_000_000_u64;
    for number in 0..header.lists {
        let mut list = PostingsList::parse_from_bytes(&wire::frame(&mut source)?)?;
        ensure!(terms.insert(list.get_term().to_string()), "duplicate term");
        let mut document = 0_u32;
        let mut previous = None;
        let mut kept = Vec::new();
        for posting in list.get_postings() {
            let delta = u32::try_from(posting.get_docid())?;
            document = document
                .checked_add(delta)
                .ok_or_else(|| anyhow::anyhow!("docID overflow"))?;
            ensure!(
                document < header.docs && previous.map_or(true, |id| document > id),
                "non-monotone or out-of-range posting"
            );
            ensure!(
                (0..=255).contains(&posting.get_tf()),
                "impact outside unsigned byte"
            );
            previous = Some(document);
            postings_in += 1;
            if document < DOCS {
                kept.push(posting.clone());
            }
        }
        postings_out += kept.len() as u64;
        list.set_df(kept.len() as i64);
        list.set_cf(kept.iter().map(|p| p.get_tf() as i64).sum());
        list.set_postings(protobuf::RepeatedField::from_vec(kept));
        let bytes = list.write_to_bytes()?;
        output_bytes += bytes.len() as u64 + 10;
        ensure!(
            output_bytes < max_output,
            "bounded prefix exceeded 1 GB write cap"
        );
        wire::write_frame(&mut writer, &bytes)?;
        if number % 1000 == 0 {
            eprintln!(
                "decoded lists {number}/{}; retained postings {postings_out}",
                header.lists
            );
        }
    }
    let mut seen_external = HashSet::new();
    for expected_id in 0..header.docs {
        let bytes = wire::frame(&mut source)?;
        let record = DocRecord::parse_from_bytes(&bytes)?;
        ensure!(
            record.get_docid() == expected_id as i32,
            "documents out of order"
        );
        ensure!(record.get_doclength() >= 0, "negative document length");
        if expected_id < DOCS {
            ensure!(
                seen_external.insert(record.get_collection_docid().to_string()),
                "duplicate external document ID in prefix"
            );
            output_bytes += bytes.len() as u64 + 10;
            ensure!(
                output_bytes < max_output,
                "bounded prefix exceeded 1 GB write cap"
            );
            wire::write_frame(&mut writer, &bytes)?;
        }
    }
    let mut tail = [0];
    ensure!(
        source.read(&mut tail)? == 0,
        "unexpected trailing CIFF bytes"
    );
    writer.flush()?;
    println!(
        "{}",
        json!({"source_documents": header.docs, "retained_documents": DOCS,
        "terms": header.lists, "source_postings": postings_in, "retained_postings": postings_out,
        "prefix_bytes": output.metadata()?.len(), "prefix_document_range": [0, DOCS - 1],
        "omitted_header_statistics": ["total_terms_in_collection", "average_doclength"]})
    );
    Ok(())
}
