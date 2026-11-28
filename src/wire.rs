//! Minimal framed-header handling for CIFF v1. Posting messages use upstream protobuf types.

use anyhow::{bail, ensure, Result};
use std::io::{Read, Write};

pub fn varint<R: Read>(input: &mut R) -> Result<u64> {
    let mut out = 0;
    for shift in (0..70).step_by(7) {
        let mut byte = [0];
        input.read_exact(&mut byte)?;
        ensure!(shift < 63 || byte[0] <= 1, "varint overflow");
        out |= ((byte[0] & 127) as u64) << shift;
        if byte[0] & 128 == 0 {
            return Ok(out);
        }
    }
    bail!("unterminated varint")
}

pub fn put_varint<W: Write>(output: &mut W, mut value: u64) -> Result<()> {
    while value >= 128 {
        output.write_all(&[(value as u8 & 127) | 128])?;
        value >>= 7;
    }
    output.write_all(&[value as u8])?;
    Ok(())
}

pub fn frame<R: Read>(input: &mut R) -> Result<Vec<u8>> {
    let len = usize::try_from(varint(input)?)?;
    ensure!(
        len <= 512 * 1024 * 1024,
        "CIFF message exceeds 512 MiB safety limit"
    );
    let mut bytes = vec![0; len];
    input.read_exact(&mut bytes)?;
    Ok(bytes)
}

pub fn write_frame<W: Write>(output: &mut W, bytes: &[u8]) -> Result<()> {
    put_varint(output, bytes.len() as u64)?;
    output.write_all(bytes)?;
    Ok(())
}

#[derive(Debug)]
pub struct Header {
    pub lists: u32,
    pub docs: u32,
}

pub fn header(bytes: &[u8]) -> Result<Header> {
    let mut cursor = std::io::Cursor::new(bytes);
    let mut lists = None;
    let mut docs = None;
    let mut version = 0;
    while cursor.position() < bytes.len() as u64 {
        let key = varint(&mut cursor)?;
        match key & 7 {
            0 => {
                let value = varint(&mut cursor)?;
                match key >> 3 {
                    1 => version = value,
                    2 => lists = Some(u32::try_from(value)?),
                    3 => docs = Some(u32::try_from(value)?),
                    _ => {}
                }
            }
            1 => {
                let mut skip = [0; 8];
                cursor.read_exact(&mut skip)?;
            }
            2 => {
                let length = varint(&mut cursor)?;
                ensure!(
                    length <= bytes.len() as u64 - cursor.position(),
                    "invalid header string length"
                );
                cursor.set_position(cursor.position() + length);
            }
            5 => {
                let mut skip = [0; 4];
                cursor.read_exact(&mut skip)?;
            }
            _ => bail!("unsupported protobuf header wire type"),
        }
    }
    ensure!(version == 1, "only CIFF v1 is supported");
    Ok(Header {
        lists: lists.ok_or_else(|| anyhow::anyhow!("missing list count"))?,
        docs: docs.ok_or_else(|| anyhow::anyhow!("missing doc count"))?,
    })
}

pub fn prefix_header(lists: u32, docs: u32) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    for (field, value) in [
        (1, 1),
        (2, lists as u64),
        (3, docs as u64),
        (4, lists as u64),
        (5, docs as u64),
    ] {
        put_varint(&mut bytes, field * 8)?;
        put_varint(&mut bytes, value)?;
    }
    let description = b"Bounded BP-order prefix; original quantized impacts; collection length statistics omitted, not zero-length observations";
    put_varint(&mut bytes, 8 * 8 + 2)?;
    put_varint(&mut bytes, description.len() as u64)?;
    bytes.extend_from_slice(description);
    Ok(bytes)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn header_and_frame_round_trip() {
        let raw = prefix_header(30_522, 100_000).unwrap();
        let mut framed = Vec::new();
        write_frame(&mut framed, &raw).unwrap();
        let recovered = frame(&mut framed.as_slice()).unwrap();
        let parsed = header(&recovered).unwrap();
        assert_eq!((parsed.lists, parsed.docs), (30_522, 100_000));
    }

    #[test]
    fn malformed_streams_fail_closed() {
        assert!(frame(&mut [5_u8, 1, 2].as_slice()).is_err());
        assert!(varint(&mut [255_u8; 12].as_slice()).is_err());
        assert!(header(&[8, 2, 16, 1, 24, 1]).is_err());
    }
}
