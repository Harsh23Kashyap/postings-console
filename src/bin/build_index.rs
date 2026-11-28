use anyhow::{ensure, Result};
use bmp::{
    ciff::{DocRecord, PostingsList},
    index::{
        forward_index::{fwd2bfwd, ForwardIndexBuilder},
        inverted_index::IndexBuilder,
    },
};
use postings_console::wire;
use protobuf::Message;
use std::{
    fs::{self, File},
    io::{BufReader, BufWriter, Write},
    path::Path,
};

fn footprint(path: &Path) -> Result<u64> {
    let mut size = 0;
    for entry in fs::read_dir(path)? {
        let entry = entry?;
        let metadata = entry.metadata()?;
        ensure!(
            !entry.file_type()?.is_symlink(),
            "symlink in source/data footprint"
        );
        size += if metadata.is_dir() {
            footprint(&entry.path())?
        } else {
            metadata.len()
        };
    }
    Ok(size)
}

struct CappedWriter<W> {
    writer: W,
    remaining: u64,
}

impl<W: Write> Write for CappedWriter<W> {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() as u64 > self.remaining {
            return Err(std::io::Error::other(
                "source/data hard footprint cap reached",
            ));
        }
        let written = self.writer.write(bytes)?;
        self.remaining -= written as u64;
        Ok(written)
    }
    fn flush(&mut self) -> std::io::Result<()> {
        self.writer.flush()
    }
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().collect();
    ensure!(args.len() == 3, "usage: build_index PREFIX.ciff INDEX.bmp");
    ensure!(
        !Path::new(&args[2]).exists(),
        "refuse to overwrite an existing native index"
    );
    let occupied = footprint(Path::new("source"))? + footprint(Path::new("data"))?;
    ensure!(
        occupied + 1_000_000 < 10_000_000_000,
        "source/data cap already reached"
    );
    let mut input = BufReader::new(File::open(&args[1])?);
    let header = wire::header(&wire::frame(&mut input)?)?;
    ensure!(
        header.docs == 100_000 && header.lists <= 65_536,
        "not the frozen bounded CIFF"
    );
    let mut index = IndexBuilder::new(header.docs as usize, 64);
    let mut forward = ForwardIndexBuilder::new(header.docs as usize);
    for term in 0..header.lists {
        let list = PostingsList::parse_from_bytes(&wire::frame(&mut input)?)?;
        let mut document = 0_u32;
        let mut previous = None;
        let mut postings = Vec::new();
        for posting in list.get_postings() {
            document = document
                .checked_add(u32::try_from(posting.get_docid())?)
                .ok_or_else(|| anyhow::anyhow!("docID overflow"))?;
            ensure!(
                document < header.docs && previous.map_or(true, |id| document > id),
                "invalid document delta"
            );
            ensure!(
                (0..=255).contains(&posting.get_tf()),
                "impact outside unsigned byte"
            );
            previous = Some(document);
            postings.push((document, posting.get_tf() as u32));
        }
        index.insert_term(list.get_term(), postings.clone());
        forward.insert_posting_list(term, &postings);
    }
    for expected in 0..header.docs {
        let record = DocRecord::parse_from_bytes(&wire::frame(&mut input)?)?;
        ensure!(
            record.get_docid() == expected as i32,
            "document record out of order"
        );
        index.insert_document(record.get_collection_docid());
    }
    let index = index.build(false);
    let blocked = fwd2bfwd(&forward.build(), 64);
    let mut writer = CappedWriter {
        writer: BufWriter::new(File::create(&args[2])?),
        remaining: 10_000_000_000 - occupied - 1_000_000,
    };
    bincode::serialize_into(&mut writer, &(&index, &blocked))?;
    writer.flush()?;
    ensure!(
        footprint(Path::new("source"))? + footprint(Path::new("data"))? <= 10_000_000_000,
        "post-build footprint cap violation"
    );
    println!(
        "{}",
        serde_json::json!({"documents": index.num_documents(),
        "terms": index.posting_lists().len(), "block_size": blocked.block_size,
        "blocks": blocked.data.len(), "index_bytes": fs::metadata(&args[2])?.len(),
        "builder": "pinned native BMP IndexBuilder and fwd2bfwd; owned capped serialization"})
    );
    Ok(())
}
