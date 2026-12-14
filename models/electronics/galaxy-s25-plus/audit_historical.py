"""Reproduce historical R010B v1 exports, checking the recorded SHA-256 and size."""
import argparse
import hashlib
import json
from pathlib import Path
import model as v1


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--exports',type=Path,required=True)
    a=p.parse_args();a.exports.mkdir(parents=True,exist_ok=True)
    meta=json.loads(Path(__file__).with_name('meta.json').read_text())
    qa=meta.get('historical_v1',meta)['qa']
    hashes,sizes=qa['variant_sha256'],qa['variant_bytes']
    expected={f'{c}_{s}' for c in v1.COLORS for s in ('off','on')}
    assert set(hashes)==set(sizes)==expected
    for c in v1.COLORS:
        for state in ('off','on'):
            key=f'{c}_{state}'
            scene=v1.build(c,state);v1.validate(scene)
            raw=v1.glb_scene(scene).export(file_type='glb',include_normals=True)
            sha=hashlib.sha256(raw).hexdigest()
            assert sha==hashes[key] and len(raw)==sizes[key],(key,sha,len(raw))
            (a.exports/f'{c}-{state}.glb').write_bytes(raw)
            print(key,len(raw),sha,flush=True)
    print('PASS: all 14 historical exports match recorded SHA-256 and bytes')


if __name__=='__main__':main()
