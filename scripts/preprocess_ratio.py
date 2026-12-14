#!/usr/bin/env python3
"""
preprocess_ratio.py — ONE compact file per (dataset, taxon, testValue, suffix)
================================================================================
18 files total.  Output is written OUTSIDE the workspace so VS Code's file
watcher is never triggered.

Output path  (default ~/ratio_cache):
  {out_root}/{dataset}/philogenie/{taxon}/ratio_{testValue}{suffix}.json.gz

Payload format (compact binary-in-JSON):
{
  "arms":     <int>,          // e.g. 378
  "ranks":    10,
  "reps":     ["rep_id0", ...],        // n_reps strings
  "ratios":   "<base64 of float32-LE array>",
              // length = n_reps * ranks * arms floats
              // order:  rep  -> rank -> arm  (outermost -> innermost)
  "patterns": "<base64 of uint8 array>",
              // each pattern is exactly 3 ASCII bytes (padded/truncated)
              // same ordering: rep -> rank -> arm
}

Browser decoding:
  const rBuf = Uint8Array.from(atob(d.ratios),   c=>c.charCodeAt(0)).buffer;
  const pBuf = Uint8Array.from(atob(d.patterns), c=>c.charCodeAt(0)).buffer;
  const ratios = new Float32Array(rBuf);
  // rep i, rank r, arm a -> ratios[i*ranks*arms + r*arms + a]
  // pattern at rep i rank r arm a:
  const off = (i*ranks*arms + r*arms + a) * 3;
  const pat = new TextDecoder().decode(pBuf.slice(off, off+3)).trimEnd();

Usage:
  python3 scripts/preprocess_ratio.py [--force] [--out-dir /path]
"""

import base64
import csv
import gzip
import json
import re
import struct
import sys
from pathlib import Path

# ── CLI args ──────────────────────────────────────────────────────────────────
FORCE = '--force' in sys.argv
_out_arg = next(
    (sys.argv[i + 1] for i, a in enumerate(sys.argv)
     if a == '--out-dir' and i + 1 < len(sys.argv)),
    None,
)
OUT_ROOT = Path(_out_arg) if _out_arg else Path.home() / 'ratio_cache'

# ── paths ─────────────────────────────────────────────────────────────────────
PUBLIC_DATA = Path(__file__).parent.parent / 'public' / 'data'

DATASETS    = ['1G_summary', '100S_summary']
TAXONS      = ['Prokaryote']
TEST_VALUES = ['all', 'cod', 'non']
SUFFIXES    = ['', '_chromosome', '_plasmid']
N_RANKS     = 10

# ── combined top-10 cell parser ──────────────────────────────────────────────
_TOP10_RE = re.compile(r"'([^']+)'\s*:\s*(\d+)")

# ── I/O helpers ───────────────────────────────────────────────────────────────
def open_csv(path: Path):
    if str(path).endswith('.gz'):
        return gzip.open(path, 'rt', newline='', encoding='utf-8')
    return open(path, 'r', newline='', encoding='utf-8')

def load_top10_ints(path: Path) -> dict:
    out = {}
    with open_csv(path) as f:
        for i, row in enumerate(csv.reader(f)):
            if i == 0 or not row or not row[0].strip():
                continue
            out[row[0].strip()] = [
                [int(count) for _, count in _TOP10_RE.findall(cell)]
                for cell in row[1:]
            ]
    return out

def load_top10_strs(path: Path) -> dict:
    out = {}
    with open_csv(path) as f:
        for i, row in enumerate(csv.reader(f)):
            if i == 0 or not row or not row[0].strip():
                continue
            out[row[0].strip()] = [
                [pattern for pattern, _ in _TOP10_RE.findall(cell)]
                for cell in row[1:]
            ]
    return out

def iter_total_counts(path: Path):
    with open_csv(path) as f:
        for i, row in enumerate(csv.reader(f)):
            if i == 0 or not row or not row[0].strip():
                continue
            vals = []
            for v in row[1:]:
                try:
                    vals.append(int(float(v)))
                except ValueError:
                    vals.append(0)
            yield row[0].strip(), vals

