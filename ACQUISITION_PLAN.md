# Source intake before evaluation

This is a non-commercial research study of the released BMP algorithm and a bounded stopping-rule extension. No paper headline, full-collection benchmark, new neural training, or commercial search service is implied.

## Inputs and terms

The central source is Mallia, Suel and Tonellotto, *Faster Learned Sparse Retrieval with Block-Max Pruning*, SIGIR 2024, DOI 10.1145/3626772.3657906. The five-page author PDF was read in full, alongside the seven-page PISA paper and ten-page Block-Max WAND paper. Source PDFs and extracted text stay local.

The native BMP repository is pinned at `67ad8c683fbc0c30145d1ee42c1dffbed8b12332`; its own code has an Apache 2.0 license. The source links CIFF Hub for its quantized impacts. The HF dataset card also declares Apache 2.0, but that declaration is not treated as granting ownership or unrestricted rights in the underlying MS MARCO collection.

Microsoft's [MS MARCO notice](https://microsoft.github.io/msmarco/Notice.html), read before intake, limits dataset use to non-commercial research and does not extend other intellectual-property rights in the underlying documents. This study stays within that research purpose. No commercial use is asserted. The raw CIFF, query vectors, decoded vectors, passage/query text, PDFs and copied upstream sources remain outside publication. The public package will contain independently written code, required code/font notices, source URLs/hashes and derived numerical research evidence; a separate privacy/scope review precedes publication.

## Exact bounded intake

- CIFF Hub revision: `b5378954a58cb1cc46019618451d6402cd65f8d6`.
- Input: `unicoil-tilde/ciff/bp-msmarco-passage-unicoil-quantized.ciff`.
- Exact source bytes: `6,003,296,238`.
- Expected SHA-256: `068d039f57a3ae31547a4ea107562c176d3cbdaf08ae0a079f2a5221db2537e2`.
- Released development-query file: `unicoil-tilde/queries/dev.pisa`, `28,596,887` bytes, SHA-256 `e7fda1c3c476e60a926790a7be9cc9a1348cbf0adce91cf81b382de2c2b19eef`.

The downloader uses the immutable dataset revision, verifies byte count and SHA-256, and preserves partial progress for exact range resumes. It creates no second full-size cache copy. It refuses a mismatched object, a range response with the wrong offset, or a combined local source/decoded footprint above 10,000,000,000 bytes. At least 12 GB of free disk is required before starting. Failed partial files are retained for diagnosis rather than silently downloaded again.

The decoded research collection is fixed before scoring: the first 100,000 document IDs in the released BP order, with their original quantized impacts and external IDs. This genuine released-data prefix is not a synthetic corpus, a representative random collection or the complete 8.8-million-passage benchmark. No source rows will be selected using relevance labels, retrieval outcomes or a favorable stopping result. The decoder must count every source record, validate monotone delta-coded document IDs and impact ranges, and retain explicit source/subset checksums and counts. It must stop if the size limit would be exceeded.

Query-file format and validity checks precede the scoring freeze. A query-disjoint development/evaluation split, all approximation settings, tie rules, exact controls, work counters, endpoint and handling of unsupported/empty inputs will be fixed in the protocol before evaluating any real query. Authored correctness fixtures may be used to test the implementation first and remain clearly separate from the released-data experiment.
