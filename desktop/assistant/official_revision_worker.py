"""Local worker for an explicitly owned two-final software experiment.

The caller opens the exact original source; this worker does not open a
microphone or create consent. Without the explicitly minted separate
fixture scope it cannot be constructed. No renderer task text or alternate
ASR/session route.
"""
from threading import Event,Thread
import time
from .official_revision_host import RevisionHostBinding
from .official_revision_transport import RevisionSocketTransport
from desktop.voice.continuous import ContinuousSpeechSource


class RevisionVoiceWorker:
    def __init__(self,source,binding,*,fixture_only,fixture_exchange=None):
        if (fixture_only is not True or type(source) is not ContinuousSpeechSource or type(binding) is not RevisionHostBinding
                or not binding.pair._approval.revision_fixture or binding.pair._approval.real
                or not (type(binding.link._transport) is RevisionSocketTransport and fixture_exchange is None
                        or callable(fixture_exchange))):
            raise ValueError('Explicit isolated revision source worker only')
        self.source=source;self.binding=binding;self.pair=binding.pair;self.owner=binding.owner
        self._exchange=fixture_exchange or self.pair.exchange_speech
        self.done=Event();self._begun=False;self.accepted=0;self.failure=None
    def start(self):
        if self._begun:return False
        self._begun=True
        Thread(target=self._run,name='xk-revision-source',daemon=True).start();return True
    def _run(self):
        proof=grant=None
        try:
            while self.pair._alive():
                if proof is None:
                    proof=self.source.take_ordinary_audio_proof(self.owner)
                    if proof is not None:
                        if proof.source is not self.source:raise RuntimeError('Wrong capture proof')
                        grant=self.pair._approval.bind_capture(self.owner,proof)
                        if grant is None:raise RuntimeError('Retired capture')
                elif self.accepted==1 and self.binding._ticket is not None and self.binding._ticket.veto.is_set() and self.binding._onset_witness is None:
                    if not self.binding.onset():raise RuntimeError('Unconfirmed onset')
                elif self.accepted<2:
                    snap=self.source.take_ordinary_audio_snapshot(self.owner,proof)
                    if snap is not None:
                        r=self.pair.begin_speech(self.owner,grant,snap)
                        if r is None:raise RuntimeError('Retired complete segment')
                        receipt=self._exchange(r)
                        if receipt is None or not self.binding.submit(receipt):raise RuntimeError('Unconfirmed final admission')
                        self.accepted+=1
                else:
                    # Already accepted the second complete sentence. The
                    # original source never produces a third; keep only its
                    # revocation/health until explicit Stop or deadline.
                    pass
                time.sleep(.015)
        except Exception:
            self.failure='local_revision_unconfirmed'
            self.binding.close_local()
        finally:
            self.binding.close_local();self.source.stop();self.done.set()
    def stop(self):
        self.binding.withdraw()
        self.source.stop()
