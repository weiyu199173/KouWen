"""Add the same-owner typed speech adapter to an isolated reviewed Mac stage."""
from pathlib import Path
import sys, shutil
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PRISTINE=(ROOT/'upstream/freefall').resolve()
def prepare(stage):
    stage=Path(stage).resolve()
    if stage==PRISTINE or stage.is_relative_to(PRISTINE):raise ValueError('never patch upstream')
    base=stage/'app'
    client=base/'Sources/FreefallClient/ClientSession.swift'
    s=client.read_text()
    anchor='    public func sendText(_ text: String, replay: Bool = false) {'
    if s.count(anchor)!=1 or 'func sendKouwenSpeech(' in s:raise ValueError('wrong or already patched stage')
    pairs=[('KouwenOwnerSpeech.swift',base/'Sources/FreefallClient/KouwenOwnerSpeech.swift'),
           ('KouwenOwnerBridge.swift',base/'Sources/FreefallApp/KouwenOwnerBridge.swift'),
           ('KouwenOwnerSpeechTests.swift',base/'Tests/FreefallClientTests/KouwenOwnerSpeechTests.swift')]
    for src,dst in pairs:
        if dst.exists() or not dst.resolve().is_relative_to(stage) or not (HERE/src).is_file():raise ValueError(str(dst))
    if not client.resolve().is_relative_to(stage):raise ValueError(str(client))
    for src,dst in pairs:shutil.copyfile(HERE/src,dst)
    client.write_text(s+'\n'+(HERE/'KouwenOwnerSender.swift.inc').read_text()+'\n')
if __name__=='__main__':prepare(sys.argv[1])
