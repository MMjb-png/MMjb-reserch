use convlog::{tenhou::Log, tenhou_to_mjai};
use std::env;
use std::fs;
use std::io::{BufWriter, Write};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = env::args().collect();

    if args.len() != 3 {
        eprintln!("Usage: mleague_to_mjai <input.json> <output.jsonl>");
        std::process::exit(1);
    }

    let input = fs::read_to_string(&args[1])?;
    let log = Log::from_json_str(&input)?;
    let events = tenhou_to_mjai(&log)?;

    let output = fs::File::create(&args[2])?;
    let mut writer = BufWriter::new(output);

    for event in &events {
        serde_json::to_writer(&mut writer, event)?;
        writer.write_all(b"\n")?;
    }

    writer.flush()?;

    println!("MJAI events: {}", events.len());

    Ok(())
}