# ── core ──────────────────────────────────────────────────────────────────────
def process_combo(dataset, taxon, test_value, suffix):
    tag      = f'{dataset}/{taxon}/{test_value}{suffix}'
    dataset_dir = PUBLIC_DATA / dataset
    out_dir  = OUT_ROOT / dataset / 'philogenie' / taxon
    out_path = out_dir / f'ratio_{test_value}{suffix}.json.gz'

    if out_path.exists() and not FORCE:
        print(f'  [skip] {tag}  (already exists)')
        return

    def find_data_file(stem):
        for ext in ('.csv.gz', '.csv'):
            p = dataset_dir / (stem + ext)
            if p.exists():
                return p
        return None

    pc_path = find_data_file(f'hc_{taxon}_{test_value}_pattern_count{suffix}')
    top10_path = find_data_file(f'hc_{taxon}_{test_value}_pattern_top10{suffix}')
    if not pc_path or not top10_path:
        print(f'  [MISS] {tag}  — pattern_count or pattern_top10 file not found')
        return

    print(f'  [{tag}] loading top10 counts …',   flush=True)
    top_cnts = load_top10_ints(top10_path)
    print(f'  [{tag}] loading top10 patterns …', flush=True)
    top_pats = load_top10_strs(top10_path)

    print(f'  [{tag}] building arrays …', flush=True)
    rep_ids     = []
    ratio_buf   = bytearray()
    pattern_buf = bytearray()
    n_arms      = None

    for rep_id, totals in iter_total_counts(pc_path):
        if rep_id not in top_cnts or rep_id not in top_pats:
            continue
        cnts = top_cnts[rep_id]
        pats = top_pats[rep_id]
        if n_arms is None:
            n_arms = len(totals)
        rep_ids.append(rep_id)
        for rank in range(N_RANKS):
            for arm in range(n_arms):
                total = totals[arm] if arm < len(totals) else 0
                c     = cnts[arm][rank] if arm < len(cnts) and rank < len(cnts[arm]) else 0
                ratio_buf += struct.pack('<f', c / total if total > 0 else 0.0)
                p = pats[arm][rank] if arm < len(pats) and rank < len(pats[arm]) else ''
                pattern_buf += (p + '   ')[:3].encode('ascii', errors='replace')

    if n_arms is None:
        print(f'  [EMPTY] {tag}')
        return

    n_reps = len(rep_ids)
    print(f'  [{tag}] {n_reps} reps x {N_RANKS} ranks x {n_arms} arms -> encoding …', flush=True)

    payload = {
        'arms':     n_arms,
        'ranks':    N_RANKS,
        'reps':     rep_ids,
        'ratios':   base64.b64encode(bytes(ratio_buf)).decode('ascii'),
        'patterns': base64.b64encode(bytes(pattern_buf)).decode('ascii'),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_path, 'wb', compresslevel=6) as f:
        f.write(json.dumps(payload, separators=(',', ':')).encode('utf-8'))

    size_kb = out_path.stat().st_size // 1024
    print(f'  DONE {tag}  -> {out_path.name}  ({size_kb} KB)', flush=True)

# ── entry ─────────────────────────────────────────────────────────────────────
def main():
    print(f'Output root: {OUT_ROOT}')
    print(f'Force:       {FORCE}\n')
    for dataset in DATASETS:
        for taxon in TAXONS:
            print(f'\n[{dataset} / {taxon}]')
            for test_value in TEST_VALUES:
                for suffix in SUFFIXES:
                    process_combo(dataset, taxon, test_value, suffix)
    print('\nAll done.')
    print(f'\nServe during dev:')
    print(f'  npx serve {OUT_ROOT} --cors --listen 5200')
    print(f'  # add VITE_RATIO_BASE_URL=http://localhost:5200 to .env.local')

if __name__ == '__main__':
    main()
