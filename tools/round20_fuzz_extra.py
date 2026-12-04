"""Fresh-seed round-20 resume corpus; run with PYTHONPATH=src."""
import random, json, hashlib
from pathlib import Path
r=random.Random(3582002)
from bisub.formats import parse_srt, parse_vtt, write_srt, write_vtt
from bisub.model import Cue
for i in range(4096):
    text=''.join(chr(r.choice((r.randrange(32,0xd800),r.randrange(0xe000,0x110000)))) for _ in range(1+i%70))
    # SRT container delimiters are deliberately absent; Unicode separators remain payload.
    start=r.randrange(10**10); end=start+r.randrange(10000)
    cue=Cue(1,start,end,[text])
    for reader,writer in ((parse_srt,write_srt),(parse_vtt,write_vtt)):
        result=reader(writer([cue]))
        assert result.skipped_count==0 and result.cues==[cue], i
print(json.dumps({'seed':3582002,'inputs':4096,'unexpected_exceptions':0,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},indent=2))
